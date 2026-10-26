import { TOUR_EVENT } from "../components/tour/tourState";
import { ArrowLeft, ArrowRight, BookOpen, ChevronRight, HelpCircle, LifeBuoy, Search, ShieldCheck, Users } from "lucide-react";
import { useEffect } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { HELP_CATEGORIES, HELP_FAQS } from "../content/voiceHelp";
import { isAgent } from "../utils/role";
import "./VoiceHelp.css";

export function HelpCenter() {
 const [params,setParams]=useSearchParams();
 const query=params.get("q") || "";
 const category=HELP_CATEGORIES.find(c=>c.id===params.get("section"));
 const article=category?.articles.find(a=>a.id===params.get("article"));
 const term=query.trim().toLowerCase();
 const results=term ? HELP_CATEGORIES.flatMap(c=>c.articles.map(a=>({category:c,article:a}))).filter(({category:c,article:a})=>[c.title,a.title,a.summary,a.note,...a.steps].join(" ").toLowerCase().includes(term)) : [];
 useEffect(()=>{window.scrollTo({top:0});},[params.get("section"),params.get("article")]);
 function search(value:string){const next=new URLSearchParams(params);if(value)next.set("q",value);else next.delete("q");setParams(next,{replace:true});}
 return <div className="voice-help">
  <header className="vh-hero"><span className="vh-eyebrow">DigiDARA Voice AI documentation</span><h1>{article ? article.title : category ? category.title : "How can we help?"}</h1><p>{article?.summary || category?.summary || "Find clear instructions for setup, conversations, calling campaigns and your workspace."}</p>
   <button className="vh-tour-start" type="button" onClick={()=>window.dispatchEvent(new Event(TOUR_EVENT))}>Start guided tour</button>
   <label className="vh-search"><Search size={21}/><input aria-label="Search Voice AI help" value={query} onChange={e=>search(e.target.value)} placeholder="Search calls, campaigns, billing, numbers..."/>{query && <button onClick={()=>search("")} type="button">Clear</button>}</label>
  </header>
  {(term || category) && <Link className="vh-back" to="/help-center"><ArrowLeft size={17}/>All guides</Link>}
  {term ? <section aria-label="Help search results"><h2>Search results</h2><p role="status">{results.length} articles found for: {query.trim()}</p><div className="vh-list">{results.map(({category:c,article:a})=><Link to={`/help-center?section=${c.id}&article=${a.id}`} key={a.id}><BookOpen size={23}/><span><small>{c.title}</small><strong>{a.title}</strong><p>{a.summary}</p></span><ChevronRight size={19}/></Link>)}</div>{!results.length && <div className="vh-empty"><HelpCircle size={32}/><h3>No articles found</h3><p>Try a shorter term such as calls, billing, CRM or knowledge.</p><button type="button" onClick={()=>search("")}>Clear search</button></div>}</section>
   : article && category ? <div className="vh-document-layout"><article className="vh-document"><section id="guide-overview"><h2>Before you begin</h2><p>{article.summary}</p></section><section id="guide-steps"><h2>Step by step</h2><ol>{article.steps.map(step=><li key={step}>{step}</li>)}</ol></section>{article.note && <section className="vh-note" id="guide-note"><h2>Keep in mind</h2><p>{article.note}</p></section>}{article.action && (!article.action.admin || !isAgent()) && <Link className="vh-action" to={article.action.to}>{article.action.label}<ArrowRight size={17}/></Link>}<Link className="vh-back" to={`/help-center?section=${category.id}`}><ArrowLeft size={17}/>All {category.title.toLowerCase()} articles</Link></article><aside className="vh-outline"><strong>In this guide</strong><a href="#guide-overview">Before you begin</a><a href="#guide-steps">Step by step</a>{article.note && <a href="#guide-note">Keep in mind</a>}<Link to="/contact-support">Contact Support</Link></aside></div>
   : category ? <section className="vh-list" aria-label={`${category.title} articles`}>{category.articles.map(a=><Link key={a.id} to={`/help-center?section=${category.id}&article=${a.id}`}><BookOpen size={23}/><span><strong>{a.title}</strong><p>{a.summary}</p></span><ChevronRight size={19}/></Link>)}</section>
   : <><section className="vh-roles" aria-label="Help by role"><div><ShieldCheck size={24}/><span><strong>Administrators</strong>Set up your workspace, team, numbers, integrations and billing.</span></div><div><Users size={24}/><span><strong>Team members</strong>Manage customers, test conversations and review call outcomes.</span></div><div><LifeBuoy size={24}/><span><strong>Something not working?</strong>Follow troubleshooting steps or contact support.</span></div></section><section className="vh-categories" aria-label="Help categories">{HELP_CATEGORIES.map((c,index)=><Link key={c.id} to={`/help-center?section=${c.id}`}><span className="vh-category-icon"><BookOpen size={26}/></span><small>GUIDE {String(index+1).padStart(2,"0")}</small><h2>{c.title}</h2><p>{c.summary}</p><span className="vh-category-count">{c.articles.length} articles<ArrowRight size={18}/></span></Link>)}</section><section className="vh-faq"><h2>Frequently asked questions</h2>{HELP_FAQS.map(([q,a])=><details key={q}><summary>{q}</summary><p>{a}</p></details>)}</section></>}
  <section className="vh-contact"><div><LifeBuoy size={28}/><span><strong>Still need help?</strong>Tell the DigiDARA team what you tried and what happened.</span></div><Link className="vh-action" to="/contact-support">Contact Support<ArrowRight size={17}/></Link></section>
 </div>;
}
