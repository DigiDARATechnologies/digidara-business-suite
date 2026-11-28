import {
  ArrowDownLeft, ArrowLeftRight, ArrowUpRight, BookOpen, Edit3, FileText, Globe, Headphones, LayoutGrid, List,
  Megaphone, MessageSquareText, Phone, PhoneCall, Pencil, Play, Plus, Search, Trash2, Users,
} from "lucide-react";
import { useMemo, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useCampaigns, useDeleteCampaign } from "../api/campaigns";
import { useCallLogs } from "../api/calls";
import { getErrorMessage } from "../api/client";
import { Modal } from "../components/ui/Modal";
import { Skeleton } from "../components/ui/Skeleton";
import { Empty, Kpi, KpiRow, MoreMenu, PageHeader, isAnswered, isQualified, languageLabel } from "../components/ux/Ux";
import type { Campaign, CallDirection } from "../types";
import "./Campaigns.css";

type Stats = { calls: number; answered: number; leads: number; language: string | null };
type Tab = "all" | "called" | "fresh";
type Sort = "newest" | "calls" | "leads" | "answer" | "name";

const DIRECTION: Record<CallDirection, { label: string; icon: typeof ArrowUpRight; tone: string }> = {
  outbound: { label: "Outbound", icon: ArrowUpRight, tone: "tone-violet" },
  inbound: { label: "Inbound", icon: ArrowDownLeft, tone: "tone-green" },
  both: { label: "In + Out", icon: ArrowLeftRight, tone: "tone-blue" },
};
const fmt = (n: number) => n.toLocaleString("en-IN");
const pct = (part: number, whole: number) => (whole ? Math.round((part * 100) / whole) : 0);

