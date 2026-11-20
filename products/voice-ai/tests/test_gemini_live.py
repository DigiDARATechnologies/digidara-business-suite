"""20 Nov 2026: opt-in Gemini Live call path; production path stays the default."""

import base64
import os
import struct
import unittest
from unittest.mock import patch

from app.api import gemini_live as gl
from app.api import plivo
from app.services.audio_utils import ulaw2pcm


class Cursor:
    def __init__(self, row=None):
        self.row = row
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if params:
            sql % tuple("x" for _ in params)

    def fetchone(self):
        return self.row


class Db:
    def __init__(self, row=None):
        self.cur = Cursor(row)
        self.commits = 0

    def cursor(self):
        return self.cur

    def commit(self):
        self.commits += 1


ENV = {"GEMINI_API_KEY": "k", "GEMINI_LIVE_TENANT_IDS": "", "GEMINI_LIVE_CAMPAIGN_IDS": ""}


class OptInTests(unittest.TestCase):
    def test_off_by_default(self):
        with patch.dict(os.environ, ENV):
            self.assertFalse(gl.gemini_live_enabled_for(54, 7))

    def test_listed_workspace_or_campaign(self):
        with patch.dict(os.environ, {**ENV, "GEMINI_LIVE_TENANT_IDS": "54, 60"}):
            self.assertTrue(gl.gemini_live_enabled_for(54, 7))
            self.assertFalse(gl.gemini_live_enabled_for(55, 7))
        with patch.dict(os.environ, {**ENV, "GEMINI_LIVE_CAMPAIGN_IDS": "7"}):
            self.assertTrue(gl.gemini_live_enabled_for(55, 7))

    def test_never_without_a_key(self):
        env = {"GEMINI_LIVE_TENANT_IDS": "54", "GEMINI_LIVE_API_KEY": "", "GEMINI_API_KEY": "",
               "GOOGLE_API_KEY": "", "GEMINI_API_KEYS": ""}
        with patch.dict(os.environ, env):
            self.assertFalse(gl.gemini_live_enabled_for(54, 7))


class RoutingTests(unittest.TestCase):
    def test_production_path_unless_listed(self):
        with patch.dict(os.environ, ENV):
            self.assertEqual(plivo._media_path(Db({"tenant_id": 54}), 7, "c1"), "/ws/plivo/media")
            self.assertEqual(plivo._media_path(None, 7, "c1"), "/ws/plivo/media")

    def test_listed_workspace_goes_to_gemini(self):
        with patch.dict(os.environ, {**ENV, "GEMINI_LIVE_TENANT_IDS": "54"}):
            self.assertEqual(plivo._media_path(Db({"tenant_id": 54}), 7, "c1"), "/ws/plivo/gemini")
            self.assertEqual(plivo._media_path(Db({"tenant_id": 9}), 7, "c1"), "/ws/plivo/media")

    def test_a_routing_error_keeps_production(self):
        class Broken:
            def cursor(self):
                raise RuntimeError("db down")
        with patch.dict(os.environ, {**ENV, "GEMINI_LIVE_TENANT_IDS": "54"}):
            self.assertEqual(plivo._media_path(Broken(), 7, "c1"), "/ws/plivo/media")

    def test_route_registered(self):
        self.assertIn("/ws/plivo/gemini", [r.path for r in gl.router.routes])


class ProtocolTests(unittest.TestCase):
    def test_setup_message(self):
        with patch.dict(os.environ, {"GEMINI_LIVE_SILENCE_MS": "50"}):  # clamped to 300
            msg = gl.build_setup_message("RULES", model="models/gemini-3.8-live", voice="Kore")["setup"]
        self.assertEqual(msg["model"], "models/gemini-3.8-live")
        self.assertEqual(msg["generationConfig"]["responseModalities"], ["AUDIO"])
        self.assertEqual(msg["systemInstruction"], {"parts": [{"text": "RULES"}]})
        self.assertEqual(msg["tools"][0]["functionDeclarations"][0]["name"], "end_call")
        vad = msg["realtimeInputConfig"]["automaticActivityDetection"]
        self.assertEqual(vad["silenceDurationMs"], 300)
        self.assertEqual(vad["startOfSpeechSensitivity"], "START_SENSITIVITY_LOW")
        self.assertEqual(msg["inputAudioTranscription"], {})
        self.assertEqual(msg["outputAudioTranscription"], {})

    def test_model_name_prefixed(self):
        with patch.dict(os.environ, {"GEMINI_LIVE_MODEL": "gemini-2.5-flash-native-audio-preview-12-2025"}):
            self.assertEqual(gl.gemini_live_model(), "models/gemini-2.5-flash-native-audio-preview-12-2025")
        with patch.dict(os.environ, {"GEMINI_LIVE_MODEL": ""}):
            self.assertEqual(gl.gemini_live_model(), "models/gemini-3.8-live")

    def test_audio_in_is_8k_pcm(self):
        mulaw = bytes([0xFF, 0x7F, 0x00, 0x80])
        audio = gl.audio_input_message(mulaw)["realtimeInput"]["audio"]
        self.assertEqual(audio["mimeType"], "audio/pcm;rate=8000")
        self.assertEqual(base64.b64decode(audio["data"]), ulaw2pcm(mulaw))

    def test_speak_first_and_tool_response(self):
        self.assertEqual(gl.speak_first_message("hi")["clientContent"]["turnComplete"], True)
        resp = gl.tool_response_message("id1", "end_call", "ok")["toolResponse"]["functionResponses"][0]
        self.assertEqual((resp["id"], resp["name"], resp["response"]), ("id1", "end_call", {"result": "ok"}))


