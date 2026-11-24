"""Gemini Live call path. 21 Nov 2026: on for every workspace that has a Gemini key."""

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


ENV = {"GEMINI_API_KEY": "k", "GEMINI_LIVE_TENANT_IDS": "", "GEMINI_LIVE_CAMPAIGN_IDS": "",
       "VOICE_CALL_ENGINE": ""}
OPENAI_ENGINE = {**ENV, "VOICE_CALL_ENGINE": "openai"}
NO_KEYS = {"GEMINI_LIVE_API_KEY": "", "GEMINI_API_KEY": "", "GOOGLE_API_KEY": "", "GEMINI_API_KEYS": ""}


class EngineSwitchTests(unittest.TestCase):
    def test_on_for_every_workspace_by_default(self):
        with patch.dict(os.environ, ENV):
            self.assertTrue(gl.gemini_live_enabled_for(54, 7))
            self.assertTrue(gl.gemini_live_enabled_for(999, None))

    def test_openai_engine_only_keeps_listed_ids(self):
        with patch.dict(os.environ, OPENAI_ENGINE):
            self.assertFalse(gl.gemini_live_enabled_for(54, 7))
        with patch.dict(os.environ, {**OPENAI_ENGINE, "GEMINI_LIVE_TENANT_IDS": "54, 60"}):
            self.assertTrue(gl.gemini_live_enabled_for(54, 7))
            self.assertFalse(gl.gemini_live_enabled_for(55, 7))
        with patch.dict(os.environ, {**OPENAI_ENGINE, "GEMINI_LIVE_CAMPAIGN_IDS": "7"}):
            self.assertTrue(gl.gemini_live_enabled_for(55, 7))

    def test_never_without_a_key(self):
        with patch.dict(os.environ, {**ENV, **NO_KEYS, "GEMINI_LIVE_TENANT_IDS": "54"}):
            self.assertFalse(gl.gemini_live_enabled_for(54, 7))

    def test_no_workspace_no_gemini(self):
        with patch.dict(os.environ, ENV):
            self.assertFalse(gl.gemini_live_enabled_for(None, 7))


class RoutingTests(unittest.TestCase):
    def test_every_workspace_goes_to_gemini(self):
        with patch.dict(os.environ, ENV):
            self.assertEqual(plivo._media_path(Db({"tenant_id": 54}), 7, "c1"), "/ws/plivo/gemini")
            self.assertEqual(plivo._media_path(Db({"tenant_id": 9}), 7, "c1"), "/ws/plivo/gemini")
            self.assertEqual(plivo._media_path(None, 7, "c1"), "/ws/plivo/media")

    def test_openai_engine_uses_old_path(self):
        with patch.dict(os.environ, OPENAI_ENGINE):
            self.assertEqual(plivo._media_path(Db({"tenant_id": 54}), 7, "c1"), "/ws/plivo/media")

    def test_a_routing_error_keeps_old_path(self):
        class Broken:
            def cursor(self):
                raise RuntimeError("db down")
        with patch.dict(os.environ, ENV):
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


class TranscriptLanguageHintTests(unittest.TestCase):
    def test_no_hint_by_default(self):
        with patch.dict(os.environ, {"GEMINI_LIVE_INPUT_LANGUAGE_CODES": ""}):
            setup = gl.build_setup_message("R", model="models/m", voice="")["setup"]
        self.assertEqual(setup["inputAudioTranscription"], {})

    def test_opt_in_language_codes(self):
        with patch.dict(os.environ, {"GEMINI_LIVE_INPUT_LANGUAGE_CODES": " ta, en ,"}):
            setup = gl.build_setup_message("R", model="models/m", voice="")["setup"]
        self.assertEqual(setup["inputAudioTranscription"], {"languageCodes": ["ta", "en"]})


