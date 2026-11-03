"use client";

import { useEffect, useState } from "react";
import { deleteLead, downloadLeadsCsv, generateLeadSummary, Lead, LeadFilters, LeadPage, listLeadsPage, updateLead } from "../../lib/leads";
import { Button, ChannelBadge, FieldError, Input, Label, Select, Spinner } from "../../components/ui";

const LEAD_SCORE_STYLES: Record<string, string> = {
  Hot: "border-red-200 bg-red-50 text-red-600",
  Warm: "border-amber-200 bg-amber-50 text-amber-600",
  Cold: "border-sky-200 bg-sky-50 text-sky-600",
};

const LEAD_SCORE_DOTS: Record<string, string> = {
  Hot: "🔴",
  Warm: "🟡",
  Cold: "🔵",
};

function LeadScoreBadge({ score, reason }: { score: string; reason: string | null }) {
  return (
    <span
      title={reason ?? undefined}
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider ${LEAD_SCORE_STYLES[score] ?? "border-slate-200 bg-slate-50 text-slate-500"}`}
    >
      <span>{LEAD_SCORE_DOTS[score] ?? "⚪"}</span>
      {score}
    </span>
  );
}


/* ─── Leads page ────────────────────────────────────────────────── */

const LEAD_SCORE_FILTERS = ["All", "Hot", "Warm", "Cold"] as const;
const LEAD_CHANNEL_FILTERS = ["All", "website", "whatsapp", "messenger", "instagram"] as const;
const LEAD_STAGES = ["New", "Contacted", "Qualified", "Won", "Lost"] as const;
const PAGE_SIZES = [20, 50, 100] as const;

type RangeKey = "all" | "today" | "7d" | "30d" | "custom";
const RANGE_LABELS: Record<RangeKey, string> = { all: "Any date", today: "Today", "7d": "Last 7 days", "30d": "Last 30 days", custom: "Custom range…" };

const STAGE_STYLES: Record<string, string> = {
  New: "border-indigo-200 bg-indigo-50 text-indigo-700",
  Contacted: "border-sky-200 bg-sky-50 text-sky-700",
  Qualified: "border-violet-200 bg-violet-50 text-violet-700",
  Won: "border-emerald-200 bg-emerald-50 text-emerald-700",
  Lost: "border-slate-200 bg-slate-100 text-slate-500",
};

/** "YYYY-MM-DD" for a Date, in the visitor's own calendar (not UTC). */
function isoDay(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

function daysAgo(n: number): string {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return isoDay(d);
}

function rangeDates(range: RangeKey, customFrom: string, customTo: string): { dateFrom?: string; dateTo?: string } {
  if (range === "today") return { dateFrom: daysAgo(0), dateTo: daysAgo(0) };
  if (range === "7d") return { dateFrom: daysAgo(6), dateTo: daysAgo(0) };
  if (range === "30d") return { dateFrom: daysAgo(29), dateTo: daysAgo(0) };
  if (range === "custom") return { dateFrom: customFrom || undefined, dateTo: customTo || undefined };
  return {};
}

function formatWhen(iso: string): { day: string; time: string } {
  const d = new Date(iso);
  return {
    day: d.toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" }),
    time: d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" }),
  };
}

function leadTitle(lead: Lead): string {
  return lead.name || lead.phone || "Anonymous visitor";
}

function Avatar({ lead, size = "h-9 w-9 text-sm" }: { lead: Lead; size?: string }) {
  return (
    <span className={`flex shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 font-semibold text-white ${size}`}>
      {leadTitle(lead).charAt(0).toUpperCase()}
    </span>
  );
}

function StageBadge({ stage }: { stage: string }) {
  return (
    <span className={`rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider ${STAGE_STYLES[stage] ?? STAGE_STYLES.New}`}>{stage}</span>
  );
}

const iconBtn = "rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-600 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900";

export default function LeadsView({ token, refreshKey, onRefresh }: { token: string | null; refreshKey: number; onRefresh: () => void }) {
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [scoreFilter, setScoreFilter] = useState<(typeof LEAD_SCORE_FILTERS)[number]>("All");
  const [channelFilter, setChannelFilter] = useState<(typeof LEAD_CHANNEL_FILTERS)[number]>("All");
  const [stageFilter, setStageFilter] = useState<"All" | (typeof LEAD_STAGES)[number]>("All");
  const [range, setRange] = useState<RangeKey>("all");
  const [customFrom, setCustomFrom] = useState("");
  const [customTo, setCustomTo] = useState("");
  const [pageSize, setPageSize] = useState<(typeof PAGE_SIZES)[number]>(20);
  const [view, setView] = useState<"table" | "cards">("table");
  const [page, setPage] = useState(1);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [exportOpen, setExportOpen] = useState(false);
  const [data, setData] = useState<LeadPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // remember the chosen view between visits
  useEffect(() => {
    const saved = window.localStorage.getItem("leads-view");
    if (saved === "cards" || saved === "table") setView(saved);
  }, []);
  function chooseView(v: "table" | "cards") { setView(v); setEditingId(null); window.localStorage.setItem("leads-view", v); }

  // search runs shortly after typing stops
  useEffect(() => {
    const t = setTimeout(() => { setQ((prev) => { if (prev !== search.trim()) setPage(1); return search.trim(); }); }, 350);
    return () => clearTimeout(t);
  }, [search]);

  const { dateFrom, dateTo } = rangeDates(range, customFrom, customTo);
  const badRange = Boolean(dateFrom && dateTo && dateFrom > dateTo);
  const filters: LeadFilters = { q, channel: channelFilter, stage: stageFilter, dateFrom, dateTo };
  const anyFilter = Boolean(q) || scoreFilter !== "All" || channelFilter !== "All" || stageFilter !== "All" || range !== "all";

  const leads = data?.items ?? [];
  const total = data?.total ?? 0;
  const counts = data?.counts ?? { Hot: 0, Warm: 0, Cold: 0, All: 0 };
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const selected = leads.find((l) => l.id === selectedId) ?? null;

  useEffect(() => {
    if (!token || badRange) return;
    let stale = false;
    setLoading(true);
    listLeadsPage(token, { ...filters, score: scoreFilter, limit: pageSize, offset: (page - 1) * pageSize })
      .then((d) => {
        if (stale) return;
        // a page past the end (e.g. after deleting the last lead on it) steps back
        if (d.items.length === 0 && d.total > 0 && page > 1) { setPage(Math.max(1, Math.ceil(d.total / pageSize))); return; }
        setData(d);
        setError(null);
      })
      .catch((e) => { if (!stale) setError(e instanceof Error ? e.message : "Could not load leads."); })
      .finally(() => { if (!stale) setLoading(false); });
    return () => { stale = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, page, pageSize, scoreFilter, channelFilter, stageFilter, q, dateFrom, dateTo, badRange, refreshKey]);

  // Esc closes the side panel
  useEffect(() => {
    if (!selectedId) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setSelectedId(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selectedId]);

  function reset<T>(set: (v: T) => void) { return (v: T) => { set(v); setPage(1); setSelectedId(null); }; }
  const changeScore = reset(setScoreFilter);
  const changeChannel = reset(setChannelFilter);
  const changeStageFilter = reset(setStageFilter);
  const changeRange = reset(setRange);
  function clearFilters() {
    setSearch(""); setQ(""); setScoreFilter("All"); setChannelFilter("All"); setStageFilter("All");
    setRange("all"); setCustomFrom(""); setCustomTo(""); setPage(1); setSelectedId(null);
  }
  function goTo(n: number) { setPage(Math.min(Math.max(1, n), pages)); setEditingId(null); setSelectedId(null); window.scrollTo({ top: 0, behavior: "smooth" }); }

  /** Change a lead's stage straight from the list, without opening it. */
  async function changeStage(lead: Lead, stage: string) {
    if (!token || stage === lead.stage) return;
    const before = data;
    setData((d) => d && { ...d, items: d.items.map((l) => (l.id === lead.id ? { ...l, stage } : l)) });
    try {
      await updateLead(token, lead.id, { stage });
      setNotice(null);
    } catch (e) {
      setData(before);
      setNotice(e instanceof Error ? e.message : "Could not change the stage.");
    }
  }

  const pageNumbers: (number | "…")[] = [];
  for (let n = 1; n <= pages; n++) {
    if (n === 1 || n === pages || Math.abs(n - page) <= 1) pageNumbers.push(n);
    else if (pageNumbers[pageNumbers.length - 1] !== "…") pageNumbers.push("…");
  }
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);

  return (
    <div className="flex flex-col gap-5">
      {/* Summary tiles: click one to filter by it */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {(["Hot", "Warm", "Cold"] as const).map((score) => (
          <button
            key={score}
            onClick={() => changeScore(scoreFilter === score ? "All" : score)}
            aria-pressed={scoreFilter === score}
            className={`flex flex-col gap-1 rounded-2xl border p-4 text-left shadow-sm transition-all hover:-translate-y-0.5 ${
              scoreFilter === score ? LEAD_SCORE_STYLES[score] : "border-slate-200 bg-white hover:border-slate-300"
            }`}
          >
            <span className="text-xl font-black text-slate-900">{counts[score]}</span>
            <span className="text-xs font-semibold text-slate-500">{LEAD_SCORE_DOTS[score]} {score}</span>
          </button>
        ))}
        <button
          onClick={() => changeScore("All")}
          aria-pressed={scoreFilter === "All"}
          className="flex flex-col gap-1 rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition-all hover:-translate-y-0.5 hover:border-slate-300"
        >
          <span className="text-xl font-black text-slate-900">{counts.All}</span>
          <span className="text-xs font-semibold text-slate-500">{anyFilter ? "Matching leads" : "Total leads"}</span>
        </button>
      </div>

      <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
        {/* Toolbar */}
        <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-bold text-slate-900">All Leads</h2>
              <p className="text-xs text-slate-400">Contacts captured across every connected channel.</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex overflow-hidden rounded-xl border border-slate-200 text-xs font-semibold" role="group" aria-label="Layout">
                {(["table", "cards"] as const).map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => chooseView(v)}
                    aria-pressed={view === v}
                    className={`px-3 py-1.5 capitalize transition ${view === v ? "bg-indigo-600 text-white" : "bg-white text-slate-500 hover:bg-slate-50"}`}
                  >
                    {v}
                  </button>
                ))}
              </div>
              <button type="button" onClick={() => setExportOpen(true)} className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900">
                <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5m0 0l5-5m-5 5V4" /></svg>
                Export
              </button>
              <button
                onClick={onRefresh}
                disabled={loading}
                className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-500 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-800 disabled:opacity-50"
              >
                {loading ? <Spinner className="h-3 w-3" /> : (
                  <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                )}
                Refresh
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[14rem] flex-1">
              <svg className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-4.35-4.35M17 11a6 6 0 11-12 0 6 6 0 0112 0z" /></svg>
              <Input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, phone or email"
                aria-label="Search leads"
                className="py-1.5 pl-9 text-sm"
              />
            </div>
            <Select value={channelFilter} onChange={(e) => changeChannel(e.target.value as typeof channelFilter)} className="w-auto py-1.5 text-xs" aria-label="Channel">
              {LEAD_CHANNEL_FILTERS.map((c) => (
                <option key={c} value={c}>{c === "All" ? "All channels" : c.charAt(0).toUpperCase() + c.slice(1)}</option>
              ))}
            </Select>
            <Select value={scoreFilter} onChange={(e) => changeScore(e.target.value as typeof scoreFilter)} className="w-auto py-1.5 text-xs" aria-label="Score">
              {LEAD_SCORE_FILTERS.map((s) => (
                <option key={s} value={s}>{s === "All" ? "All scores" : s}</option>
              ))}
            </Select>
            <Select value={stageFilter} onChange={(e) => changeStageFilter(e.target.value as typeof stageFilter)} className="w-auto py-1.5 text-xs" aria-label="Stage">
              <option value="All">All stages</option>
              {LEAD_STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
            </Select>
            <Select value={range} onChange={(e) => changeRange(e.target.value as RangeKey)} className="w-auto py-1.5 text-xs" aria-label="Date">
              {(Object.keys(RANGE_LABELS) as RangeKey[]).map((r) => <option key={r} value={r}>{RANGE_LABELS[r]}</option>)}
            </Select>
            {anyFilter && (
              <button type="button" onClick={clearFilters} className="text-xs font-semibold text-indigo-600 hover:text-indigo-800">Clear filters</button>
            )}
          </div>

          {range === "custom" && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
              <label className="flex items-center gap-2">From
                <Input type="date" value={customFrom} max={customTo || undefined} onChange={(e) => { setCustomFrom(e.target.value); setPage(1); }} className="w-auto py-1.5 text-xs" />
              </label>
              <label className="flex items-center gap-2">To
                <Input type="date" value={customTo} min={customFrom || undefined} onChange={(e) => { setCustomTo(e.target.value); setPage(1); }} className="w-auto py-1.5 text-xs" />
              </label>
              {badRange && <span className="font-medium text-red-600">The start date must be before the end date.</span>}
            </div>
          )}
          {notice && <p className="text-xs font-medium text-red-600">{notice}</p>}
        </div>

        {/* Results */}
        {error ? (
          <div className="px-5 py-10 text-center text-sm text-red-600">{error}</div>
        ) : !data && loading ? (
          <div className="flex items-center justify-center gap-2 px-5 py-16 text-sm text-slate-400"><Spinner className="h-4 w-4" />Loading leads…</div>
        ) : leads.length === 0 ? (
          <div className="flex flex-col items-center gap-3 px-5 py-16 text-center">
            <span className="text-3xl">📭</span>
            <p className="text-sm text-slate-400">
              {anyFilter ? "No leads match these filters." : "No leads yet. Conversations will appear here automatically."}
            </p>
            {anyFilter && <button type="button" onClick={clearFilters} className={iconBtn}>Clear filters</button>}
          </div>
        ) : view === "table" ? (
          <div className={`overflow-x-auto transition-opacity ${loading ? "opacity-60" : ""}`}>
            <table className="w-full min-w-[40rem] text-left text-sm">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-5 py-2.5">Lead</th>
                  <th className="px-3 py-2.5">Channel</th>
                  <th className="px-3 py-2.5">Score</th>
                  <th className="px-3 py-2.5">Stage</th>
                  <th className="hidden px-3 py-2.5 md:table-cell">Captured</th>
                  <th className="px-5 py-2.5 text-right"><span className="sr-only">Open</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {leads.map((lead) => {
                  const when = formatWhen(lead.created_at);
                  return (
                    <tr
                      key={lead.id}
                      onClick={() => setSelectedId(lead.id)}
                      className={`cursor-pointer transition hover:bg-slate-50 ${selectedId === lead.id ? "bg-indigo-50/60" : ""}`}
                    >
                      <td className="px-5 py-3">
                        <div className="flex min-w-0 items-center gap-3">
                          <Avatar lead={lead} />
                          <div className="min-w-0">
                            <p className="truncate font-medium text-slate-900">{leadTitle(lead)}</p>
                            <p className="truncate text-xs text-slate-400">{[lead.email, lead.phone].filter(Boolean).join(" · ") || "No contact details"}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-3"><ChannelBadge channel={lead.channel} label={lead.channel.charAt(0).toUpperCase() + lead.channel.slice(1)} /></td>
                      <td className="px-3 py-3">{lead.lead_score ? <LeadScoreBadge score={lead.lead_score} reason={lead.lead_score_reason} /> : <span className="text-xs text-slate-300">Not scored</span>}</td>
                      <td className="px-3 py-3" onClick={(e) => e.stopPropagation()}>
                        <select
                          value={lead.stage}
                          onChange={(e) => changeStage(lead, e.target.value)}
                          aria-label={`Stage for ${leadTitle(lead)}`}
                          className={`cursor-pointer rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider outline-none focus:ring-2 focus:ring-indigo-300 ${STAGE_STYLES[lead.stage] ?? STAGE_STYLES.New}`}
                        >
                          {LEAD_STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
                        </select>
                      </td>
                      <td className="hidden whitespace-nowrap px-3 py-3 text-xs text-slate-500 md:table-cell">
                        {when.day}<span className="block text-[11px] text-slate-400">{when.time}</span>
                      </td>
                      <td className="px-5 py-3 text-right">
                        <button type="button" onClick={(e) => { e.stopPropagation(); setSelectedId(lead.id); }} className={iconBtn}>View</button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className={`divide-y divide-slate-100 transition-opacity ${loading ? "opacity-60" : ""}`}>
            {leads.map((lead) =>
              editingId === lead.id ? (
                <LeadEditRow
                  key={lead.id}
                  token={token}
                  lead={lead}
                  onCancel={() => setEditingId(null)}
                  onSaved={() => { setEditingId(null); onRefresh(); }}
                />
              ) : (
                <div key={lead.id} className="px-5 py-4 transition hover:bg-slate-50">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex min-w-0 items-center gap-3">
                      <Avatar lead={lead} />
                      <div className="min-w-0">
                        <p className="font-medium text-slate-900">{leadTitle(lead)}</p>
                        <p className="mt-0.5 truncate text-xs text-slate-400">{[lead.email, lead.phone].filter(Boolean).join(" · ") || "No contact details"}</p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <ChannelBadge channel={lead.channel} label={lead.channel.charAt(0).toUpperCase() + lead.channel.slice(1)} />
                      {lead.lead_score && <LeadScoreBadge score={lead.lead_score} reason={lead.lead_score_reason} />}
                      <StageBadge stage={lead.stage} />
                      <span className="text-[10px] text-slate-400">{new Date(lead.created_at).toLocaleString()}</span>
                      <button type="button" onClick={() => setEditingId(lead.id)} className={iconBtn}>Edit</button>
                      <LeadDeleteButton token={token} lead={lead} onDeleted={onRefresh} />
                    </div>
                  </div>
                  <LeadSummary token={token} lead={lead} onUpdated={onRefresh} />
                </div>
              )
            )}
          </div>
        )}

        {/* Pager */}
        {total > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-4">
            <div className="flex flex-wrap items-center gap-3">
              <p className="text-xs text-slate-500">Showing <b className="text-slate-800">{from}–{to}</b> of <b className="text-slate-800">{total}</b> leads</p>
              <label className="flex items-center gap-1.5 text-xs text-slate-400">Rows
                <Select value={String(pageSize)} onChange={(e) => { setPageSize(Number(e.target.value) as typeof pageSize); setPage(1); setSelectedId(null); }} className="w-auto py-1 text-xs" aria-label="Rows per page">
                  {PAGE_SIZES.map((n) => <option key={n} value={n}>{n}</option>)}
                </Select>
              </label>
            </div>
            {pages > 1 && (
              <nav className="flex items-center gap-1" aria-label="Leads pages">
                <button type="button" onClick={() => goTo(page - 1)} disabled={page === 1 || loading} className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:opacity-40">‹ Previous</button>
                {pageNumbers.map((n, i) => n === "…" ? (
                  <span key={`gap-${i}`} className="px-1.5 text-xs text-slate-400">…</span>
                ) : (
                  <button
                    key={n}
                    type="button"
                    onClick={() => goTo(n)}
                    aria-current={n === page ? "page" : undefined}
                    disabled={loading}
                    className={`min-w-[2rem] rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${n === page ? "bg-indigo-600 text-white" : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"}`}
                  >
                    {n}
                  </button>
                ))}
                <button type="button" onClick={() => goTo(page + 1)} disabled={page === pages || loading} className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:opacity-40">Next ›</button>
              </nav>
            )}
          </div>
        )}
      </div>

      {selected && (
        <LeadDrawer
          token={token}
          lead={selected}
          onClose={() => setSelectedId(null)}
          onChanged={onRefresh}
          onStage={(stage) => changeStage(selected, stage)}
        />
      )}
      {exportOpen && (
        <ExportDialog
          token={token}
          active={{ q, channel: channelFilter, score: scoreFilter, stage: stageFilter }}
          initialFrom={dateFrom ?? ""}
          initialTo={dateTo ?? ""}
          onClose={() => setExportOpen(false)}
        />
      )}
    </div>
  );
}

