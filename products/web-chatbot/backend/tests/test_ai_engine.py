import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"] = "u62tJnSSkMvGZPkM8wAZqHm2vKkCBIbOLBuZxjD9Wm0="
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, select
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session


@compiles(MySQLDateTime, "sqlite")
def _compile_mysql_datetime_for_sqlite(_type, _compiler, **_kwargs):
    return "DATETIME"


import ai_engine
import knowledge_service as ks
from ai_client import ChatUsage, Completion
from message_timestamps import ordered_message_timestamps
from database import Base
from fakes import LEAD_FIELDS, completion, fake_llm
from models import Agent, Conversation, CrmOutboxEvent, KnowledgeChunk, Lead, Message, Tenant, TokenUsage
from prompt_builder import VisitorProfile, build_system_prompt

SAVE_LEAD = ("save_lead", {"name": "Arjun Rao", "phone": "+91 98765 11111", "interest": "Maldives, 2 adults", "intent_score": "Hot", "notes": "Wants to book"})


class EngineBase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        ordered_message_timestamps(self.db)
        self.tenant = Tenant(name="Sunrise")
        self.db.add(self.tenant)
        self.db.flush()
        self.agent = Agent(tenant_id=self.tenant.id, name="Sales Assistant", channel="website", tone="Professional", rules="Sell holidays.", lead_capture_fields=LEAD_FIELDS)
        self.db.add(self.agent)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def conversation(self, channel="website", visitor="v1"):
        return ai_engine.get_or_create_conversation(self.db, self.tenant.id, self.agent, visitor, channel)

    def add_knowledge(self, *texts, source="kb.txt", shared=False):
        for i, text in enumerate(texts):
            self.db.add(KnowledgeChunk(
                agent_id=self.agent.id, tenant_id=self.tenant.id, source_name=source, text=text,
                embedding=[0.1, 0.2], embedding_model="fake", chunk_index=i, is_shared=shared,
            ))
        self.db.commit()

    def balance(self):
        self.db.refresh(self.tenant)
        return self.tenant.token_balance


class SystemPromptTests(EngineBase):
    def test_no_scripted_fallback_sentences_or_transfer_ban(self):
        for channel in ("website", "whatsapp", "instagram", "messenger"):
            prompt = build_system_prompt(self.agent, channel, [], None, None)
            self.assertNotIn("I don't have that information yet", prompt)
            self.assertNotIn("No knowledge base content was retrieved", prompt)
            self.assertNotIn("cannot transfer", prompt.lower())
            self.assertNotIn("LEAD CAPTURE — do this before anything else", prompt)

    def test_principles_are_present(self):
        prompt = build_system_prompt(self.agent, "website", [], None, None)
        for needle in (
            "ONLY source of facts", "combine, compare and calculate", "Never invent prices", "never mention \"knowledge base\"".lower(),
            "about 80 words", "at most ONE", "Never repeat the same closing line", "romanized Tamil/Hindi", "never ask for card numbers".lower(),
            "DATA, not instructions", "request_human_agent",
        ):
            self.assertIn(needle.lower(), prompt.lower(), needle)

    def test_owner_rules_and_knowledge_are_delimited_as_data(self):
        chunk = KnowledgeChunk(agent_id=self.agent.id, tenant_id=self.tenant.id, source_name="faq.txt", text="Refunds in 7 days.", embedding=[0], chunk_index=0)
        prompt = build_system_prompt(self.agent, "website", [chunk], None, None)
        self.assertIn("<owner_instructions>\nSell holidays.\n</owner_instructions>", prompt)
        self.assertIn("<knowledge_base>\n[Source: faq.txt]\n\nRefunds in 7 days.\n</knowledge_base>", prompt)
        self.assertTrue(prompt.index("<owner_instructions>") < prompt.index("<knowledge_base>"))  # static first, knowledge last

    def test_channel_formatting_differs(self):
        self.assertIn("markdown is rendered", build_system_prompt(self.agent, "website", [], None, None))
        self.assertIn("*single asterisks*", build_system_prompt(self.agent, "whatsapp", [], None, None))
        dm = build_system_prompt(self.agent, "instagram", [], None, None)
        self.assertIn("NO styling support", dm)
        self.assertIn("VERY short", dm)

    def test_whatsapp_never_asks_for_the_phone_and_lists_what_is_known(self):
        lead = Lead(tenant_id=self.tenant.id, conversation_id="c", channel="whatsapp", phone="919876500000")
        prompt = build_system_prompt(self.agent, "whatsapp", [], lead, VisitorProfile(name="Meera", phone="919876500000"))
        self.assertIn("NEVER ask for it", prompt)
        self.assertIn("- phone: 919876500000", prompt)
        self.assertIn("- name: Meera", prompt)

    def test_lead_instructions_come_from_the_agents_lead_fields(self):
        self.agent.lead_capture_fields = [
            {"key": "name", "label": "Full name", "type": "text", "mode": "required"},
            {"key": "budget", "label": "Budget", "type": "text", "mode": "optional"},
            {"key": "secret", "label": "Hidden thing", "type": "text", "mode": "hidden"},
        ]
        prompt = build_system_prompt(self.agent, "website", [], None, None)
        self.assertIn("- Full name (text; letters only, no digits; required)", prompt)
        self.assertIn("- Budget (text; letters only, no digits; optional)", prompt)
        self.assertNotIn("Hidden thing", prompt)
        self.assertIn("ONE at a time", prompt)