class TranscriptAssemblerTests(unittest.TestCase):
    """Gemini's caller transcription has no guaranteed order: its tail can
    arrive after turnComplete. Those words must stay in their own turn."""

    def test_late_caller_words_stay_in_their_turn(self):
        t = gl.TranscriptAssembler(grace_seconds=1.0)
        t.add_user("எனக்கு Goa tour ")
        t.add_assistant("சரி, Goa tour விவரம் சொல்றேன்.")
        self.assertEqual(t.turn_complete(now=10.0), [])       # held, not cut off
        t.add_user("price வேணும்")                             # late tail of the same turn
        self.assertEqual(t.due(now=10.5), [])                  # still in grace
        self.assertEqual(t.due(now=11.0), [
            ("user", "எனக்கு Goa tour price வேணும்"),
            ("assistant", "சரி, Goa tour விவரம் சொல்றேன்."),
        ])
        t.add_user("next question")
        t.add_assistant("answer")
        t.turn_complete(now=20.0)
        self.assertEqual(t.flush_all(), [("user", "next question"), ("assistant", "answer")])

    def test_greeting_turn_has_no_empty_caller_line(self):
        t = gl.TranscriptAssembler(grace_seconds=1.0)
        t.add_assistant("வணக்கம்!")
        t.turn_complete(now=0.0)
        self.assertEqual(t.due(now=1.0), [("assistant", "வணக்கம்!")])

    def test_next_turn_completing_saves_the_held_one_first_in_order(self):
        t = gl.TranscriptAssembler(grace_seconds=5.0)
        t.add_user("one")
        t.add_assistant("reply one")
        t.turn_complete(now=0.0)
        t.add_assistant("reply two")
        self.assertEqual(t.turn_complete(now=1.0), [("user", "one"), ("assistant", "reply one")])
        self.assertEqual(t.flush_all(), [("assistant", "reply two")])

    def test_call_end_saves_everything_in_order(self):
        t = gl.TranscriptAssembler(grace_seconds=5.0)
        t.add_user("bye")
        t.add_assistant("goodbye")
        t.turn_complete(now=0.0)
        t.add_user(" hello?")
        t.add_assistant("partial")
        self.assertEqual(t.flush_all(), [("user", "bye hello?"), ("assistant", "goodbye"),
                                         ("assistant", "partial")])
        self.assertEqual(t.flush_all(), [])
        self.assertEqual(t.due(now=99.0), [])

    def test_grace_setting_is_clamped(self):
        with patch.dict(os.environ, {"GEMINI_LIVE_TRANSCRIPT_GRACE_MS": "99999"}):
            self.assertEqual(gl.transcript_grace_seconds(), 5.0)
        with patch.dict(os.environ, {"GEMINI_LIVE_TRANSCRIPT_GRACE_MS": ""}):
            self.assertEqual(gl.transcript_grace_seconds(), 1.0)

    def test_call_handler_uses_the_assembler_not_turn_complete_cutoff(self):
        import inspect
        src = inspect.getsource(gl.gemini_live_call)
        self.assertIn("lines_in.turn_complete(", src)
        self.assertIn("lines_in.flush_all()", src)
        self.assertNotIn('state["user_text"]', src)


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



class StoredKeyTests(unittest.TestCase):
    """Key order: workspace's own key -> server key -> DigiDARA workspace's key."""

    NO_ENV_KEY = {**NO_KEYS, "GEMINI_LIVE_TENANT_IDS": "", "GEMINI_LIVE_CAMPAIGN_IDS": "",
                  "PLATFORM_ADMIN_TENANT_IDS": "42", "VOICE_CALL_ENGINE": ""}

    def run_with(self, tenant_id, stored, env=None):
        from app.services import tenant_credentials_service as creds
        with patch.dict(os.environ, {**self.NO_ENV_KEY, **(env or {})}),              patch.object(creds, "resolve_gemini_api_key", side_effect=lambda db, t: stored.get(t)):
            return (gl.gemini_live_enabled_for(tenant_id, 7, db=object()),
                    gl.gemini_key_for_call(object(), tenant_id))

    def test_workspace_own_key_first(self):
        self.assertEqual(self.run_with(54, {54: "AIzaOWN", 42: "AIzaSHARED"}, {"GEMINI_API_KEY": "srv"}),
                         (True, "AIzaOWN"))

    def test_server_key_next(self):
        self.assertEqual(self.run_with(54, {42: "AIzaSHARED"}, {"GEMINI_API_KEY": "srv"}), (True, "srv"))

    def test_digidara_key_is_shared_with_every_workspace(self):
        self.assertEqual(self.run_with(54, {42: "AIzaSHARED"}), (True, "AIzaSHARED"))
        self.assertEqual(self.run_with(42, {42: "AIzaSHARED"}), (True, "AIzaSHARED"))

    def test_no_key_anywhere_stays_on_old_path(self):
        self.assertEqual(self.run_with(54, {}), (False, ""))

    def test_routing_uses_saved_key(self):
        from app.services import tenant_credentials_service as creds
        with patch.dict(os.environ, self.NO_ENV_KEY),              patch.object(creds, "resolve_gemini_api_key", return_value="AIzaTEST"):
            self.assertEqual(plivo._media_path(Db({"tenant_id": 54}), 7, "c1"), "/ws/plivo/gemini")

    def test_gemini_is_a_storable_provider(self):
        from app.services import tenant_credentials_service as creds
        self.assertIn("gemini", creds.PROVIDERS)
        self.assertEqual(creds.REQUIRED_FIELDS["gemini"], ("api_key",))


