import {
  ArrowDownLeft, ArrowLeftRight, ArrowUpRight, BookOpen, Circle, Edit3, FileText, Globe, Headphones, LayoutGrid, List,
  Megaphone, MessageSquareText, Phone, PhoneCall, Pencil, Play, Plus, Rocket, Search, Trash2, Users,
} from "lucide-react";
import { useMemo, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useCampaigns, useDeleteCampaign } from "../api/campaigns";
import { useCallLogs } from "../api/calls";
import { getErrorMessage } from "../api/client";
import { Skeleton } from "../components/ui/Skeleton";
import { Empty, Kpi, KpiRow, MoreMenu, PageHeader, isAnswered, isQualified, languageLabel } from "../components/ux/Ux";
import type { Campaign, CallDirection } from "../types";
import "./Campaigns.css";

type Stats = { calls: number; answered: number; leads: number; language: string | null };
type Tab = "all" | "called" | "fresh";

const DIRECTION: Record<CallDirection, { label: string; icon: typeof ArrowUpRight; tone: string }> = {
  outbound: { label: "Outbound", icon: ArrowUpRight, tone: "tone-violet" },
  inbound: { label: "Inbound", icon: ArrowDownLeft, tone: "tone-green" },
  both: { label: "In + Out", icon: ArrowLeftRight, tone: "tone-blue" },
};
const ICON_TONES = ["tone-violet", "tone-blue", "tone-teal", "tone-amber", "tone-rose", "tone-green"];
const fmt = (n: number) => n.toLocaleString("en-IN");

