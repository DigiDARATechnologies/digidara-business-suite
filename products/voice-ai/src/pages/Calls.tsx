import { endOfDay, format, isAfter, isBefore, parseISO } from "date-fns";
import {
  AlertTriangle, ArrowDownLeft, ArrowUpRight, Download, ExternalLink, Headphones, Phone, PhoneCall, Radio, Search, Timer, Users,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useCallLogs } from "../api/calls";
import { useCampaigns } from "../api/campaigns";
import { useCustomers } from "../api/customers";
import { LiveDuration } from "../components/ui/LiveDuration";
import { Skeleton } from "../components/ui/Skeleton";
import { Empty, Kpi, KpiRow, PageHeader, Pager, downloadCsv, initials, isAnswered, isQualified } from "../components/ux/Ux";
import type { CallLog } from "../types";
import { formatDuration } from "../utils/formatDuration";
import { callFullSummary, callQuickSummary } from "../utils/callSummary";
import { inboundCallerLabel } from "../utils/callHeading";
import { callLeadTier } from "../utils/leads";
import { isLiveStatus, normalizedStatus, statusTone } from "../utils/statusBadge";
import "./Calls.css";

const PAGE_SIZE = 15;
/** Must match the Calls.css breakpoint that shows the preview panel. Below
 *  it the panel is hidden, so a row click opens the full call page instead. */
const PREVIEW_MEDIA = "(min-width: 1601px)";
const TONE: Record<string, string> = { green: "tone-green", amber: "tone-amber", red: "tone-rose", blue: "tone-blue", gray: "plain" };
const LEAD: Record<string, { label: string; tone: string }> = {
  hot: { label: "Hot", tone: "tone-green" },
  warm: { label: "Warm", tone: "tone-amber" },
  cold: { label: "Cold", tone: "tone-blue" },
};

function parsed(value?: string | null): Date | null {
  if (!value) return null;
  const date = parseISO(value.replace(" ", "T"));
  return Number.isNaN(date.getTime()) ? null : date;
}

function DurationCell({ log }: { log: CallLog }) {
  const live = isLiveStatus(log.status, log.call_status, log.created_at);
  if (live) return (
    <span className="calls-live-duration">
      <span className="live-dot" />
      <LiveDuration createdAt={log.created_at} />
    </span>
  );
  return <>{formatDuration(log.duration)}</>;
}

function StatusPill({ log }: { log: CallLog }) {
  return <span className={`ux-pill dot status-pill ${TONE[statusTone(log.status, log.call_status)] || "plain"}`}>{normalizedStatus(log.status, log.call_status)}</span>;
}

function LeadPill({ log }: { log: CallLog }) {
  const tier = callLeadTier(log);
  const lead = tier ? LEAD[tier] : undefined;
  return lead ? <span className={`ux-pill ${lead.tone}`}>{lead.label}</span> : <span className="ux-muted">—</span>;
}

function DirectionPill({ value }: { value?: string | null }) {
  if (value === "inbound") return <span className="ux-pill tone-green"><ArrowDownLeft size={14} />Inbound</span>;
  if (value === "outbound") return <span className="ux-pill tone-violet"><ArrowUpRight size={14} />Outbound</span>;
  return <span className="ux-muted">—</span>;
}

