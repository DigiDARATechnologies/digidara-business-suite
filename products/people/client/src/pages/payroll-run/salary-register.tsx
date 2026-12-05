import { useCallback, useEffect, useMemo, useState } from "react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Download, Loader2, Pencil, Printer, RefreshCw, RotateCcw, Save } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { OVERRIDE_KEYS, computeRegister, solveForNet, type OverrideKey } from "@/lib/salary-register-calc";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

type SheetRow = {
    sl_no: number;
    employee_id: number;
    name: string;
    department?: string | null;
    uan: string;
    esi_no: string;
    actual_sal: number;
    days_in_month: number;
    days_worked: number;
    overrides: Partial<Record<OverrideKey, number>>;
};

const compute = computeRegister;

const fmt = (n: number) => (Number.isFinite(n) ? n.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : "0");
const currentMonth = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
};
const monthLabel = (m: string) => new Date(`${m}-01T00:00:00`).toLocaleDateString("en-GB", { month: "long", year: "numeric" });

/** Editable numeric cell: commits on blur/Enter; `null` clears an override. */
function NumCell({ value, overridden, onCommit, width = "w-20" }: {
    value: number; overridden?: boolean; onCommit: (v: number | null) => void; width?: string;
}) {
    const [draft, setDraft] = useState<string | null>(null);
    const commit = () => {
        if (draft === null) return;
        const text = draft.trim();
        setDraft(null);
        if (text === String(value)) return;
        if (text === "") return onCommit(null);
        const n = Number(text.replace(/,/g, ""));
        if (Number.isFinite(n) && n >= 0) onCommit(n);
    };
    return (
        <input
            inputMode="decimal"
            value={draft ?? fmt(value)}
            onFocus={(e) => { setDraft(String(value)); e.currentTarget.select(); }}
            onChange={(e) => setDraft(e.target.value)}
            onBlur={commit}
            onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") setDraft(null); }}
            title={overridden ? "Manually edited — clear the cell to restore the automatic value" : undefined}
            className={`${width} rounded border px-1.5 py-1 text-right text-sm tabular-nums outline-none focus:border-blue-500 focus:bg-white ${
                overridden ? "border-amber-300 bg-amber-50 font-bold text-amber-900" : "border-transparent bg-transparent hover:border-[#D1D5DB]"
            }`}
        />
    );
}

function TextCell({ value, onChange, width, placeholder }: { value: string; onChange: (v: string) => void; width: string; placeholder?: string }) {
    return (
        <input value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder}
            className={`${width} rounded border border-transparent bg-transparent px-1.5 py-1 text-sm outline-none hover:border-[#D1D5DB] focus:border-blue-500 focus:bg-white`} />
    );
}

