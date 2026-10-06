"""ClickUp chatbot items (6 Oct 2026):
- Janani: every time the chat starts from scratch;
- Janani: "I'm not sure what the playground page refers to";
- Kiruthika: "outbound calls today" returned the all-time total;
- Kiruthika: "answered calls" unknown, and "Yes" after an offer got a greeting;
- Janani: Playground slow, no Tamil/English choice.
"""

import json
import unittest
from unittest.mock import MagicMock, patch

from app.api import chat
from app.services import assistant_tools
from app.services.chatbot_knowledge import build_chatbot_knowledge

ADMIN = {"id": 7, "tenant_id": 42, "role_code": "admin", "full_name": "A", "tenant_name": "T"}
AGENT = {**ADMIN, "id": 8, "role_code": "agent"}


def _db(fetchone=None, fetchall=None):
    db = MagicMock()
    cur = db.cursor.return_value
    cur.fetchone.return_value = fetchone if fetchone is not None else {}
    cur.fetchall.return_value = fetchall if fetchall is not None else []
    return db, cur


def _sql(cur):
    return [(c.args[0], c.args[1] if len(c.args) > 1 else ()) for c in cur.execute.call_args_list]


class ToolQueryTests(unittest.TestCase):
    def test_today_outbound_filters_date_and_direction_for_this_tenant_only(self):
        db, cur = _db(fetchall=[{"total_calls": 3}])
        assistant_tools.call_stats(cur, 42, {"date_from": "2026-10-06", "date_to": "2026-10-06", "direction": "outbound"}, True)
        sql, params = _sql(cur)[0]
        self.assertIn("l.tenant_id=%s", sql)
        self.assertIn("l.created_at >= %s", sql)
        self.assertIn("COALESCE(l.call_direction,'outbound')=%s", sql)
        self.assertEqual(params, [42, "2026-10-06", "2026-10-06", "outbound"])

    def test_answered_uses_the_dashboard_definition(self):
        db, cur = _db(fetchall=[{}])
        assistant_tools.call_stats(cur, 42, {}, True)
        self.assertIn("COALESCE(l.call_status,l.status) IN ('completed','answered','in-progress')", _sql(cur)[0][0])

    def test_bad_dates_and_group_names_are_ignored_not_injected(self):
        db, cur = _db(fetchall=[{}])
        assistant_tools.call_stats(cur, 42, {"date_from": "1; DROP TABLE x", "group_by": "evil"}, True)
        sql, params = _sql(cur)[0]
        self.assertNotIn("DROP", sql)
        self.assertEqual(params, [42])

    def test_personal_fields_only_when_allowed(self):
        db, cur = _db(fetchall=[])
        assistant_tools.list_calls(cur, 42, {}, False)
        self.assertNotIn("customer_phone", _sql(cur)[0][0])
        assistant_tools.list_calls(cur, 42, {}, True)
        self.assertIn("customer_phone", _sql(cur)[1][0])

    def test_customer_search_refused_without_access(self):
        db, cur = _db(fetchall=[{"total": 5}])
        result = assistant_tools.customers(cur, 42, {"search": "ravi"}, False)
        self.assertNotIn("matches", result)
        self.assertIn("note", result)

    def test_call_detail_hides_transcript_without_access(self):
        db, cur = _db(fetchall=[{"call_id": 1, "customer_name": "R", "customer_phone": "9",
                                 "summary": "s", "transcript": "t"}])
        result = assistant_tools.call_detail(cur, 42, {"call_id": 1}, False)
        for key in ("customer_name", "customer_phone", "summary", "transcript_end"):
            self.assertNotIn(key, result)

    def test_unknown_tool_and_errors_return_json(self):
        cur = MagicMock()
        self.assertIn("error", json.loads(assistant_tools.run_tool(cur, 42, "drop_all", "{}", True)))
        cur.execute.side_effect = RuntimeError("db down")
        self.assertIn("error", json.loads(assistant_tools.run_tool(cur, 42, "campaigns", "{}", True)))


class ConversationTests(unittest.TestCase):
    def test_previous_turns_are_sent_so_yes_continues_the_offer(self):
        db, cur = _db(fetchall=[
            {"role": "assistant", "message": "Want a campaign breakdown?"},
            {"role": "user", "message": "answered calls?"},
        ])
        with patch.object(chat, "_assistant_completion", return_value={"content": "ok"}) as llm:
            chat.website_assistant(chat.ChatRequest(message="Yes"), user=ADMIN, db=db)
        messages = llm.call_args.args[0]
        self.assertEqual([m["content"] for m in messages[1:]], ["answered calls?", "Want a campaign breakdown?", "Yes"])
        self.assertIn("accepts what you offered", messages[0]["content"])

    def test_tool_calls_are_run_and_answered(self):
        db, cur = _db(fetchall=[])
        rounds = [
            {"content": None, "tool_calls": [{"id": "c1", "function": {"name": "campaigns", "arguments": "{}"}}]},
            {"content": "You have 0 campaigns."},
        ]
        with patch.object(chat, "_assistant_completion", side_effect=rounds) as llm:
            result = chat.website_assistant(chat.ChatRequest(message="campaigns?"), user=ADMIN, db=db)
        self.assertEqual(result["reply"], "You have 0 campaigns.")
        self.assertEqual(llm.call_args.args[0][-1]["role"], "tool")

    def test_new_chat_only_clears_this_users_conversation(self):
        db, cur = _db()
        chat.assistant_new_chat(user=ADMIN, db=db)
        sql, params = _sql(cur)[0]
        self.assertIn("SET cleared_at=NOW()", sql)
        self.assertEqual(params, (42, 7))

    def test_prompt_knows_today_and_the_playground(self):
        prompt = chat._assistant_prompt(ADMIN, True, "/dashboard")
        self.assertIn("Today is", prompt)
        self.assertIn("Playground", build_chatbot_knowledge())