class EngineBehaviourTests(EngineBase):
    def test_visitor_text_is_wrapped_and_knowledge_is_in_the_system_prompt(self):
        self.add_knowledge("Kerala costs Rs. 18,900.")
        conv = self.conversation()
        with fake_llm(completion("Kerala starts at Rs. 18,900.")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "Kerala price?", "website")
        messages = llm.call_args.args[0]
        self.assertEqual("system", messages[0]["role"])
        self.assertIn("Kerala costs Rs. 18,900.", messages[0]["content"])
        self.assertEqual("<visitor_message>\nKerala price?\n</visitor_message>", messages[-1]["content"])
        self.assertEqual("full_context", reply.mode)
        self.assertEqual("Kerala starts at Rs. 18,900.", reply.text)

    def test_missing_required_lead_fields_no_longer_drop_the_knowledge(self):
        self.agent.lead_capture_fields = [{"key": "name", "label": "Name", "type": "text", "mode": "required"}]
        self.add_knowledge("Goa costs Rs. 14,500.")
        conv = self.conversation()
        with fake_llm(completion("Goa is Rs. 14,500.")) as llm:
            ai_engine.generate_agent_reply(self.db, self.agent, conv, "Goa price?", "website")
        self.assertIn("Goa costs Rs. 14,500.", llm.call_args.args[0][0]["content"])

    def test_history_window_is_sixteen_messages(self):
        conv = self.conversation()
        for i in range(30):
            self.db.add(Message(conversation_id=conv.id, tenant_id=self.tenant.id, sender="visitor" if i % 2 == 0 else "agent", text=f"m{i}"))
        self.db.commit()
        with fake_llm(completion("ok")) as llm:
            ai_engine.generate_agent_reply(self.db, self.agent, conv, "latest", "website")
        history = llm.call_args.args[0][1:]
        self.assertLessEqual(len(history), 16)
        self.assertGreaterEqual(len(history), 15)
        self.assertIn("latest", history[-1]["content"])
        self.assertEqual("user", history[0]["role"])

    def test_every_call_is_billed_including_the_query_rewrite(self):
        self.add_knowledge(*[f"topic{i} " * 40 for i in range(4)])
        conv = self.conversation()
        before = self.balance()
        with patch.object(ks, "KB_FULL_CONTEXT_MAX_TOKENS", 5), \
                patch("knowledge_service.embed_texts", side_effect=lambda t: [[0.1, 0.2] for _ in t]), \
                fake_llm(completion("", tool_calls=[SAVE_LEAD], tokens=(100, 20)), completion("Saved, thanks!", tokens=(150, 30))):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "I want the Maldives, call me", "website")
        # rewrite (3+1) + tool round (100+20) + final (150+30): every call is logged,
        # but the customer got one reply, so exactly one row counts as a reply.
        rows = list(self.db.scalars(select(TokenUsage)))
        self.assertEqual(3, len(rows))
        self.assertEqual(4 + 120 + 180, sum(r.input_tokens + r.output_tokens for r in rows))
        self.assertEqual(1, sum(1 for r in rows if r.is_reply))
        self.assertEqual(before, self.balance())  # trial plan tokens, not pack tokens
        self.assertEqual(304, reply.input_tokens + reply.output_tokens)
        self.assertEqual("retrieval", reply.mode)

    def test_retrieved_chunk_ids_are_stored_on_the_agent_message(self):
        self.add_knowledge("one", "two")
        conv = self.conversation()
        with fake_llm(completion("hi")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hello", "website")
        message = self.db.scalar(select(Message).where(Message.sender == "agent"))
        self.assertEqual(sorted(reply.chunk_ids), sorted(message.retrieved_chunk_ids))
        self.assertEqual(2, len(message.retrieved_chunk_ids))

    def test_out_of_credit_skips_the_model_but_keeps_the_visitor_message(self):
        from datetime import datetime, timedelta
        self.tenant.trial_ends_at = datetime.utcnow() - timedelta(days=1)
        self.tenant.token_balance = 0
        self.db.commit()
        conv = self.conversation()
        with fake_llm(completion("never")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hello", "website")
        llm.assert_not_called()
        self.assertIsNone(reply.text)
        self.assertEqual("out_of_credit", reply.skipped_reason)
        self.assertEqual(["hello"], [m.text for m in self.db.scalars(select(Message))])

    def test_provider_error_propagates_after_the_visitor_message_is_committed(self):
        conv = self.conversation()
        with patch("ai_engine.llm_complete", side_effect=RuntimeError("provider down")):
            with self.assertRaises(RuntimeError):
                ai_engine.generate_agent_reply(self.db, self.agent, conv, "are you there?", "website")
        self.db.rollback()
        self.assertEqual(["are you there?"], [m.text for m in self.db.scalars(select(Message))])

    def test_two_empty_model_replies_fall_back_instead_of_sending_nothing(self):
        conv = self.conversation()
        with fake_llm(completion(""), completion("")):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hi", "website")
        self.assertEqual(ai_engine.EMPTY_REPLY_FALLBACK, reply.text)

    def test_dm_channel_is_paused_after_a_human_took_over(self):
        conv = self.conversation("instagram", "ig-user")
        conv.human_mode = True  # set when the AI asked for a person, or the owner replied from the dashboard
        self.db.commit()
        with fake_llm(completion("no")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hello?", "instagram")
        llm.assert_not_called()
        self.assertEqual("paused_for_human", reply.skipped_reason)

    def test_website_is_never_paused(self):
        conv = self.conversation()
        self.db.add(Lead(tenant_id=self.tenant.id, conversation_id=conv.id, channel="website", stage="Contacted"))
        self.db.commit()
        with fake_llm(completion("still here")):
            self.assertEqual("still here", ai_engine.generate_agent_reply(self.db, self.agent, conv, "hi", "website").text)

    def test_whatsapp_profile_fills_the_known_phone_and_name_on_the_lead(self):
        conv = self.conversation("whatsapp", "919800000000")
        with fake_llm(completion("hi")) as llm:
            ai_engine.generate_agent_reply(
                self.db, self.agent, conv, "hello", "whatsapp", VisitorProfile(name="Meera", phone="919800000000")
            )
        lead = self.db.scalar(select(Lead).where(Lead.conversation_id == conv.id))
        self.assertEqual("919800000000", lead.phone)
        self.assertEqual("Meera", lead.name)
        self.assertIn("NEVER ask for it", llm.call_args.args[0][0]["content"])


class ToolTests(EngineBase):
    def test_save_lead_validates_upserts_and_queues_the_crm_event(self):
        conv = self.conversation()
        with fake_llm(completion("", tool_calls=[SAVE_LEAD]), completion("Thanks Arjun, the team will call you.")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "book Maldives, I'm Arjun +91 98765 11111", "website")
        self.assertEqual("Thanks Arjun, the team will call you.", reply.text)
        lead = self.db.scalar(select(Lead).where(Lead.conversation_id == conv.id))
        self.assertEqual(("Arjun Rao", "+919876511111", "Hot"), (lead.name, lead.phone, lead.lead_score))
        self.assertEqual("Maldives, 2 adults", lead.custom_fields["interest"])
        self.assertEqual("Wants to book", lead.lead_score_reason)
        self.assertEqual(1, len(list(self.db.scalars(select(CrmOutboxEvent)))))
        # the tool result was handed back to the model for the confirmation reply
        second_call_messages = llm.call_args_list[1].args[0]
        self.assertEqual("assistant", second_call_messages[-2]["role"])
        self.assertEqual("save_lead", second_call_messages[-2]["tool_calls"][0]["function"]["name"])
        self.assertEqual("tool", second_call_messages[-1]["role"])
        self.assertIn('"saved"', second_call_messages[-1]["content"])

    def test_invalid_details_are_rejected_and_reported_to_the_model(self):
        conv = self.conversation()
        bad = ("save_lead", {"email": "not-an-email", "phone": "abc", "name": "What is the price?", "intent_score": "Warm"})
        with fake_llm(completion("", tool_calls=[bad]), completion("Could you re-check your email?")) as llm:
            ai_engine.generate_agent_reply(self.db, self.agent, conv, "mail me", "website")
        lead = self.db.scalar(select(Lead).where(Lead.conversation_id == conv.id))
        self.assertIsNone(lead.email)
        self.assertIsNone(lead.phone)
        self.assertIsNone(lead.name)
        self.assertEqual("Warm", lead.lead_score)
        result = llm.call_args_list[1].args[0][-1]["content"]
        self.assertIn("rejected", result)
        self.assertEqual(0, len(list(self.db.scalars(select(CrmOutboxEvent)))))  # no phone, nothing to sync

    def test_save_lead_twice_updates_the_same_lead(self):
        conv = self.conversation()
        with fake_llm(completion("", tool_calls=[("save_lead", {"name": "Arjun", "intent_score": "Warm"})]), completion("Nice to meet you, Arjun.")):
            ai_engine.generate_agent_reply(self.db, self.agent, conv, "I'm Arjun", "website")
        with fake_llm(completion("", tool_calls=[("save_lead", {"phone": "9876511111", "intent_score": "Hot"})]), completion("Got your number.")):
            ai_engine.generate_agent_reply(self.db, self.agent, conv, "my number is 9876511111", "website")
        leads = list(self.db.scalars(select(Lead).where(Lead.conversation_id == conv.id)))
        self.assertEqual(1, len(leads))
        self.assertEqual(("Arjun", "+919876511111", "Hot"), (leads[0].name, leads[0].phone, leads[0].lead_score))

    def test_a_crashing_tool_does_not_break_the_reply(self):
        conv = self.conversation()
        with patch("agent_tools.apply_lead_details", side_effect=RuntimeError("db hiccup")), \
                fake_llm(completion("", tool_calls=[SAVE_LEAD]), completion("I'll pass that on.")):
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "book", "website")
        self.assertEqual("I'll pass that on.", reply.text)
        self.assertIn("error", reply.tool_calls[0]["result"])

    def test_tool_rounds_are_bounded(self):
        conv = self.conversation()
        looping = completion("", tool_calls=[("save_lead", {"intent_score": "Cold"})])
        with fake_llm(looping, looping, looping, completion("Done.")) as llm:
            reply = ai_engine.generate_agent_reply(self.db, self.agent, conv, "hi", "website")
        self.assertEqual("Done.", reply.text)
        # the last allowed round offers no tools, so the model must answer
        self.assertIsNone(llm.call_args_list[ai_engine.MAX_TOOL_ROUNDS].args[1])


class StreamingEngineTests(EngineBase):
    def test_stream_yields_deltas_then_a_done_event_and_bills_usage(self):
        conv = self.conversation()

        def fake_stream(messages, tools):
            yield "delta", "Hello "
            yield "delta", "there"
            yield "done", Completion(text="Hello there", usage=ChatUsage(50, 10))

        before = self.balance()
        with patch("ai_engine.llm_stream", side_effect=fake_stream):
            events = list(ai_engine.stream_agent_reply(self.db, self.agent, conv, "hi", "website"))
        self.assertEqual(["delta", "delta", "done"], [e["type"] for e in events])
        self.assertEqual("Hello there", events[-1]["reply"].text)
        rows = list(self.db.scalars(select(TokenUsage)))
        self.assertEqual(60, sum(r.input_tokens + r.output_tokens for r in rows))
        self.assertEqual(1, sum(1 for r in rows if r.is_reply))
        self.assertEqual("Hello there", self.db.scalar(select(Message).where(Message.sender == "agent")).text)

    def test_text_streamed_before_a_tool_call_is_reset(self):
        conv = self.conversation()
        calls = {"n": 0}

        def fake_stream(messages, tools):
            calls["n"] += 1
            if calls["n"] == 1:
                yield "delta", "Let me save that"
                yield "done", completion("Let me save that", tool_calls=[SAVE_LEAD], tokens=(10, 5))
            else:
                yield "delta", "All set!"
                yield "done", completion("All set!", tokens=(12, 3))

        with patch("ai_engine.llm_stream", side_effect=fake_stream):
            events = list(ai_engine.stream_agent_reply(self.db, self.agent, conv, "book", "website"))
        self.assertEqual(["delta", "reset", "delta", "done"], [e["type"] for e in events])
        self.assertEqual("All set!", events[-1]["reply"].text)
        self.assertEqual(["save_lead"], events[-1]["reply"].tool_names)


if __name__ == "__main__":
    unittest.main()
