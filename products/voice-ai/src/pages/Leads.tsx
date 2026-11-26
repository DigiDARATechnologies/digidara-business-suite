import { CalendarDays, CircleDashed, Download, Flame, LayoutGrid, List, Phone, PhoneCall, Search, Snowflake, Sun, Users, type LucideIcon } from "lucide-react";
import { useMemo, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";
import { useCallLogs, useRunUpload } from "../api/calls";
import { useCampaigns } from "../api/campaigns";
import { getErrorMessage } from "../api/client";
import { useCustomers } from "../api/customers";
import { Modal } from "../components/ui/Modal";
import { Skeleton } from "../components/ui/Skeleton";
import { Empty, Kpi, KpiRow, PageHeader, downloadCsv, initials, parseDate, relativeDay, type Tone } from "../components/ux/Ux";
import { buildCallListFile } from "../utils/callQueue";
import { buildLeads, tierLabel, type DerivedLead, type LeadTier } from "../utils/leads";
import { isDigidaraWorkspace } from "../utils/workspace";
import "./Leads.css";

const STAGES: Array<{ tier: LeadTier; title: string; hint: string; icon: LucideIcon; tone: Tone }> = [
  { tier: "hot", title: "Hot", hint: "Ready to convert — call first", icon: Flame, tone: "rose" },
  { tier: "warm", title: "Warm", hint: "Interested — nurture them", icon: Sun, tone: "amber" },
  { tier: "cold", title: "Cold", hint: "Low interest for now", icon: Snowflake, tone: "blue" },
  { tier: "unscored", title: "Not yet scored", hint: "No completed conversation yet", icon: CircleDashed, tone: "violet" },
];
type Range = "all" | "today" | "7" | "30" | "90" | "custom";
const RANGES: Array<[Range, string]> = [
  ["all", "Any time"], ["today", "Today"], ["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"], ["custom", "Custom range"],
];

/** Start/end (inclusive) of the chosen "last contacted" window, or null for any time. */
function rangeBounds(range: Range, from: string, to: string): [Date | null, Date | null] | null {
  const today = new Date();
  const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  if (range === "all") return null;
  if (range === "custom") {
    if (!from && !to) return null;
    return [from ? new Date(`${from}T00:00:00`) : null, to ? new Date(`${to}T23:59:59.999`) : null];
  }
  const days = range === "today" ? 0 : Number(range) - 1;
  const start = startOfDay(today);
  start.setDate(start.getDate() - days);
  return [start, null];
}

const PILL: Record<LeadTier, string> = { hot: "tone-rose", warm: "tone-amber", cold: "tone-blue", unscored: "plain" };

function ScoreBar({ score }: { score: number | null }) {
  if (score === null) return <span className="ux-muted">—</span>;
  const pct = Math.max(0, Math.min(100, score));
  return (
    <span className="lead-score">
      <i><em style={{ width: `${pct}%` }} className={pct >= 70 ? "hi" : pct >= 40 ? "mid" : "lo"} /></i>
      <b>{score}</b>
    </span>
  );
}

export function LeadsPipeline() {
  const navigate = useNavigate();
  const customers = useCustomers();
  const calls = useCallLogs(false);
  const campaigns = useCampaigns();
  const runUpload = useRunUpload();
  const showCourse = isDigidaraWorkspace();
  const [view, setView] = useState<"board" | "list">("board");
  const [search, setSearch] = useState("");
  const [tierFilter, setTierFilter] = useState<"all" | LeadTier>("all");
  const [range, setRange] = useState<Range>("all");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  // "Call all" per lead category: the column's customers are called one after
  // another through the Bulk Calling queue.
  const [callStage, setCallStage] = useState<LeadTier | null>(null);
  const [campaignId, setCampaignId] = useState("");

  const leads = useMemo(() => buildLeads(customers.data || [], calls.data || []), [customers.data, calls.data]);
  if (customers.isLoading || calls.isLoading) return <Skeleton className="h-[70vh]" />;

  const bounds = rangeBounds(range, from, to);
  const dated = bounds
    ? leads.filter((l) => {
        const d = parseDate(l.lastContacted);
        if (!d) return false; // never contacted: outside any date window
        return (!bounds[0] || d >= bounds[0]) && (!bounds[1] || d <= bounds[1]);
      })
    : leads;
  const term = search.trim().toLowerCase();
  const matches = (l: DerivedLead) => !term || `${l.customer.name} ${l.customer.email} ${l.customer.phone || ""}`.toLowerCase().includes(term);
  const inStage = (tier: LeadTier) => dated.filter((l) => l.tier === tier);
  const shownIn = (tier: LeadTier) =>
    inStage(tier).filter(matches).sort((a, b) => (b.leadScore ?? -1) - (a.leadScore ?? -1));
  const callable = (tier: LeadTier) => inStage(tier).filter((l) => l.customer.phone);
  const count = (tier: LeadTier) => inStage(tier).length;
  const scored = dated.filter((l) => l.leadScore !== null);
  const avgScore = scored.length ? Math.round(scored.reduce((t, l) => t + (l.leadScore || 0), 0) / scored.length) : null;
  const listRows = dated
    .filter((l) => tierFilter === "all" || l.tier === tierFilter)
    .filter(matches)
    .sort((a, b) => (b.leadScore ?? -1) - (a.leadScore ?? -1));

  async function callAll() {
    if (!callStage || !campaignId) { toast.error("Choose a campaign."); return; }
    const { file, count: n } = buildCallListFile(inStage(callStage).map((x) => x.customer), `${callStage}-leads`);
    if (!n) { toast.error("No customer in this category has a phone number."); return; }
    try {
      const result = await runUpload.mutateAsync({ file, campaignId: Number(campaignId) });
      toast.success(result.message || `Calling ${n} ${tierLabel[callStage]} one after another.`, { duration: 6000 });
      setCallStage(null);
      navigate("/bulk-calling");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  function exportLeads() {
    downloadCsv(
      "leads",
      ["Name", "Email", "Phone", "Language", "Lead tier", "Lead score", "Calls", "Last contacted"],
      listRows.map((l) => [l.customer.name, l.customer.email, l.customer.phone || "", l.customer.language || "", tierLabel[l.tier], l.leadScore ?? "", l.callCount, l.lastContacted || ""]),
    );
  }

  return (
    <div className="leads-page">
      <PageHeader
        title="Leads"
        subtitle="Prioritise who to call next, based on how each conversation went."
        actions={
          <>
            <button type="button" className="ux-btn" onClick={exportLeads} disabled={!leads.length}><Download size={18} />Export</button>
            <button type="button" className="ux-btn ux-btn-primary" disabled={!callable("hot").length} onClick={() => setCallStage("hot")}><PhoneCall size={18} />Call hot leads</button>
          </>
        }
      />

      <KpiRow cols={5}>
        <Kpi icon={Users} tone="violet" label={bounds ? "Leads in range" : "All leads"} value={dated.length.toLocaleString("en-IN")} sub={avgScore !== null ? <>Avg. score <b>{avgScore}</b></> : "No scores yet"} />
        {STAGES.map((s) => (
          <Kpi key={s.tier} icon={s.icon} tone={s.tone} label={s.title} value={count(s.tier).toLocaleString("en-IN")} sub={dated.length ? `${Math.round((count(s.tier) * 100) / dated.length)}% of leads` : undefined} />
        ))}
      </KpiRow>

      <section className="ux-card leads-board-card">
        <div className="ux-toolbar leads-toolbar">
          <label className="ux-search"><Search size={18} /><input placeholder="Search name, phone or email" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search leads" /></label>
          <div className="leads-date">
            <CalendarDays size={17} />
            <select className="ux-select" value={range} onChange={(e) => setRange(e.target.value as Range)} aria-label="Last contacted">
              {RANGES.map(([key, label]) => <option key={key} value={key}>{key === "all" ? "Last contacted: any time" : label}</option>)}
            </select>
            {range === "custom" && (
              <>
                <label className="calls-date"><span>From</span><input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} aria-label="From date" /></label>
                <label className="calls-date"><span>To</span><input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} aria-label="To date" /></label>
              </>
            )}
            {range !== "all" && <button type="button" className="ux-link" onClick={() => { setRange("all"); setFrom(""); setTo(""); }}>Clear</button>}
          </div>
          {view === "list" && (
            <select className="ux-select" value={tierFilter} onChange={(e) => setTierFilter(e.target.value as typeof tierFilter)} aria-label="Lead tier">
              <option value="all">All tiers</option>
              {STAGES.map((s) => <option key={s.tier} value={s.tier}>{s.title}</option>)}
            </select>
          )}
          <div className="leads-view" role="group" aria-label="Layout">
            <button type="button" className={view === "board" ? "active" : ""} aria-pressed={view === "board"} onClick={() => setView("board")}><LayoutGrid size={17} />Board</button>
            <button type="button" className={view === "list" ? "active" : ""} aria-pressed={view === "list"} onClick={() => setView("list")}><List size={17} />List</button>
          </div>
        </div>

        {!leads.length ? (
          <Empty icon={Users} title="No leads yet" text="Add customers and complete calls to create lead scores." />
        ) : !dated.length ? (
          <Empty icon={CalendarDays} title="No leads contacted in this period" text="Choose a wider date range or clear the filter." />
        ) : view === "board" ? (
          <div className="leads-board">
            {STAGES.map((s) => {
              const items = shownIn(s.tier);
              return (
                <section key={s.tier} className={`leads-col col-${s.tier}`}>
                  <header>
                    <span className={`leads-col-icon tone-${s.tone}`}><s.icon size={18} /></span>
                    <div><b>{s.title}</b><small>{s.hint}</small></div>
                    <span className="leads-col-count">{count(s.tier)}</span>
                  </header>
                  {callable(s.tier).length > 0 && (
                    <button type="button" className="ux-btn ux-btn-soft small leads-call-all" onClick={() => setCallStage(s.tier)}><Phone size={15} />Call all {callable(s.tier).length}</button>
                  )}
                  <div className="leads-cards">
                    {items.map((l) => (
                      <button type="button" key={l.customer.id} className="lead-card" onClick={() => navigate(`/customers/${l.customer.id}`)}>
                        <span className="lead-card-top">
                          <span className="ux-avatar">{initials(l.customer.name)}</span>
                          <span className="lead-card-name"><b>{l.customer.name}</b><small>{l.customer.phone || l.customer.email}</small></span>
                        </span>
                        <span className="lead-card-meta">
                          <span className="ux-pill plain cap">{l.customer.language || "No language"}</span>
                          {showCourse && l.customer.investigated_course && <span className="ux-pill tone-violet">{l.customer.investigated_course}</span>}
                        </span>
                        <span className="lead-card-foot">
                          <ScoreBar score={l.leadScore} />
                          <small>{relativeDay(l.lastContacted)}</small>
                        </span>
                      </button>
                    ))}
                    {!items.length && <p className="leads-col-empty">{term ? "No matches" : "No leads here yet"}</p>}
                  </div>
                </section>
              );
            })}
          </div>
        ) : (
          <div className="ux-table-wrap">
            <table className="ux-table leads-table">
              <thead><tr><th>Customer</th><th>Tier</th><th>Lead score</th><th>Language</th><th className="num">Calls</th><th>Last contacted</th></tr></thead>
              <tbody>
                {listRows.map((l) => (
                  <tr key={l.customer.id} onClick={() => navigate(`/customers/${l.customer.id}`)}>
                    <td><div className="ux-person"><span className="ux-avatar">{initials(l.customer.name)}</span><div><b>{l.customer.name}</b><small>{l.customer.phone || l.customer.email}</small></div></div></td>
                    <td><span className={`ux-pill dot ${PILL[l.tier]}`}>{tierLabel[l.tier]}</span></td>
                    <td><ScoreBar score={l.leadScore} /></td>
                    <td className="cap">{l.customer.language || "—"}</td>
                    <td className="num">{l.callCount}</td>
                    <td className="ux-muted">{relativeDay(l.lastContacted)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!listRows.length && <Empty icon={Search} title="No leads match" text="Try a different tier or search." />}
          </div>
        )}
      </section>

      <Modal title={callStage ? `Call all ${tierLabel[callStage]} (${callable(callStage).length})` : "Call leads"} open={Boolean(callStage)} onClose={() => setCallStage(null)}>
        <div className="space-y-4">
          <p className="text-sm text-slate-500">They are called one after another; each call starts when the previous one ends. Follow progress on Bulk Calling.</p>
          <label><span className="label">Campaign</span>
            <select className="field" value={campaignId} onChange={(e) => setCampaignId(e.target.value)}>
              <option value="">Select campaign</option>
              {(campaigns.data || []).map((c) => <option key={c.id} value={c.id}>{c.campaign_name}</option>)}
            </select>
          </label>
          <button type="button" className="accent-btn" onClick={callAll} disabled={runUpload.isPending}><Phone size={16} />Start calls</button>
        </div>
      </Modal>
    </div>
  );
}
