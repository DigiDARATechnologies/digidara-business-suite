import base64
import ast
import io
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import requests

from app.services.call_end_verification import verify_caller_ending
from app.services.conversation_policy_service import build_response_instruction
from app.services.groq_service import ANALYSIS_PROMPT
from app.services.conversation_end import farewell_instruction


class CallerEndingTests(unittest.TestCase):
    def test_transcript_goodbye_cannot_arm_hangup_in_either_language_path(self):
        tree = ast.parse(Path("app/api/openai_realtime.py").read_text(encoding="utf-8"))
        branches = [node for node in ast.walk(tree) if isinstance(node, ast.If)
                    and ast.unparse(node.test) == "latest_intent in {'end_call', 'not_interested'}"]
        self.assertEqual(len(branches), 2)  # Tamil planner and English ASR paths
        for branch in branches:
            scope = {"latest_intent": "end_call", "end_call_intent_count": 0,
                     "customer_requested_end": False, "call_sid": None}
            exec(compile(ast.Module(body=branch.body, type_ignores=[]), "bridge", "exec"), scope)
            self.assertEqual(scope["end_call_intent_count"], 1)
            self.assertFalse(scope["customer_requested_end"])

    def test_veto_clears_stale_state_before_next_response_done(self):
        tree = ast.parse(Path("app/api/openai_realtime.py").read_text(encoding="utf-8"))
        veto = next(node for node in ast.walk(tree) if isinstance(node, ast.If)
                    and ast.unparse(node.test) == "not verified['end_confirmed'] or caller_resumed")
        resets = []
        for statement in veto.body:
            if not isinstance(statement, ast.Assign):
                break
            resets.append(statement)
        gate = next(node for node in ast.walk(tree) if isinstance(node, ast.If)
                    and ast.unparse(node.test) == 'customer_requested_end and (not pending_response_items)')
        for confirmed, resumed in ((False, False), (True, True)):
            scope = {"customer_requested_end": True, "pending_tool_call": ("old", "customer_goodbye"),
                     "final_farewell_requested": True, "call_lifecycle_state": "ENDING",
                     "ending_trigger": "end_call:customer_goodbye", "pending_response_items": []}
            if not confirmed or resumed:
                exec(compile(ast.Module(body=resets, type_ignores=[]), "bridge", "exec"), scope)
            self.assertFalse(eval(compile(ast.Expression(gate.test), "bridge", "eval"), scope))
            self.assertIsNone(scope["pending_tool_call"])
            self.assertFalse(scope["final_farewell_requested"])
            self.assertEqual(scope["call_lifecycle_state"], "ACTIVE")
        # An actually authorised end still reaches the normal playback hangup.
        self.assertTrue(eval(compile(ast.Expression(gate.test), "bridge", "eval"),
                             {"customer_requested_end": True, "pending_response_items": []}))

    @patch("app.services.call_end_verification.requests.post")
    def test_question_audio_rejects_false_realtime_goodbye(self, post):
        post.return_value.json.return_value = {"choices": [{"message": {"content":
            '{"end_confirmed": false, "caller_words": "Whose number is that? I need your office location."}'}}]}
        result = verify_caller_ending(b"\xff" * 8000, "tenant-key")
        self.assertFalse(result["end_confirmed"])
        self.assertIn("office", result["caller_words"])
        payload = post.call_args.kwargs["json"]
        self.assertNotIn("thank you", payload["messages"][1].__str__())
        wav_bytes = base64.b64decode(payload["messages"][1]["content"][0]["input_audio"]["data"])
        with wave.open(io.BytesIO(wav_bytes)) as wav:
            self.assertEqual((wav.getnchannels(), wav.getframerate(), wav.getnframes()), (1, 8000, 8000))

    @patch("app.services.call_end_verification.requests.post")
    def test_actual_caller_closing_is_allowed(self, post):
        post.return_value.json.return_value = {"choices": [{"message": {"content":
            '{"end_confirmed": true, "caller_words": "No, thank you."}'}}]}
        self.assertTrue(verify_caller_ending(b"\xff" * 8000, "tenant-key")["end_confirmed"])

    @patch("app.services.call_end_verification.requests.post")
    def test_timeout_malformed_and_truthy_strings_cannot_hang_up(self, post):
        post.side_effect = requests.Timeout()
        self.assertFalse(verify_caller_ending(b"\xff", "tenant-key")["end_confirmed"])
        post.side_effect = None
        for content in ('not json', '{"end_confirmed": "true", "caller_words": "bye"}',
                        '{"end_confirmed": true, "caller_words": ""}', 'null'):
            with self.subTest(content=content):
                post.return_value.json.return_value = {"choices": [{"message": {"content": content}}]}
                self.assertFalse(verify_caller_ending(b"\xff", "tenant-key")["end_confirmed"])

    def test_corrections_and_unfinished_contact_requests_are_in_turn_policy(self):
        for language in ("english", "tamil"):
            policy = build_response_instruction(language, "Whose number is that?")
            self.assertIn("tomorrow 11 AM", policy)
            self.assertIn("whose number", policy)
            self.assertIn("courier/cruise", policy)
        for language in ("english", "tamil"):
            callback = build_response_instruction(language, "Call me tomorrow 11 AM, not today 6 PM")
            self.assertIn("correction replaces", callback)
        self.assertIn("year shorthand", ANALYSIS_PROMPT)
        self.assertIn("ending as uncertain", ANALYSIS_PROMPT)

    def test_farewell_does_not_add_an_unrequested_callback(self):
        for language in ("english", "tamil"):
            instruction = farewell_instruction(language)
            self.assertIn("Do not promise", instruction)
            self.assertNotIn("Our counsellor will call", instruction)


if __name__ == "__main__":
    unittest.main()