export function Campaigns() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const campaigns = useCampaigns();
  const calls = useCallLogs(false);
  const deleteCampaign = useDeleteCampaign();
  const [tab, setTab] = useState<Tab>("all");
  const [search, setSearch] = useState(params.get("search") || "");
  const [direction, setDirection] = useState<"all" | CallDirection>("all");
  const [view, setView] = useState<"grid" | "list">("grid");
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const stats = useMemo(() => {
    const map = new Map<number, { calls: number; answered: number; leads: number; languages: Array<string | null | undefined> }>();
    (calls.data || []).forEach((log) => {
      if (!log.campaign_id) return;
      const s = map.get(log.campaign_id) || { calls: 0, answered: 0, leads: 0, languages: [] };
      s.calls += 1;
      if (isAnswered(log)) s.answered += 1;
      if (isQualified(log)) s.leads += 1;
      s.languages.push(log.language);
      map.set(log.campaign_id, s);
    });
    return map;
  }, [calls.data]);
  const statsFor = (id: number): Stats => {
    const s = stats.get(id);
    return { calls: s?.calls ?? 0, answered: s?.answered ?? 0, leads: s?.leads ?? 0, language: languageLabel(s?.languages || []) };
  };

  async function remove(campaign: Campaign) {
    if (!confirm(`Delete ${campaign.campaign_name}?`)) return;
    try {
      await deleteCampaign.mutateAsync(campaign.id);
      toast.success("Campaign deleted.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  if (campaigns.isLoading) return <Skeleton className="h-[70vh]" />;

  const all = campaigns.data || [];
  const withCalls = all.filter((c) => statsFor(c.id).calls > 0);
  const counts = { all: all.length, called: withCalls.length, fresh: all.length - withCalls.length };
  const term = search.trim().toLowerCase();
  const shown = all
    .filter((c) => tab === "all" || (tab === "called" ? statsFor(c.id).calls > 0 : statsFor(c.id).calls === 0))
    .filter((c) => direction === "all" || (c.call_direction || "outbound") === direction)
    .filter((c) => !term || `${c.campaign_name} ${c.objective}`.toLowerCase().includes(term));
  const selected = all.find((c) => c.id === selectedId) || shown[0] || all[0] || null;
  const totals = all.reduce((t, c) => { const s = statsFor(c.id); return { calls: t.calls + s.calls, answered: t.answered + s.answered, leads: t.leads + s.leads }; }, { calls: 0, answered: 0, leads: 0 });
  const statCell = (n: number, has: boolean) => (has ? fmt(n) : "—");

  const menu = (c: Campaign) => [
    { label: "Test in Playground", icon: MessageSquareText, onClick: () => navigate(`/playground?campaign=${c.id}`) },
    { label: "Edit campaign", icon: Edit3, onClick: () => navigate(`/campaigns/${c.id}/edit`) },
    { label: "Delete", icon: Trash2, onClick: () => remove(c), danger: true },
  ];

  return (
    <div className="camp">
      <PageHeader
        title="Campaigns"
        subtitle="Create voice campaigns. Refine your prompts. Turn conversations into opportunities."
        actions={<button type="button" className="ux-btn ux-btn-primary" onClick={() => navigate("/campaigns/new")}><Plus size={18} />New campaign</button>}
      />

      <div className="camp-layout">
        <div className="camp-main">
          <KpiRow cols={4}>
            <Kpi icon={Megaphone} tone="violet" label="Total campaigns" value={fmt(all.length)} />
            <Kpi icon={Play} tone="green" label="With calls" value={fmt(counts.called)} />
            <Kpi icon={PhoneCall} tone="blue" label="Total calls" value={calls.isError ? "—" : fmt(totals.calls)} />
            <Kpi icon={Users} tone="amber" label="Qualified leads" value={calls.isError ? "—" : fmt(totals.leads)} />
          </KpiRow>

          <section className="ux-card camp-board">
            <div className="ux-toolbar camp-toolbar">
              <div className="ux-tabs" role="tablist" aria-label="Filter campaigns">
                {([["all", "All"], ["called", "With calls"], ["fresh", "No calls yet"]] as Array<[Tab, string]>).map(([key, label]) => (
                  <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}>{label}<span>{counts[key]}</span></button>
                ))}
              </div>
              <label className="ux-search"><Search size={18} /><input placeholder="Search campaigns…" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search campaigns" /></label>
              <select className="ux-select" value={direction} onChange={(e) => setDirection(e.target.value as typeof direction)} aria-label="Call direction">
                <option value="all">Direction</option>
                <option value="outbound">Outbound</option>
                <option value="inbound">Inbound</option>
                <option value="both">In + Out</option>
              </select>
              <div className="camp-view" role="group" aria-label="Layout">
                <button type="button" className={view === "grid" ? "active" : ""} aria-pressed={view === "grid"} aria-label="Card view" onClick={() => setView("grid")}><LayoutGrid size={18} /></button>
                <button type="button" className={view === "list" ? "active" : ""} aria-pressed={view === "list"} aria-label="List view" onClick={() => setView("list")}><List size={18} /></button>
              </div>
            </div>

            {!shown.length ? (
              <Empty icon={Megaphone} title={all.length ? "No campaigns match these filters" : "No campaigns yet"} text={all.length ? "Try a different tab or search." : "Create a campaign to give your AI agent its script."} />
            ) : view === "grid" ? (
              <div className="camp-grid">
                {shown.map((c, i) => {
                  const s = statsFor(c.id);
                  const dir = DIRECTION[c.call_direction || "outbound"];
                  const has = s.calls > 0;
                  return (
                    <article key={c.id} className={`camp-card ${selected?.id === c.id ? "selected" : ""}`} onClick={() => setSelectedId(c.id)}>
                      <div className="camp-card-top">
                        <span className={`camp-icon ${ICON_TONES[i % ICON_TONES.length]}`}><Megaphone size={20} /></span>
                        <span className={`ux-pill ${dir.tone}`}><dir.icon size={14} />{dir.label}</span>
                        {!has && <span className="ux-pill plain dot muted-dot">No calls yet</span>}
                        <span className="camp-card-menu" onClick={(e) => e.stopPropagation()}><MoreMenu label={`More actions for ${c.campaign_name}`} items={menu(c)} /></span>
                      </div>
                      <h3>{c.campaign_name}</h3>
                      <p>{c.objective}</p>
                      {s.language && <span className="ux-pill plain camp-lang"><Globe size={14} />{s.language}</span>}
                      <div className="camp-stats">
                        <div><small>Calls</small><b>{statCell(s.calls, has)}</b></div>
                        <div><small>Answered</small><b className="t-green">{statCell(s.answered, has)}</b></div>
                        <div><small>Leads</small><b className="t-green">{statCell(s.leads, has)}</b></div>
                      </div>
                      <div className="camp-card-foot" onClick={(e) => e.stopPropagation()}>
                        <button type="button" className="ux-link camp-view-prompt" onClick={() => setSelectedId(c.id)}><FileText size={16} />View prompt</button>
                        <button type="button" className={`ux-btn small ${has ? "ux-btn-primary" : "ux-btn-soft"}`} onClick={() => navigate(`/campaigns/${c.id}/edit`)}>
                          {has ? "Manage campaign" : <><Play size={14} />Continue setup</>}
                        </button>
                      </div>
                    </article>
                  );
                })}
              </div>
            ) : (
              <div className="ux-table-wrap">
                <table className="ux-table">
                  <thead><tr><th>Campaign</th><th>Direction</th><th>Language</th><th className="num">Calls</th><th className="num">Answered</th><th className="num">Leads</th><th className="center">Actions</th></tr></thead>
                  <tbody>
                    {shown.map((c) => {
                      const s = statsFor(c.id);
                      const dir = DIRECTION[c.call_direction || "outbound"];
                      return (
                        <tr key={c.id} className={selected?.id === c.id ? "selected" : ""} onClick={() => setSelectedId(c.id)} style={{ cursor: "pointer" }}>
                          <td><b>{c.campaign_name}</b></td>
                          <td><span className={`ux-pill ${dir.tone}`}><dir.icon size={14} />{dir.label}</span></td>
                          <td>{s.language || <span className="ux-muted">—</span>}</td>
                          <td className="num">{statCell(s.calls, s.calls > 0)}</td>
                          <td className="num">{statCell(s.answered, s.calls > 0)}</td>
                          <td className="num">{statCell(s.leads, s.calls > 0)}</td>
                          <td className="center" onClick={(e) => e.stopPropagation()}><MoreMenu label={`More actions for ${c.campaign_name}`} items={menu(c)} /></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {all.length > 0 && !calls.isError && (
            <section className="ux-card camp-totals">
              <Megaphone size={22} />
              <b>Campaign totals:</b>
              <span><em>{fmt(totals.calls)}</em> calls</span>·
              <span><em>{fmt(totals.answered)}</em> answered</span>·
              <span><em>{fmt(totals.leads)}</em> qualified leads</span>
            </section>
          )}
        </div>

        <aside className="camp-side">
          <section className="ux-card">
            <div className="ux-card-head"><h2>Campaign details</h2></div>
            {selected ? <CampaignDetails campaign={selected} stats={statsFor(selected.id)} onEdit={() => navigate(`/campaigns/${selected.id}/edit`)} onTest={() => navigate(`/playground?campaign=${selected.id}`)} /> : <Empty icon={Megaphone} title="No campaign selected" />}
          </section>

          <section className="ux-card camp-launch">
            <div className="ux-card-head"><h2><Rocket size={22} />Before you launch</h2></div>
            <ul>
              <li><Circle size={18} />Review your prompt</li>
              <li><Circle size={18} />Test both languages in the Playground</li>
              <li><Circle size={18} />Confirm your audience and calling number</li>
            </ul>
          </section>
        </aside>
      </div>
    </div>
  );
}

function CampaignDetails({ campaign, stats, onEdit, onTest }: { campaign: Campaign; stats: Stats; onEdit: () => void; onTest: () => void }) {
  const dir = DIRECTION[campaign.call_direction || "outbound"];
  return (
    <>
      <div className="camp-detail-head">
        <span className="camp-icon tone-violet"><Megaphone size={20} /></span>
        <b>{campaign.campaign_name}</b>
        <span className={`ux-pill ${dir.tone}`}><dir.icon size={14} />{dir.label}</span>
      </div>
      <dl className="camp-detail">
        <div><dt><Headphones size={17} />Calls</dt><dd>{stats.calls ? `${fmt(stats.calls)} · ${fmt(stats.answered)} answered` : "No calls yet"}</dd></div>
        <div><dt><Globe size={17} />Language</dt><dd>{stats.language || "—"}</dd></div>
        <div><dt><Phone size={17} />Number</dt><dd>{campaign.phone_number || "Default calling number"}</dd></div>
        <div><dt><BookOpen size={17} />Prompt length</dt><dd>{fmt(campaign.ai_prompt.length)} characters</dd></div>
      </dl>
      <h3 className="camp-preview-title">Objective</h3>
      <p className="camp-objective">{campaign.objective}</p>
      <h3 className="camp-preview-title">Prompt preview</h3>
      <pre className="camp-prompt">{campaign.ai_prompt}</pre>
      <div className="camp-detail-actions">
        <button type="button" className="ux-btn ux-btn-primary" onClick={onEdit}><Pencil size={16} />Edit prompt</button>
        <button type="button" className="ux-btn" onClick={onTest}><MessageSquareText size={16} />Test in Playground</button>
      </div>
    </>
  );
}
