import { Activity, BarChart3, BookOpen, CheckCircle2, Clock3, CreditCard, Headphones, Link2, LockKeyhole, Phone, Play, Plus, Search, ShieldCheck, Upload, Users } from "lucide-react";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";
import { useCustomer, useCustomers } from "../api/customers";
import { useCampaign, useCampaigns, useSaveCampaign, useWorkspaceNumbers } from "../api/campaigns";
import { getRecordingUrl, useCallLog, useCallLogs, useCustomerCallLogs, useRunSheet, useRunUpload } from "../api/calls";
import { sendChatMessage } from "../api/chat";
import { useAnalyticsReport, useDashboardSummary, useSystemData, useUsageSummary } from "../api/insights";
import { useKBDocuments, useKBStatus } from "../api/knowledgeBase";
import { getErrorMessage } from "../api/client";
import { buildLeads, tierLabel } from "../utils/leads";
import type { LeadTier } from "../utils/leads";
import { buildCallListFile } from "../utils/callQueue";
import { Modal } from "../components/ui/Modal";
import { callFullSummary } from "../utils/callSummary";
import { isLiveStatus } from "../utils/statusBadge";
import type { CallDirection, CampaignPayload, CallLog } from "../types";
import { createAdmin } from "../api/auth";
import { TenantNameForm } from "../components/TenantNameForm";
import { AssistantAccessCard } from "./Settings";
import { CrmConnectionForm } from "../components/CrmConnectionForm";
import { WebhookForm } from "../components/WebhookForm";
import { PlanSubscriptionPanel } from "../components/PlanSubscriptionPanel";

const Header=({title,description,action,onAction}:{title:string;description:string;action?:string;onAction?:()=>void})=><div className="page-heading"><div><h1>{title}</h1><p>{description}</p></div>{action&&<button className="accent-btn" onClick={onAction}><Plus size={16}/>{action}</button>}</div>;
const Loading=()=> <div className="panel empty-state">Loading real data…</div>;
const ErrorState=({message}:{message:string})=><div className="panel empty-state"><p>Unable to load data.</p><small>{message}</small></div>;
const Empty=({text}:{text:string})=><div className="empty-state"><p>{text}</p></div>;
const Metric=({label,value,icon:Icon}:{label:string;value:string|number;icon:any})=><article className="metric"><span className="metric-icon"><Icon size={20}/></span><div><small>{label}</small><strong>{value}</strong></div></article>;
const Table=({headers,rows,onRow}:{headers:string[];rows:any[][];onRow?:(i:number)=>void})=><div className="table-scroll"><table className="modern-table"><thead><tr>{headers.map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i} onClick={()=>onRow?.(i)}>{r.map((c,j)=><td key={j}>{j===r.length-1?<span className="status-chip">{String(c)}</span>:String(c??"—")}</td>)}</tr>)}</tbody></table></div>;
const Waveform=()=> <div className="waveform" aria-label="Live audio activity">{Array.from({length:60},(_,i)=><i key={i} style={{height:`${18+Math.abs(Math.sin(i*.63))*58}%`}}/>)}</div>;
const Transcript=({text}:{text?:string|null})=><div className="transcript-feed">{text?.split("\n").filter(Boolean).map((line,i)=>{const user=/^(user|customer):/i.test(line);const ai=/^assistant:/i.test(line);return <div key={i} className={`chat-line ${ai?'ai':user?'user':''}`}><b>{ai?'AI assistant':user?'Customer':'Transcript'}</b><p>{line.replace(/^(assistant|user|customer):\s*/i,'')}</p></div>})||<Empty text="Transcript has not arrived yet."/>}</div>;