class DownsamplerTests(unittest.TestCase):
    def test_averages_triples_and_carries_leftovers(self):
        d = gl.Downsampler24kTo8k()
        first = d.feed(struct.pack("<4h", 3, 6, 9, 30))       # 1 full triple + 1 carried
        second = d.feed(struct.pack("<2h", 30, 30))           # completes the carried triple
        self.assertEqual(struct.unpack("<1h", first), (6,))
        self.assertEqual(struct.unpack("<1h", second), (30,))

    def test_one_third_the_length(self):
        out = gl.Downsampler24kTo8k().feed(b"\x00\x00" * 2400)  # 100 ms at 24 kHz
        self.assertEqual(len(out), 800 * 2)                       # 100 ms at 8 kHz


class UsageTests(unittest.TestCase):
    def test_per_modality(self):
        usage = gl.usage_from_metadata({
            "promptTokenCount": 1500, "responseTokenCount": 400,
            "promptTokensDetails": [{"modality": "TEXT", "tokenCount": 1200}, {"modality": "AUDIO", "tokenCount": 300}],
            "responseTokensDetails": [{"modality": "AUDIO", "tokenCount": 400}],
        })
        self.assertEqual(usage, {"input_audio": 300, "input_text": 1200, "output_audio": 400, "output_text": 0})

    def test_totals_only(self):
        usage = gl.usage_from_metadata({"promptTokenCount": 100, "responseTokenCount": 50})
        self.assertEqual(usage, {"input_audio": 0, "input_text": 100, "output_audio": 50, "output_text": 0})

    def test_cost_uses_configured_rates(self):
        env = {"GEMINI_LIVE_AUDIO_INPUT_USD_PER_M": "3", "GEMINI_LIVE_TEXT_INPUT_USD_PER_M": "0.5",
               "GEMINI_LIVE_AUDIO_OUTPUT_USD_PER_M": "12", "GEMINI_LIVE_TEXT_OUTPUT_USD_PER_M": "2"}
        with patch.dict(os.environ, env):
            cost = gl.estimate_gemini_cost_usd({"input_audio": 1_000_000, "input_text": 2_000_000,
                                                "output_audio": 100_000, "output_text": 0})
        self.assertAlmostEqual(cost, 3 + 1 + 1.2)


class OptOutTests(unittest.TestCase):
    def test_writes_customer_and_suppression_like_production(self):
        db = Db()
        gl.record_opt_out(db, tenant_id=54, customer_id=9, phone="+91 98765 43210", call_sid="CA1")
        sql = " ".join(s for s, _ in db.cur.executed)
        self.assertIn("conversation_end_reason='customer_do_not_call'", sql)
        self.assertIn("do_not_call=TRUE", sql)
        self.assertIn("INSERT INTO suppression_list", sql)
        self.assertEqual(db.commits, 1)


if __name__ == "__main__":
    unittest.main()