export function Campaigns() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const campaigns = useCampaigns();
  const calls = useCallLogs(false);
  const deleteCampaign = useDeleteCampaign();
  const [tab, setTab] = useState<Tab>("all");
  const [search, setSearch] = useState(params.get("search") || "");
  const [direction, setDirection] = useState<"all" | CallDirection>("all");
  const [sort, setSort] = useState<Sort>("newest");
  // Table is the default; the choice is remembered on this device.
  const [view, setViewState] = useState<"grid" | "list">(() => (localStorage.getItem("camp-view") === "grid" ? "grid" : "list"));
  const setView = (v: "grid" | "list") => { setViewState(v); localStorage.setItem("camp-view", v); };
  // The campaign whose prompt is open in the dialog.
  const [promptId, setPromptId] = useState<number | null>(null);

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
  const sorters: Record<Sort, (a: Campaign, b: Campaign) => number> = {
    newest: (a, b) => b.id - a.id,
    calls: (a, b) => statsFor(b.id).calls - statsFor(a.id).calls,
    leads: (a, b) => statsFor(b.id).leads - statsFor(a.id).leads,
    answer: (a, b) => {
      const x = statsFor(a.id);
      const y = statsFor(b.id);
      return pct(y.answered, y.calls) - pct(x.answered, x.calls);
    },
    name: (a, b) => a.campaign_name.localeCompare(b.campaign_name),
  };
  const shown = all
    .filter((c) => tab === "all" || (tab === "called" ? statsFor(c.id).calls > 0 : statsFor(c.id).calls === 0))
    .filter((c) => direction === "all" || (c.call_direction || "outbound") === direction)
    .filter((c) => !term || `${c.campaign_name} ${c.objective}`.toLowerCase().includes(term))
    .sort(sorters[sort]);
  const promptCampaign = all.find((c) => c.id === promptId) || null;
  const totals = all.reduce((t, c) => { const s = statsFor(c.id); return { calls: t.calls + s.calls, answered: t.answered + s.answered, leads: t.leads + s.leads }; }, { calls: 0, answered: 0, leads: 0 });
  const statCell = (n: number, has: boolean) => (has ? fmt(n) : "—");
  const filtersOn = tab !== "all" || direction !== "all" || Boolean(term);

  const menu = (c: Campaign) => [
    { label: "View prompt", icon: FileText, onClick: () => setPromptId(c.id) },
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

      <div className="camp-main">
        <KpiRow cols={4}>
          <Kpi icon={Megaphone} tone="violet" label="Total campaigns" value={fmt(all.length)}
            sub={counts.fresh ? `${fmt(counts.fresh)} not started yet` : all.length ? "All campaigns have calls" : undefined} />
          <Kpi icon={Play} tone="green" label="With calls" value={fmt(counts.called)}
            sub={all.length ? `${pct(counts.called, all.length)}% of campaigns` : undefined} />
          <Kpi icon={PhoneCall} tone="blue" label="Total calls" value={calls.isError ? "—" : fmt(totals.calls)}
            sub={!calls.isError && totals.calls ? `${pct(totals.answered, totals.calls)}% answered` : undefined} />
          <Kpi icon={Users} tone="amber" label="Qualified leads" value={calls.isError ? "—" : fmt(totals.leads)}
            sub={!calls.isError && totals.answered ? `${pct(totals.leads, totals.answered)}% of answered calls` : undefined} />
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
              <option value="all">All directions</option>
              <option value="outbound">Outbound</option>
              <option value="inbound">Inbound</option>
              <option value="both">In + Out</option>
            </select>
            <select className="ux-select" value={sort} onChange={(e) => setSort(e.target.value as Sort)} aria-label="Sort campaigns">
              <option value="newest">Newest first</option>
              <option value="calls">Most calls</option>
              <option value="leads">Most leads</option>
              <option value="answer">Best answer rate</option>
              <option value="name">Name A–Z</option>
            </select>
            <div className="camp-view" role="group" aria-label="Layout">
              <button type="button" className={view === "grid" ? "active" : ""} aria-pressed={view === "grid"} aria-label="Card view" onClick={() => setView("grid")}><LayoutGrid size={18} /></button>
              <button type="button" className={view === "list" ? "active" : ""} aria-pressed={view === "list"} aria-label="List view" onClick={() => setView("list")}><List size={18} /></button>
            </div>
          </div>

          {filtersOn && shown.length > 0 && (
            <div className="camp-result-line">
              Showing <b>{shown.length}</b> of {all.length} campaigns
              <button type="button" className="ux-link" onClick={() => { setTab("all"); setDirection("all"); setSearch(""); }}>Clear filters</button>
            </div>
          )}

          {!shown.length ? (
            <Empty icon={Megaphone} title={all.length ? "No campaigns match these filters" : "No campaigns yet"} text={all.length ? "Try a different tab or search." : "Create a campaign to give your AI agent its script."} />
          ) : view === "grid" ? (
            <div className="camp-grid">
              {shown.map((c) => {
                const s = statsFor(c.id);
                const dir = DIRECTION[c.call_direction || "outbound"];
                const has = s.calls > 0;
                return (
                  <article key={c.id} className="camp-card">
                    <div className="camp-card-head">
                      <button type="button" className="camp-card-body" onClick={() => setPromptId(c.id)} title="Open campaign details">
                        <h3>{c.campaign_name}</h3>
                        <span className="camp-meta"><dir.icon size={13} />{dir.label}{s.language && <><i />{s.language}</>}</span>
                      </button>
                      <span className="camp-card-menu" onClick={(e) => e.stopPropagation()}><MoreMenu label={`More actions for ${c.campaign_name}`} items={menu(c)} /></span>
                    </div>

                    <p>{c.objective}</p>

                    <dl className="camp-kv">
                      <div><dt>Calls</dt><dd>{statCell(s.calls, has)}</dd></div>
                      <div><dt>Answer rate</dt><dd>{has ? `${pct(s.answered, s.calls)}%` : "—"}</dd></div>
                      <div><dt>Leads</dt><dd>{statCell(s.leads, has)}</dd></div>
                      <div><dt>Conversion</dt><dd>{has ? `${pct(s.leads, s.answered)}%` : "—"}</dd></div>
                    </dl>

                    <div className="camp-card-foot">
                      <StatusLabel has={has} />
                      <button type="button" className="ux-btn small camp-manage" onClick={() => navigate(`/campaigns/${c.id}/edit`)}>
                        {has ? "Manage" : "Continue setup"}
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="ux-table-wrap camp-table">
              <table className="ux-table">
                <thead><tr><th>Campaign</th><th>Status</th><th>Direction</th><th>Language</th><th className="num">Calls</th><th>Answer rate</th><th className="num">Leads</th><th className="num">Conversion</th><th className="center"><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>
                  {shown.map((c) => {
                    const s = statsFor(c.id);
                    const dir = DIRECTION[c.call_direction || "outbound"];
                    const has = s.calls > 0;
                    const rate = pct(s.answered, s.calls);
                    return (
                      <tr key={c.id} onClick={() => setPromptId(c.id)}>
                        <td className="camp-col-name"><b>{c.campaign_name}</b><small className="camp-row-sub">{c.objective}</small></td>
                        <td><StatusLabel has={has} /></td>
                        <td><span className="camp-dir"><dir.icon size={14} />{dir.label}</span></td>
                        <td>{s.language || <span className="ux-muted">—</span>}</td>
                        <td className="num">{statCell(s.calls, has)}</td>
                        <td>{has ? <span className="camp-rate"><span className="camp-rate-track"><span style={{ width: `${rate}%` }} /></span>{rate}%</span> : <span className="ux-muted">—</span>}</td>
                        <td className="num">{statCell(s.leads, has)}</td>
                        <td className="num">{has ? `${pct(s.leads, s.answered)}%` : <span className="ux-muted">—</span>}</td>
                        <td className="center" onClick={(e) => e.stopPropagation()}><MoreMenu label={`More actions for ${c.campaign_name}`} items={menu(c)} /></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <Modal title={promptCampaign ? promptCampaign.campaign_name : "Campaign prompt"} open={Boolean(promptCampaign)} onClose={() => setPromptId(null)}>
        {promptCampaign && (
          <CampaignDetails
            campaign={promptCampaign}
            stats={statsFor(promptCampaign.id)}
            onEdit={() => navigate(`/campaigns/${promptCampaign.id}/edit`)}
            onTest={() => navigate(`/playground?campaign=${promptCampaign.id}`)}
          />
        )}
      </Modal>
    </div>
  );
}

function StatusLabel({ has }: { has: boolean }) {
  return <span className={`camp-status ${has ? "on" : ""}`}>{has ? "Running" : "Not started"}</span>;
}

function CampaignDetails({ campaign, stats, onEdit, onTest }: { campaign: Campaign; stats: Stats; onEdit: () => void; onTest: () => void }) {
  const dir = DIRECTION[campaign.call_direction || "outbound"];
  return (
    <>
      <div className="camp-detail-head">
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
      <div className="camp-detail-actions two">
        <button type="button" className="ux-btn ux-btn-primary" onClick={onEdit}><Pencil size={16} />Edit prompt</button>
        <button type="button" className="ux-btn" onClick={onTest}><MessageSquareText size={16} />Test in Playground</button>
      </div>
    </>
  );
}