export function OverviewPage(){const q=useDashboardSummary();if(q.isLoading)return <Loading/>;if(q.isError)return <ErrorState message={getErrorMessage(q.error)}/>;const d=q.data!;const totalLang=d.english_calls+d.tamil_calls;const en=totalLang?Math.round(d.english_calls*100/totalLang):0;return <><Header title="Voice Operations" description="Live metrics calculated from your database. No sample records are displayed."/><section className="metric-grid"><Metric label="Total calls" value={d.total_calls} icon={Phone}/><Metric label="Answered calls" value={d.answered_calls} icon={Headphones}/><Metric label="Qualified leads" value={d.qualified_leads} icon={Users}/><Metric label="Avg response latency" value={d.avg_response_latency_ms?`${d.avg_response_latency_ms} ms`:"—"} icon={Activity}/></section><section className="dashboard-grid"><article className="panel span-2"><h2>Current activity {d.live_calls>0&&<span className="live-tag">{d.live_calls} LIVE</span>}</h2>{d.total_calls?<><Waveform/><div className="mini-metrics"><span><b>{d.live_calls}</b>Active</span><span><b>{d.answer_rate}%</b>Answer rate</span><span><b>{d.conversion_rate}%</b>Conversion</span><span><b>{d.avg_duration_seconds}s</b>Avg duration</span></div></>:<Empty text="Calls will appear here after your first real campaign call."/>}</article><article className="panel"><h2>Language distribution</h2>{totalLang?<><div className="donut" style={{background:`conic-gradient(#18bce8 0 ${en}%,var(--accent) ${en}%)`}}><b>{totalLang}<small>Total calls</small></b></div><div className="legend"><span>● English {en}%</span><span>● Tamil {100-en}%</span></div></>:<Empty text="No language data yet."/>}</article><article className="panel"><h2>Real usage</h2><div className="health-row"><span>Customers</span><b>{d.customers}</b></div><div className="health-row"><span>Campaigns</span><b>{d.campaigns}</b></div><div className="health-row"><span>Estimated OpenAI</span><b>${d.openai_estimated_usd.toFixed(4)}</b></div><div className="health-row"><span>Recorded Plivo</span><b>₹{d.plivo_recorded_inr.toFixed(2)}</b></div></article></section><section className="panel"><h2>Campaign performance</h2>{d.campaign_performance.length?<Table headers={["Campaign","Calls","Qualified","Conversion"]} rows={d.campaign_performance.map(x=>[x.campaign_name,x.calls,x.qualified,x.calls?`${Math.round(x.qualified*100/x.calls)}%`:"0%"])}/>:<Empty text="Create a campaign and make calls to populate performance."/>}</section></>}

export function Customer360(){const {id}=useParams();const customerQuery=useCustomer(id);const logs=useCustomerCallLogs(id);const customer=customerQuery.data;const history=logs.data||[];if(customerQuery.isLoading||logs.isLoading)return <Loading/>;if(!customer)return <ErrorState message="Customer was not found."/>;const latest=history[0];return <><Header title={customer.name} description="Customer 360 generated from the customer and call-log tables."/><section className="profile-card"><span className="avatar-lg">{customer.name.split(" ").map(x=>x[0]).slice(0,2).join("")}</span><div><h2>{customer.name}</h2><p>{customer.phone||"No phone"} · {customer.email} · {customer.language||"No language"}</p></div><div className="score"><b>{latest?.lead_score??"—"}</b><small>Latest lead score</small></div></section><section className="two-col"><article className="panel"><h2>Call history</h2>{history.length?<Table headers={["Call SID","Status","Duration","Lead"]} rows={history.map(x=>[x.call_sid||`#${x.id}`,x.call_status||x.status,x.duration||0,x.qualification||"—"])}/>:<Empty text="This customer has no calls yet."/>}</article><article className="panel"><h2>Current information</h2><Table headers={["Field","Value"]} rows={[["Language",customer.language||"—"],["Course",customer.investigated_course||"—"],["Program type",customer.internship_or_course||"—"],["Latest summary",latest?.quick_summary||latest?.summary||"—"]]}/></article></section></>}