class StoredKeyTests(unittest.TestCase):
    """A Gemini key saved in Provider Credentials turns the path on, but only
    for DigiDARA's own workspace (PLATFORM_ADMIN_TENANT_IDS)."""

    NO_ENV_KEY = {"GEMINI_LIVE_API_KEY": "", "GEMINI_API_KEY": "", "GOOGLE_API_KEY": "",
                  "GEMINI_API_KEYS": "", "GEMINI_LIVE_TENANT_IDS": "", "GEMINI_LIVE_CAMPAIGN_IDS": "",
                  "PLATFORM_ADMIN_TENANT_IDS": "42"}

    def run_with_key(self, tenant_id, stored="AIzaTEST"):
        from app.services import tenant_credentials_service as creds
        with patch.dict(os.environ, self.NO_ENV_KEY), \
             patch.object(creds, "resolve_gemini_api_key", return_value=stored):
            return (gl.gemini_live_enabled_for(tenant_id, 7, db=object()),
                    gl.gemini_key_for_call(object(), tenant_id))

    def test_our_workspace_with_saved_key_uses_gemini(self):
        self.assertEqual(self.run_with_key(42), (True, "AIzaTEST"))

    def test_customer_workspace_saved_key_is_ignored(self):
        self.assertEqual(self.run_with_key(54), (False, ""))

    def test_no_saved_key_stays_on_production(self):
        self.assertEqual(self.run_with_key(42, stored=None), (False, ""))

    def test_routing_uses_saved_key(self):
        from app.services import tenant_credentials_service as creds
        with patch.dict(os.environ, self.NO_ENV_KEY), \
             patch.object(creds, "resolve_gemini_api_key", return_value="AIzaTEST"):
            self.assertEqual(plivo._media_path(Db({"tenant_id": 42}), 7, "c1"), "/ws/plivo/gemini")
            self.assertEqual(plivo._media_path(Db({"tenant_id": 54}), 7, "c1"), "/ws/plivo/media")

    def test_gemini_is_a_storable_provider(self):
        from app.services import tenant_credentials_service as creds
        self.assertIn("gemini", creds.PROVIDERS)
        self.assertEqual(creds.REQUIRED_FIELDS["gemini"], ("api_key",))


class PlatformSwitchTests(unittest.TestCase):
    """Platform admin turns Gemini Live on/off for DigiDARA's own workspace only."""

    def call(self, fn, tenant_id, *args):
        from fastapi import HTTPException
        from app.api import platform_admin as pa
        from app.services import tenant_credentials_service as creds
        saved, removed = [], []
        db = Db({"id": tenant_id, "subscription_status": "active"})
        with patch.dict(os.environ, {"PLATFORM_ADMIN_TENANT_IDS": "42"}), \
             patch.object(creds, "set_credential", side_effect=lambda d, t, p, f: saved.append((t, p, f))), \
             patch.object(creds, "delete_credential", side_effect=lambda d, t, p: removed.append((t, p))):
            try:
                result = getattr(pa, fn)(tenant_id, *args, admin={"id": 1}, db=db)
            except HTTPException as exc:
                result = exc
        return result, saved, removed

    def test_turn_on_for_our_workspace(self):
        from app.api import platform_admin as pa
        result, saved, _ = self.call("enable_gemini_live", 42, pa.GeminiKeyIn(api_key="AIza" + "x" * 30))
        self.assertIn("Gemini Live is on", result["message"])
        self.assertEqual(saved, [(42, "gemini", {"api_key": "AIza" + "x" * 30})])

    def test_refused_for_customer_workspace(self):
        from app.api import platform_admin as pa
        result, saved, _ = self.call("enable_gemini_live", 54, pa.GeminiKeyIn(api_key="AIza" + "x" * 30))
        self.assertEqual(result.status_code, 409)
        self.assertEqual(saved, [])

    def test_turn_off(self):
        result, _, removed = self.call("disable_gemini_live", 42)
        self.assertIn("off", result["message"])
        self.assertEqual(removed, [(42, "gemini")])

    def test_routes_are_platform_admin_only(self):
        from app.api import platform_admin as pa
        for path in ("/platform/tenants/{tenant_id}/gemini-live",):
            for route in [r for r in pa.router.routes if r.path == path]:
                self.assertIn(pa.current_platform_admin, [d.call for d in route.dependant.dependencies])


class AnswerQualityTests(unittest.TestCase):
    """21 Nov 2026: Gemini calls connected fast but did not answer properly.
    Production gives answer rules + looked-up facts with every reply; Gemini
    only takes instructions at setup, so it gets them all up front."""

    def test_answer_rules_cover_the_per_turn_basics(self):
        rules = gl.GEMINI_ANSWER_RULES
        for phrase in ("Answer that question in your first sentence", "COMPLETE BUSINESS KNOWLEDGE",
                       "Do not go back to the sales script", "call end_call"):
            self.assertIn(phrase, rules)

    def test_full_knowledge_respects_a_larger_limit_only_when_asked(self):
        from types import SimpleNamespace
        from app.livekit_agent import memory_kb
        docs = [SimpleNamespace(text="fact " * 3000, collection="faq")]  # ~15k chars, over a 1k budget
        with patch.object(memory_kb, "_build_corpus", return_value=docs), \
             patch.object(memory_kb, "_for_campaign", side_effect=lambda corpus, cid: corpus), \
             patch.dict(os.environ, {"FULL_KNOWLEDGE_MAX_TOKENS": "1000"}):
            self.assertIsNone(memory_kb.get_full_knowledge("ta", tenant_id=1, db=None))            # production unchanged
            self.assertIsNotNone(memory_kb.get_full_knowledge("ta", tenant_id=1, db=None, max_tokens=60000))
