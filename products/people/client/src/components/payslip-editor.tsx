import { useEffect, useMemo, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Download, Loader2, Plus, RotateCcw, Trash2 } from "lucide-react";
import { downloadPayslip, type PayslipDownloadData, type PayslipLine } from "@/lib/payslip-download";
import { toast } from "sonner";

const inr = (n: number) => `₹${Number(n || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const monthTitle = (m: string) => {
    const match = /^(\d{4})-(\d{2})$/.exec(m || "");
    return match ? new Date(Number(match[1]), Number(match[2]) - 1, 1).toLocaleDateString("en-IN", { month: "long", year: "numeric" }) : m;
};

function Lines({ title, tone, lines, onChange }: {
    title: string; tone: string; lines: PayslipLine[]; onChange: (next: PayslipLine[]) => void;
}) {
    const set = (i: number, patch: Partial<PayslipLine>) => onChange(lines.map((l, k) => (k === i ? { ...l, ...patch } : l)));
    return (
        <div className="space-y-2">
            <div className="flex items-center justify-between">
                <h4 className={`text-xs font-bold uppercase tracking-wider ${tone}`}>{title}</h4>
                <button type="button" onClick={() => onChange([...lines, { label: "", amount: 0 }])}
                    className="flex items-center gap-1 text-xs font-semibold text-blue-700 hover:underline">
                    <Plus className="h-3.5 w-3.5" /> Add line
                </button>
            </div>
            {lines.length === 0 && <p className="text-xs text-[#6B7280]">No lines.</p>}
            {lines.map((l, i) => (
                <div key={i} className="flex items-center gap-2">
                    <Input value={l.label} placeholder="Description" onChange={(e) => set(i, { label: e.target.value })} className="h-10 flex-1 bg-white" />
                    <Input type="number" min="0" step="0.01" value={l.amount} onChange={(e) => set(i, { amount: Math.max(0, Number(e.target.value) || 0) })} className="h-10 w-32 bg-white text-right" />
                    <button type="button" onClick={() => onChange(lines.filter((_, k) => k !== i))} aria-label="Remove line"
                        className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-[#E5E7EB] text-[#6B7280] hover:border-red-300 hover:bg-red-50 hover:text-red-600">
                        <Trash2 className="h-4 w-4" />
                    </button>
                </div>
            ))}
        </div>
    );
}

/** Editable payslip: the admin can adjust any line, then print or save the payslip as PDF. Edits change the document only, never the stored payroll. */
export function PayslipEditorDialog({ open, onClose, initial }: {
    open: boolean; onClose: () => void; initial: PayslipDownloadData | null;
}) {
    const [data, setData] = useState<PayslipDownloadData | null>(initial);
    const [busy, setBusy] = useState(false);

    useEffect(() => { if (open) setData(initial); }, [open, initial]);

    const totals = useMemo(() => {
        const sum = (l: PayslipLine[]) => (l || []).reduce((t, x) => t + Number(x.amount || 0), 0);
        const gross = data ? sum(data.earnings) : 0;
        const ded = data ? sum(data.deductions) : 0;
        return { gross, ded, net: gross - ded };
    }, [data]);

    if (!data) return null;
    const patch = (p: Partial<PayslipDownloadData>) => setData((d) => (d ? { ...d, ...p } : d));
    const edited = JSON.stringify(data) !== JSON.stringify(initial);

    const print = async () => {
        if (totals.net < 0) { toast.error("Deductions are higher than earnings. Correct the amounts first."); return; }
        setBusy(true);
        try {
            await downloadPayslip({ ...data, earnings: data.earnings.filter((l) => l.label.trim()), deductions: data.deductions.filter((l) => l.label.trim()), netSalary: totals.net });
            toast.success("Payslip ready", { description: "Choose Save as PDF in the print window." });
        } catch (e) {
            toast.error(e instanceof Error ? e.message : "Unable to prepare the payslip.");
        } finally {
            setBusy(false);
        }
    };

    const label = "text-[11px] font-bold uppercase tracking-wide text-[#6B7280]";
    return (
        <Dialog open={open} onOpenChange={(o) => { if (!o && !busy) onClose(); }}>
            <DialogContent className="max-h-[92vh] overflow-y-auto bg-white text-[#1F2937] sm:max-w-2xl">
                <DialogHeader>
                    <DialogTitle>Payslip — {data.employeeName}</DialogTitle>
                    <DialogDescription>{monthTitle(data.month)}. Change anything below, then print or save as PDF. Edits apply to this payslip copy only.</DialogDescription>
                </DialogHeader>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <label className="space-y-1"><span className={label}>Employee name</span>
                        <Input value={data.employeeName} onChange={(e) => patch({ employeeName: e.target.value })} className="bg-white" /></label>
                    <label className="space-y-1"><span className={label}>Designation / department</span>
                        <Input value={data.department || ""} onChange={(e) => patch({ department: e.target.value })} className="bg-white" /></label>
                    <label className="space-y-1"><span className={label}>Payment date</span>
                        <Input type="date" value={(data.paymentDate || "").slice(0, 10)} onChange={(e) => patch({ paymentDate: e.target.value })} className="bg-white" /></label>
                    <label className="space-y-1"><span className={label}>Days worked</span>
                        <Input value={data.daysWorked || ""} placeholder="e.g. 30 of 30" onChange={(e) => patch({ daysWorked: e.target.value })} className="bg-white" /></label>
                    <label className="space-y-1"><span className={label}>UAN (PF No.)</span>
                        <Input value={data.uan || ""} onChange={(e) => patch({ uan: e.target.value })} className="bg-white" /></label>
                    <label className="space-y-1"><span className={label}>ESI No.</span>
                        <Input value={data.esiNo || ""} onChange={(e) => patch({ esiNo: e.target.value })} className="bg-white" /></label>
                </div>

                <div className="grid grid-cols-1 gap-5 border-t border-[#E5E7EB] pt-4">
                    <Lines title="Earnings" tone="text-emerald-700" lines={data.earnings} onChange={(earnings) => patch({ earnings })} />
                    <Lines title="Deductions (PF, TDS, other)" tone="text-red-600" lines={data.deductions} onChange={(deductions) => patch({ deductions })} />
                    <Lines title="Employer contributions (information only)" tone="text-[#6B7280]" lines={data.employer || []} onChange={(employer) => patch({ employer })} />
                </div>

                <div className="grid grid-cols-3 gap-3 rounded-xl border border-blue-200 bg-blue-50 p-4 text-center">
                    <div><p className={label}>Gross</p><p className="text-lg font-bold">{inr(totals.gross)}</p></div>
                    <div><p className={label}>Deductions</p><p className="text-lg font-bold text-red-600">{inr(totals.ded)}</p></div>
                    <div><p className={label}>Net pay</p><p className={`text-xl font-black ${totals.net < 0 ? "text-red-600" : "text-blue-700"}`}>{inr(totals.net)}</p></div>
                </div>

                <DialogFooter className="gap-2">
                    <Button variant="ghost" disabled={!edited || busy} onClick={() => setData(initial)} className="mr-auto text-[#6B7280]">
                        <RotateCcw className="mr-2 h-4 w-4" /> Reset to original
                    </Button>
                    <Button variant="outline" onClick={onClose} disabled={busy}>Close</Button>
                    <Button onClick={print} disabled={busy} className="bg-blue-600 text-white hover:bg-blue-700">
                        {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />} Print / Save PDF
                    </Button>
                </DialogFooter>
            </DialogContent>
        </Dialog>
    );
}