export function CampaignBuilder() {
  const { id } = useParams();
  const campaignQuery = useCampaign(id);
  const numbers = useWorkspaceNumbers();
  const save = useSaveCampaign();
  const nav = useNavigate();
  const existing = campaignQuery.data;
  const [form, setForm] = useState<CampaignPayload>({
    campaign_name: "", objective: "", ai_prompt: "", call_direction: "outbound", phone_number: null,
  });
  useEffect(() => {
    if (existing)
      setForm({
        campaign_name: existing.campaign_name,
        objective: existing.objective,
        ai_prompt: existing.ai_prompt,
        call_direction: existing.call_direction || "outbound",
        phone_number: existing.phone_number,
      });
  }, [existing?.id]);
  const direction = form.call_direction || "outbound";
  // Inbound needs a number that can answer calls; outbound one that can dial out.
  const usableNumbers = (numbers.data || []).filter(
    (n) => (direction === "outbound" || n.inbound) && (direction === "inbound" || n.outbound),
  );
  useEffect(() => {
    if (!form.phone_number && usableNumbers.length === 1) setForm((f) => ({ ...f, phone_number: usableNumbers[0].number }));
  }, [direction, numbers.data]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.campaign_name.trim() || !form.objective.trim() || !form.ai_prompt.trim())
      return toast.error("Complete all campaign fields.");
    if (direction !== "outbound" && !form.phone_number)
      return toast.error("Choose which number this campaign answers.");
    try {
      await save.mutateAsync({ id: existing?.id, payload: form });
      toast.success(
        direction === "outbound" ? "Campaign saved." : `Campaign saved — calls to ${form.phone_number} will use it.`,
      );
      nav("/campaigns");
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  }
  if (id && campaignQuery.isLoading) return <Loading />;
  if (id && !existing) return <ErrorState message="Campaign was not found." />;
  return (
    <>
      <Header title={existing ? "Edit Campaign" : "New Campaign"} description="This form saves directly to the campaigns table." />
      <form className="two-col" onSubmit={submit}>
        <article className="panel form-grid">
          <label>Campaign name<input value={form.campaign_name} onChange={(e) => setForm({ ...form, campaign_name: e.target.value })} /></label>
          <label>
            Used for
            <select
              value={direction}
              onChange={(e) => setForm({ ...form, call_direction: e.target.value as CallDirection, phone_number: null })}
            >
              <option value="outbound">Outbound calls (we call customers)</option>
              <option value="inbound">Inbound calls (customers call us)</option>
              <option value="both">Both inbound and outbound</option>
            </select>
          </label>
          <label>
            Phone number
            <select
              value={form.phone_number || ""}
              onChange={(e) => setForm({ ...form, phone_number: e.target.value || null })}
            >
              <option value="">{direction === "outbound" ? "Default calling number" : "Choose a number…"}</option>
              {usableNumbers.map((n) => (
                <option key={n.number} value={n.number}>
                  {n.number} {n.inbound && n.outbound ? "(inbound + outbound)" : n.inbound ? "(inbound)" : "(outbound)"}
                </option>
              ))}
            </select>
            {!numbers.isLoading && !usableNumbers.length && (
              <span className="text-xs text-amber-600">
                No number available for this yet — set one up under Calling Number.
              </span>
            )}
            {direction !== "outbound" && (
              <span className="text-xs text-slate-500">
                Calls to this number will be answered with this campaign.
              </span>
            )}
          </label>
          <label>Objective<textarea value={form.objective} onChange={(e) => setForm({ ...form, objective: e.target.value })} /></label>
          <label>AI prompt<textarea value={form.ai_prompt} onChange={(e) => setForm({ ...form, ai_prompt: e.target.value })} /></label>
          <button className="accent-btn" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save campaign"}</button>
        </article>
        <article className="panel">
          <h2>Prompt checklist</h2>
          <p className="text-sm text-slate-500">
            AI disclosure, Tamil/English delivery, factual safeguards and the course/internship/project sales flow are
            applied automatically. Add this campaign&apos;s objective, special offer facts and desired closing action
            without inventing fees or guarantees.
          </p>
          <p className="text-sm text-slate-500 mt-2">
            {direction === "outbound"
              ? "Outbound: write it as a follow-up call — the customer enquired earlier."
              : "Inbound: the caller rang you — don't assume an enquiry; answer their question first, then guide them to one next step."}
          </p>
          <div className="health-row"><span>Characters</span><b>{form.ai_prompt.length}</b></div>
        </article>
      </form>
    </>
  );
}

