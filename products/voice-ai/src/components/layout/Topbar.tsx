import { Menu, Moon, Search, Sun } from "lucide-react";
import { NotificationBell } from "./NotificationBell";
import { useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const navigate = useNavigate();
  const [dark,setDark]=useState(()=>localStorage.getItem("digidara-theme")==="dark");
  const [search,setSearch]=useState("");
  useEffect(()=>{document.documentElement.dataset.theme=dark?"dark":"light";localStorage.setItem("digidara-theme",dark?"dark":"light")},[dark]);
  useEffect(()=>{const sync=(e:Event)=>setDark((e as CustomEvent<string>).detail==="dark");window.addEventListener("digidara-theme-change",sync);return()=>window.removeEventListener("digidara-theme-change",sync)},[]);

  function runSearch(event: React.FormEvent) {
    event.preventDefault();
    const q=search.trim();
    if(!q) return;
    if(/call|sid|phone/i.test(q)) navigate(`/calls?search=${encodeURIComponent(q)}`);
    else if(/campaign/i.test(q)) navigate(`/campaigns?search=${encodeURIComponent(q)}`);
    else navigate(`/customers?search=${encodeURIComponent(q)}`);
  }

  return (
    <header className="topbar">
      <button className="icon-btn md:hidden" onClick={onMenu} aria-label="Open menu">
        <Menu size={19} />
      </button>
      <form className="top-search" onSubmit={runSearch}><Search size={17}/><input aria-label="Global search" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search customers, calls, campaigns, leads..."/></form>
      <div className="top-actions"><span className="lang-switch" title="Your AI agent calls in English and Tamil"><span>English</span><span>Tamil</span></span><span className="top-divider" aria-hidden="true"/><button className="icon-btn" onClick={()=>setDark(v=>!v)} aria-label="Toggle complete light or dark theme">{dark?<Sun size={18}/>:<Moon size={18}/>}</button><NotificationBell/></div>
    </header>
  );
}
