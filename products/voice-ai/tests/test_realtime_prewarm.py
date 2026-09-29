import asyncio
import json
import os
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from app.services import realtime_prewarm


class FakeConnection:
    def __init__(self):
        self.closed = False

    async def close(self):
        self.closed = True


class RealtimePrewarmTests(unittest.IsolatedAsyncioTestCase):
    """Bare-connection pre-warming (claim/expire). _generate_greeting is
    mocked out here -- these tests aren't about the greeting pre-synthesis
    path, and without this, prewarm() would try to hit a real DB and (on
    any machine with TAMIL_TTS_PROVIDER=sarvam set) real OpenAI/Sarvam APIs
    on every one of these, since that's the point of `prewarm` no longer
    being a no-op beyond opening one connection."""

    async def asyncSetUp(self):
        realtime_prewarm._pending.clear()
        realtime_prewarm._pending_greetings.clear()
        realtime_prewarm.bind_event_loop(asyncio.get_running_loop())
        usage = patch("app.services.realtime_prewarm._record_background_usage")
        usage.start()
        self.addCleanup(usage.stop)
        patcher = patch(
            "app.services.realtime_prewarm._generate_greeting",
            AsyncMock(return_value=None),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    async def asyncTearDown(self):
        realtime_prewarm._pending.clear()
        realtime_prewarm._pending_greetings.clear()
        realtime_prewarm._main_loop = None

    async def _wait_for_claim(self, correlation_id: str, attempts: int = 100):
        result = None
        for _ in range(attempts):
            result = realtime_prewarm.claim(correlation_id)
            if result is not None:
                return result
            await asyncio.sleep(0.01)
        return result

    def test_claim_returns_none_when_nothing_pending(self):
        self.assertIsNone(realtime_prewarm.claim("no-such-call"))

    async def test_prewarm_is_noop_when_loop_not_bound(self):
        realtime_prewarm._main_loop = None
        realtime_prewarm.prewarm("corr-unbound", 1, 10, 20, db=MagicMock())
        await asyncio.sleep(0.05)
        self.assertIsNone(realtime_prewarm.claim("corr-unbound"))

    @patch("app.services.realtime_prewarm.resolve_openai_api_key", return_value="")
    @patch("app.services.realtime_prewarm.resolve_realtime_model", return_value="gpt-realtime-2.1")
    async def test_prewarm_is_noop_without_an_api_key(self, _model, _key):
        realtime_prewarm.prewarm("corr-nokey", 1, 10, 20, db=MagicMock())
        await asyncio.sleep(0.05)
        self.assertIsNone(realtime_prewarm.claim("corr-nokey"))

    @patch("app.services.realtime_prewarm.resolve_openai_api_key", return_value="sk-test")
    @patch("app.services.realtime_prewarm.resolve_realtime_model", return_value="gpt-realtime-2.1")
    async def test_prewarm_then_claim_returns_the_connected_object(self, _model, _key):
        fake = FakeConnection()
        with patch("app.services.realtime_prewarm._connect", AsyncMock(return_value=fake)):
            realtime_prewarm.prewarm("corr-ready", 1, 10, 20, db=MagicMock())
            result = await self._wait_for_claim("corr-ready")
        self.assertIs(result, fake)
        # A second claim on the same call finds nothing -- claim() consumes it.
        self.assertIsNone(realtime_prewarm.claim("corr-ready"))

    @patch("app.services.realtime_prewarm.resolve_openai_api_key", return_value="sk-test")
    @patch("app.services.realtime_prewarm.resolve_realtime_model", return_value="gpt-realtime-2.1")
    async def test_connect_failure_leaves_nothing_to_claim(self, _model, _key):
        with patch(
            "app.services.realtime_prewarm._connect",
            AsyncMock(side_effect=RuntimeError("connect boom")),
        ):
            realtime_prewarm.prewarm("corr-failed", 1, 10, 20, db=MagicMock())
            await asyncio.sleep(0.05)
        self.assertIsNone(realtime_prewarm.claim("corr-failed"))

    @patch("app.services.realtime_prewarm.resolve_openai_api_key", return_value="sk-test")
    @patch("app.services.realtime_prewarm.resolve_realtime_model", return_value="gpt-realtime-2.1")
    async def test_an_unclaimed_connection_is_closed_after_the_timeout(self, _model, _key):
        """A call that's never answered (or answered after the caller gave
        up waiting) must not leak an open Realtime session forever."""
        fake = FakeConnection()
        with patch("app.services.realtime_prewarm._connect", AsyncMock(return_value=fake)), \
             patch("app.services.realtime_prewarm.CLAIM_TIMEOUT_SECONDS", 0.05):
            realtime_prewarm.prewarm("corr-expires", 1, 10, 20, db=MagicMock())
            await asyncio.sleep(0.2)
        self.assertTrue(fake.closed)
        self.assertIsNone(realtime_prewarm.claim("corr-expires"))


class FakeOpenAIGreetingConnection:
    """Fakes just enough of the OpenAI Realtime WS protocol for
    _generate_greeting: accepts session.update/response.create sends, then
    yields a couple of text deltas and a response.done on iteration."""

    def __init__(self, deltas):
        self._deltas = deltas
        self.sent = []

    async def send(self, message):
        self.sent.append(json.loads(message))

    def __aiter__(self):
        async def gen():
            for delta in self._deltas:
                yield json.dumps({"type": "response.output_text.delta", "delta": delta})
            yield json.dumps({"type": "response.done"})
        return gen()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class PrewarmedGreetingTests(unittest.IsolatedAsyncioTestCase):
    """The greeting text+audio pre-synthesized while the call rings, so the
    live handler can replay it instantly instead of generating it after the
    customer answers."""

    async def asyncSetUp(self):
        realtime_prewarm._pending_greetings.clear()
        realtime_prewarm.bind_event_loop(asyncio.get_running_loop())
        usage = patch("app.services.realtime_prewarm._record_background_usage")
        usage.start()
        self.addCleanup(usage.stop)

    async def asyncTearDown(self):
        realtime_prewarm._pending_greetings.clear()
        realtime_prewarm._main_loop = None

    @patch("app.services.realtime_prewarm.CLAIM_TIMEOUT_SECONDS", 0.01)
    @patch("app.services.realtime_prewarm.sarvam_tts_enabled", return_value=False)
    async def test_nothing_is_generated_when_sarvam_is_not_enabled(self, _enabled):
        """OpenAI's own native audio streams progressively as it generates
        -- it doesn't have Sarvam's "wait for a full sentence, then a
        separate network hop" cost, so there's nothing this buffering
        workaround would help with here."""
        await realtime_prewarm._generate_greeting("corr-no-sarvam", 1, 10, 20, "sk-test")
        self.assertIsNone(await realtime_prewarm.claim_greeting("corr-no-sarvam", timeout=0.05))

    @patch("app.services.realtime_prewarm.CLAIM_TIMEOUT_SECONDS", 0.01)
    @patch("app.services.realtime_prewarm.sarvam_tts_enabled", return_value=True)
    @patch("app.services.realtime_prewarm._load_greeting_context", return_value=None)
    async def test_nothing_is_generated_when_the_customer_cannot_be_loaded(self, _ctx, _enabled):
        await realtime_prewarm._generate_greeting("corr-no-customer", 1, 10, 20, "sk-test")
        self.assertIsNone(await realtime_prewarm.claim_greeting("corr-no-customer", timeout=0.05))

    @patch("app.services.realtime_prewarm.elevenlabs_tts_enabled", return_value=False)
    @patch("app.services.realtime_prewarm.sarvam_tts_enabled", return_value=True)
    @patch("app.services.realtime_prewarm.resolve_realtime_model", return_value="gpt-realtime-2.1")
    @patch(
        "app.services.realtime_prewarm._load_greeting_context",
        return_value={
            "customer": {"id": 10, "name": "Ranjeeth", "investigated_course": "AI Systems Engineer"},
            "tenant_name": "DigiDara Technologies",
        },
    )
    async def test_generated_greeting_can_be_claimed_with_text_and_audio(self, _ctx, _model, _enabled, _eleven):
        fake_connection = FakeOpenAIGreetingConnection(["Vanakkam ", "Ranjeeth."])

        # A real SarvamSpeechSession invokes its on_chunk callback
        # asynchronously as audio arrives -- capture the one _generate_
        # greeting actually constructs it with, so fake .speak() calls can
        # simulate producing audio the same way, instead of being a no-op
        # that would leave result.audio_chunks empty.
        captured = {}

        def fake_sarvam_session(on_chunk, should_continue):
            fake_sarvam = AsyncMock()
            fake_sarvam.start = AsyncMock()
            fake_sarvam.finish = AsyncMock()

            async def fake_speak(text):
                await on_chunk(f"<audio:{text}>".encode())

            fake_sarvam.speak = AsyncMock(side_effect=fake_speak)
            captured["session"] = fake_sarvam
            return fake_sarvam

        async def fake_connect(url, headers):
            return fake_connection

        # Fired as a background task, same as prewarm() does in production
        # -- awaiting _generate_greeting to full completion directly would
        # also run its own trailing (real, ~45s) self-expiry cleanup before
        # this test ever got a chance to claim the result.
        with patch("app.services.realtime_prewarm._connect", fake_connect), \
             patch("app.services.realtime_prewarm.SarvamSpeechSession", side_effect=fake_sarvam_session):
            task = asyncio.create_task(
                realtime_prewarm._generate_greeting("corr-greeting", 1, 10, 20, "sk-test")
            )
            # Let the task actually start running (register itself in
            # _pending_greetings) before checking for it -- create_task()
            # only schedules it, it doesn't run any of its body yet.
            await asyncio.sleep(0)
            try:
                result = await realtime_prewarm.claim_greeting("corr-greeting", timeout=2.0)
            finally:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task

        self.assertIsNotNone(result)
        self.assertTrue(result.ok)
        self.assertEqual(result.text, "Vanakkam Ranjeeth.")
        self.assertEqual(result.audio_chunks, [b"<audio:Vanakkam Ranjeeth.>"])
        captured["session"].speak.assert_awaited_with("Vanakkam Ranjeeth.")
        captured["session"].finish.assert_awaited()
        # A second claim on the same call finds nothing -- claim_greeting()
        # consumes it, same contract as the bare-connection claim().
        self.assertIsNone(await realtime_prewarm.claim_greeting("corr-greeting", timeout=0.05))

    @patch("app.services.realtime_prewarm.CLAIM_TIMEOUT_SECONDS", 0.01)
    @patch("app.services.realtime_prewarm.sarvam_tts_enabled", return_value=True)
    @patch("app.services.realtime_prewarm.resolve_realtime_model", return_value="gpt-realtime-2.1")
    @patch(
        "app.services.realtime_prewarm._load_greeting_context",
        return_value={
            "customer": {"id": 10, "name": "Ranjeeth", "investigated_course": "AI Systems Engineer"},
            "tenant_name": "DigiDara Technologies",
        },
    )
    async def test_an_api_error_leaves_nothing_ok_to_claim(self, _ctx, _model, _enabled):
        class ErroringConnection(FakeOpenAIGreetingConnection):
            def __aiter__(self):
                async def gen():
                    yield json.dumps({"type": "error", "message": "boom"})
                return gen()

        fake_sarvam = AsyncMock()
        fake_sarvam.start = AsyncMock()
        fake_sarvam.finish = AsyncMock()

        async def fake_connect(url, headers):
            return ErroringConnection([])

        with patch("app.services.realtime_prewarm._connect", fake_connect), \
             patch("app.services.realtime_prewarm.SarvamSpeechSession", return_value=fake_sarvam):
            await realtime_prewarm._generate_greeting("corr-error", 1, 10, 20, "sk-test")

        self.assertIsNone(await realtime_prewarm.claim_greeting("corr-error", timeout=0.05))

    async def test_claim_greeting_gives_up_after_its_timeout(self):
        """A still-in-flight generation shouldn't be waited on forever --
        claim_greeting must return None once its own timeout elapses,
        leaving the caller to generate the greeting live instead."""
        pending = realtime_prewarm.PrewarmedGreeting()
        realtime_prewarm._pending_greetings["corr-slow"] = pending
        result = await realtime_prewarm.claim_greeting("corr-slow", timeout=0.05)
        self.assertIsNone(result)

    async def test_a_known_slow_voice_gets_a_wider_default_wait(self):
        """Regression for a real call (120): switching SARVAM_TAMIL_SPEAKER
        to 'tanya' (measured directly: 3.24s to synthesize a real greeting
        line, vs. 2.75s for 'ritu') made a fast-answered call outrun the
        still-in-flight greeting, timing out at the old fixed 3.0s bound
        into the slower full-live-generation fallback instead of just
        waiting a little longer for a greeting that was already almost
        ready. claim_greeting()'s default timeout must widen automatically
        for a voice known to run this close to the line, without needing
        the caller to know or pass a per-voice value itself."""
        with patch.dict(os.environ, {"SARVAM_TAMIL_SPEAKER": "tanya"}, clear=True):
            self.assertEqual(4.5, realtime_prewarm._greeting_claim_timeout_seconds())
        with patch.dict(os.environ, {"SARVAM_TAMIL_SPEAKER": "ritu"}, clear=True):
            self.assertEqual(3.0, realtime_prewarm._greeting_claim_timeout_seconds())
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(3.0, realtime_prewarm._greeting_claim_timeout_seconds())


class RealtimePrewarmWiringTests(unittest.TestCase):
    def test_outbound_call_placement_prewarms_before_dialing(self):
        source = Path("app/services/telephony_service.py").read_text(encoding="utf-8")
        prewarm_index = source.index(
            "realtime_prewarm.prewarm(correlation_id, tenant_id, customer_id, campaign_id, db)"
        )
        create_call_index = source.index("result = provider.create_call(")
        self.assertLess(
            prewarm_index, create_call_index,
            "prewarm must be scheduled before the phone actually starts ringing",
        )

    def test_media_stream_handler_claims_the_prewarmed_connection(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("realtime_prewarm.claim(correlation_id)", source)
        # Must fall back to a normal connect when nothing was pre-warmed
        # (inbound calls, a failed prewarm, or an answer too fast to win
        # the race) -- not block or error.
        claim_index = source.index("realtime_prewarm.claim(correlation_id)")
        fallback_block = source[claim_index:claim_index + 600]
        self.assertIn("await websockets.connect(", fallback_block)

    def test_greeting_request_prefers_a_pregenerated_greeting_over_live(self):
        source = Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertIn("realtime_prewarm.claim_greeting(correlation_id)", source)
        claim_index = source.index("realtime_prewarm.claim_greeting(correlation_id)")
        block = source[claim_index:claim_index + 900]
        self.assertIn("play_pregenerated_greeting(pregenerated_greeting)", block)
        # Must still fall back to a live response.create when nothing was
        # pre-synthesized in time (a call answered unusually fast, a
        # failed/slow generation, or Sarvam not enabled).
        self.assertIn('"type": "response.create"', block)


if __name__ == "__main__":
    unittest.main()
