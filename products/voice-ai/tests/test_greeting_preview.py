import asyncio
import base64
import io
import json
import unittest
import wave
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from app.api import auth
from app.services import greeting_preview_service as preview


class GreetingPreviewGeminiTests(unittest.IsolatedAsyncioTestCase):
 def setUp(self):preview._CACHE.clear()
 async def test_gemini_key_renders_with_gemini_not_openai(self):
  db=MagicMock();db.cursor.return_value.fetchone.return_value={"name":"Example Business"}
  sample={"text":"Vanakkam","audio_base64":"d2F2","mime_type":"audio/wav"}
  with patch("app.services.gemini_engine.gemini_text_key",return_value="AIzaKEY"),       patch.object(preview,"resolve_openai_api_key") as openai_key,       patch.object(preview,"_render",new=AsyncMock()) as openai_render,       patch.object(preview,"_render_gemini",new=AsyncMock(return_value=sample)) as gemini_render:
   result=await preview.generate_preview(db,42,"tamil")
  gemini_render.assert_awaited_once_with("Example Business","tamil","AIzaKEY")
  openai_render.assert_not_awaited();openai_key.assert_not_called()
  self.assertEqual(result["text"],"Vanakkam")


class GreetingPreviewTests(unittest.IsolatedAsyncioTestCase):
 def setUp(self):
  preview._CACHE.clear()
  # These cover the OpenAI path (VOICE_CALL_ENGINE=openai / no Gemini key).
  patcher=patch("app.services.gemini_engine.gemini_text_key",return_value="");patcher.start();self.addCleanup(patcher.stop)
 def db(self,name="Example Business"):
  db=MagicMock();db.cursor.return_value.fetchone.return_value={"name":name};return db
 async def test_reads_authenticated_workspace_and_returns_wav(self):
  db=self.db();sample={"text":"Hello","audio_base64":"d2F2","mime_type":"audio/wav"}
  with patch.object(preview,"voice_key",return_value=("google","voice")),patch.object(preview,"resolve_openai_api_key",return_value="test-only-key"),patch.object(preview,"_render",new=AsyncMock(return_value=sample)) as render:
   result=await preview.generate_preview(db,42,"english")
  self.assertEqual(db.cursor.return_value.execute.call_args.args,("SELECT name FROM tenants WHERE id=%s",(42,)))
  render.assert_awaited_once_with("Example Business","english","test-only-key")
  self.assertEqual(result["tenant_name"],"Example Business")
  db.commit.assert_not_called()
 async def test_cache_is_tenant_name_and_language_scoped(self):
  db=self.db()
  with patch.object(preview,"voice_key",return_value=("google","voice")),patch.object(preview,"resolve_openai_api_key",return_value="test-key"),patch.object(preview,"_render",new=AsyncMock(return_value={"text":"Hi"})) as render:
   await preview.generate_preview(db,1,"english");await preview.generate_preview(db,1,"english")
   await preview.generate_preview(db,2,"english");await preview.generate_preview(db,1,"tamil")
   db.cursor.return_value.fetchone.return_value={"name":"Changed Business"}
   await preview.generate_preview(db,1,"english")
   self.assertEqual(render.await_count,4)
 async def test_missing_key_returns_safe_error(self):
  with patch.object(preview,"voice_key",return_value=("google","voice")),patch.object(preview,"resolve_openai_api_key",return_value=None):
   with self.assertRaises(HTTPException) as e:await preview.generate_preview(self.db(),1,"english")
   self.assertEqual(e.exception.status_code,503)
 async def test_blank_name_and_invalid_language_do_not_call_provider(self):
  with patch.object(preview,"_render",new=AsyncMock()) as render:
   for name,language in ((" ","english"),("Business","invalid")):
    with self.assertRaises(HTTPException):await preview.generate_preview(self.db(name),1,language)
   render.assert_not_awaited()
 async def test_provider_failure_is_not_cached(self):
  with patch.object(preview,"voice_key",return_value=("google","voice")),patch.object(preview,"resolve_openai_api_key",return_value="test-key"),patch.object(preview,"_render",new=AsyncMock(side_effect=RuntimeError("failure"))):
   with self.assertRaises(RuntimeError):await preview.generate_preview(self.db(),1,"english")
   self.assertEqual(len(preview._CACHE),0)
 async def test_billing_disabled_is_a_clear_service_error(self):
  from types import SimpleNamespace
  cause=RuntimeError("private provider detail");cause.details=[SimpleNamespace(reason="BILLING_DISABLED")]
  wrapped=RuntimeError("wrapped");wrapped.__context__=cause
  with patch.object(preview,"voice_key",return_value=("google","voice")),patch.object(preview,"resolve_openai_api_key",return_value="test-key"),patch.object(preview,"_render",new=AsyncMock(side_effect=wrapped)):
   with self.assertRaises(HTTPException) as e:await preview.generate_preview(self.db(),1,"english")
   self.assertEqual(e.exception.status_code,503)
   self.assertIn("billing disabled",e.exception.detail)
   self.assertNotIn("private",e.exception.detail)
 def test_wav_uses_call_audio_sample_format(self):
  raw=preview.wav_from_mulaw(bytes([255])*8000)
  with wave.open(io.BytesIO(raw)) as audio:
   self.assertEqual((audio.getnchannels(),audio.getsampwidth(),audio.getframerate(),audio.getnframes()),(1,2,8000,8000))
 async def test_uses_live_policy_and_selected_google_voice_language(self):
  ws=MagicMock();ws.send=AsyncMock()
  ws.__aenter__=AsyncMock(return_value=ws);ws.__aexit__=AsyncMock()
  events=[{"type":"session.updated"},{"type":"response.output_text.delta","delta":"Hello from Example Business"},{"type":"response.done","response":{"status":"completed"}}]
  async def stream():
   while events:yield json.dumps(events.pop(0))
  ws.__aiter__.side_effect=stream
  tts=MagicMock();tts.start=AsyncMock();tts.finish=AsyncMock();tts.stop=AsyncMock()
  def factory(collect,check,language):
   async def speak(text):await collect(bytes([255])*8000)
   tts.speak=AsyncMock(side_effect=speak);self.assertEqual(language,"english");return tts
  with patch.object(preview,"voice_key",return_value=("google","voice")),patch.object(preview.google,"google_tts_enabled",return_value=True),patch.object(preview.google,"GoogleSpeechSession",side_effect=factory),patch.object(preview.realtime_prewarm,"_connect",new=AsyncMock(return_value=ws)),patch.object(preview,"resolve_realtime_model",return_value="configured-model"),patch.object(preview,"build_greeting_instruction",return_value="live greeting policy") as policy:
   result=await preview._render("Example Business","english","test-key")
  policy.assert_called_once_with("english",{"name":""},0,"Example Business")
  self.assertEqual(json.loads(ws.send.call_args_list[1].args[0])["response"]["instructions"],"live greeting policy")
  self.assertEqual(base64.b64decode(result["audio_base64"])[:4],b"RIFF")
  tts.stop.assert_awaited_once()


class PreviewRouteTests(unittest.TestCase):
 def setUp(self):
  self.db=MagicMock();app=FastAPI();app.state.limiter=auth.limiter;app.include_router(auth.router)
  app.dependency_overrides[auth.get_db]=lambda:self.db
  self.app=app;self.client=TestClient(app)
 def test_requires_authentication(self):
  response=self.client.post("/tenants/me/greeting-preview",json={"language":"english"})
  self.assertIn(response.status_code,(401,403))
 def test_agent_cannot_preview(self):
  with patch.object(auth,"_authenticated_user",return_value={"role_code":"agent","tenant_id":42}):
   self.assertEqual(self.client.post("/tenants/me/greeting-preview",json={"language":"english"}).status_code,403)
 def test_errors_do_not_expose_provider_secret(self):
  self.app.dependency_overrides[auth.current_admin]=lambda:{"role_code":"admin","tenant_id":42}
  with patch.object(preview,"generate_preview",new=AsyncMock(side_effect=RuntimeError("private-provider-key"))):
   response=self.client.post("/tenants/me/greeting-preview",json={"language":"english"})
  self.assertEqual(response.status_code,502);self.assertNotIn("private",response.text)
