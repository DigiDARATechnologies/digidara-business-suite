"use client";

import { ReactNode, useId, useRef, useState } from "react";

/* Theme-aware visual kit for the Overview and Billing pages.
   Colours come from the CSS-variable tokens in app/globals.css
   (text-fg, bg-surface, border-line …) so every label stays legible in both
   the light and dark themes. One hue family (indigo -> fuchsia); single-
   measure charts, so the title names the series; every mark has a hover
   tooltip and the same data is available in the tables beside them. */

const A1 = "var(--accent-1)";
const A2 = "var(--accent-2)";

export function Glass({ className = "", children }: { className?: string; children: ReactNode }) {
  return (
    <div className={`relative overflow-hidden rounded-2xl border border-line bg-surface shadow-card backdrop-blur-xl ${className}`}>
      {children}
    </div>
  );
}

export function Panel({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Glass className={`p-5 ${className}`}>
      <div className="mb-5 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-fg">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-fg-3">{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </Glass>
  );
}

export function EmptyNote({ children }: { children: ReactNode }) {
  return <p className="rounded-xl border border-dashed border-line py-8 text-center text-xs text-fg-3">{children}</p>;
}

/* ── geometry helpers ─────────────────────────────────────────────── */

function niceMax(max: number): number {
  if (max <= 4) return 4;
  const pow = Math.pow(10, Math.floor(Math.log10(max)));
  const n = max / pow;
  const step = n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10;
  return step * pow;
}

function smoothPath(pts: [number, number][]): string {
  if (pts.length === 0) return "";
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1];
    const [x1, y1] = pts[i];
    const cx = (x0 + x1) / 2;
    d += ` C${cx},${y0} ${cx},${y1} ${x1},${y1}`; // horizontal tangents: never overshoots the data
  }
  return d;
}