/** Focused editor for one employee: only real inputs are editable; everything else is a live read-only result. */
function EmployeeEditDialog({ row, month, onClose, onSave, onReset }: {
    row: SheetRow; month: string; onClose: () => void; onSave: (r: SheetRow) => Promise<void>; onReset: () => Promise<void>;
}) {
    const [draft, setDraft] = useState<SheetRow>(row);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const c = computeRegister(draft);
    const hasManual = Object.keys(draft.overrides || {}).some((k) => !["esi_ee", "esi_er"].includes(k));
    const setNum = (key: "actual_sal" | "days_in_month" | "days_worked", v: string) =>
        setDraft((d) => ({ ...d, [key]: v === "" ? 0 : Math.max(0, Number(v) || 0) }));
    const setEsi = (key: "esi_ee" | "esi_er", v: string) => setDraft((d) => {
        const next = { ...d.overrides };
        if (v.trim() === "" || !Number.isFinite(Number(v)) || Number(v) < 0) delete next[key]; else next[key] = Number(v);
        return { ...d, overrides: next };
    });
    const run = async (fn: () => Promise<void>, validate = true) => {
        if (validate) {
            if (draft.days_in_month <= 0) { setError("Days in month must be greater than 0."); return; }
            if (draft.days_worked > draft.days_in_month) { setError("Days worked cannot exceed days in the month."); return; }
        }
        setBusy(true); setError("");
        try { await fn(); } catch (e: any) { setError(e?.message || "Could not save."); } finally { setBusy(false); }
    };
    const lbl = "text-[10px] font-black uppercase tracking-wide text-[#6B7280]";
    const result: [string, number][] = [
        ["Gross wages", c.gross], ["Basic", c.basic], ["DA", c.da], ["HRA", c.hra],
        ["EPF (employee)", c.epf_ee], ["Total deductions", c.total_ded], ["EPF (employer)", c.epf_er],
    ];
    return (
        <Dialog open onOpenChange={(o) => { if (!o && !busy) onClose(); }}>
            <DialogContent className="max-h-[90vh] overflow-y-auto bg-white text-[#1F2937] sm:max-w-xl">
                <DialogHeader>
                    <DialogTitle>Edit salary — {row.name}</DialogTitle>
                    <DialogDescription>{month}. Enter the details below; everything else is calculated.</DialogDescription>
                </DialogHeader>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    <label className="space-y-1"><span className={lbl}>Actual salary (₹)</span>
                        <Input type="number" min="0" value={draft.actual_sal} onChange={(e) => setNum("actual_sal", e.target.value)} /></label>
                    <label className="space-y-1"><span className={lbl}>Days in month</span>
                        <Input type="number" min="1" max="31" value={draft.days_in_month} onChange={(e) => setNum("days_in_month", e.target.value)} /></label>
                    <label className="space-y-1"><span className={lbl}>Days worked</span>
                        <Input type="number" min="0" max="31" step="0.5" value={draft.days_worked} onChange={(e) => setNum("days_worked", e.target.value)} /></label>
                    <label className="space-y-1"><span className={lbl}>UAN</span>
                        <Input value={draft.uan} maxLength={30} onChange={(e) => setDraft({ ...draft, uan: e.target.value })} /></label>
                    <label className="space-y-1"><span className={lbl}>ESI No</span>
                        <Input value={draft.esi_no} maxLength={30} onChange={(e) => setDraft({ ...draft, esi_no: e.target.value })} /></label>
                    <span />
                    <label className="space-y-1"><span className={lbl}>ESI employee (₹)</span>
                        <Input type="number" min="0" placeholder="0" value={draft.overrides?.esi_ee ?? ""} onChange={(e) => setEsi("esi_ee", e.target.value)} /></label>
                    <label className="space-y-1"><span className={lbl}>ESI employer (₹)</span>
                        <Input type="number" min="0" placeholder="0" value={draft.overrides?.esi_er ?? ""} onChange={(e) => setEsi("esi_er", e.target.value)} /></label>
                </div>
                <div className="rounded-xl border border-[#E5E7EB] bg-[#F8F6F1] p-3">
                    <p className={`${lbl} mb-2`}>Calculated</p>
                    <div className="grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-3">
                        {result.map(([l, v]) => (
                            <div key={l} className="flex justify-between"><span className="text-[#6B7280]">{l}</span><b className="tabular-nums">{fmt(v)}</b></div>
                        ))}
                    </div>
                    {hasManual && <p className="mt-2 text-[11px] font-semibold text-amber-700">Some calculated values were edited manually in the sheet. Use “Restore automatic” to clear them.</p>}
                </div>
                <div className="flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4">
                    <div>
                        <span className="text-xs font-black uppercase text-emerald-700">Net salary (editable)</span>
                        <p className="text-[11px] text-emerald-700/80">Type the final amount; gross, basic, DA, HRA and EPF adjust to match.</p>
                    </div>
                    <div className="flex items-center text-2xl font-black text-emerald-700">
                        ₹<NumCell value={c.net} width="w-36" onCommit={(v) => v !== null && setDraft((d) => ({ ...d, ...solveForNet(d, v) }))} />
                    </div>
                </div>
                {error && <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-semibold text-red-700">{error}</p>}
                <DialogFooter className="gap-2">
                    <Button variant="ghost" onClick={() => run(onReset, false)} disabled={busy} className="mr-auto text-[#6B7280]">
                        <RotateCcw className="mr-2 h-4 w-4" /> Restore automatic
                    </Button>
                    <Button variant="outline" onClick={onClose} disabled={busy}>Cancel</Button>
                    <Button onClick={() => run(() => onSave(draft))} disabled={busy} className="bg-blue-600 text-white hover:bg-blue-700">
                        {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />} Save employee
                    </Button>
                </DialogFooter>
            </DialogContent>
        </Dialog>
    );
}

export default function SalaryRegister() {
    const [month, setMonth] = useState(currentMonth());
    const [rows, setRows] = useState<SheetRow[]>([]);
    const [company, setCompany] = useState({ name: "", address: "" });
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [dirty, setDirty] = useState(false);
    const [editing, setEditing] = useState<SheetRow | null>(null);
    const [message, setMessage] = useState<{ type: "ok" | "error"; text: string } | null>(null);

    const load = useCallback(async (target: string) => {
        setLoading(true);
        setMessage(null);
        try {
            const response = await fetchWithAuth(`/api/salary-register?month=${target}`);
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error(result.message || "Could not load the salary register.");
            setRows(result.data.rows);
            setCompany(result.data.company);
            setDirty(false);
        } catch (error: any) {
            setRows([]);
            setMessage({ type: "error", text: error?.message || "Could not load the salary register." });
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => { load(month); }, [month, load]);

    const changeMonth = (value: string) => {
        if (!value || value === month) return;
        if (dirty && !window.confirm("You have unsaved changes. Discard them and switch month?")) return;
        setMonth(value);
    };

    const patch = (employeeId: number, change: Partial<SheetRow>) => {
        setRows((prev) => prev.map((r) => (r.employee_id === employeeId ? { ...r, ...change } : r)));
        setDirty(true);
    };
    const setOverride = (r: SheetRow, key: OverrideKey, value: number | null) => {
        const next = { ...r.overrides };
        if (value === null) delete next[key]; else next[key] = value;
        patch(r.employee_id, { overrides: next });
    };

    const computed = useMemo(() => rows.map((r) => ({ row: r, c: compute(r) })), [rows]);
    const totals = useMemo(() => {
        const t = { actual: 0, dim: 0, worked: 0, gross: 0, basic: 0, da: 0, hra: 0, epf_wages: 0, epf_ee: 0, esi_ee: 0, total_ded: 0, net: 0, epf_er: 0, esi_er: 0 };
        for (const { row, c } of computed) {
            t.actual += row.actual_sal; t.dim += row.days_in_month; t.worked += row.days_worked;
            for (const k of OVERRIDE_KEYS) t[k] += c[k];
        }
        return t;
    }, [computed]);

    const save = async () => {
        setSaving(true);
        setMessage(null);
        try {
            const response = await fetchWithAuth(`/api/salary-register?month=${month}`, {
                method: "PUT",
                body: JSON.stringify({ rows: rows.map(({ employee_id, uan, esi_no, actual_sal, days_in_month, days_worked, overrides }) => ({ employee_id, uan, esi_no, actual_sal, days_in_month, days_worked, overrides })) }),
            });
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error(result.message || "Could not save.");
            setDirty(false);
            setMessage({ type: "ok", text: `Salary register for ${monthLabel(month)} saved.` });
        } catch (error: any) {
            setMessage({ type: "error", text: error?.message || "Could not save." });
        } finally {
            setSaving(false);
        }
    };

    const apiError = async (response: Response, fallback: string) => {
        let body: any = null;
        try { body = await response.json(); } catch { /* non-JSON body */ }
        const text = body?.message || body?.error;
        if (response.status === 403) return "You do not have permission to edit salaries.";
        if (response.status === 401) return "Your session expired. Please sign in again.";
        return text || `${fallback} (error ${response.status})`;
    };

    /** Saves one employee's row. Uses the bulk endpoint with a single row, so other employees are untouched. */
    const saveEmployee = async (updated: SheetRow) => {
        const { employee_id, uan, esi_no, actual_sal, days_in_month, days_worked, overrides } = updated;
        const response = await fetchWithAuth(`/api/salary-register?month=${month}`, {
            method: "PUT",
            body: JSON.stringify({ rows: [{ employee_id, uan, esi_no, actual_sal, days_in_month, days_worked, overrides }] }),
        });
        if (!response.ok) throw new Error(await apiError(response, "Could not save this employee"));
        const result = await response.json().catch(() => null);
        if (!result?.success || !result.saved) throw new Error(result?.message || "Nothing was saved for this employee.");
        setRows((prev) => prev.map((r) => (r.employee_id === employee_id ? { ...r, ...updated } : r)));
        setMessage({ type: "ok", text: `${updated.name}'s salary saved.` });
    };

    const resetEmployee = async (employeeId: number) => {
        if (dirty && !window.confirm("Restoring reloads the sheet and discards other unsaved edits. Continue?")) throw new Error("Cancelled — nothing was changed.");
        const response = await fetchWithAuth(`/api/salary-register/employee/${employeeId}?month=${month}`, {
            method: "PATCH",
            body: JSON.stringify({ reset: true }),
        });
        if (!response.ok) throw new Error(await apiError(response, "Could not restore this employee"));
        await load(month);
        setMessage({ type: "ok", text: "Employee restored to automatic values." });
    };

    const resetOverrides = () => {
        if (!window.confirm("Restore all automatic calculations for this month?")) return;
        setRows((prev) => prev.map((r) => ({ ...r, overrides: {} })));
        setDirty(true);
    };

    const tableRows = () => computed.map(({ row, c }) => [
        row.sl_no, row.uan, row.esi_no, row.name, row.actual_sal, row.days_in_month, row.days_worked,
        c.gross, c.basic, c.da, c.hra, c.epf_wages, c.epf_ee, c.esi_ee, c.total_ded, c.net, c.epf_er, c.esi_er,
    ]);
    const totalRow = () => ["", "", "", "TOTAL", totals.actual, totals.dim, totals.worked, totals.gross, totals.basic, totals.da,
        totals.hra, totals.epf_wages, totals.epf_ee, totals.esi_ee, totals.total_ded, totals.net, totals.epf_er, totals.esi_er];
    const HEADERS = ["SL NO", "UAN", "ESI", "NAME", "ACTUAL SAL", "NO OF DAYS IN THE MONTH", "NO OF DAYS WORKED", "GROSS WAGES",
        "BASIC", "DA", "HRA", "EPF WAGES", "EPF EE", "ESI EE", "TOTAL DED", "NET SAL", "EPF ER", "ESI ER"];

    const exportCsv = () => {
        const esc = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
        const lines = [
            esc(company.name), esc(company.address), "",
            HEADERS.map(esc).join(","),
            ...tableRows().map((r) => r.map(esc).join(",")),
            totalRow().map(esc).join(","),
        ];
        const url = URL.createObjectURL(new Blob(["﻿" + lines.join("\n")], { type: "text/csv;charset=utf-8" }));
        const a = document.createElement("a");
        a.href = url; a.download = `salary_register_${month}.csv`; a.click();
        URL.revokeObjectURL(url);
    };

    const printSheet = () => {
        const w = window.open("", "_blank");
        if (!w) return;
        const cell = (v: unknown, i: number) => `<td style="text-align:${i < 4 && i !== 0 ? "left" : "right"}">${typeof v === "number" && i > 3 ? fmt(v) : String(v ?? "").replace(/</g, "&lt;")}</td>`;
        const esc = (s: string) => s.replace(/</g, "&lt;");
        w.document.write(`<html><head><title>Salary Register ${monthLabel(month)}</title><style>
            body{font-family:Arial,sans-serif;margin:16px}h1{text-align:center;margin:0;font-size:20px}p{text-align:center;margin:4px 0 12px;font-size:12px}
            table{border-collapse:collapse;width:100%;font-size:10px}th,td{border:1px solid #000;padding:3px 4px}th{text-transform:uppercase}
            tr.total td{font-weight:bold}@page{size:landscape}</style></head><body>
            <h1>${esc(company.name)}</h1><p>${esc(company.address)}</p><p><b>Salary register — ${monthLabel(month)}</b></p>
            <table><thead><tr>${HEADERS.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>
            ${tableRows().map((r) => `<tr>${r.map(cell).join("")}</tr>`).join("")}
            <tr class="total">${totalRow().map(cell).join("")}</tr></tbody></table></body></html>`);
        w.document.close();
        w.focus();
        w.print();
    };

    const th = "border border-[#111827] bg-white px-2 py-2 text-left text-[10px] font-black uppercase leading-tight text-[#111827] align-bottom";
    const td = "border border-[#111827]/70 px-0.5 py-0.5";

    return (
        <Layout>
            <div className="min-w-0 space-y-4 pb-12">
                <div className="flex flex-col gap-3 kit-card p-4 md:flex-row md:items-center md:justify-between">
                    <div>
                        <h1 className="text-3xl font-black text-[#1F2937]">Salary Register</h1>
                        <p className="mt-1 text-sm font-medium text-[#6B7280]">
                            Monthly salary sheet. Click any cell to edit — amber cells are manual edits; clear a cell to restore the automatic value.
                        </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                        <Input type="month" value={month} onChange={(e) => changeMonth(e.target.value)} className="h-10 w-44 bg-white" aria-label="Month" />
                        <Button variant="outline" onClick={() => load(month)} className="h-10 rounded-xl bg-white" disabled={loading}>
                            <RefreshCw className={`mr-2 h-4 w-4 ${loading ? "animate-spin" : ""}`} /> Reload
                        </Button>
                        <Button variant="outline" onClick={resetOverrides} className="h-10 rounded-xl bg-white" disabled={loading || !rows.length}>
                            <RotateCcw className="mr-2 h-4 w-4" /> Auto-calculate
                        </Button>
                        <Button variant="outline" onClick={exportCsv} className="h-10 rounded-xl bg-white" disabled={!rows.length}>
                            <Download className="mr-2 h-4 w-4" /> Export
                        </Button>
                        <Button variant="outline" onClick={printSheet} className="h-10 rounded-xl bg-white" disabled={!rows.length}>
                            <Printer className="mr-2 h-4 w-4" /> Print
                        </Button>
                        <Button onClick={save} disabled={saving || !dirty} className="h-10 rounded-xl bg-blue-600 text-white hover:bg-blue-700">
                            {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
                            {dirty ? "Save changes" : "Saved"}
                        </Button>
                    </div>
                </div>

                {message && (
                    <div className={`rounded-xl border px-4 py-3 text-sm font-semibold ${message.type === "ok" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-red-200 bg-red-50 text-red-700"}`}>
                        {message.text}
                    </div>
                )}

                <div className="overflow-x-auto rounded-2xl border border-[#E2E8F0] bg-white shadow-sm">
                    <div className="min-w-[1500px]">
                        <div className="border-b border-[#111827] px-4 py-3 text-center">
                            <h2 className="text-2xl font-black uppercase tracking-wide text-[#111827]">{company.name || "Company"}</h2>
                            {company.address && <p className="mt-1 text-xs font-bold text-[#111827]">{company.address}</p>}
                            <p className="mt-1 text-xs font-semibold text-[#6B7280]">Salary register — {monthLabel(month)}</p>
                        </div>

                        {loading ? (
                            <div className="py-20 text-center"><Loader2 className="mx-auto h-7 w-7 animate-spin text-blue-600" /></div>
                        ) : rows.length === 0 ? (
                            <div className="py-20 text-center text-sm font-medium text-[#6B7280]">No active employees found.</div>
                        ) : (
                            <table className="w-full border-collapse text-sm">
                                <thead>
                                    <tr>
                                        {HEADERS.slice(0, 16).map((h, i) => <th key={h} className={`${th} ${i === 0 ? "w-12" : ""}`}>{h}</th>)}
                                        <th className="w-4 border-0 bg-white" />
                                        {HEADERS.slice(16).map((h) => <th key={h} className={th}>{h}</th>)}
                                    </tr>
                                </thead>
                                <tbody>
                                    {computed.map(({ row: r, c }) => {
                                        const num = (key: OverrideKey) => (
                                            <td className={td}>
                                                <NumCell value={c[key]} overridden={r.overrides?.[key] !== undefined} onCommit={(v) => setOverride(r, key, v)} />
                                            </td>
                                        );
                                        return (
                                            <tr key={r.employee_id} className="hover:bg-blue-50/40">
                                                <td className={`${td} px-2 text-center font-semibold`}>{r.sl_no}</td>
                                                <td className={td}><TextCell value={r.uan} onChange={(v) => patch(r.employee_id, { uan: v })} width="w-32" placeholder="UAN" /></td>
                                                <td className={td}><TextCell value={r.esi_no} onChange={(v) => patch(r.employee_id, { esi_no: v })} width="w-28" placeholder="ESI No" /></td>
                                                <td className={`${td} px-2 font-semibold text-[#111827]`}>
                                                    <button type="button" onClick={() => setEditing(r)} title={`Edit ${r.name}`}
                                                        className="float-right ml-2 rounded p-1 text-[#6B7280] hover:bg-blue-50 hover:text-blue-600">
                                                        <Pencil className="h-3.5 w-3.5" />
                                                    </button>
                                                    {r.name}
                                                    {r.department && <span className="block text-[10px] font-medium text-[#6B7280]">{r.department}</span>}
                                                </td>
                                                <td className={td}><NumCell value={r.actual_sal} onCommit={(v) => patch(r.employee_id, { actual_sal: v ?? 0 })} width="w-24" /></td>
                                                <td className={td}><NumCell value={r.days_in_month} onCommit={(v) => patch(r.employee_id, { days_in_month: v ?? 0 })} width="w-14" /></td>
                                                <td className={td}><NumCell value={r.days_worked} onCommit={(v) => patch(r.employee_id, { days_worked: v ?? 0 })} width="w-14" /></td>
                                                {num("gross")}{num("basic")}{num("da")}{num("hra")}{num("epf_wages")}{num("epf_ee")}{num("esi_ee")}{num("total_ded")}
                                                <td className={td}>
                                                    <NumCell value={c.net} overridden={r.overrides?.net !== undefined} width="w-24"
                                                        onCommit={(v) => (v === null ? setOverride(r, "net", null) : patch(r.employee_id, solveForNet(r, v)))} />
                                                </td>
                                                <td className="w-4 border-0" />
                                                {num("epf_er")}{num("esi_er")}
                                            </tr>
                                        );
                                    })}
                                    <tr className="font-black">
                                        <td className={td} colSpan={3} />
                                        <td className={`${td} px-2`}>TOTAL</td>
                                        {[totals.actual, totals.dim, totals.worked, totals.gross, totals.basic, totals.da, totals.hra, totals.epf_wages, totals.epf_ee, totals.esi_ee, totals.total_ded, totals.net].map((v, i) => (
                                            <td key={i} className={`${td} px-2 text-right tabular-nums`}>{fmt(v)}</td>
                                        ))}
                                        <td className="w-4 border-0" />
                                        <td className={`${td} px-2 text-right tabular-nums`}>{fmt(totals.epf_er)}</td>
                                        <td className={`${td} px-2 text-right tabular-nums`}>{fmt(totals.esi_er)}</td>
                                    </tr>
                                </tbody>
                            </table>
                        )}
                    </div>
                </div>

                <p className="text-xs font-medium text-[#6B7280]">
                    Automatic rules: Gross = Actual Sal × Days Worked ÷ Days in Month · Basic 50% · DA 20% · HRA 30% · EPF Wages = Basic + DA · EPF EE 12% · EPF ER 13% · Net = Gross − Total Deductions. ESI is blank unless you enter it.
                </p>
            </div>
            {editing && (
                <EmployeeEditDialog
                    row={editing}
                    month={monthLabel(month)}
                    onClose={() => setEditing(null)}
                    onSave={async (r) => { await saveEmployee(r); setEditing(null); }}
                    onReset={async () => { await resetEmployee(editing.employee_id); setEditing(null); }}
                />
            )}
        </Layout>
    );
}