export function LiveOperations(){const calls=useCallLogs(2000);const customers=useCustomers();const live=(calls.data||[]).filter(x=>isLiveStatus(x.status,x.call_status,x.created_at));const names=new Map((customers.data||[]).map(x=>[x.id,x.name]));const [selectedId,setSelectedId]=useState<number|null>(null);const selected=live.find(x=>x.id===selectedId)||live[0];if(calls.isLoading)return <Loading/>;return <><Header title="Live Call Control Room" description="Customer and AI turns refresh from the active Realtime session every two seconds."/><section className="metric-grid"><Metric label="Active calls" value={live.length} icon={Phone}/><Metric label="English" value={live.filter(x=>x.language==="english").length} icon={Activity}/><Metric label="Tamil" value={live.filter(x=>x.language==="tamil").length} icon={Activity}/><Metric label="Connected" value={live.filter(x=>x.call_status==="in-progress").length} icon={Headphones}/></section>{live.length?<section className="live-layout"><article className="panel call-list"><h2>Active conversations</h2>{live.map(x=><button key={x.id} className={selected?.id===x.id?"selected":""} onClick={()=>setSelectedId(x.id)}><span><b>{names.get(x.customer_id||0)||`Customer #${x.customer_id}`}</b><small>{x.language||"—"} · {x.call_status||x.status}</small></span><span className="status-chip">Live</span></button>)}</article><article className="panel"><h2>{names.get(selected?.customer_id||0)||`Call #${selected?.id}`}</h2><Waveform/><h3>Live two-sided transcript</h3><Transcript text={selected?.transcript}/><p><b>Response latency:</b> {selected?.avg_response_latency_ms?`${selected.avg_response_latency_ms} ms`:"Measuring…"}</p></article></section>:<div className="panel"><Empty text="There are no live calls. Finished or stale calls are removed automatically."/></div>}</>}