function shortDate(iso: string): string {
  return new Date(iso + "T00:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

/* ── Area chart with crosshair tooltip ────────────────────────────── */

export function AreaChart({
  points,
  format = (n) => n.toLocaleString(),
  unit,
  height = 240,
}: {
  points: { date: string; value: number }[];
  format?: (n: number) => string;
  unit: string;
  height?: number;
}) {
  const uid = useId().replace(/:/g, "");
  const ref = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const W = 1000;
  const H = 240;
  const top = niceMax(Math.max(0, ...points.map((p) => p.value)));
  const total = points.reduce((s, p) => s + p.value, 0);

  if (total === 0) {
    return (
      <div className="flex items-center justify-center rounded-xl border border-dashed border-line text-xs text-fg-3" style={{ height }}>
        No {unit} in this period yet
      </div>
    );
  }

  const n = points.length;
  const xAt = (i: number) => (n === 1 ? W / 2 : (i / (n - 1)) * W);
  const yAt = (v: number) => H - 6 - (v / top) * (H - 18);
  const pts: [number, number][] = points.map((p, i) => [xAt(i), yAt(p.value)]);
  const line = smoothPath(pts);
  const area = `${line} L${xAt(n - 1)},${H} L${xAt(0)},${H} Z`;
  const ticks = [top, top / 2, 0];
  const active = hover !== null ? points[hover] : null;

  function onMove(e: React.MouseEvent) {
    const box = ref.current?.getBoundingClientRect();
    if (!box) return;
    const ratio = Math.min(1, Math.max(0, (e.clientX - box.left) / box.width));
    setHover(n === 1 ? 0 : Math.round(ratio * (n - 1)));
  }

  return (
    <div>
      <div className="flex gap-3" style={{ height }}>
        <div className="flex w-10 shrink-0 flex-col justify-between pb-0.5 text-right text-[10px] tabular-nums text-fg-3">
          {ticks.map((t) => (
            <span key={t}>{format(Math.round(t))}</span>
          ))}
        </div>
        <div ref={ref} className="relative flex-1" onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
          <div aria-hidden className="absolute inset-0 flex flex-col justify-between">
            {ticks.map((t) => (
              <div key={t} className="border-t border-dashed border-line" />
            ))}
          </div>
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="absolute inset-0 h-full w-full overflow-visible">
            <defs>
              <linearGradient id={`${uid}f`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" style={{ stopColor: A1 }} stopOpacity="0.4" />
                <stop offset="100%" style={{ stopColor: A1 }} stopOpacity="0" />
              </linearGradient>
              <linearGradient id={`${uid}s`} x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" style={{ stopColor: A1 }} />
                <stop offset="100%" style={{ stopColor: A2 }} />
              </linearGradient>
            </defs>
            <path d={area} fill={`url(#${uid}f)`} />
            <path d={line} fill="none" stroke={`url(#${uid}s)`} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
          </svg>
          {active && hover !== null && (
            <>
              <div aria-hidden className="pointer-events-none absolute bottom-0 top-0 w-px bg-fg-3/40" style={{ left: `${(xAt(hover) / W) * 100}%` }} />
              <div
                aria-hidden
                className="pointer-events-none absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-fuchsia-500 shadow-[0_0_12px_2px_rgba(192,38,211,0.45)] dark:border-[#0b0b22]"
                style={{ left: `${(xAt(hover) / W) * 100}%`, top: `${(yAt(active.value) / H) * 100}%` }}
              />
              {/* Tooltip is a fixed dark bubble in both themes, so its text is always legible. */}
              <div
                className="pointer-events-none absolute z-10 whitespace-nowrap rounded-lg border border-white/10 bg-[#14142f] px-3 py-2 text-[11px] text-slate-300 shadow-xl"
                style={{
                  left: `${Math.min(88, Math.max(12, (xAt(hover) / W) * 100))}%`,
                  top: 0,
                  transform: "translate(-50%, -110%)",
                }}
              >
                <span className="block text-[10px] text-slate-400">{shortDate(active.date)}</span>
                <span className="text-sm font-bold tabular-nums text-white">{format(active.value)}</span> {unit}
              </div>
            </>
          )}
        </div>
      </div>
      <div className="ml-[3.25rem] mt-2 flex justify-between text-[10px] text-fg-3">
        <span>{shortDate(points[0].date)}</span>
        <span>{shortDate(points[Math.floor(n / 2)].date)}</span>
        <span>{shortDate(points[n - 1].date)}</span>
      </div>
    </div>
  );
}

/* ── Sparkline (inside stat cards) ────────────────────────────────── */

export function Sparkline({ values }: { values: number[] }) {
  const uid = useId().replace(/:/g, "");
  const max = Math.max(...values, 0);
  if (values.length < 2 || max === 0) return <div className="h-9" aria-hidden />;
  const W = 120;
  const H = 36;
  const pts: [number, number][] = values.map((v, i) => [(i / (values.length - 1)) * W, H - 3 - (v / max) * (H - 8)]);
  const line = smoothPath(pts);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="h-9 w-full" aria-hidden>
      <defs>
        <linearGradient id={uid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" style={{ stopColor: A1 }} stopOpacity="0.3" />
          <stop offset="100%" style={{ stopColor: A1 }} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={`${line} L${W},${H} L0,${H} Z`} fill={`url(#${uid})`} />
      <path d={line} fill="none" style={{ stroke: A1 }} strokeWidth={1.8} strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

/* ── Ring gauge ───────────────────────────────────────────────────── */

export function Ring({ percent, size = 148, children }: { percent: number; size?: number; children?: ReactNode }) {
  const uid = useId().replace(/:/g, "");
  const stroke = 11;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const p = Math.min(100, Math.max(0, percent));
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <defs>
          <linearGradient id={uid} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" style={{ stopColor: A1 }} />
            <stop offset="100%" style={{ stopColor: A2 }} />
          </linearGradient>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" style={{ stroke: "var(--c-track)" }} strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={`url(#${uid})`}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - p / 100)}
          style={{ transition: "stroke-dashoffset 0.8s ease" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">{children}</div>
    </div>
  );
}

/* ── Horizontal bars ──────────────────────────────────────────────── */

export function HBars({ items, empty = "Nothing yet" }: { items: { key: string; label: ReactNode; value: number }[]; empty?: string }) {
  const max = Math.max(0, ...items.map((i) => i.value));
  const sum = items.reduce((s, i) => s + i.value, 0);
  if (max === 0) return <EmptyNote>{empty}</EmptyNote>;
  return (
    <ul className="flex flex-col gap-3.5">
      {items.map((i) => (
        <li key={i.key} className="text-xs">
          <div className="mb-1.5 flex items-center justify-between">
            <span className="flex min-w-0 items-center gap-2 truncate text-fg-2">{i.label}</span>
            <span className="font-semibold tabular-nums text-fg">
              {i.value.toLocaleString()}
              <span className="ml-1.5 font-normal text-fg-3">{sum ? Math.round((i.value / sum) * 100) : 0}%</span>
            </span>
          </div>
          <span className="block h-2 overflow-hidden rounded-full bg-track">
            <span
              className="block h-full rounded-full bg-gradient-to-r from-indigo-500 to-fuchsia-500"
              style={{ width: `${Math.max(2, (i.value / max) * 100)}%` }}
            />
          </span>
        </li>
      ))}
    </ul>
  );
}

/* ── Stat card, delta, controls ───────────────────────────────────── */

export function Delta({ current, previous }: { current: number; previous: number }) {
  if (previous === 0 && current === 0) return <span className="text-[11px] text-fg-3">no change</span>;
  if (previous === 0) return <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">▲ new this period</span>;
  const pct = Math.round(((current - previous) / previous) * 100);
  if (pct === 0) return <span className="text-[11px] text-fg-3">flat vs previous</span>;
  // Arrow + sign carry the meaning, never colour alone.
  return (
    <span className={`text-[11px] font-semibold ${pct > 0 ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"}`}>
      {pct > 0 ? "▲" : "▼"} {Math.abs(pct)}% <span className="font-normal text-fg-3">vs previous</span>
    </span>
  );
}

export function StatCard({
  label,
  value,
  hint,
  icon,
  spark,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon: ReactNode;
  spark?: number[];
}) {
  return (
    <Glass className="p-4 transition hover:bg-hover">
      <div className="flex items-center justify-between">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-fg-3">{label}</p>
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-600 ring-1 ring-line dark:text-indigo-200">
          {icon}
        </span>
      </div>
      <p className="mt-3 text-3xl font-black tabular-nums tracking-tight text-fg">{value}</p>
      <div className="mt-1 min-h-[1rem]">{hint}</div>
      {spark && <div className="-mb-1 mt-3">{<Sparkline values={spark} />}</div>}
    </Glass>
  );
}

export function RangeSelect({ value, onChange }: { value: number; onChange: (d: number) => void }) {
  return (
    <div className="inline-flex rounded-xl border border-line bg-surface p-0.5 text-xs font-semibold">
      {[7, 30, 90].map((d) => (
        <button
          key={d}
          type="button"
          onClick={() => onChange(d)}
          className={`rounded-lg px-3 py-1.5 transition ${
            value === d ? "bg-gradient-to-r from-indigo-500 to-fuchsia-600 text-white shadow-md shadow-indigo-500/30" : "text-fg-3 hover:text-fg"
          }`}
        >
          {d}d
        </button>
      ))}
    </div>
  );
}

export function Tabs<T extends string>({
  value,
  onChange,
  items,
}: {
  value: T;
  onChange: (v: T) => void;
  items: { id: T; label: string }[];
}) {
  return (
    <div className="inline-flex rounded-xl border border-line bg-surface p-0.5 text-xs font-semibold">
      {items.map((m) => (
        <button
          key={m.id}
          type="button"
          onClick={() => onChange(m.id)}
          className={`rounded-lg px-3 py-1.5 transition ${value === m.id ? "bg-fg text-canvas" : "text-fg-3 hover:text-fg"}`}
        >
          {m.label}
        </button>
      ))}
    </div>
  );
}

export const ICONS = {
  chat: (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z" />
    </svg>
  ),
  users: (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M17 20h5v-1a4 4 0 00-3-3.87M9 20H4v-1a4 4 0 013-3.87m5-5.13a4 4 0 100-8 4 4 0 000 8zm6 3a4 4 0 10-8 0h8z" />
    </svg>
  ),
  flame: (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 3c1 3-2 4-2 7a2 2 0 004 0c0-1-.5-1.5-.5-1.5S17 10 17 14a5 5 0 01-10 0c0-5 4-6 5-11z" />
    </svg>
  ),
  bolt: (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M13 2L4 14h7l-1 8 9-12h-7l1-8z" />
    </svg>
  ),
};