class PlatformSwitchTests(unittest.TestCase):
    """Platform admin saves/removes a workspace's own Gemini key (any workspace)."""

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

    def test_save_key_for_any_workspace(self):
        from app.api import platform_admin as pa
        for tenant_id in (42, 54):
            result, saved, _ = self.call("enable_gemini_live", tenant_id, pa.GeminiKeyIn(api_key="AIza" + "x" * 30))
            self.assertIn("Gemini key saved", result["message"])
            self.assertEqual(saved, [(tenant_id, "gemini", {"api_key": "AIza" + "x" * 30})])

    def test_remove_key(self):
        result, _, removed = self.call("disable_gemini_live", 54)
        self.assertIn("removed", result["message"])
        self.assertEqual(removed, [(54, "gemini")])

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



def run_fake_call(gemini_script, grace_ms="100", media_bytes=16000):
    """Runs the real call handler with a fake Plivo socket and a fake Gemini
    socket. gemini_script(gates) is an async generator of Gemini messages;
    once it sets gates["greeted"], Plivo sends media_bytes of caller audio
    (8000 bytes = 1 s) and sets gates["media"]."""
    import asyncio
    import json

    saved, opt_outs, finalized = [], [], {}

    class FakeGemini:
        def __init__(self, gates):
            self.gates = gates

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def send(self, data):
            json.loads(data)

        async def recv(self):
            return json.dumps({"setupComplete": {}})

        def __aiter__(self):
            async def gen():
                async for message in gemini_script(self.gates):
                    yield json.dumps(message)
                self.gates["finished"].set()
                await asyncio.sleep(3600)
            return gen()

    class FakePlivo:
        def __init__(self, gates):
            self.gates = gates
            self.url = type("U", (), {"path": "/ws/plivo/gemini", "query": ""})()
            self.headers, self.query_params = {}, {}

        async def accept(self):
            pass

        async def close(self, code=None, reason=None):
            raise AssertionError(f"call closed early: {reason}")

        async def send_json(self, data):
            pass

        async def iter_text(self):
            yield json.dumps({"event": "start"})
            await self.gates["greeted"].wait()
            payload = base64.b64encode(b"\xff" * media_bytes).decode()
            yield json.dumps({"event": "media", "media": {"payload": payload}})
            await asyncio.sleep(0)
            self.gates["media"].set()
            await self.gates["finished"].wait()
            await asyncio.sleep(0.25)
            yield json.dumps({"event": "stop"})

    class DbStub(Db):
        def close(self):
            pass

    async def run():
        gates = {name: asyncio.Event() for name in ("greeted", "media", "finished")}
        env = {"PLIVO_VALIDATE_WEBSOCKET_SIGNATURES": "false", "GEMINI_LIVE_TRANSCRIPT_GRACE_MS": grace_ms}
        with patch.dict(os.environ, env), \
             patch.object(gl, "validate_stream_token", return_value=True), \
             patch.object(gl, "_validate_context", return_value=5), \
             patch.object(gl, "get_db_connection", return_value=DbStub()), \
             patch.object(gl, "gemini_key_for_call", return_value="k"), \
             patch.object(gl, "_build_instructions", return_value=("RULES", "greet")), \
             patch.object(gl, "parse_start", return_value=("CALL1", "S1")), \
             patch.object(gl, "media_payload", side_effect=lambda e: e["media"]["payload"]), \
             patch.object(gl.websockets, "connect", return_value=FakeGemini(gates)), \
             patch.object(gl, "save_conversation",
                          side_effect=lambda db, cid, who, text, call_sid: saved.append((who, text))), \
             patch.object(gl, "record_opt_out", side_effect=lambda db, **kw: opt_outs.append(kw)), \
             patch.object(gl, "_finalize", side_effect=lambda *a: finalized.setdefault("transcript", a[5])), \
             patch("app.api.openai_realtime._load_stream_customer",
                   return_value={"tenant_id": 5, "phone": "+919800000000"}):
            await gl.gemini_live_call(FakePlivo(gates), customer_id=7, campaign_id=3,
                                      correlation_id="c1", token="t")

    asyncio.run(run())
    return saved, opt_outs, finalized.get("transcript")


