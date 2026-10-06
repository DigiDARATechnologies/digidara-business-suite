import { Bell, CheckCircle2, Flame, PhoneMissed } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

type Notification = { id: number; kind: "lead" | "call" | "failed"; title: string; detail: string; at: string; link: string };

const SEEN_KEY = "digidara-notifications-seen";
const icons = { lead: Flame, call: CheckCircle2, failed: PhoneMissed };

function readSeen(): number {
  try { return Number(localStorage.getItem(SEEN_KEY) || 0); } catch { return 0; }
}
const time = (at: string) => new Date(at.replace(" ", "T")).getTime() || 0;

/** Recent workspace activity; unread = newer than when the bell was last opened. */
export function NotificationBell() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState(readSeen);
  const box = useRef<HTMLDivElement>(null);
  const query = useQuery({
    queryKey: ["notifications"],
    queryFn: async () => (await api.get<{ notifications: Notification[] }>("/notifications")).data.notifications,
    refetchInterval: 30000,
  });
  const items = query.data || [];
  const unread = items.filter((n) => time(n.at) > seen).length;

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  function toggle() {
    setOpen((v) => !v);
    if (!open && items.length) {
      const latest = Math.max(...items.map((n) => time(n.at)));
      try { localStorage.setItem(SEEN_KEY, String(latest)); } catch { /* private mode */ }
      setTimeout(() => setSeen(latest), 1500); // let the user see what was new first
    }
  }

  return (
    <div className="notify-wrap" ref={box}>
      <button className="icon-btn notify-btn" onClick={toggle} aria-label={`Notifications${unread ? `, ${unread} new` : ""}`} aria-expanded={open}>
        <Bell size={18} />
        {unread > 0 && <span className="notify-count">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="notify-panel" role="dialog" aria-label="Notifications">
          <header>Notifications <small>last 7 days</small></header>
          {query.isLoading ? <p className="notify-empty">Loading…</p> : !items.length ? (
            <p className="notify-empty">No call activity in the last 7 days.</p>
          ) : (
            <ul>
              {items.map((n) => {
                const Icon = icons[n.kind] || CheckCircle2;
                return (
                  <li key={n.id}>
                    <button className={`notify-item ${n.kind} ${time(n.at) > seen ? "unread" : ""}`} onClick={() => { setOpen(false); navigate(n.link); }}>
                      <Icon size={16} />
                      <span><b>{n.title}</b><small>{n.detail} · {new Date(n.at.replace(" ", "T")).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</small></span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