export function CallDetail(){
  const {id}=useParams();
  const q=useCallLog(id);
  const [audio,setAudio]=useState("");
  const [audioError,setAudioError]=useState("");
  if(q.isLoading)return <Loading/>;
  if(q.isError||!q.data)return <ErrorState message={getErrorMessage(q.error)}/>;
  const x=q.data;
  async function loadAudio(){
    try{setAudio(await getRecordingUrl(x.id))}
    catch(e){setAudioError(getErrorMessage(e))}
  }
  return <>
    <Header title={`Call ${x.provider_call_id||x.call_sid||`#${x.id}`}`} description="Two-sided transcript, complete recording, outcome and measured provider usage."/>
    <section className="metric-grid">
      <Metric label="Status" value={x.call_status||x.status||"—"} icon={Phone}/>
      <Metric label="Duration" value={`${x.duration||0}s`} icon={Clock3}/>
      <Metric label="Lead score" value={x.lead_score??"—"} icon={Users}/>
      <Metric label="Credits used" value={`${(x.input_audio_tokens||0)+(x.output_audio_tokens||0)+(x.input_text_tokens||0)+(x.output_text_tokens||0)} tokens`} icon={CreditCard}/>
    </section>
    <section className="two-col">
      <article className="panel">
        <h2>Full conversation</h2>
        <Transcript text={x.transcript}/>
        <h3>Enhanced dual-channel recording</h3>
        <p className="text-sm text-slate-500">The complete caller and assistant channels are denoised and independently volume-normalized.</p>
        {audio?<audio controls src={audio} className="w-full"/>:(x.provider_recording_id||x.recording_sid)?<button className="accent-btn" onClick={loadAudio}><Play size={16}/>Load enhanced recording</button>:<p>Recording is processing or was not enabled for this call.</p>}
        {audioError&&<p>{audioError}</p>}
      </article>
      <article className="panel">
        <h2>Call summary</h2>
        <p className="whitespace-pre-wrap leading-7">{callFullSummary(x)}</p>
        <h2>Outcome & usage</h2>
        <Table headers={["Field","Value"]} rows={[["Provider",x.provider||"—"],["Qualification",x.qualification||"—"],["End reason",x.conversation_end_reason?.replace(/_/g," ")||"—"],["Model",x.realtime_model||"—"],["Input audio tokens",x.input_audio_tokens||0],["Output audio tokens",x.output_audio_tokens||0],["Estimated OpenAI (USD)",`$${Number(x.estimated_openai_cost_usd||0).toFixed(6)}`],["Recorded Plivo (USD)",`$${Number(x.estimated_telephony_cost_usd||0).toFixed(6)}`]]}/>
      </article>
    </section>
  </>
}

export function LeadsPipeline(){
  const navigate=useNavigate();
  const customers=useCustomers();
  const calls=useCallLogs(false);
  const campaigns=useCampaigns();
  const runUpload=useRunUpload();
  // "Call all" per lead category: the column's customers are called one after
  // another through the Bulk Calling queue.
  const [callStage,setCallStage]=useState<LeadTier|null>(null);
  const [campaignId,setCampaignId]=useState("");
  const leads=useMemo(()=>buildLeads(customers.data||[],calls.data||[]),[customers.data,calls.data]);
  if(customers.isLoading||calls.isLoading)return <Loading/>;
  const stages=["hot","warm","cold","unscored"] as const;
  const inStage=(stage:LeadTier)=>leads.filter(x=>x.tier===stage);
  async function callAll(){
    if(!callStage||!campaignId){toast.error("Choose a campaign.");return;}
    const {file,count}=buildCallListFile(inStage(callStage).map(x=>x.customer),`${callStage}-leads`);
    if(!count){toast.error("No customer in this category has a phone number.");return;}
    try{
      const result=await runUpload.mutateAsync({file,campaignId:Number(campaignId)});
      toast.success(result.message||`Calling ${count} ${tierLabel[callStage]} one after another.`,{duration:6000});
      setCallStage(null);
      navigate("/bulk-calling");
    }catch(error){toast.error(getErrorMessage(error));}
  }
  return <>
    <Header title="Lead Pipeline" description="Computed from real customers and call outcomes."/>
    <div className="kanban">{stages.map(stage=>{const items=inStage(stage);return <section key={stage}>
      <h2>{stage}<span>{items.length}</span></h2>
      {items.some(x=>x.customer.phone)&&<button type="button" className="soft-btn kanban-call-all" onClick={()=>setCallStage(stage)}><Phone size={14}/>Call all {items.filter(x=>x.customer.phone).length}</button>}
      {items.map(x=><article key={x.customer.id}><div className="lead-title"><span>{x.customer.name.slice(0,2).toUpperCase()}</span><b>{x.customer.name}</b></div><small>{x.customer.language||"—"}</small><a>{x.customer.investigated_course||"No course selected"}</a><div className="score-row">Score <b>{x.leadScore??"—"}</b></div></article>)}
    </section>})}</div>
    {!leads.length&&<div className="panel"><Empty text="Add customers and complete calls to create lead scores."/></div>}
    <Modal title={callStage?`Call all ${tierLabel[callStage]} (${inStage(callStage).filter(x=>x.customer.phone).length})`:"Call leads"} open={Boolean(callStage)} onClose={()=>setCallStage(null)}>
      <div className="space-y-4">
        <p className="text-sm text-slate-500">They are called one after another; each call starts when the previous one ends. Follow progress on Bulk Calling.</p>
        <label><span className="label">Campaign</span>
          <select className="field" value={campaignId} onChange={e=>setCampaignId(e.target.value)}>
            <option value="">Select campaign</option>
            {(campaigns.data||[]).map(c=><option key={c.id} value={c.id}>{c.campaign_name}</option>)}
          </select>
        </label>
        <button type="button" className="accent-btn" onClick={callAll} disabled={runUpload.isPending}><Phone size={16}/>Start calls</button>
      </div>
    </Modal>
  </>
}

export function Analytics(){const q=useDashboardSummary();const report=useAnalyticsReport();if(q.isLoading||report.isLoading)return <Loading/>;if(q.isError||report.isError)return <ErrorState message="Analytics data could not be loaded."/>;const d=q.data!;return <><Header title="Analytics & Reports" description="Owner view of campaign conversion, call completion and estimated provider spend."/><section className="metric-grid"><Metric label="Conversion" value={`${d.conversion_rate}%`} icon={BarChart3}/><Metric label="Answer rate" value={`${d.answer_rate}%`} icon={Phone}/><Metric label="Qualified" value={d.qualified_leads} icon={Users}/><Metric label="Estimated spend" value={`₹${d.total_estimated_inr.toFixed(2)}`} icon={CreditCard}/></section><section className="panel"><h2>Campaign ROI</h2><Table headers={["Campaign","Calls","Completed","Qualified","Conversion","Estimated cost","Cost / qualified"]} rows={(report.data?.campaigns||[]).map(x=>[x.campaign_name,x.calls,x.completed,x.qualified,`${x.conversion_rate}%`,`₹${Number(x.total_estimated_inr).toFixed(2)}`,`₹${Number(x.cost_per_qualified_inr).toFixed(2)}`])}/></section><section className="panel"><h2>Customer usage</h2><Table headers={["Customer","Language","Calls","Lead","Minutes","Estimated cost"]} rows={(report.data?.customers||[]).map(x=>[x.name,x.language||'—',x.calls,x.latest_qualification||'—',(Number(x.seconds)/60).toFixed(1),`₹${Number(x.total_estimated_inr).toFixed(2)}`])}/></section></>}

export function KnowledgeCollections(){const status=useKBStatus();const [collection,setCollection]=useState("");const selected=collection||status.data?.collections?.[0]||"";const docs=useKBDocuments(selected);if(status.isLoading)return <Loading/>;return <><Header title="Knowledge Base" description="Real collections and documents from the configured RAG service."/><section className="two-col kb-layout"><article className="panel"><h2>Collections</h2>{status.data?.collections?.map(x=><button className={`collection ${selected===x?'active':''}`} onClick={()=>setCollection(x)} key={x}><BookOpen/>{x}</button>)}{!status.data?.collections?.length&&<Empty text="No knowledge collections exist."/>}</article><article className="panel"><h2>{selected||"Documents"}</h2>{docs.isLoading?<Loading/>:docs.data?.length?<Table headers={["Document ID","Preview","Source"]} rows={docs.data.map(x=>[x.id,x.preview,x.metadata?.source||"—"])}/>:<Empty text="This collection has no documents."/>}</article></section></>}

export function BulkOperations(){const run=useRunSheet();const campaigns=useCampaigns();const [sheet,setSheet]=useState("");const [campaign,setCampaign]=useState("");async function submit(e:FormEvent){e.preventDefault();try{const r=await run.mutateAsync({sheet_url:sheet,campaign_id:Number(campaign)});toast.success(r.message)}catch(err){toast.error(getErrorMessage(err))}}return <><Header title="Bulk Calling" description="Uses the existing Google Sheets queue and real campaign API."/><form className="two-col" onSubmit={submit}><article className="panel form-grid"><label>Google Sheet URL<input value={sheet} onChange={e=>setSheet(e.target.value)} placeholder="https://docs.google.com/spreadsheets/..."/></label><label>Campaign<select value={campaign} onChange={e=>setCampaign(e.target.value)}><option value="">Select campaign</option>{campaigns.data?.map(x=><option value={x.id} key={x.id}>{x.campaign_name}</option>)}</select></label><button className="accent-btn" disabled={!sheet||!campaign||run.isPending}>{run.isPending?"Starting…":"Validate and start"}</button></article><article className="panel"><h2>Requirements</h2><p className="text-sm text-slate-500">The sheet must use the columns expected by the backend Google Sheets service. Only consented and active contacts should be included.</p></article></form></>}

export function PlaygroundLab(){
  const campaigns=useCampaigns();const customers=useCustomers();const [params]=useSearchParams();
  const [campaign,setCampaign]=useState(params.get("campaign")||"");const [customer,setCustomer]=useState("");
  const [message,setMessage]=useState("");const [history,setHistory]=useState<Array<{who:string;text:string;ms?:number}>>([]);const [sending,setSending]=useState(false);const [language,setLanguage]=useState<""|"english"|"tamil">("");
  const historyEndRef=useRef<HTMLDivElement>(null);
  useEffect(()=>{historyEndRef.current?.scrollIntoView({block:"end"})},[history]);
  async function send(e:FormEvent){e.preventDefault();const userMessage=message.trim();if(!campaign||!userMessage)return;setSending(true);const started=performance.now();try{const r=await sendChatMessage({campaignId:Number(campaign),customerId:customer?Number(customer):undefined,message:userMessage,language:language||undefined,history:history.map(x=>({role:x.who==="AI"?"assistant" as const:"user" as const,content:x.text}))});setHistory(h=>[...h,{who:"You",text:userMessage},{who:"AI",text:r.reply||r.error||"No response",ms:Math.round(performance.now()-started)}]);setMessage("")}catch(err){toast.error(getErrorMessage(err))}finally{setSending(false)}}
  return <><Header title="AI Playground" description="Sends real messages through the selected campaign’s chat endpoint."/><section className="two-col playground-lab"><article className="panel form-grid"><label>Campaign<select value={campaign} onChange={e=>setCampaign(e.target.value)}><option value="">Select campaign</option>{campaigns.data?.map(x=><option value={x.id} key={x.id}>{x.campaign_name}</option>)}</select></label><label>Language<select value={language} onChange={e=>{setLanguage(e.target.value as ""|"english"|"tamil");setHistory([])}}><option value="">Campaign default</option><option value="english">English</option><option value="tamil">Tamil</option></select></label><label>Customer (optional)<select value={customer} onChange={e=>setCustomer(e.target.value)}><option value="">No customer context</option>{customers.data?.map(x=><option value={x.id} key={x.id}>{x.name}</option>)}</select></label></article><article className="panel playground-conversation"><div className="flex items-center justify-between"><h2>Conversation</h2><button type="button" className="soft-btn" disabled={sending||!history.length} onClick={()=>setHistory([])}>Clear chat</button></div><div className="playground-conversation-history" aria-live="polite">{history.map((x,i)=><div className={`chat-line ${x.who==='AI'?'ai':''}`} key={i}><b>{x.who}</b><p>{x.text}</p>{x.ms!==undefined&&<small className="text-xs text-slate-500">{x.ms} ms</small>}</div>)}{!history.length&&<Empty text="Choose a campaign and send a message."/>}<div ref={historyEndRef}/></div><form className="search-field playground-lab-composer" onSubmit={send}><input value={message} onChange={e=>setMessage(e.target.value)} placeholder="Ask a real campaign question…" aria-label="Campaign question"/><button className="accent-btn playground-lab-send" disabled={sending}>{sending?"…":"Send"}</button></form></article></section></>}

const systemTypes:{[k:string]:{path:string;title:string;desc:string;icon:any}}={integrations:{path:"integrations",title:"Integrations",desc:"Configuration state read from server environment variables.",icon:Link2},team:{path:"team",title:"Team & Roles",desc:"Users stored in the app_users table.",icon:Users},audit:{path:"audit-logs",title:"Audit Logs",desc:"Security events stored in audit_logs.",icon:ShieldCheck},security:{path:"security",title:"Security Center",desc:"Runtime security configuration without exposing secrets.",icon:LockKeyhole}};
function TeamAdmin(){const q=useSystemData("team");const [open,setOpen]=useState(false);const [form,setForm]=useState({full_name:"",email:"",password:"",role_code:"agent" as "admin"|"agent"});const [busy,setBusy]=useState(false);async function submit(e:FormEvent){e.preventDefault();setBusy(true);try{await createAdmin(form);toast.success(form.role_code==="admin"?"Administrator created.":"Team member created.");setForm({full_name:"",email:"",password:"",role_code:"agent"});setOpen(false);await q.refetch()}catch(err){toast.error(getErrorMessage(err))}finally{setBusy(false)}}return <><Header title="Team & Roles" description="Team accounts stored in app_users." action="Add team member" onAction={()=>setOpen(true)}/>{q.isLoading?<Loading/>:q.data?.length?<section className="admin-grid">{q.data.map((x:any)=><article className="panel integration-card" key={x.id}><span><Users size={22}/></span><div><h2>{x.full_name}</h2><p>{x.email} · {x.role_code} · {x.is_active?"Active":"Disabled"}</p></div></article>)}</section>:<div className="panel"><Empty text="No team members exist yet."/></div>}{open&&<div className="modal-backdrop" onClick={()=>setOpen(false)}><form className="modal form-grid" onClick={e=>e.stopPropagation()} onSubmit={submit}><h2>Add team member</h2><p className="text-sm text-slate-500">Agents get day-to-day access to customers, campaigns, calls, and leads. Administrators also get billing, integrations, and security settings.</p><label>Full name<input required minLength={2} value={form.full_name} onChange={e=>setForm({...form,full_name:e.target.value})}/></label><label>Email<input required type="email" value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></label><label>Temporary password<input required type="password" minLength={10} value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/></label><label>Role<select value={form.role_code} onChange={e=>setForm({...form,role_code:e.target.value as "admin"|"agent"})}><option value="agent">Agent</option><option value="admin">Administrator</option></select></label><div className="button-row"><button type="button" className="soft-btn" onClick={()=>setOpen(false)}>Cancel</button><button className="accent-btn" disabled={busy}>{busy?"Creating…":"Create"}</button></div></form></div>}</>}
export function AdminPage({type}:{type:string}){if(type==="billing")return <Billing/>;if(type==="team")return <TeamAdmin/>;const cfg=systemTypes[type];const q=useSystemData(cfg.path);if(q.isLoading)return <Loading/>;return <><Header title={cfg.title} description={cfg.desc}/>{q.isError?<ErrorState message={getErrorMessage(q.error)}/>:q.data?.length?<section className="admin-grid">{q.data.map((x:any,i:number)=><article className="panel integration-card" key={x.id||x.name||i}><span><cfg.icon size={22}/></span><div><h2>{x.name||x.full_name||x.action}</h2><p>{x.status||x.email||x.result}</p></div></article>)}</section>:<div className="panel"><Empty text={`No ${cfg.title.toLowerCase()} records exist yet.`}/></div>}</>}
function Billing(){const q=useUsageSummary();if(q.isLoading)return <Loading/>;if(q.isError||!q.data)return <ErrorState message="Usage data could not be loaded."/>;const d=q.data;return <><Header title="Usage & Billing" description="Cache-aware OpenAI estimates and recorded Plivo costs. Provider invoices remain authoritative."/><PlanSubscriptionPanel/><section className="metric-grid"><Metric label="Calls" value={d.calls} icon={Phone}/><Metric label="Minutes" value={(Number(d.seconds)/60).toFixed(1)} icon={Phone}/><Metric label="OpenAI tokens" value={Number(d.tokens).toLocaleString()} icon={Activity}/><Metric label="Estimated OpenAI" value={`$${Number(d.openai_estimated_usd).toFixed(4)}`} icon={CreditCard}/><Metric label="Voice characters (ElevenLabs)" value={Number(d.voice_characters||0).toLocaleString()} icon={Activity}/><Metric label="Estimated voice" value={`₹${Number(d.voice_estimated_inr||0).toFixed(2)}`} icon={CreditCard}/><Metric label="Estimated total" value={`₹${Number(d.total_estimated_inr).toFixed(2)}`} icon={CreditCard}/></section><section className="panel"><h2>Usage by customer</h2><Table headers={["Customer","Calls","Minutes","OpenAI tokens","OpenAI estimate (USD)","Voice estimate (INR)","Plivo recorded (INR)","Estimated total (INR)"]} rows={d.customers.map(x=>[x.name,x.calls,(Number(x.seconds)/60).toFixed(1),Number(x.tokens).toLocaleString(),`$${Number(x.openai_estimated_usd).toFixed(4)}`,`₹${Number(x.voice_estimated_inr||0).toFixed(2)}`,`₹${Number(x.plivo_recorded_inr).toFixed(2)}`,`₹${Number(x.total_estimated_inr).toFixed(2)}`])}/><p className="text-sm text-slate-500">OpenAI estimates apply cached-token rates and ₹{d.openai_usd_to_inr}/USD. Plivo presentation uses its separate account rate ₹{d.plivo_usd_to_inr}/USD. Voice is estimated from characters spoken at the voice provider's list rate. Historical calls without captured usage remain zero; provider invoices are authoritative.</p></section>{(d.shared_services||[]).length>0&&<section className="panel"><h2>Other AI services this month</h2><Table headers={["Provider","Service","Requests","Quantity"]} rows={d.shared_services.map(x=>[x.provider,x.service.replace(/_/g," "),x.requests,Number(x.quantity).toLocaleString()])}/></section>}</>}

export function SettingsCenter(){return <><Header title="Settings" description="Runtime configuration is controlled through .env and backend settings."/><section className="two-col settings-layout"><article className="panel"><h2>Organization</h2><TenantNameForm/></article><article className="panel"><h2>CRM connection</h2><CrmConnectionForm/></article><article className="panel"><h2>Lead webhook</h2><WebhookForm/></article><article className="panel"><h2>Theme</h2><p className="text-sm text-slate-500">Use the sun/moon button in the top bar. The selected complete-site theme is saved in this browser.</p></article><AssistantAccessCard/></section></>}