export function Calls() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [statusFilter, setStatusFilter] = useState("");
  const [directionFilter, setDirectionFilter] = useState<"all" | "inbound" | "outbound">("all");
  const [alertsOnly, setAlertsOnly] = useState(searchParams.get("alerts") === "1");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const initialCalls = useCallLogs(false);
  const hasLive = (initialCalls.data || []).some((log) => isLiveStatus(log.status, log.call_status, log.created_at));
  const calls = useCallLogs(hasLive ? 5000 : false);
  const logs = calls.data || initialCalls.data || [];
  const liveCalls = logs.filter((log) => isLiveStatus(log.status, log.call_status, log.created_at));

  const customers = useCustomers();
  const campaigns = useCampaigns();
  const customerMap = useMemo(() => new Map((customers.data || []).map((c) => [c.id, c.name])), [customers.data]);
  const customerPhones = useMemo(() => new Map((customers.data || []).map((c) => [c.id, c.phone])), [customers.data]);
  const campaignMap = useMemo(() => new Map((campaigns.data || []).map((c) => [c.id, c.campaign_name])), [campaigns.data]);
  const customerLabel = (log: CallLog, fallback: string) => inboundCallerLabel(log.call_direction, customerPhones.get(log.customer_id || 0), fallback);
  const nameOf = (log: CallLog) => customerLabel(log, log.customer_id ? (customerMap.get(log.customer_id) || `Customer #${log.customer_id}`) : `Call #${log.id}`);

  const filtered = useMemo(() => {
    return logs
      .filter((log) => {
        const haystack = [
          log.provider_call_id || log.call_sid || "",
          log.status || "",
          log.call_status || "",
          callFullSummary(log),
          callQuickSummary(log),
          log.customer_id ? (customerMap.get(log.customer_id) || "") : "",
          log.call_direction === "inbound" ? customerPhones.get(log.customer_id || 0) || "" : "",
        ].join(" ").toLowerCase();
        if (search && !haystack.includes(search.toLowerCase())) return false;
        if (statusFilter && normalizedStatus(log.status, log.call_status) !== statusFilter) return false;
        if (directionFilter !== "all" && (log.call_direction || "") !== directionFilter) return false;
        if (alertsOnly && !log.is_abnormal) return false;
        const created = parsed(log.created_at);
        if (from && created && isBefore(created, parseISO(from))) return false;
        if (to && created && isAfter(created, endOfDay(parseISO(to)))) return false; // "To" includes that whole day
        return true;
      })
      .sort((a, b) => (parsed(b.created_at)?.getTime() || 0) - (parsed(a.created_at)?.getTime() || 0));
  }, [logs, search, statusFilter, directionFilter, alertsOnly, from, to, customerMap, customerPhones]);

  const uniqueStatuses = useMemo(() => Array.from(new Set(logs.map((log) => normalizedStatus(log.status, log.call_status)))).sort(), [logs]);
  const directionCounts = useMemo(() => {
    const counts = { all: logs.length, inbound: 0, outbound: 0 };
    logs.forEach((log) => {
      if (log.call_direction === "inbound") counts.inbound += 1;
      else if (log.call_direction === "outbound") counts.outbound += 1;
    });
    return counts;
  }, [logs]);

  if (initialCalls.isLoading) return <Skeleton className="h-[70vh]" />;

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const paged = filtered.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);
  const selected = logs.find((log) => log.id === selectedId) || paged[0] || null;
  const answered = logs.filter(isAnswered);
  const avgDuration = answered.length ? Math.round(answered.reduce((t, l) => t + Number(l.duration || 0), 0) / answered.length) : 0;
  const reviewCount = logs.filter((l) => l.is_abnormal).length;
  const filtersActive = Boolean(search || statusFilter || alertsOnly || from || to);
  const resetPage = () => setPage(1);

  // Wide screens show the call in the side panel; narrow ones open the full call page.
  function openRow(log: CallLog) {
    if (window.matchMedia(PREVIEW_MEDIA).matches) setSelectedId(log.id);
    else navigate(`/calls/${log.id}`);
  }

  function exportCalls() {
    downloadCsv(
      "call-history",
      ["Date", "Customer", "Campaign", "Direction", "Status", "Lead", "Lead score", "Duration (s)", "Health", "Summary"],
      filtered.map((l) => [
        parsed(l.created_at) ? format(parsed(l.created_at) as Date, "yyyy-MM-dd HH:mm") : "",
        nameOf(l), l.campaign_id ? campaignMap.get(l.campaign_id) || "" : "", l.call_direction || "",
        normalizedStatus(l.status, l.call_status), callLeadTier(l) || "", l.lead_score ?? "", l.duration ?? "",
        l.is_abnormal ? "Review" : "Normal", callQuickSummary(l),
      ]),
    );
  }

  return (
    <div className="calls-page">
      <PageHeader
        title="Call History"
        subtitle="Every call your AI agent made or answered. Review outcomes, transcripts and anything that needs attention."
        actions={
          <>
            {liveCalls.length > 0 && <button type="button" className="ux-btn" onClick={() => navigate("/live-calls")}><Radio size={18} />Live calls ({liveCalls.length})</button>}
            <button type="button" className="ux-btn" onClick={exportCalls} disabled={!filtered.length}><Download size={18} />Export</button>
          </>
        }
      />

      <KpiRow cols={5}>
        <Kpi icon={Phone} tone="violet" label="Total calls" value={logs.length.toLocaleString("en-IN")} />
        <Kpi icon={Headphones} tone="green" label="Answered" value={answered.length.toLocaleString("en-IN")} sub={<>Answer rate <b>{logs.length ? Math.round((answered.length * 100) / logs.length) : 0}%</b></>} />
        <Kpi icon={Users} tone="violet" label="Qualified leads" value={logs.filter(isQualified).length.toLocaleString("en-IN")} />
        <Kpi icon={Timer} tone="blue" label="Avg. duration" value={formatDuration(avgDuration)} sub="Answered calls" />
        <Kpi icon={AlertTriangle} tone={reviewCount ? "amber" : "green"} label="Needs review" value={reviewCount.toLocaleString("en-IN")} sub={reviewCount ? <button type="button" className="ux-link" onClick={() => { setAlertsOnly(true); resetPage(); }}>Show these calls</button> : "All calls look normal"} />
      </KpiRow>

      {liveCalls.length > 0 && (
        <section className="calls-live">
          <span className="calls-live-badge"><span className="live-dot" />{liveCalls.length} live call{liveCalls.length > 1 ? "s" : ""}</span>
          {liveCalls.map((log) => (
            <button key={log.id} type="button" onClick={() => openRow(log)}>
              <span className="ux-avatar">{initials(nameOf(log))}</span>
              <span><b>{nameOf(log)}</b><small>LIVE · <LiveDuration createdAt={log.created_at} /></small></span>
            </button>
          ))}
        </section>
      )}

      <div className="calls-layout">
        <section className="ux-card calls-list">
          <div className="calls-list-top">
            <div className="ux-tabs" role="tablist" aria-label="Filter calls by direction">
              {(["all", "inbound", "outbound"] as const).map((key) => (
                <button key={key} type="button" role="tab" aria-selected={directionFilter === key} className={directionFilter === key ? "active" : ""} onClick={() => { setDirectionFilter(key); resetPage(); }}>
                  {key === "all" ? "All" : key === "inbound" ? "Inbound" : "Outbound"}<span>{directionCounts[key]}</span>
                </button>
              ))}
            </div>
            <label className={`calls-alert-toggle ${alertsOnly ? "active" : ""}`}>
              <input type="checkbox" checked={alertsOnly} onChange={(e) => { setAlertsOnly(e.target.checked); resetPage(); }} />
              <AlertTriangle size={16} />Needs review only
            </label>
          </div>

          <div className="ux-toolbar ch-filters">
            <label className="ux-search"><Search size={18} /><input placeholder="Search customer, summary or call ID" value={search} onChange={(e) => { setSearch(e.target.value); resetPage(); }} aria-label="Search calls" /></label>
            <select className="ux-select" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); resetPage(); }} aria-label="Status">
              <option value="">All statuses</option>
              {uniqueStatuses.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
            <label className="calls-date"><span>From</span><input type="date" value={from} max={to || undefined} onChange={(e) => { setFrom(e.target.value); resetPage(); }} aria-label="From date" /></label>
            <label className="calls-date"><span>To</span><input type="date" value={to} min={from || undefined} onChange={(e) => { setTo(e.target.value); resetPage(); }} aria-label="To date" /></label>
            {filtersActive && <button type="button" className="ux-link" onClick={() => { setSearch(""); setStatusFilter(""); setAlertsOnly(false); setFrom(""); setTo(""); resetPage(); }}>Clear filters</button>}
          </div>

          <div className="ux-table-wrap">
            <table className="ux-table ch-table">
              <thead>
                <tr>
                  <th>Customer</th>
                  <th>Direction</th>
                  <th>Status</th>
                  <th>Lead</th>
                  <th>Health</th>
                  <th className="num" title="Recorded by the telephony provider when the call ends.">Duration</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {paged.map((log) => (
                  <tr key={log.id} className={selected?.id === log.id ? "selected" : ""} onClick={() => openRow(log)}>
                    <td>
                      <div className="ux-person">
                        <span className="ux-avatar">{initials(nameOf(log))}</span>
                        <div><b>{nameOf(log)}</b><small>{log.campaign_id ? campaignMap.get(log.campaign_id) || "Campaign" : "No campaign"}</small></div>
                      </div>
                    </td>
                    <td><DirectionPill value={log.call_direction} /></td>
                    <td><StatusPill log={log} /></td>
                    <td><LeadPill log={log} /></td>
                    <td>{log.is_abnormal ? <span className="ux-pill tone-rose"><AlertTriangle size={13} />Review</span> : <span className="ux-pill tone-green">Normal</span>}</td>
                    <td className="num calls-strong"><DurationCell log={log} /></td>
                    <td className="calls-date-cell">{parsed(log.created_at) ? <><b>{format(parsed(log.created_at) as Date, "d MMM yyyy")}</b><small>{format(parsed(log.created_at) as Date, "h:mm a")}</small></> : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!paged.length && <Empty icon={PhoneCall} title={logs.length ? "No calls match your filters" : "No calls yet"} text={logs.length ? "Try a different tab, date or search." : "Calls appear here after your first campaign call."} />}
          </div>

          <div className="ux-pager">
            <span>{filtered.length ? `Showing ${(current - 1) * PAGE_SIZE + 1}–${Math.min(current * PAGE_SIZE, filtered.length)} of ${filtered.length} calls` : "No calls"}</span>
            <Pager page={current} pages={pages} onPage={setPage} />
          </div>
        </section>

        <aside className="calls-side">
          <section className="ux-card">
            <div className="ux-card-head"><h2>Call preview</h2></div>
            {selected ? <CallPreview log={selected} name={nameOf(selected)} campaign={selected.campaign_id ? campaignMap.get(selected.campaign_id) : undefined} onOpen={() => navigate(`/calls/${selected.id}`)} /> : <Empty icon={PhoneCall} title="No call selected" />}
          </section>
        </aside>
      </div>
    </div>
  );
}

function CallPreview({ log, name, campaign, onOpen }: { log: CallLog; name: string; campaign?: string; onOpen: () => void }) {
  const created = parsed(log.created_at);
  const turns = (log.transcript || "").split("\n").filter(Boolean).slice(0, 6);
  return (
    <>
      <div className="calls-prev-head">
        <span className="ux-avatar lg">{initials(name)}</span>
        <div>
          <b>{name}</b>
          <small>{created ? format(created, "d MMM yyyy, h:mm a") : "—"}</small>
        </div>
      </div>
      <div className="calls-prev-pills">
        <StatusPill log={log} />
        {log.call_direction && <DirectionPill value={log.call_direction} />}
        {callLeadTier(log) && <LeadPill log={log} />}
      </div>
      <button type="button" className="ux-btn ux-btn-primary wide calls-prev-open" onClick={onOpen}><ExternalLink size={17} />Open full call</button>

      {log.is_abnormal && (
        <div className="calls-prev-alert">
          <AlertTriangle size={16} />
          <span><b>Needs review</b>{(log.abnormal_reasons || []).map((r) => r.replace(/_/g, " ")).join(", ")}</span>
        </div>
      )}

      <dl className="calls-prev-meta">
        <div><dt>Campaign</dt><dd>{campaign || "—"}</dd></div>
        <div><dt>Duration</dt><dd><DurationCell log={log} /></dd></div>
        <div><dt>Language</dt><dd className="cap">{log.language || "—"}</dd></div>
        <div><dt>Interruptions</dt><dd>{log.interruption_count ?? 0}</dd></div>
      </dl>

      {log.lead_score != null && (
        <div className="calls-prev-score">
          <div><span>Lead score</span><b>{log.lead_score}/100</b></div>
          <i><em style={{ width: `${Math.max(0, Math.min(100, log.lead_score))}%` }} /></i>
        </div>
      )}

      {callQuickSummary(log) && (
        <div className="calls-prev-block">
          <h3>Outcome</h3>
          <p>{callQuickSummary(log)}</p>
        </div>
      )}

      <div className="calls-prev-block">
        <h3>Transcript</h3>
        {turns.length ? (
          <div className="calls-prev-transcript">
            {turns.map((line, i) => {
              const lower = line.toLowerCase();
              const ai = lower.startsWith("assistant:");
              const user = lower.startsWith("user:") || lower.startsWith("customer:");
              const text = line.includes(":") ? line.split(":").slice(1).join(":").trim() : line;
              return <p key={i} className={ai ? "ai" : user ? "user" : ""}><b>{ai ? "AI" : user ? "Customer" : ""}</b>{text || line}</p>;
            })}
          </div>
        ) : (
          <p className="ux-muted">No transcript recorded yet.</p>
        )}
      </div>

    </>
  );
}