/* ─── Side panel with everything about one lead ─────────────────── */

function LeadDrawer({ token, lead, onClose, onChanged, onStage }: {
  token: string | null; lead: Lead; onClose: () => void; onChanged: () => void; onStage: (stage: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const digits = (lead.phone || "").replace(/\D/g, "");
  const when = formatWhen(lead.created_at);
  const answers = Object.entries(lead.custom_fields ?? {}).filter(([, v]) => v);

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={`Lead ${leadTitle(lead)}`}>
      <button type="button" aria-label="Close" onClick={onClose} className="absolute inset-0 bg-slate-900/40" />
      <aside className="relative flex h-full w-full max-w-md flex-col overflow-y-auto bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div className="flex min-w-0 items-center gap-3">
            <Avatar lead={lead} size="h-11 w-11 text-base" />
            <div className="min-w-0">
              <p className="truncate font-bold text-slate-900">{leadTitle(lead)}</p>
              <p className="text-xs text-slate-400">Captured {when.day}, {when.time}</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="rounded-xl border border-slate-200 p-2 text-slate-400 transition hover:bg-slate-50 hover:text-slate-700" aria-label="Close panel">
            <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor"><path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" /></svg>
          </button>
        </div>

        <div className="flex flex-col gap-5 px-5 py-5">
          <div className="flex flex-wrap items-center gap-2">
            <ChannelBadge channel={lead.channel} label={lead.channel.charAt(0).toUpperCase() + lead.channel.slice(1)} />
            {lead.lead_score && <LeadScoreBadge score={lead.lead_score} reason={lead.lead_score_reason} />}
          </div>
          {lead.lead_score_reason && <p className="-mt-2 text-xs leading-5 text-slate-500">{lead.lead_score_reason}</p>}

          {/* Quick actions */}
          <div className="flex flex-wrap gap-2">
            {lead.phone && <a href={`tel:${lead.phone}`} className={iconBtn}>Call</a>}
            {digits.length >= 11 && <a href={`https://wa.me/${digits}`} target="_blank" rel="noopener noreferrer" className={iconBtn}>WhatsApp</a>}
            {lead.email && <a href={`mailto:${lead.email}`} className={iconBtn}>Email</a>}
            {!lead.phone && !lead.email && <span className="text-xs text-slate-400">No contact details yet.</span>}
          </div>

          {editing ? (
            <LeadEditRow
              compact
              token={token}
              lead={lead}
              onCancel={() => setEditing(false)}
              onSaved={() => { setEditing(false); onChanged(); }}
            />
          ) : (
            <dl className="grid grid-cols-[6rem_1fr] gap-x-3 gap-y-3 text-sm">
              <dt className="text-slate-400">Phone</dt><dd className="break-words text-slate-800">{lead.phone || "—"}</dd>
              <dt className="text-slate-400">Email</dt><dd className="break-words text-slate-800">{lead.email || "—"}</dd>
              <dt className="self-center text-slate-400">Stage</dt>
              <dd>
                <Select value={lead.stage} onChange={(e) => onStage(e.target.value)} className="w-auto py-1.5 text-xs" aria-label="Stage">
                  {LEAD_STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
                </Select>
              </dd>
              {answers.map(([k, v]) => (
                <div key={k} className="contents"><dt className="break-words text-slate-400">{k.replace(/_/g, " ")}</dt><dd className="break-words text-slate-800">{v}</dd></div>
              ))}
            </dl>
          )}

          <LeadSummary token={token} lead={lead} onUpdated={onChanged} />

          {!editing && (
            <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
              <button type="button" onClick={() => setEditing(true)} className={iconBtn}>Edit details</button>
              <LeadDeleteButton token={token} lead={lead} onDeleted={() => { onClose(); onChanged(); }} />
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}

/* ─── Export: pick a date range, download a CSV ─────────────────── */

function ExportDialog({ token, active, initialFrom, initialTo, onClose }: {
  token: string | null;
  active: { q: string; channel: string; score: string; stage: string };
  initialFrom: string; initialTo: string; onClose: () => void;
}) {
  const [from, setFrom] = useState(initialFrom);
  const [to, setTo] = useState(initialTo);
  const [useFilters, setUseFilters] = useState(true);
  const [count, setCount] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const today = daysAgo(0);
  const bad = Boolean(from && to && from > to);
  const filterNotes = [
    active.q && `search “${active.q}”`,
    active.channel !== "All" && active.channel,
    active.score !== "All" && active.score,
    active.stage !== "All" && active.stage,
  ].filter(Boolean) as string[];
  const exportFilters: LeadFilters = {
    dateFrom: from || undefined, dateTo: to || undefined,
    ...(useFilters ? { q: active.q, channel: active.channel, score: active.score, stage: active.stage } : {}),
  };

  // how many leads this export will contain
  useEffect(() => {
    if (!token || bad) { setCount(null); return; }
    let stale = false;
    setCount(null);
    const t = setTimeout(() => {
      listLeadsPage(token, { ...exportFilters, limit: 1 })
        .then((d) => { if (!stale) setCount(d.total); })
        .catch(() => { if (!stale) setCount(null); });
    }, 250);
    return () => { stale = true; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, from, to, useFilters, bad]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  function preset(f: string, t: string) { setFrom(f); setTo(t); }
  function thisMonth() { const d = new Date(); preset(isoDay(new Date(d.getFullYear(), d.getMonth(), 1)), today); }

  async function run() {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      await downloadLeadsCsv(token, exportFilters);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not export leads.");
    } finally {
      setBusy(false);
    }
  }

  const chip = "rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-semibold text-slate-600 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Export leads">
      <button type="button" aria-label="Close" onClick={onClose} className="absolute inset-0 bg-slate-900/40" />
      <div className="relative w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl">
        <h3 className="text-lg font-bold text-slate-900">Export leads</h3>
        <p className="mt-1 text-xs text-slate-500">Downloads a CSV file that opens in Excel or Google Sheets.</p>

        <div className="mt-5 flex flex-wrap gap-2">
          <button type="button" className={chip} onClick={() => preset(today, today)}>Today</button>
          <button type="button" className={chip} onClick={() => preset(daysAgo(6), today)}>Last 7 days</button>
          <button type="button" className={chip} onClick={() => preset(daysAgo(29), today)}>Last 30 days</button>
          <button type="button" className={chip} onClick={thisMonth}>This month</button>
          <button type="button" className={chip} onClick={() => preset("", "")}>All time</button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3">
          <div>
            <Label>From date</Label>
            <Input type="date" value={from} max={to || today} onChange={(e) => setFrom(e.target.value)} />
          </div>
          <div>
            <Label>To date</Label>
            <Input type="date" value={to} min={from || undefined} max={today} onChange={(e) => setTo(e.target.value)} />
          </div>
        </div>
        <p className="mt-2 text-[11px] text-slate-400">Both days are included. Leave a date empty for no limit.</p>

        {filterNotes.length > 0 && (
          <label className="mt-4 flex cursor-pointer items-start gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={useFilters} onChange={(e) => setUseFilters(e.target.checked)} className="mt-0.5" />
            <span>Only the leads matching my current filters ({filterNotes.join(", ")})</span>
          </label>
        )}

        <div className="mt-5 min-h-[1.25rem] text-sm">
          {bad ? <span className="font-medium text-red-600">The start date must be before the end date.</span>
            : count === null ? <span className="text-slate-400">Counting leads…</span>
            : count === 0 ? <span className="font-medium text-amber-600">No leads in this range.</span>
            : <span className="text-slate-700"><b>{count.toLocaleString()}</b> {count === 1 ? "lead" : "leads"} will be exported.</span>}
        </div>
        <FieldError>{error}</FieldError>

        <div className="mt-5 flex items-center justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="button" loading={busy} disabled={bad || count === 0} onClick={run}>{busy ? "Preparing…" : "Download CSV"}</Button>
        </div>
      </div>
    </div>
  );
}


/* ─── Two-step delete, summary box and edit form ───────────────── */

function LeadDeleteButton({ token, lead, onDeleted }: { token: string | null; lead: Lead; onDeleted: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      await deleteLead(token, lead.id);
      onDeleted();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the lead.");
      setBusy(false);
    }
  }

  if (!confirming) {
    return (
      <button
        type="button"
        onClick={() => setConfirming(true)}
        className="rounded-lg border border-red-200 bg-white px-2.5 py-1 text-[10px] font-semibold text-red-600 transition hover:bg-red-50"
      >
        Delete
      </button>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1">
      <span className="text-[11px] font-medium text-red-700">Delete this lead and its chat? This cannot be undone.</span>
      <button type="button" onClick={run} disabled={busy} className="flex items-center gap-1 rounded-md bg-red-600 px-2 py-0.5 text-[11px] font-bold text-white transition hover:bg-red-700 disabled:opacity-60">
        {busy && <Spinner className="h-3 w-3" />}
        {busy ? "Deleting..." : "Yes, delete"}
      </button>
      <button type="button" onClick={() => setConfirming(false)} disabled={busy} className="text-[11px] font-semibold text-slate-500 hover:text-slate-800">Cancel</button>
      {error && <span className="basis-full text-[11px] text-red-600">{error}</span>}
    </span>
  );
}

function LeadSummary({ token, lead, onUpdated }: { token: string | null; lead: Lead; onUpdated: () => void }) {
  const noConversation = lead.message_count === 0;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      await generateLeadSummary(token, lead.id);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not write the summary.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-3 rounded-xl border border-indigo-100 bg-indigo-50/60 px-4 py-3">
      <div className="flex items-center justify-between gap-3">
        <p className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-600">
          <svg className="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor"><path d="M10 2l1.8 4.7L16.5 8.5l-4.7 1.8L10 15l-1.8-4.7L3.5 8.5l4.7-1.8L10 2zM15.5 13l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z" /></svg>
          Conversation summary
        </p>
        {!noConversation && (
          <button
            type="button"
            onClick={run}
            disabled={busy}
            className="flex items-center gap-1.5 text-[11px] font-semibold text-indigo-600 transition hover:text-indigo-800 disabled:opacity-50"
          >
            {busy && <Spinner className="h-3 w-3" />}
            {busy ? "Writing..." : lead.conversation_summary ? "Refresh" : "Generate summary"}
          </button>
        )}
      </div>
      {noConversation ? (
        <p className="mt-1.5 text-xs text-slate-400">No conversation with this contact yet, so there is nothing to summarise.</p>
      ) : lead.conversation_summary ? (
        <p className="mt-1.5 whitespace-pre-wrap text-sm leading-6 text-slate-700">{lead.conversation_summary}</p>
      ) : (
        <p className="mt-1.5 text-xs text-slate-400">No summary yet. Click "Generate summary" to write one from this chat.</p>
      )}
      {error && <p className="mt-1.5 text-xs text-red-600">{error}</p>}
    </div>
  );
}

function LeadEditRow({ token, lead, onCancel, onSaved, compact = false }: {
  token: string | null; lead: Lead; onCancel: () => void; onSaved: () => void; compact?: boolean;
}) {
  const [name, setName] = useState(lead.name || "");
  const [email, setEmail] = useState(lead.email || "");
  const [phone, setPhone] = useState(lead.phone || "");
  const [stage, setStage] = useState(lead.stage);
  const [score, setScore] = useState<string>(lead.lead_score ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSave() {
    if (!token) return;
    setSaving(true);
    setError(null);
    try {
      await updateLead(token, lead.id, {
        name: name.trim() || undefined,
        email: email.trim() || undefined,
        phone: phone.trim() || undefined,
        stage,
        ...(score && score !== lead.lead_score ? { lead_score: score as "Hot" | "Warm" | "Cold" } : {}),
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save lead");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className={`flex flex-col gap-3 bg-indigo-50/40 ${compact ? "rounded-2xl p-4" : "px-5 py-4"}`}>
      <div className={`grid grid-cols-1 gap-3 ${compact ? "" : "sm:grid-cols-5"}`}>
        <div>
          <Label>Name</Label>
          <Input type="text" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div>
          <Label>Email</Label>
          <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div>
          <Label>Phone</Label>
          <Input type="text" value={phone} onChange={(e) => setPhone(e.target.value)} />
        </div>
        <div>
          <Label>Stage</Label>
          <Select value={stage} onChange={(e) => setStage(e.target.value)}>
            {LEAD_STAGES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </Select>
        </div>
        <div>
          <Label>Category</Label>
          <Select value={score} onChange={(e) => setScore(e.target.value)}>
            {!lead.lead_score && <option value="">Not scored yet</option>}
            <option value="Hot">🔴 Hot</option>
            <option value="Warm">🟡 Warm</option>
            <option value="Cold">🔵 Cold</option>
          </Select>
        </div>
      </div>
      <FieldError>{error}</FieldError>
      <div className="flex items-center gap-2">
        <Button type="button" loading={saving} onClick={handleSave}>{saving ? "Saving..." : "Save"}</Button>
        <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
      </div>
    </div>
  );
}
