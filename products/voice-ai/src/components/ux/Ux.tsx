import { ChevronLeft, ChevronRight, MoreHorizontal } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import type { CallLog } from "../../types";
import { isConversation } from "../../utils/leads";

export type Tone = "blue" | "green" | "violet" | "rose" | "amber" | "teal";

/** Page title, subtitle and the action buttons on the right. */
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="ux-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {actions && <div className="ux-actions">{actions}</div>}
    </header>
  );
}

/** KPI tile: tinted icon square, label, big value, optional sub line or flag. */
export function Kpi({ icon: Icon, tone, label, value, sub, flag }: {
  icon: LucideIcon; tone: Tone; label: string; value: ReactNode; sub?: ReactNode; flag?: ReactNode;
}) {
  return (
    <article className="ux-kpi">
      <span className={`ux-kpi-icon tone-${tone}`} aria-hidden="true"><Icon size={24} /></span>
      <div className="ux-kpi-body">
        <small>{label}</small>
        <strong>{value}</strong>
        {sub && <em>{sub}</em>}
        {flag}
      </div>
    </article>
  );
}

export function KpiRow({ cols, children }: { cols: number; children: ReactNode }) {
  return <section className="ux-kpis" style={{ ["--kpi-cols" as string]: cols }}>{children}</section>;
}

export function UxCard({ title, icon: Icon, actions, children, className = "" }: {
  title?: ReactNode; icon?: LucideIcon; actions?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={`ux-card ${className}`}>
      {(title || actions) && (
        <div className="ux-card-head">
          {title && <h2>{Icon && <Icon size={20} />}{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function Empty({ icon: Icon, title, text }: { icon?: LucideIcon; title: string; text?: string }) {
  return (
    <div className="ux-empty">
      {Icon && <Icon size={26} />}
      <b>{title}</b>
      {text && <span>{text}</span>}
    </div>
  );
}

export function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).map((part) => part[0]).slice(0, 2).join("").toUpperCase() || "?";
}

/** Numbered pagination: 1 2 3 … last, with previous/next arrows. */
export function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (page: number) => void }) {
  const shown = new Set([1, pages, page - 1, page, page + 1].filter((n) => n >= 1 && n <= pages));
  const list = [...shown].sort((a, b) => a - b);
  return (
    <div className="ux-pages">
      <button type="button" aria-label="Previous page" disabled={page <= 1} onClick={() => onPage(page - 1)}><ChevronLeft size={16} /></button>
      {list.map((n, i) => (
        <span key={n} style={{ display: "contents" }}>
          {i > 0 && n - list[i - 1] > 1 && <span>…</span>}
          <button type="button" className={n === page ? "active" : ""} aria-current={n === page ? "page" : undefined} onClick={() => onPage(n)}>{n}</button>
        </span>
      ))}
      <button type="button" aria-label="Next page" disabled={page >= pages} onClick={() => onPage(page + 1)}><ChevronRight size={16} /></button>
    </div>
  );
}

/** "…" button with a small dropdown of actions. Closes on outside click or Escape. */
export function MoreMenu({ label, items }: { label: string; items: Array<{ label: string; icon?: LucideIcon; onClick: () => void; danger?: boolean }> }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent | KeyboardEvent) => {
      if (event instanceof KeyboardEvent ? event.key === "Escape" : !ref.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", close); };
  }, [open]);
  return (
    <div className="ux-menu-wrap" ref={ref}>
      <button type="button" className="ux-icon-btn" aria-label={label} aria-haspopup="menu" aria-expanded={open} onClick={(e) => { e.stopPropagation(); setOpen((v) => !v); }}>
        <MoreHorizontal size={18} />
      </button>
      {open && (
        <div className="ux-menu" role="menu" onClick={(e) => e.stopPropagation()}>
          {items.map((item) => (
            <button key={item.label} type="button" role="menuitem" className={item.danger ? "danger" : ""} onClick={() => { setOpen(false); item.onClick(); }}>
              {item.icon && <item.icon size={16} />}{item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Download rows as a CSV file (Excel opens it directly). */
export function downloadCsv(filename: string, headers: string[], rows: Array<Array<string | number | null | undefined>>) {
  const cell = (v: string | number | null | undefined) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const csv = [headers, ...rows].map((r) => r.map(cell).join(",")).join("\n");
  const url = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `${filename}-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

/** Parse the API's "YYYY-MM-DD HH:MM:SS" / ISO timestamps. */
export function parseDate(value?: string | null): Date | null {
  if (!value) return null;
  const d = new Date(value.includes("T") ? value : value.replace(" ", "T"));
  return Number.isNaN(d.getTime()) ? null : d;
}

/** "Today, 10:45 AM" / "Yesterday" / "3 days ago" / "12 Nov". */
export function relativeDay(value?: string | null): string {
  const d = parseDate(value);
  if (!d) return "Not contacted";
  const today = new Date();
  const startOf = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const days = Math.round((startOf(today) - startOf(d)) / 86_400_000);
  const time = d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  if (days === 0) return `Today, ${time}`;
  if (days === 1) return "Yesterday";
  if (days > 1 && days < 7) return `${days} days ago`;
  if (days < 0) return d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) + `, ${time}`;
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: d.getFullYear() === today.getFullYear() ? undefined : "numeric" });
}

/** A call where the customer actually talked (see utils/leads isConversation). */
export function isAnswered(call: CallLog): boolean {
  return isConversation(call);
}

/** Hot or warm lead from the AI's qualification of the call. */
export function isQualified(call: { qualification?: string | null }): boolean {
  return call.qualification === "hot" || call.qualification === "warm";
}

/** "English" / "Tamil" / "Bilingual" from the languages seen on a set of calls. */
export function languageLabel(languages: Array<string | null | undefined>): string | null {
  const set = new Set(languages.filter(Boolean).map((l) => String(l).toLowerCase()));
  if (set.has("english") && set.has("tamil")) return "Bilingual";
  if (set.has("tamil")) return "Tamil";
  if (set.has("english")) return "English";
  return null;
}
