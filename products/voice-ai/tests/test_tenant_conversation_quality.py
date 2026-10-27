import json
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import MagicMock,patch
from app.services.conversation_policy_service import build_initial_session_instructions,build_existing_english_session_instructions,is_wrong_language_for_tamil
from app.api.openai_realtime import _validated_turn_instruction
from app.services.call_summary import fallback_summary
from app.services.followup_details import validate_followup_details
from app.services.speech_chunks import extract_speech_chunks
from app.services import call_log_service,groq_service

class TenantConversationQualityTests(unittest.TestCase):
 def test_interleaved_business_prompts_do_not_inherit_other_company_facts(self):
  for builder in (lambda c,p,n,k:build_initial_session_instructions("tamil",c,p,tenant_name=n,knowledge=k),lambda c,p,n,k:build_existing_english_session_instructions(c,p,tenant_name=n,knowledge=k)):
   travel=builder({}, {"ai_prompt":"Travel adviser; custom holiday enquiries"},"Holiday Co","Bali itinerary")
   education=builder({"internship_or_course":"Course"},{"ai_prompt":"Explain Python course"},"College Co","Python syllabus")
   other=builder({}, {"ai_prompt":"Help with product warranties"},"Shop Co","Warranty lasts one year")
   self.assertNotIn("College Co",travel);self.assertNotIn("Python syllabus",travel)
   self.assertNotIn("COURSE ROUTE",travel);self.assertNotIn("COURSE ROUTE",other)
   self.assertIn("Bali itinerary",travel);self.assertIn("Python syllabus",education)
   self.assertNotIn("Bali itinerary",education);self.assertNotIn("Bali itinerary",other)
 def test_dates_are_not_always_callback_slots(self):
  trip=_validated_turn_instruction("28 October at night","english","What date are you travelling?")
  callback=_validated_turn_instruction("tomorrow at 6 PM","english","When should our team call back?")
  self.assertNotIn("CALLBACK TIME HEARD",trip)
  self.assertIn("CALLBACK TIME HEARD",callback)
 def test_interrupted_line_check_recovers_answer_not_new_menu(self):
  answer=_validated_turn_instruction("Hello?","english","Bali...",interrupted_reply={"heard":"Bali...","full":"Bali has five-day and eight-day packages."})
  self.assertIn("five-day",answer);self.assertIn("do not restart",answer)
 def test_short_count_has_context_and_is_not_forced_to_old_product(self):
  reply=_validated_turn_instruction("two people","english","How many travellers?",customer={"investigated_course":"Bali"})
  self.assertIn("last question",reply)
  self.assertNotIn("Bali course",reply)
  self.assertNotIn("different DigiDARA",reply)
 def test_fallback_summary_does_not_invent_an_industry_or_scheduled_callback(self):
  summary,_=fallback_summary("user: Please call back about my hotel booking.\nassistant: Our team can help.","completed")
  self.assertNotIn("course",summary);self.assertNotIn("counsellor",summary)
  self.assertIn("scheduling is not confirmed",summary)
 def test_foreign_script_in_tamil_output_requires_regeneration(self):
  self.assertTrue(is_wrong_language_for_tamil("\u0b89\u0b99\u0bcd\u0b95 dates, \u4eba\u6570"))

class CallbackValidationTests(unittest.TestCase):
 def setUp(self):self.now=datetime(2026,10,27,17,0,tzinfo=ZoneInfo("Asia/Kolkata"))
 def validate(self,**changes):
  return validate_followup_details({"callback_requested":True,"followup_date":"2026-10-27","followup_time":"18:00",**changes},now=self.now)
 def test_explicit_request_keeps_exact_time_and_is_not_booked(self):
  result=self.validate();self.assertEqual(result["time"],"18:00");self.assertEqual(result["status"],"requested")
 def test_event_date_does_not_make_callback(self):
  result=self.validate(callback_requested=False,lead_status="interested")
  self.assertIsNone(result["status"]);self.assertIsNone(result["date"])
 def test_past_date_is_not_silently_moved_to_future(self):
  result=self.validate(followup_date="2026-08-28");self.assertIsNone(result["date"])
 def test_bad_or_ambiguous_time_stays_unknown(self):
  for clock in ("night","25:00","6","N/A","16:00"):
   self.assertIsNone(self.validate(followup_time=clock)["time"])
 def test_each_call_gets_its_own_callback_details(self):
  first=self.validate();second=self.validate(callback_requested=False)
  self.assertEqual(first["time"],"18:00");self.assertIsNone(second["time"])

class SpeechChunkTests(unittest.TestCase):
 def test_long_complete_clause_can_start_before_full_sentence(self):
  text="We can help you customize your holiday around your preferred travel dates, and your budget"
  chunks,left=extract_speech_chunks(text,first_chunk=True)
  self.assertEqual(len(chunks),1);self.assertEqual(left,"and your budget")
 def test_never_splits_phone_number_amount_or_acknowledgement(self):
  for text in ("Okay, please tell me more", "Our support number is 91 98459 79090, and please call us", "The total price for everyone is 25000, and taxes apply"):
   chunks,left=extract_speech_chunks(text,first_chunk=True);self.assertEqual(chunks,[]);self.assertEqual(left,text)
 def test_normal_sentence_behavior_preserved(self):
  self.assertEqual(extract_speech_chunks("Hello. More",first_chunk=True),(["Hello."]," More"))

