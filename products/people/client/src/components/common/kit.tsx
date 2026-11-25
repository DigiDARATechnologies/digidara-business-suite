import { type ReactNode } from "react";
import { Link } from "wouter";
import { AlertTriangle, ChevronRight, Inbox, Loader2, RefreshCw } from "lucide-react";
import {
    AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
    AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";

/* ───────── Page header ───────── */
export function PageHeader({ title, subtitle, actions, crumbs }: {
    title: string; subtitle?: string; actions?: ReactNode; crumbs?: { label: string; href?: string }[];
}) {
    return (
        <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <div className="min-w-0">
                {crumbs && crumbs.length > 0 && (
                    <nav aria-label="Breadcrumb" className="mb-1 flex items-center gap-1 text-xs text-[#64748B]">
                        {crumbs.map((c, i) => (
                            <span key={c.label} className="flex items-center gap-1">
                                {i > 0 && <ChevronRight className="h-3 w-3 opacity-60" />}
                                {c.href ? <Link href={c.href} className="hover:text-[#1C44C2]">{c.label}</Link> : <span>{c.label}</span>}
                            </span>
                        ))}
                    </nav>
                )}
                <h1 className="truncate text-2xl font-bold tracking-tight text-[#0F172A]">{title}</h1>
                {subtitle && <p className="mt-1 text-sm text-[#64748B]">{subtitle}</p>}
            </div>
            {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
    );
}

/* ───────── Statistic card (clickable when it has an href or onClick) ───────── */
const TONES: Record<string, { bg: string; fg: string; bar: string; fill: string; line: string }> = {
    blue: { bg: "#EBF1FF", fg: "#2456E5", bar: "#2456E5", fill: "#EEF3FF", line: "#CFDDFB" },
    indigo: { bg: "#EEEDFE", fg: "#4F46E5", bar: "#4F46E5", fill: "#F1F0FE", line: "#D8D5FA" },
    cyan: { bg: "#E0F5FA", fg: "#0E8FAE", bar: "#0EA5C6", fill: "#E9F7FB", line: "#BFE6F0" },
    green: { bg: "#E4F6EC", fg: "#12A150", bar: "#12A150", fill: "#EAF7F0", line: "#C2E6D2" },
    amber: { bg: "#FEF3DC", fg: "#B45309", bar: "#D97706", fill: "#FEF6E3", line: "#F5DDA8" },
    red: { bg: "#FDE8E8", fg: "#C62828", bar: "#DC2626", fill: "#FDEEEE", line: "#F6C9C9" },
    slate: { bg: "#EEF2F7", fg: "#475569", bar: "#64748B", fill: "#F1F4F8", line: "#D5DCE6" },
};

export function StatCard({ label, value, icon, tone = "blue", hint, href, onClick, loading }: {
    label: string; value: ReactNode; icon: ReactNode; tone?: keyof typeof TONES; hint?: ReactNode;
    href?: string; onClick?: () => void; loading?: boolean;
}) {
    const t = TONES[tone] || TONES.blue;
    const body = (
        <>
            <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1.5" style={{ background: t.bar }} />
            <div className="flex items-start justify-between gap-3">
                <p className="pt-1 text-[13px] font-semibold uppercase tracking-wide" style={{ color: t.fg }}>{label}</p>
                <span
                    className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl text-white"
                    style={{ background: `linear-gradient(135deg, ${t.bar}, ${t.fg})`, boxShadow: `0 8px 18px ${t.bar}55` }}
                >
                    {icon}
                </span>
            </div>
            {loading ? (
                <div className="kit-skeleton mt-4 h-10 w-24" />
            ) : (
                <p className="mt-3 text-4xl font-extrabold tabular-nums tracking-tight text-[#0B1220]">{value}</p>
            )}
            {hint && <p className="mt-1.5 text-xs font-medium text-[#475569]">{hint}</p>}
        </>
    );
    const cls = "kit-stat relative block w-full overflow-hidden rounded-2xl border p-5 pt-6 text-left";
    const tint = {
        background: `linear-gradient(135deg, ${t.fill} 0%, #FFFFFF 120%)`,
        borderColor: t.line,
        boxShadow: `0 1px 2px rgba(15,23,42,0.06), 0 10px 24px ${t.bar}1F`,
    } as const;
    if (href) return <Link href={href} className={cls} style={tint} aria-label={`${label}: open details`}>{body}</Link>;
    if (onClick) return <button type="button" onClick={onClick} className={cls} style={tint}>{body}</button>;
    return <div className={cls} style={tint}>{body}</div>;
}

/* ───────── Status badge ───────── */
const STATUS: Record<string, string> = {
    paid: "bg-[#E4F6EC] text-[#0E7A3E]", approved: "bg-[#E4F6EC] text-[#0E7A3E]", active: "bg-[#E4F6EC] text-[#0E7A3E]",
    present: "bg-[#E4F6EC] text-[#0E7A3E]", completed: "bg-[#E4F6EC] text-[#0E7A3E]", success: "bg-[#E4F6EC] text-[#0E7A3E]",
    captured: "bg-[#E4F6EC] text-[#0E7A3E]",
    pending: "bg-[#FEF3DC] text-[#9A5B07]", finalized: "bg-[#FEF3DC] text-[#9A5B07]", late: "bg-[#FEF3DC] text-[#9A5B07]",
    created: "bg-[#FEF3DC] text-[#9A5B07]", "in progress": "bg-[#FEF3DC] text-[#9A5B07]",
    rejected: "bg-[#FDE8E8] text-[#B42323]", absent: "bg-[#FDE8E8] text-[#B42323]", failed: "bg-[#FDE8E8] text-[#B42323]",
    inactive: "bg-[#EEF2F7] text-[#475569]", terminated: "bg-[#FDE8E8] text-[#B42323]", cancelled: "bg-[#EEF2F7] text-[#475569]",
    wfh: "bg-[#EEEDFE] text-[#4338CA]", "on leave": "bg-[#E0F5FA] text-[#0B7893]", withdrawn: "bg-[#EEF2F7] text-[#475569]",
};
export function StatusBadge({ status, className = "" }: { status: string; className?: string }) {
    const key = String(status || "").trim().toLowerCase();
    return (
        <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${STATUS[key] || "bg-[#EEF2F7] text-[#475569]"} ${className}`}>
            <span className="h-1.5 w-1.5 rounded-full bg-current" />
            {status || "Unknown"}
        </span>
    );
}

/* ───────── Empty / error / loading states ───────── */
export function EmptyState({ title = "Nothing to show yet", description, action, icon }: {
    title?: string; description?: string; action?: ReactNode; icon?: ReactNode;
}) {
    return (
        <div className="flex flex-col items-center justify-center gap-2 px-6 py-14 text-center">
            <span className="grid h-12 w-12 place-items-center rounded-full bg-[#EBF1FF] text-[#2456E5]">{icon || <Inbox className="h-6 w-6" />}</span>
            <p className="text-sm font-semibold text-[#0F172A]">{title}</p>
            {description && <p className="max-w-sm text-sm text-[#64748B]">{description}</p>}
            {action && <div className="mt-2">{action}</div>}
        </div>
    );
}

export function ErrorState({ message = "We could not load this data.", onRetry }: { message?: string; onRetry?: () => void }) {
    return (
        <div className="flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
            <span className="grid h-12 w-12 place-items-center rounded-full bg-[#FDE8E8] text-[#DC2626]"><AlertTriangle className="h-6 w-6" /></span>
            <p className="text-sm font-semibold text-[#0F172A]">Something went wrong</p>
            <p className="max-w-sm text-sm text-[#64748B]">{message}</p>
            {onRetry && <Button variant="outline" size="sm" onClick={onRetry} className="mt-2"><RefreshCw className="mr-2 h-3.5 w-3.5" /> Try again</Button>}
        </div>
    );
}

export function TableSkeleton({ rows = 6, cols = 5 }: { rows?: number; cols?: number }) {
    return (
        <div className="space-y-3 p-5" aria-busy="true" aria-label="Loading">
            {Array.from({ length: rows }).map((_, r) => (
                <div key={r} className="flex gap-4">
                    {Array.from({ length: cols }).map((__, c) => <div key={c} className="kit-skeleton h-5 flex-1" />)}
                </div>
            ))}
        </div>
    );
}

export function CardSkeleton({ height = 220 }: { height?: number }) {
    return <div className="kit-skeleton w-full" style={{ height }} aria-busy="true" aria-label="Loading" />;
}

/* ───────── Chart container ───────── */
export function ChartCard({ title, subtitle, action, loading, error, empty, emptyText = "No data for this period.", children, className = "" }: {
    title: string; subtitle?: string; action?: ReactNode; loading?: boolean; error?: string | null; empty?: boolean;
    emptyText?: string; children: ReactNode; className?: string;
}) {
    return (
        <section className={`kit-card flex flex-col ${className}`}>
            <header className="flex items-start justify-between gap-3 px-5 pt-5">
                <div>
                    <h3 className="text-[15px] font-semibold text-[#0F172A]">{title}</h3>
                    {subtitle && <p className="mt-0.5 text-xs text-[#64748B]">{subtitle}</p>}
                </div>
                {action}
            </header>
            <div className="min-h-0 flex-1 p-5">
                {loading ? <CardSkeleton height={220} /> : error ? <ErrorState message={error} /> : empty ? <EmptyState title="No data" description={emptyText} /> : children}
            </div>
        </section>
    );
}

/* ───────── Confirmation dialog ───────── */
export function ConfirmDialog({ open, onOpenChange, title, description, confirmLabel = "Confirm", tone = "default", busy, onConfirm }: {
    open: boolean; onOpenChange: (open: boolean) => void; title: string; description?: ReactNode;
    confirmLabel?: string; tone?: "default" | "danger"; busy?: boolean; onConfirm: () => void | Promise<void>;
}) {
    return (
        <AlertDialog open={open} onOpenChange={(o) => { if (!busy) onOpenChange(o); }}>
            <AlertDialogContent className="bg-white">
                <AlertDialogHeader>
                    <AlertDialogTitle>{title}</AlertDialogTitle>
                    {description && <AlertDialogDescription>{description}</AlertDialogDescription>}
                </AlertDialogHeader>
                <AlertDialogFooter>
                    <AlertDialogCancel disabled={busy}>Cancel</AlertDialogCancel>
                    <AlertDialogAction
                        disabled={busy}
                        onClick={(e) => { e.preventDefault(); void onConfirm(); }}
                        className={tone === "danger" ? "bg-red-600 text-white hover:bg-red-700" : "bg-[#2456E5] text-white hover:bg-[#1C44C2]"}
                    >
                        {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}{confirmLabel}
                    </AlertDialogAction>
                </AlertDialogFooter>
            </AlertDialogContent>
        </AlertDialog>
    );
}
