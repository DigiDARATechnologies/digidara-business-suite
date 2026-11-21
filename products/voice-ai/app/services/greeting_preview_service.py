"""Bounded, administrator-requested sample using the live greeting/voice path.

No dial, customer record, campaign queue, entitlement or provider settings are
modified. The business name is always read from the authenticated workspace.
"""
import asyncio
import base64
import io
import json
import time
import wave
from collections import OrderedDict
from fastapi import HTTPException
from app.services.audio_utils import ulaw2pcm
from app.services.conversation_policy_service import build_greeting_instruction
from app.services.tamil_conversation_service import resolve_realtime_model, resolve_realtime_voice
from app.services.tenant_credentials_service import resolve_openai_api_key
from app.services import realtime_prewarm, google_tts_service as google, elevenlabs_tts_service as eleven, sarvam_tts_service as sarvam

_CACHE = OrderedDict()


def wav_from_mulaw(raw):
    output = io.BytesIO()
    with wave.open(output,"wb") as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(8000)
        wav.writeframes(ulaw2pcm(raw))
    return output.getvalue()


def voice_key(language):
    if google.google_tts_enabled(): return ("google",google.resolve_google_voice(language))
    if eleven.elevenlabs_tts_enabled(): return ("elevenlabs",str(eleven.resolve_elevenlabs_voice_id(language)))
    if language == "tamil" and sarvam.sarvam_tts_enabled(): return ("sarvam",sarvam.resolve_sarvam_speaker())
    voice,_,label=resolve_realtime_voice(language)
    return ("openai",str(voice),label)


async def _render(name,language,key):
    model=resolve_realtime_model(language)
    instruction=build_greeting_instruction(language,{"name":""},0,name)
    chunks=[]; text=[]; size=0; completed=False
    external=voice_key(language)[0] != "openai"
    session={"type":"realtime","model":model,"output_modalities":["text"] if external else ["audio"]}
    if not external:
        from app.api.openai_realtime import resolve_realtime_speed
        voice,_,_=resolve_realtime_voice(language)
        session["audio"]={"output":{"format":{"type":"audio/pcmu"},"voice":voice,"speed":resolve_realtime_speed(language)}}
    async with await realtime_prewarm._connect(f"wss://api.openai.com/v1/realtime?model={model}",{"Authorization":f"Bearer {key}"}) as ws:
        await ws.send(json.dumps({"type":"session.update","session":session}))
        # Do not issue response.create until the provider accepts the session.
        async for raw in ws:
            event=json.loads(raw)
            if event.get("type")=="error":raise RuntimeError("Greeting session rejected")
            if event.get("type")=="session.updated":break
        await ws.send(json.dumps({"type":"response.create","response":{"output_modalities":session["output_modalities"],"instructions":instruction,"max_output_tokens":300}}))
        async for raw in ws:
            event=json.loads(raw); kind=event.get("type")
            if kind in ("response.output_text.delta","response.output_audio_transcript.delta"):
                text.append(event.get("delta") or "")
                if sum(map(len,text))>2400:raise RuntimeError("Greeting text too long")
            elif kind=="response.output_audio.delta":
                chunk=base64.b64decode(event.get("delta") or "");size+=len(chunk)
                if size>240000:raise RuntimeError("Greeting audio too long")
                chunks.append(chunk)
            elif kind=="error":raise RuntimeError("Greeting generation failed")
            elif kind=="response.done":
                if (event.get("response") or {}).get("status") not in (None,"completed"):raise RuntimeError("Greeting incomplete")
                completed=True
                break
    if not completed:raise RuntimeError("Greeting stream ended early")
    spoken="".join(text).strip()
    if not spoken:raise RuntimeError("No greeting text")
    if external:
        chunks.clear()
        async def collect(chunk):
            nonlocal size
            size+=len(chunk)
            if size>240000:raise RuntimeError("Greeting audio too long")
            chunks.append(chunk)
        if google.google_tts_enabled():tts=google.GoogleSpeechSession(collect,lambda:True,language=language)
        elif eleven.elevenlabs_tts_enabled():tts=eleven.ElevenLabsSpeechSession(collect,lambda:True,language=language)
        else:tts=sarvam.SarvamSpeechSession(collect,lambda:True)
        try:
            await tts.start();await tts.speak(spoken);await tts.finish()
        finally:
            await tts.stop()
    if not chunks:raise RuntimeError("No greeting audio")
    return {"text":spoken,"audio_base64":base64.b64encode(wav_from_mulaw(b"".join(chunks))).decode(),"mime_type":"audio/wav"}