class ScopedCallbackPersistenceTests(unittest.TestCase):
 def test_request_time_is_written_only_to_the_matching_tenant_and_call(self):
  from test_call_log_service import _base_row,_mock_db
  analysis=json.dumps({"summary":"Callback requested","quick_summary":"Callback requested","callback_requested":True,"followup_date":"2026-10-27","followup_time":"18:00","lead_status":"callback_requested"})
  with patch.object(groq_service,"analyze_conversation",return_value=analysis):
   for tenant,call in ((11,101),(22,202)):
    db,cursor=_mock_db(_base_row(id=call,tenant_id=tenant,created_at=datetime(2026,10,27,12,0)))
    call_log_service.finalize_call_log(db,"sid-"+str(call),"completed",90,transcript="user: Please call me today at 6 PM.\nassistant: Request noted.")
    write=next(c for c in cursor.execute.call_args_list if "SET followup_time" in c.args[0])
    self.assertEqual(write.args[1],("18:00","Asia/Kolkata","requested",call,tenant))
    final=next(c for c in cursor.execute.call_args_list if "followup_required = %s" in c.args[0])
    self.assertEqual(final.args[0].count("%s"),len(final.args[1]))
    self.assertIn("WHERE call_sid = %s AND tenant_id = %s",final.args[0])
    self.assertEqual(final.args[1][-1],tenant)
 def test_late_nonterminal_status_has_a_terminal_state_guard(self):
  db=MagicMock();db.cursor.return_value.fetchone.return_value=None
  call_log_service.update_call_log_status(db,"test-call","in-progress")
  sql,params=db.cursor.return_value.execute.call_args_list[0].args
  self.assertIn("status NOT IN",sql);self.assertEqual(params[-1],"in-progress")

class TenantTranscriptionTests(unittest.TestCase):
 def test_vocabulary_belongs_only_to_the_current_workspace(self):
  from app.api.openai_realtime import tamil_transcription_prompt,_input_transcription_config
  for name,terms,other in (("Holiday Co","Bali, Goa, hotel, tour","Python syllabus"),("College Co","Python syllabus","Bali")):
   customer={"_asr_business_name":name,"_asr_campaign_context":terms}
   prompt=tamil_transcription_prompt(customer)
   self.assertIn(name,prompt);self.assertIn(terms,prompt)
   self.assertNotIn(other,prompt);self.assertNotIn("DigiDara Technologies",prompt)
   self.assertLessEqual(len(prompt),1000)
 def test_unrelated_global_asr_override_cannot_replace_scoped_vocabulary(self):
  from app.api.openai_realtime import _input_transcription_config
  with patch.dict("os.environ",{"OPENAI_TRANSCRIPTION_PROMPT_TAMIL":"Unrelated Academy courses"}):
   config=_input_transcription_config("tamil","model",{"_asr_business_name":"Shop Co"})
   self.assertIn("Shop Co",config["prompt"]);self.assertNotIn("Unrelated Academy",config["prompt"])

class ExplicitDateTests(unittest.TestCase):
 def test_past_date_gets_clarification_without_year_guess(self):
  from app.services.conversation_dates import past_date_instruction
  from datetime import date
  for text in ("28 August 2026","2026-08-28","28/08/2026"):
   note=past_date_instruction(text,today=date(2026,10,27))
   self.assertIn("2026-08-28 is in the past",note)
   self.assertIn("historical only",note)
  self.assertEqual(past_date_instruction("28 October 2026",today=date(2026,10,27)),"")

class LatestCallRegressionTests(unittest.TestCase):
 def test_summary_cannot_schedule_callback(self):
  from app.services.call_summary import build_call_summary
  full,quick=build_call_summary({"customer_need":"Two-day mountain trip", "discussion":"Arranged a callback", "outcome":"Customer scheduled a callback", "next_action":"Callback scheduled for tomorrow at 10:00", "quick_summary":"Customer scheduled a callback for tomorrow."}, "user: Please call tomorrow", "completed")
  for text in (full,quick):
   self.assertNotIn("scheduled",text.lower());self.assertNotIn("arranged",text.lower())
  self.assertIn("10:00",full)
 def test_contact_charges_and_frustration_guidance_is_workspace_scoped(self):
  text=_validated_turn_instruction("Can I call for free?", "english", "Our team can help")
  self.assertIn("charges",text);self.assertIn("workspace's approved contact",text)
  self.assertIn("Never speak internal terms",text);self.assertIn("frustrated",text)
 def test_analysis_requires_commitment_and_records_unresolved_requests(self):
  self.assertIn('"commitment_evidence": null',groq_service.ANALYSIS_PROMPT)
  self.assertIn("unanswered questions",groq_service.ANALYSIS_PROMPT)

 def test_hot_requires_customer_evidence_not_assistant_promise(self):
  rate=call_log_service.verified_lead_rating
  self.assertEqual(rate({},"user: Call tomorrow",85,"hot"),(79,"warm"))
  self.assertEqual(rate({"commitment_evidence":"I will book"},"assistant: I will book\nuser: Call tomorrow",85,"hot"),(79,"warm"))
  self.assertEqual(rate({"commitment_evidence":"I will book today"},"user: I will book today",90,"hot"),(90,"hot"))

 def test_summary_preserves_unanswered_contact_and_frustration(self):
  from app.services.call_summary import build_call_summary
  full,_=build_call_summary({"customer_need":"Trip", "unresolved_requests":"Contact number not supplied; customer frustrated by deferrals"},"user: Give me contact details", "completed")
  self.assertIn("Contact number not supplied",full);self.assertIn("frustrated",full)

 def test_relative_dates_use_call_date_for_historical_analysis(self):
  from datetime import date
  fake=MagicMock()
  fake.chat.completions.create.return_value.choices=[MagicMock(message=MagicMock(content="{}"))]
  with patch.object(groq_service,"client",fake):
   groq_service.analyze_conversation("user: Call tomorrow",call_date=date(2026,10,27))
  self.assertIn("2026-10-27",fake.chat.completions.create.call_args.kwargs["messages"][0]["content"])
