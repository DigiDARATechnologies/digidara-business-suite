import { useState } from "react";
import { BookOpen, Copy, Mail } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import "./VoiceHelp.css";
const SUPPORT_EMAIL="support@digidaraaiagents.com";
export function VoiceSupport() {
 const [params]=useSearchParams();
 const bug=params.get("topic")==="bug";
 let account:{full_name?:string;email?:string;workspace_slug?:string}={};
 try{account=JSON.parse(localStorage.getItem("digidara-user") || "{}");}catch{/* Safe empty defaults. */}
 const [name,setName]=useState(account.full_name || "");
 const [email,setEmail]=useState(account.email || "");
 const [topic,setTopic]=useState("General question");
 const [message,setMessage]=useState("");
 const [copied,setCopied]=useState(false);
 const [copyError,setCopyError]=useState(false);
 const title=bug ? "Report a Bug" : "Contact Support";
 const subject=`DigiDARA Voice AI ${bug ? "bug report" : "support"}: ${bug ? message.trim().slice(0,100) || "Issue report" : topic}`;
 const body=[`Name: ${name}`,`Email: ${email}`,`Workspace: ${account.workspace_slug || "Not provided"}`,`Topic: ${bug ? "Report a bug" : topic}`,"",message.trim(),...(bug ? ["","Technical details",`Page: ${window.location.origin}${window.location.pathname}`,`Screen: ${window.innerWidth} x ${window.innerHeight}`,`Theme: ${document.documentElement.dataset.theme || "light"}`,`Browser: ${navigator.userAgent}`] : [])].join("\n");
 const complete=`To: ${SUPPORT_EMAIL}\nSubject: ${subject}\n\n${body}`;
 const gmail=`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(SUPPORT_EMAIL)}&su=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
 const outlook=`https://outlook.office.com/mail/deeplink/compose?to=${encodeURIComponent(SUPPORT_EMAIL)}&subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
 return <div className="voice-help vh-support"><Link className="vh-back" to="/help-center">Back to Help Center</Link><header className="vh-heading"><span className="vh-eyebrow">DigiDARA Voice AI customer care</span><h1>{title}</h1><p>{bug ? "Describe what happened so we can investigate." : "Tell us what you need help with."}</p></header><Link className="vh-support-help" to="/help-center"><BookOpen size={25}/><span><strong>Find an answer immediately</strong>Browse Voice AI setup and troubleshooting guides.</span></Link>
  <form className="vh-support-form" onSubmit={e=>e.preventDefault()}><div className="vh-form-row"><label>Your name<input value={name} onChange={e=>setName(e.target.value)} autoComplete="name"/></label><label>Your email<input type="email" value={email} onChange={e=>setEmail(e.target.value)} autoComplete="email"/></label></div>{!bug && <label>Help topic<select value={topic} onChange={e=>setTopic(e.target.value)}>{["General question","Account and login","Plans and billing","Calling and audio","Campaigns and bulk calling","Knowledge base","Numbers and integrations","Feature request"].map(t=><option key={t}>{t}</option>)}</select></label>}<label>{bug ? "What is not working?" : "Your message"}<textarea rows={6} maxLength={4000} value={message} onChange={e=>setMessage(e.target.value)} placeholder={bug ? "Include the call ID and time, steps to reproduce, expected result and what happened instead." : "Describe your question and what you have already tried."}/></label>
  <p className="vh-muted">{bug && "Your workspace, browser, screen size and theme are included below. "}Do not include passwords, payment card details, API keys or unnecessary customer information.</p><details className="vh-preview"><summary>Preview email</summary><pre>{complete}</pre></details>
  <div className="vh-actions"><a className="vh-action" href={gmail} target="_blank" rel="noopener noreferrer"><Mail size={17}/>Open Gmail</a><a className="vh-action secondary" href={outlook} target="_blank" rel="noopener noreferrer">Open Outlook</a><a className="vh-action secondary" href={`mailto:${SUPPORT_EMAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`}>Email app</a><button type="button" onClick={async()=>{try{await navigator.clipboard.writeText(complete);setCopied(true);setCopyError(false);}catch{setCopyError(true);}}}><Copy size={17}/>{copied ? "Copied" : "Copy email"}</button></div><p role="status">{copyError ? "Copy is unavailable. Select the text in Preview email and copy it manually." : "This prepares an email. Review it and press Send in your email app."}</p></form>
  <p>Support email: <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a></p>
 </div>;
}

export function VoiceReleaseNotes(){
 return <div className="voice-help"><Link className="vh-back" to="/help-center">Back to Help Center</Link><header className="vh-heading"><span className="vh-eyebrow">DigiDARA Voice AI product updates</span><h1>Release Notes</h1><p>Recent changes available in Voice AI.</p></header><article className="vh-document"><h2>26 October 2026 - Monthly auto-renewal</h2><ul><li>Plan Subscribe buttons now open monthly Razorpay authorisation directly.</li><li>Dedicated-number purchases also use monthly renewal. Minute packs remain one-time purchases.</li><li>Continue authorisation and cancel auto-renewal remain available in Billing.</li></ul><h2>26 October 2026 - Help and support</h2><ul><li>New workspace guided tour with highlighted areas, progress, Skip and a Help-menu restart.</li><li>Account Help menu with searchable Voice AI guides.</li><li>Contact Support and Report a Bug email preparation.</li><li>Access to Voice AI terms and privacy information.</li></ul><h2>24 October 2026 - Billing</h2><ul><li>One Subscribe action opens Razorpay with Subscription and One-Time choices.</li><li>Workspace references and duplicate-payment checks protect payment activation.</li><li>Existing pending subscriptions can continue authorisation; cancellation controls remain available.</li><li>Checkout popup is centered and fits desktop and mobile screens.</li></ul><h3>Current billing limits</h3><p>Only one recurring plan can be open per workspace. Prepaid workspaces can schedule the same plan after their paid period ends. The number checkout adds a new slot. Contact support for prepaid renewal scheduling or existing-number renewal. Payment authorisation alone does not grant access.</p><Link className="vh-action" to="/help-center?section=billing">Read billing guides</Link></article></div>;
}
