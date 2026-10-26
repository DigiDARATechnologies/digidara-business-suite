import { FormEvent, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { previewGreeting, updateTenantName } from "../api/auth";
import { getErrorMessage } from "../api/client";
import { Button } from "./ui/Button";
import "./TenantNameForm.css";

function currentTenantName(): string {
 try {return JSON.parse(localStorage.getItem("digidara-user") || "{}").tenant_name || "";}catch{return "";}
}
export function TenantNameForm({onboarding=false}:{onboarding?:boolean}) {
 const navigate=useNavigate();
 const [name,setName]=useState(currentTenantName);
 const [savedName,setSavedName]=useState(currentTenantName);
 const [saving,setSaving]=useState(false);
 const [confirmed,setConfirmed]=useState(!onboarding);
 const [savedAt,setSavedAt]=useState<string|null>(null);
 const [language,setLanguage]=useState<"english"|"tamil">("english");
 const [generating,setGenerating]=useState(false);
 const [preview,setPreview]=useState<{url:string;text:string}|null>(null);
 const [heard,setHeard]=useState(false);
 const [error,setError]=useState("");
 const request=useRef<AbortController|null>(null);
 const generation=useRef(0);
 const audio=useRef<HTMLAudioElement>(null);
 const unchanged=name.trim()===savedName;
 useEffect(()=>{
  generation.current++;request.current?.abort();setGenerating(false);setPreview(null);setHeard(false);setError("");
 },[name,language]);
 useEffect(()=>()=>{if(preview)URL.revokeObjectURL(preview.url);},[preview]);
 useEffect(()=>()=>{generation.current++;request.current?.abort();},[]);
 async function handleSubmit(event:FormEvent<HTMLFormElement>){
  event.preventDefault();
  const trimmed=name.trim();if(trimmed.length<2){toast.error("Enter a business name with at least 2 characters.");return;}
  setSaving(true);setSavedAt(null);
  try{
   const result=await updateTenantName(trimmed);
   const user=JSON.parse(localStorage.getItem("digidara-user") || "{}");
   localStorage.setItem("digidara-user",JSON.stringify({...user,tenant_name:result.tenant_name}));
   setName(result.tenant_name);setSavedName(result.tenant_name);setConfirmed(true);
   setSavedAt(new Date().toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"}));
   toast.success("Business name saved. Your AI will use it on the next call.");
  }catch(e){toast.error(getErrorMessage(e));}finally{setSaving(false);}
 }
 async function playGreeting(){
  if(preview){void audio.current?.play().catch(()=>setError("Use the audio player's play button to listen."));return;}
  const id=++generation.current;
  request.current?.abort();const controller=new AbortController();request.current=controller;
  setGenerating(true);setError("");
  try{
   const result=await previewGreeting(language,controller.signal);
   if(id!==generation.current)return;
   if(result.tenant_name!==savedName)throw new Error("Workspace name changed. Save the current business name and try again.");
   const bytes=Uint8Array.from(atob(result.audio_base64),c=>c.charCodeAt(0));
   const url=URL.createObjectURL(new Blob([bytes],{type:"audio/wav"}));
   setPreview({url,text:result.text});
  }catch(e){if(!controller.signal.aborted)setError(getErrorMessage(e));}
  finally{if(id===generation.current)setGenerating(false);}
 }
 return <div className="business-greeting-setup">
  {onboarding && <h3>1. Confirm your business name</h3>}
  <form onSubmit={handleSubmit}>
   <p>This is the business name your AI uses when introducing itself to customers.</p>
   <label htmlFor="business-name">Business / workspace name</label>
   <input id="business-name" className="field" value={name} onChange={e=>setName(e.target.value)} maxLength={180} required minLength={2} disabled={saving}/>
   <Button disabled={saving || name.trim().length<2 || (unchanged && confirmed)}>{saving ? "Saving..." : onboarding && !confirmed ? "Save and confirm name" : "Save name"}</Button>
   {savedAt && <p className="business-greeting-saved" role="status">Saved at {savedAt}. Calls will use {savedName}.</p>}
   {!unchanged && <p className="business-greeting-hint">Save your changes before playing the greeting.</p>}
  </form>
  <section className="business-greeting-preview" aria-label="Call greeting preview">
   <h3>{onboarding ? "2. Listen to your call greeting" : "Listen to your call greeting"}</h3>
   <p>Hear a sample opening with your saved business name and the configured call voice. Customer details and campaign context can change the wording in live calls.</p>
   <div className="business-greeting-actions"><label htmlFor="greeting-language">Greeting language<select id="greeting-language" value={language} onChange={e=>setLanguage(e.target.value as "english"|"tamil")} disabled={generating}><option value="english">English</option><option value="tamil">Tamil</option></select></label><Button type="button" variant="secondary" onClick={()=>void playGreeting()} disabled={!confirmed || !unchanged || saving || generating}>{generating ? "Preparing audio..." : "Play greeting"}</Button></div>
   {!confirmed && <p className="business-greeting-hint">Save and confirm your business name first.</p>}
   {preview && <div className="business-greeting-result"><p>{preview.text}</p><audio ref={audio} controls autoPlay src={preview.url} onEnded={()=>setHeard(true)} aria-label="Business greeting audio"/><p className="business-greeting-hint">If playback does not start automatically, press Play in the audio player.</p></div>}
   {error && <p className="business-greeting-error" role="alert">{error}</p>}
   {onboarding && error && <div className="business-greeting-later"><Button type="button" variant="secondary" onClick={()=>navigate("/dashboard",{replace:true})}>Finish later</Button><p>You can return to Settings to listen when greeting audio is available.</p></div>}
  </section>
  {onboarding && <div className="business-greeting-complete"><Button type="button" onClick={()=>navigate("/dashboard",{replace:true})} disabled={!confirmed || !unchanged || !heard || saving || generating}>Complete setup</Button><p>{heard && unchanged ? "Your business greeting is ready." : "Save the name and listen to the greeting to the end to complete setup."}</p></div>}
 </div>;
}
