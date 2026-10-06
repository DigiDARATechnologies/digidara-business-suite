import { Bot, Plus, Send, X } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { api, getErrorMessage } from "../api/client";

type Message={role:"user"|"assistant";text:string};
export function AssistantChat(){
 const [open,setOpen]=useState(false);const [text,setText]=useState("");const [busy,setBusy]=useState(false);const location=useLocation();const end=useRef<HTMLDivElement>(null);
 const [messages,setMessages]=useState<Message[]>([]);const [loaded,setLoaded]=useState(false);const [personalData,setPersonalData]=useState(false);
 // The conversation is kept on the server per user, so it survives refresh and sign-in.
 useEffect(()=>{if(!open||loaded)return;api.get("/assistant/history").then(({data})=>{setMessages(data.messages||[]);setPersonalData(Boolean(data.personal_data))}).catch(()=>{}).finally(()=>setLoaded(true))},[open,loaded]);
 useEffect(()=>{end.current?.scrollIntoView({behavior:"smooth"})},[messages,open]);
 async function send(e:FormEvent){e.preventDefault();const question=text.trim();if(!question||busy)return;setMessages(m=>[...m,{role:"user",text:question}]);setText("");setBusy(true);try{const {data}=await api.post("/assistant/chat",{message:question,page:location.pathname});setMessages(m=>[...m,{role:"assistant",text:data.reply||"No answer was returned."}])}catch(err){setMessages(m=>[...m,{role:"assistant",text:getErrorMessage(err)}])}finally{setBusy(false)}}
 async function newChat(){if(busy)return;try{await api.post("/assistant/new-chat");setMessages([])}catch(err){setMessages(m=>[...m,{role:"assistant",text:getErrorMessage(err)}])}}
 return <div className="assistant-widget">{open&&<section className="assistant-window" aria-label="DigiDara assistant"><header><span><Bot size={18}/></span><div><b>DigiDara Assistant</b><small>App guide + your workspace data</small></div><button className="assistant-new-chat" onClick={newChat} disabled={busy||!messages.length} aria-label="New chat" title="Start a new chat"><Plus size={14}/>New chat</button><button onClick={()=>setOpen(false)} aria-label="Close assistant"><X size={18}/></button></header><div className="assistant-messages">{!messages.length&&<div className="assistant-welcome"><Bot/><b>How can I help?</b><p>Ask how to use any page, or about your calls, leads, customers, campaigns and billing — e.g. "How many outbound calls today?"</p></div>}{messages.map((m,i)=><p key={i} className={`assistant-message ${m.role}`}>{m.text}</p>)}{busy&&<p className="assistant-typing">Looking that up…</p>}<div ref={end}/></div><form onSubmit={send}><input value={text} onChange={e=>setText(e.target.value)} placeholder="Ask about DigiDara…" aria-label="Assistant question"/><button disabled={busy||!text.trim()} aria-label="Send"><Send size={17}/></button></form><footer>{personalData?"Read-only · customer details visible to your role":"Read-only · customer personal details hidden for your role"}</footer></section>}<button className="assistant-fab" onClick={()=>setOpen(v=>!v)} aria-label="Open DigiDara assistant"><Bot size={22}/><span>Ask DigiDara</span></button></div>
}
