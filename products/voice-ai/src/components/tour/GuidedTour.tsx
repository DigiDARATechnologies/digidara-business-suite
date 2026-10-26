import { Compass, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { allows, useMyPermissions } from "../../api/permissions";
import { isAgent } from "../../utils/role";
import { readTourState, storeTourState, TOUR_EVENT, TourState } from "./tourState";
import "./GuidedTour.css";

interface Step {id:string;title:string;text:string;path:string;selector:string;admin?:boolean;permission?:string;action?:string;}
const STEPS:Step[]=[
 {id:"business",title:"Start with your business name",text:"Confirm the name customers should hear when your AI introduces itself. After this tour, save the correct business name here.",path:"/settings?section=general&setup=1",selector:"#business-name",admin:true},
 {id:"greeting",title:"Hear your call greeting",text:"Choose English or Tamil and play a sample using your saved business name. Listen before completing setup. If audio is unavailable, you can finish later.",path:"/settings?section=general&setup=1",selector:".business-greeting-preview h3",admin:true},
 {id:"overview",title:"Your workspace at a glance",text:"Overview brings together calling activity, usage and lead results. Check available usage before starting a campaign.",path:"/dashboard",selector:'[data-voice-tour="nav-dashboard"]',permission:"dashboard"},
 {id:"customers",title:"Keep your customer contacts here",text:"Add and review contacts in Customers. Check phone numbers and consent before using Call now. This tour will not place a call.",path:"/customers",selector:'[data-voice-tour="nav-customers"]',permission:"customers"},
 {id:"campaigns",title:"Tell the AI what the conversation is for",text:"Campaigns contain your business introduction, call purpose and conversation instructions. Create and test a campaign before using it with customers.",path:"/campaigns",selector:'[data-voice-tour="nav-campaigns"]',permission:"campaigns"},
 {id:"knowledge",title:"Give the AI your business information",text:"Add approved services, prices and answers to My Knowledge Base. Keep it current and leave out passwords or confidential information you are not authorised to upload.",path:"/my-knowledge-base",selector:'[data-voice-tour="nav-my-knowledge-base"]',permission:"knowledge_base"},
 {id:"playground",title:"Test before making real calls",text:"Playground lets you check a campaign's conversation with sample questions. Sending a message uses the AI service; simply viewing this tour does not send one.",path:"/playground",selector:'[data-voice-tour="nav-playground"]',permission:"playground",action:"use"},
 {id:"bulk",title:"Prepare your calling list",text:"Upload and check your list in Bulk Calling, then choose the correct campaign. Starting a batch is a separate action that places real calls. The tour never starts it.",path:"/bulk-calling",selector:'[data-voice-tour="nav-bulk-calling"]',permission:"bulk_calling"},
 {id:"history",title:"Review what happened on a call",text:"Call History shows completed attempts, transcripts, recordings and summaries when available. Use the call ID and time when reporting a problem.",path:"/calls",selector:'[data-voice-tour="nav-calls"]',permission:"calls"},
 {id:"leads",title:"Follow up on interested customers",text:"Review lead classifications and summaries here. Verify important details against the conversation before taking the next action.",path:"/leads",selector:'[data-voice-tour="nav-leads"]',permission:"leads"},
 {id:"billing",title:"Manage your plan and minutes",text:"Usage & Billing shows your plan, minutes and add-ons. Subscribe opens Razorpay's payment choices. Nothing is purchased or authorised during this tour.",path:"/billing",selector:".billing-section-head",admin:true},
 {id:"settings",title:"Manage your workspace settings",text:"Return to Settings for team access, calling-number verification, CRM connections and permissions. Your administrator controls these options.",path:"/settings?section=general",selector:".settings-menu",admin:true},
 {id:"help",title:"Help is always close by",text:"Find step-by-step guides, release notes and support in Account menu > Help. You can restart this tour from Help whenever you need a refresher.",path:"/help-center",selector:".vh-hero"},
];

export function GuidedTour(){
 const location=useLocation(),navigate=useNavigate();
 const agent=isAgent(),permissions=useMyPermissions();
 const [tour,setTour]=useState<TourState|null>(readTourState);
 const [rect,setRect]=useState<{top:number;left:number;width:number;height:number}|null>(null);
 const dialog=useRef<HTMLDialogElement>(null),heading=useRef<HTMLHeadingElement>(null);
 const steps=STEPS.filter(s=>!agent || (!s.admin && (!s.permission || allows(permissions.data?.permissions,s.permission,s.action || "view"))));
 const index=Math.max(0,steps.findIndex(s=>s.id===tour?.step));
 const step=steps[index];
 const active=!!tour && ["active","pending"].includes(tour.status) && (!agent || !permissions.isLoading);
 function setState(next:TourState){storeTourState(next);setTour(next);}
 useEffect(()=>{
  const restart=()=>setState({status:"active",step:"start",returnTo:location.pathname,signup:false});
  window.addEventListener(TOUR_EVENT,restart);return()=>window.removeEventListener(TOUR_EVENT,restart);
 },[location.pathname,agent,permissions.data]);
 useEffect(()=>{
  if(!active || !tour || !step)return;
  if(tour.status==="pending" || tour.step!==step.id)setState({...tour,status:"active",step:step.id});
  const path=step.path+(tour.signup && step.id==="settings" ? "&setup=1" : "");
  // Replays do not mark ordinary Settings visits as new account setup.
  const target=!tour.signup ? path.replace("&setup=1","") : path;
  if(location.pathname+location.search!==target)navigate(target,{replace:true});
 },[active,step?.id,location.pathname,location.search]);
 useEffect(()=>{
  if(!active)return;
  const previous=document.body.style.overflow;document.body.style.overflow="hidden";
  dialog.current?.showModal();heading.current?.focus();
  return()=>{document.body.style.overflow=previous;dialog.current?.close();};
 },[active]);
 useEffect(()=>{
  if(!active || !step)return;
  setRect(null);heading.current?.focus();let timer:ReturnType<typeof setTimeout>;let stopped=false;
  function measure(){
   if(stopped)return;
   const candidates=[...document.querySelectorAll<HTMLElement>(step.selector),...document.querySelectorAll<HTMLElement>(".page-wrap h1")];
   const target=candidates.find(el=>el.getClientRects().length && el.getBoundingClientRect().width>0);
   if(target){
    const r=target.getBoundingClientRect();
    const top=Math.max(8,r.top-6),left=Math.max(8,r.left-6),right=Math.min(innerWidth-8,r.right+6),bottom=Math.min(innerHeight-8,r.bottom+6);
    setRect(right>left && bottom>top ? {top,left,width:right-left,height:bottom-top}:null);
   }
  }
  const target=[...document.querySelectorAll<HTMLElement>(step.selector)].find(el=>el.getClientRects().length);
  target?.scrollIntoView({block:"center",inline:"nearest",behavior:"auto"});
  measure();timer=setTimeout(measure,250);
  const observer=new MutationObserver(measure),page=document.querySelector(".page-wrap");
  if(page)observer.observe(page,{childList:true,subtree:true});
  window.addEventListener("resize",measure);window.addEventListener("scroll",measure,true);
  return()=>{stopped=true;observer.disconnect();clearTimeout(timer);window.removeEventListener("resize",measure);window.removeEventListener("scroll",measure,true);};
 },[active,step?.id,location.pathname,location.search]);
 function finish(status:"completed"|"skipped"){
  if(!tour)return;
  setState({...tour,status});navigate(tour.returnTo,{replace:true});
 }
 if(!active || !tour || !step)return null;
 return <dialog className="voice-tour-dialog" ref={dialog} aria-labelledby="voice-tour-title" aria-describedby="voice-tour-description" onCancel={event=>{event.preventDefault();finish("skipped");}}>
  {rect ? <div className="voice-tour-highlight" style={rect} aria-hidden="true"/> : <div className="voice-tour-shade" aria-hidden="true"/>}
  <section className={`voice-tour-card${rect && rect.top>window.innerHeight/2 ? " voice-tour-card-top" : ""}`}>
   <header><span><Compass size={18}/>VOICE AI QUICK TOUR</span><button type="button" onClick={()=>finish("skipped")} aria-label="Skip tour"><X size={20}/></button></header>
   <p className="voice-tour-counter" aria-live="polite">Step {index+1} of {steps.length}</p>
   <h2 id="voice-tour-title" ref={heading} tabIndex={-1}>{step.title}</h2><p id="voice-tour-description">{step.text}</p>
   <div className="voice-tour-progress" aria-hidden="true"><i style={{width:`${(index+1)/steps.length*100}%`}}/></div>
   <footer><button type="button" className="voice-tour-skip" onClick={()=>finish("skipped")}>Skip tour</button><div><button type="button" disabled={!index} onClick={()=>setState({...tour,step:steps[index-1].id})}>Back</button><button type="button" className="voice-tour-next" onClick={()=>index===steps.length-1 ? finish("completed") : setState({...tour,step:steps[index+1].id})}>{index===steps.length-1 ? tour.signup ? "Start setup" : "Finish tour" : "Next"}</button></div></footer>
  </section>
 </dialog>;
}