class RoleAccessTests(unittest.TestCase):
    def test_admin_always_allowed(self):
        self.assertTrue(chat._assistant_allows_personal(MagicMock(), ADMIN))

    def test_agent_allowed_only_when_admin_enabled_it(self):
        db, _ = _db(fetchone={"assistant_personal_data_roles": ""})
        self.assertFalse(chat._assistant_allows_personal(db, AGENT))
        db, _ = _db(fetchone={"assistant_personal_data_roles": "agent"})
        self.assertTrue(chat._assistant_allows_personal(db, AGENT))

    def test_settings_ignore_unknown_roles(self):
        db, cur = _db()
        out = chat.put_assistant_settings(chat.AssistantSettings(personal_data_roles=["agent", "root", "admin"]), admin=ADMIN, db=db)
        self.assertEqual(out["personal_data_roles"], ["admin", "agent"])
        self.assertEqual(_sql(cur)[0][1], ("agent", 42))


class PlaygroundTests(unittest.TestCase):
    def test_language_choice_overrides_campaign_default(self):
        self.assertEqual(chat._playground_language("english", "Speak strictly in Tamil"), "english")
        self.assertEqual(chat._playground_language(None, "Speak strictly in Tamil"), "tamil")
        self.assertEqual(chat._playground_language(None, "x", {"language": "Tamil"}), "tamil")

    def test_history_is_trimmed_and_sent(self):
        history = [chat.ChatTurn(role="user", content=f"m{i}") for i in range(15)]
        turns = chat._playground_history(chat.ChatRequest(message="q", history=history))
        self.assertEqual(len(turns), chat.PLAYGROUND_HISTORY_TURNS)
        self.assertEqual(turns[-1]["content"], "m14")

    def test_campaign_knowledge_is_preloaded_so_slow_retrieval_is_skipped(self):
        with patch.object(chat, "get_full_knowledge", return_value="FEES: 10k") as full, \
             patch.object(chat, "list_branches", return_value=[]):
            prompt = chat._playground_prompt(MagicMock(), 42, 5, "PROMPT", "tamil", "fees?")
        self.assertIn("RETRIEVED KNOWLEDGE", prompt)
        self.assertIn("FEES: 10k", prompt)
        self.assertEqual(full.call_args.kwargs["campaign_id"], 5)


class PlaygroundNetworkErrorTests(unittest.TestCase):
    """Playground showed "Network Error": Groq refused the request (413, over
    its 8k tokens/minute) and the endpoint crashed with a 500."""

    def test_large_knowledge_is_trimmed_to_best_matches(self):
        big = "x" * (chat.PLAYGROUND_FULL_KNOWLEDGE_MAX_CHARS + 1)
        with patch.object(chat, "get_full_knowledge", return_value=big),              patch.object(chat, "memory_kb_search", return_value="TOP MATCHES") as search,              patch.object(chat, "list_branches", return_value=[]):
            prompt = chat._playground_prompt(MagicMock(), 42, 5, "P", "english", "fees?")
        self.assertIn("TOP MATCHES", prompt)
        self.assertNotIn(big, prompt)
        self.assertEqual(search.call_args.kwargs["campaign_id"], 5)

    def test_provider_failure_returns_a_message_not_a_crash(self):
        with patch.object(chat, "get_campaign_prompt", return_value="P"),              patch.object(chat, "_playground_prompt", return_value="P"),              patch.object(chat, "generate_response", side_effect=RuntimeError("413")):
            out = chat.chat(27, chat.ChatRequest(message="hi"), admin=ADMIN, db=MagicMock())
        self.assertIn("error", out)

    def test_groq_refusal_falls_back_to_openai(self):
        from app.services import groq_service
        failing = MagicMock()
        failing.chat.completions.create.side_effect = RuntimeError("413 too large")
        with patch.object(groq_service, "_is_mock", False), patch.object(groq_service, "client", failing),              patch.object(groq_service, "_build_grounded_system_prompt", return_value="S"),              patch.object(groq_service, "_chat_completion_via_openai", return_value="from openai") as openai:
            self.assertEqual(groq_service.generate_response("P", "hi"), "from openai")
        openai.assert_called_once()


if __name__ == "__main__":
    unittest.main()
