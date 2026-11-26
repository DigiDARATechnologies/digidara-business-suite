import { Activity, Globe, Headphones, History, Megaphone, PhoneCall, PhoneIncoming, Radio, Sheet, Users } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useCallLogs } from "../api/calls";
import { useCampaigns } from "../api/campaigns";
import { useCustomers } from "../api/customers";
import { LiveDuration } from "../components/ui/LiveDuration";
import { Skeleton } from "../components/ui/Skeleton";
import { Kpi, KpiRow, PageHeader, initials } from "../components/ux/Ux";
import type { CallLog } from "../types";
import { isLiveStatus } from "../utils/statusBadge";
import "./LiveCalls.css";

function connected(call: CallLog) {
  const s = (call.call_status || call.status || "").toLowerCase();
  return s === "in-progress" || s === "answered" || s === "ongoing";
}

function Turns({ text }: { text?: string | null }) {
  const end = useRef<HTMLDivElement>(null);
  const lines = (text || "").split("\n").filter(Boolean);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [lines.length]);
  if (!lines.length) return <p className="live-waiting"><span className="live-dot" />Waiting for the first words…</p>;
  return (
    <div className="live-turns">
      {lines.map((line, i) => {
        const ai = /^assistant:/i.test(line);
        const user = /^(user|customer):/i.test(line);
        return (
          <div key={i} className={`live-turn ${ai ? "ai" : user ? "user" : "note"}`}>
            <b>{ai ? "AI agent" : user ? "Customer" : "Note"}</b>
            <p>{line.replace(/^(assistant|user|customer):\s*/i, "")}</p>
          </div>
        );
      })}
      <div ref={end} />
    </div>
  );
}

export function LiveOperations() {
  const navigate = useNavigate();
  const calls = useCallLogs(2000);
  const customers = useCustomers();
  const campaigns = useCampaigns();
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const live = useMemo(
    () => (calls.data || []).filter((x) => isLiveStatus(x.status, x.call_status, x.created_at)),
    [calls.data],
  );
  const people = useMemo(() => new Map((customers.data || []).map((c) => [c.id, c])), [customers.data]);
  const campaignNames = useMemo(() => new Map((campaigns.data || []).map((c) => [c.id, c.campaign_name])), [campaigns.data]);

  if (calls.isLoading) return <Skeleton className="h-[70vh]" />;

  const selected = live.find((x) => x.id === selectedId) || live[0];
  const nameOf = (c: CallLog) => people.get(c.customer_id || 0)?.name || `Customer #${c.customer_id ?? "—"}`;
  const connectedCount = live.filter(connected).length;

  return (
    <div className="live-page">
      <PageHeader
        title="Live Calls"
        subtitle="Watch conversations as they happen. Updates every two seconds."
        actions={<button type="button" className="ux-btn" onClick={() => navigate("/calls")}><History size={16} />Call history</button>}
      />

      <KpiRow cols={5}>
        <Kpi icon={Radio} tone="rose" label="Active calls" value={live.length} />
        <Kpi icon={Headphones} tone="green" label="Connected" value={connectedCount} />
        <Kpi icon={PhoneIncoming} tone="amber" label="Ringing / dialling" value={live.length - connectedCount} />
        <Kpi icon={Globe} tone="blue" label="English" value={live.filter((x) => x.language === "english").length} />
        <Kpi icon={Globe} tone="violet" label="Tamil" value={live.filter((x) => x.language === "tamil").length} />
      </KpiRow>

      {!live.length ? (
        <section className="ux-card live-empty">
          <span className="live-empty-icon"><Radio size={26} /></span>
          <h2>No calls are live right now</h2>
          <p>When your AI agent is on a call, it appears here with a live transcript. Finished calls move to Call History automatically.</p>
          <div>
            <button type="button" className="ux-btn ux-btn-primary" onClick={() => navigate("/customers")}><PhoneCall size={16} />Call a customer</button>
            <button type="button" className="ux-btn" onClick={() => navigate("/bulk-calling")}><Sheet size={16} />Start bulk calling</button>
          </div>
        </section>
      ) : (
        <section className="live-layout-2">
          <aside className="ux-card live-list">
            <div className="ux-card-head"><h2>Active conversations <span className="ux-pill tone-rose">{live.length}</span></h2></div>
            {live.map((call) => (
              <button key={call.id} type="button" className={`live-item ${selected?.id === call.id ? "active" : ""}`} onClick={() => setSelectedId(call.id)}>
                <span className="ux-avatar">{initials(nameOf(call))}</span>
                <span className="live-item-text">
                  <b>{nameOf(call)}</b>
                  <small>{call.campaign_id ? campaignNames.get(call.campaign_id) || "Campaign" : "No campaign"}</small>
                </span>
                <span className="live-item-meta">
                  <span className={`ux-pill dot ${connected(call) ? "tone-green" : "tone-amber"}`}>{connected(call) ? "Live" : "Ringing"}</span>
                  <small><LiveDuration createdAt={call.created_at} /></small>
                </span>
              </button>
            ))}
          </aside>

          {selected && (
            <article className="ux-card live-focus">
              <header className="live-focus-head">
                <span className="ux-avatar lg">{initials(nameOf(selected))}</span>
                <div>
                  <h2>{nameOf(selected)}</h2>
                  <p>
                    {people.get(selected.customer_id || 0)?.phone || "No phone"}
                    {" · "}
                    <Megaphone size={13} /> {selected.campaign_id ? campaignNames.get(selected.campaign_id) || "Campaign" : "No campaign"}
                  </p>
                </div>
                <div className="live-focus-timer">
                  <span className={`ux-pill dot ${connected(selected) ? "tone-green" : "tone-amber"}`}>{connected(selected) ? "Connected" : "Ringing"}</span>
                  <b><LiveDuration createdAt={selected.created_at} /></b>
                </div>
              </header>

              <div className={`live-wave ${connected(selected) ? "on" : ""}`} aria-label="Live audio activity">
                {Array.from({ length: 48 }, (_, i) => <i key={i} style={{ animationDelay: `${(i % 12) * 0.08}s`, height: `${20 + Math.abs(Math.sin(i * 0.7)) * 70}%` }} />)}
              </div>

              <dl className="live-stats">
                <div><dt><Globe size={15} />Language</dt><dd className="cap">{selected.language || "—"}</dd></div>
                <div><dt><Activity size={15} />Avg. reply time</dt><dd>{selected.avg_response_latency_ms ? `${Math.round(selected.avg_response_latency_ms)} ms` : "Measuring…"}</dd></div>
                <div><dt><Users size={15} />Interruptions</dt><dd>{selected.interruption_count ?? 0}</dd></div>
                <div><dt><PhoneCall size={15} />Direction</dt><dd className="cap">{selected.call_direction || "—"}</dd></div>
              </dl>

              <h3 className="live-section-title">Live transcript</h3>
              <Turns text={selected.transcript} />
            </article>
          )}
        </section>
      )}
    </div>
  );
}