async def _render_gemini(name,language,key):
    """Greeting words and voice both from Gemini, in the voice the calls use."""
    import os
    import httpx
    from app.services import gemini_engine, gemini_service
    from app.api.gemini_live import DEFAULT_VOICE
    instruction=build_greeting_instruction(language,{"name":""},0,name)
    spoken=(await asyncio.to_thread(
        gemini_engine.chat_text,key,
        [{"role":"system","content":instruction},{"role":"user","content":"Say your opening line now. Reply with only the exact words to speak."}],
        30,max_tokens=300,
    )).strip()
    if not spoken:raise RuntimeError("No greeting text")
    if len(spoken)>2400:raise RuntimeError("Greeting text too long")
    voice=(os.getenv("GEMINI_LIVE_VOICE") or DEFAULT_VOICE).split("#",1)[0].strip() or DEFAULT_VOICE
    payload={"contents":[{"role":"user","parts":[{"text":f"Say this warmly, as a phone call greeting: {spoken}"}]}],
             "generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}}}
    async with httpx.AsyncClient(timeout=40) as http:
        response=await http.post(f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_service.TTS_MODEL}:generateContent",params={"key":key},json=payload)
    response.raise_for_status()
    audio=gemini_service._as_wav(gemini_service._extract_inline_audio(response.json()))
    return {"text":spoken,"audio_base64":base64.b64encode(audio).decode(),"mime_type":"audio/wav"}


async def generate_preview(db,tenant_id,language):
    if language not in ("english","tamil"):raise HTTPException(422,"Choose English or Tamil.")
    cursor=db.cursor();cursor.execute("SELECT name FROM tenants WHERE id=%s",(tenant_id,));row=cursor.fetchone()
    if not row:raise HTTPException(404,"Workspace not found.")
    name=str(row["name"]).strip()
    if len(name)<2:raise HTTPException(422,"Save your business name first.")
    from app.services import gemini_engine
    gemini_key=gemini_engine.gemini_text_key(db,tenant_id)
    cache_key=(tenant_id,name,language,("gemini",) if gemini_key else voice_key(language))
    now=time.monotonic()
    cached=_CACHE.get(cache_key)
    if cached and cached[0]>now:return {**cached[1],"tenant_name":name,"language":language}
    api_key=gemini_key or resolve_openai_api_key(db,tenant_id)
    if not api_key:raise HTTPException(503,"Greeting preview is not configured. Contact support.")
    try:
        render=_render_gemini if gemini_key else _render
        result=await asyncio.wait_for(render(name,language,api_key),timeout=45)
    except Exception as error:
        cause=error
        for _ in range(8):
            if cause is None:break
            for detail in getattr(cause,"details",[]) or []:
                reason=detail.get("reason") if isinstance(detail,dict) else getattr(detail,"reason",None)
                if reason=="BILLING_DISABLED":
                    raise HTTPException(503,"Greeting audio is unavailable because the configured speech service has billing disabled. Contact DigiDARA support.") from None
            cause=cause.__context__
        raise
    _CACHE[cache_key]=(time.monotonic()+300,result)
    _CACHE.move_to_end(cache_key)
    while len(_CACHE)>64:_CACHE.popitem(last=False)
    return {**result,"tenant_name":name,"language":language}
