import os
import unittest
from unittest.mock import MagicMock,patch
from app.services.telephony.plivo_provider import PlivoProvider,automatic_machine_hangup_enabled
from app.services.telephony.factory import get_telephony_provider
class MachineHangupPolicyTests(unittest.TestCase):
 def test_only_explicit_tenant_omits_amd(self):
  with patch.dict(os.environ,{"PLIVO_NO_MACHINE_HANGUP_TENANT_IDS":"12, invalid"}):
   for tenant in (12,42,None):
    client=MagicMock(); client.calls.create.return_value={"request_uuid":"test"}
    p=PlivoProvider("id","token","+918000000000",client=client,tenant_id=tenant)
    p.create_call(to="to",answer_url="a",ring_url="r",hangup_url="h",fallback_url="f",time_limit_seconds=900)
    options=client.calls.create.call_args.kwargs
    if tenant==12:
     self.assertNotIn("machine_detection",options)
     self.assertNotIn("machine_detection_time",options)
    else:self.assertEqual(options["machine_detection"],"hangup")
    self.assertEqual(options["time_limit"],900)
 def test_factory_preserves_authenticated_workspace_not_number_owner(self):
  with patch.dict(os.environ,{"PLIVO_NO_MACHINE_HANGUP_TENANT_IDS":"12"}),patch("app.services.tenant_credentials_service.resolve_plivo_credentials",return_value={"auth_id":"owner","auth_token":"secret","from_number":"+918000000000"}):
   p=get_telephony_provider(MagicMock(),12)
   self.assertEqual(p.tenant_id,12)
   self.assertFalse(automatic_machine_hangup_enabled(p.tenant_id))

class MachineAnswerCallbackTests(unittest.IsolatedAsyncioTestCase):
 async def test_false_machine_flag_continues_only_for_opted_out_workspace(self):
  from app.api import plivo
  for tenant in (12,42):
   request=MagicMock();request.base_url="https://voice.test/";request.headers={}
   db=MagicMock()
   with patch.dict(os.environ,{"PLIVO_NO_MACHINE_HANGUP_TENANT_IDS":"12","SKIP_LANGUAGE_PROMPT":"true"}),patch.object(plivo,"_signed_form",return_value={"CallUUID":"test","Machine":"true"}),patch.object(plivo,"_bind",return_value={"id":1,"tenant_id":tenant,"provider_call_id":"test"}),patch.object(plivo,"_stream_urls",return_value=("wss://voice.test/stream","https://voice.test/record","https://voice.test/status")),patch.object(plivo.call_log_service,"update_call_log_status"):
    response=await plivo.answer(request,customer_id=1,campaign_id=2,correlation_id="test",db=db)
   xml=response.body.decode()
   if tenant==12:
    self.assertNotIn("<Hangup",xml)
    self.assertIn("<Stream",xml)
   else:self.assertIn("<Hangup",xml)