def said(**content):
    return {"serverContent": content}


class LiveCallTranscriptTests(unittest.TestCase):
    """The real call handler, with caller words arriving AFTER turnComplete."""

    EXPECTED = [
        ("assistant", "Hello, this is DigiDARA."),
        ("user", "please do not call me again"),
        ("assistant", "Sorry to bother you."),
    ]

    def test_audio_offsets_place_late_and_new_caller_words(self):
        async def script(gates):
            yield said(outputTranscription={"text": "Hello, this is DigiDARA."})
            yield said(turnComplete=True)                 # caller audio so far: 0 s
            gates["greeted"].set()
            await gates["media"].wait()                   # caller audio now: 2 s
            yield said(inputTranscription={"text": "please do not ", "startOffset": "0.400s"})
            yield said(outputTranscription={"text": "Sorry to bother you."})
            yield said(turnComplete=True)                 # held turn ends at 2 s of audio
            yield said(inputTranscription={"text": "call me again", "startOffset": "1.500s"})  # late
            yield {"voiceActivity": {"type": "ACTIVITY_START"}}   # offsets win over this
            yield said(inputTranscription={"text": "hello?",
                                           "startOffset": {"seconds": 2, "nanos": 600000000}})

        # A 5 s grace proves the offsets, not the timer, split the turns.
        saved, opt_outs, transcript = run_fake_call(script, grace_ms="5000")
        self.assertEqual(saved, self.EXPECTED + [("user", "hello?")])
        self.assertEqual(transcript, [f"{w}: {t}" for w, t in self.EXPECTED] + ["user: hello?"])
        self.assertEqual([o["call_sid"] for o in opt_outs], ["CALL1"])

    def test_without_offsets_voice_activity_and_grace_place_caller_words(self):
        async def script(gates):
            yield said(outputTranscription={"text": "Hello, this is DigiDARA."})
            yield said(turnComplete=True)
            gates["greeted"].set()
            await gates["media"].wait()
            yield {"voiceActivity": {"type": "ACTIVITY_START"}}   # caller starts a new sentence
            yield said(inputTranscription={"text": "please do not "})
            yield said(outputTranscription={"text": "Sorry to bother you."})
            yield said(turnComplete=True)
            yield said(inputTranscription={"text": "call me again"})   # late tail, inside grace

        saved, opt_outs, transcript = run_fake_call(script)
        self.assertEqual(saved, self.EXPECTED)
        self.assertEqual(transcript, [f"{w}: {t}" for w, t in self.EXPECTED])
        self.assertEqual(len(opt_outs), 1)


class OffsetParsingTests(unittest.TestCase):
    def test_duration_forms(self):
        self.assertEqual(gl.duration_seconds("1.250s"), 1.25)
        self.assertEqual(gl.duration_seconds({"seconds": "3", "nanos": 500000000}), 3.5)
        self.assertIsNone(gl.duration_seconds(None))
        self.assertIsNone(gl.duration_seconds("garbage"))

    def test_assembler_offsets(self):
        t = gl.TranscriptAssembler(grace_seconds=60)
        t.add_user("a ", 0.1)
        t.add_assistant("A")
        t.turn_complete(now=0, caller_audio_seconds=2.0)
        self.assertEqual(t.add_user("tail", 1.9), [])
        self.assertEqual(t.caller_started_speaking(), [])          # offsets known: not trusted
        self.assertEqual(t.add_user("new", 2.1), [("user", "a tail"), ("assistant", "A")])
        self.assertEqual(t.flush_all(), [("user", "new")])

    def test_voice_activity_closes_held_turn_without_offsets(self):
        t = gl.TranscriptAssembler(grace_seconds=60)
        t.add_user("a")
        t.add_assistant("A")
        t.turn_complete(now=0)
        self.assertEqual(t.caller_started_speaking(), [("user", "a"), ("assistant", "A")])
        self.assertEqual(t.caller_started_speaking(), [])


if __name__ == "__main__":
    unittest.main()
