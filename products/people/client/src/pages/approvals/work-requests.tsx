import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Check, X, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { describeRequest, TypeBadge } from "@/lib/work-requests";

const FILTERS = ["Pending", "Approved", "Rejected", "All"] as const;
const TYPES = ["All", "Permission", "Out of Office"] as const;
const STATUS_TONE: Record<string, string> = {
    Pending: "bg-amber-50 text-amber-700 border-amber-200",
    Approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Rejected: "bg-red-50 text-red-700 border-red-200",
    Cancelled: "bg-gray-50 text-gray-600 border-gray-200",
};

export default function WorkRequestsApproval() {
    const [status, setStatus] = useState<(typeof FILTERS)[number]>("Pending");
    const [type, setType] = useState<(typeof TYPES)[number]>("All");
    const [rows, setRows] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [remarks, setRemarks] = useState<Record<number, string>>({});
    const [busy, setBusy] = useState<number | null>(null);

    const load = async () => {
        setLoading(true);
        try {
            const q = new URLSearchParams();
            if (status !== "All") q.set("status", status);
            if (type !== "All") q.set("type", type);
            const res = await fetchWithAuth(`/api/work-requests/admin?${q.toString()}`);
            const json = await res.json();
            if (json.success) setRows(json.data || []);
            else toast.error(json.message || "Could not load requests");
        } catch {
            toast.error("Could not load requests");
        } finally {
            setLoading(false);
        }
    };
    useEffect(() => { load(); /* eslint-disable-next-line */ }, [status, type]);

    const decide = async (id: number, decision: "Approved" | "Rejected") => {
        setBusy(id);
        try {
            const res = await fetchWithAuth(`/api/work-requests/${id}/decision`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ status: decision, admin_remark: remarks[id] || "" }),
            });
            const json = await res.json().catch(() => ({}));
            if (res.ok && json.success) { toast.success(`Request ${decision.toLowerCase()}`); load(); }
            else toast.error(json.message || "Could not update request");
        } finally {
            setBusy(null);
        }
    };

    const chip = (active: boolean) => cn("rounded-full px-4 py-1.5 text-sm font-medium border transition-all",
        active ? "bg-[#2456E5]/10 text-[#2456E5] border-[#2456E5]/30" : "bg-white text-[#6B7280] border-[#E5E7EB] hover:text-[#1F2937]");

    return (
        <Layout>
            <div className="max-w-5xl mx-auto space-y-6 pb-12">
                <div>
                    <h1 className="text-2xl font-bold text-[#1F2937]">Permission Requests</h1>
                    <p className="text-sm text-[#6B7280] mt-1">Approve or reject short permission and out-of-office requests. Work From Home is a working mode and needs no approval.</p>
                </div>

                <div className="flex flex-wrap gap-x-6 gap-y-3">
                    <div className="flex gap-2 flex-wrap">{FILTERS.map((f) => <button key={f} onClick={() => setStatus(f)} className={chip(status === f)}>{f}</button>)}</div>
                    <div className="flex gap-2 flex-wrap">{TYPES.map((t) => <button key={t} onClick={() => setType(t)} className={chip(type === t)}>{t === "All" ? "All types" : t}</button>)}</div>
                </div>

                {loading ? (
                    <div className="py-16 flex justify-center"><Loader2 className="h-6 w-6 animate-spin text-[#2456E5]" /></div>
                ) : rows.length === 0 ? (
                    <Card className="rounded-2xl border-dashed border-[#E5E7EB]"><CardContent className="py-14 text-center text-sm text-[#9CA3AF]">No requests found.</CardContent></Card>
                ) : (
                    <div className="space-y-3">
                        {rows.map((r) => (
                            <Card key={r.id} className="rounded-2xl border-[#E5E7EB] shadow-sm">
                                <CardContent className="p-4 sm:p-5 space-y-3">
                                    <div className="flex flex-wrap items-start justify-between gap-2">
                                        <div>
                                            <p className="font-semibold text-[#1F2937]">{r.employee_name || "Unknown employee"}</p>
                                            <p className="text-xs text-[#6B7280]">{r.department || "General"}</p>
                                        </div>
                                        <div className="flex items-center gap-2">
                                            <TypeBadge type={r.request_type} />
                                            <Badge variant="outline" className={cn("shadow-none text-xs", STATUS_TONE[r.status])}>{r.status}</Badge>
                                        </div>
                                    </div>
                                    <p className="text-sm font-medium text-[#1F2937]">{describeRequest(r)}</p>
                                    {r.location && <p className="text-xs text-[#6B7280]">📍 {r.location}</p>}
                                    <p className="text-sm text-[#4B5563]">{r.reason}</p>
                                    {r.admin_remark && r.status !== "Pending" && <p className="text-xs text-[#4B5563] bg-[#F9FAFB] rounded-lg p-2">Remark: {r.admin_remark}</p>}
                                    {r.status === "Pending" && (
                                        <div className="flex flex-col sm:flex-row gap-2 pt-1">
                                            <Input placeholder="Remark (optional)" value={remarks[r.id] || ""} onChange={(e) => setRemarks((p) => ({ ...p, [r.id]: e.target.value }))} className="h-10 bg-white" />
                                            <Button disabled={busy === r.id} onClick={() => decide(r.id, "Approved")} className="bg-[#16A34A] hover:bg-[#15803D] text-white"><Check className="h-4 w-4 mr-1" /> Approve</Button>
                                            <Button disabled={busy === r.id} onClick={() => decide(r.id, "Rejected")} variant="outline" className="border-red-200 text-red-600 hover:bg-red-50"><X className="h-4 w-4 mr-1" /> Reject</Button>
                                        </div>
                                    )}
                                </CardContent>
                            </Card>
                        ))}
                    </div>
                )}
            </div>
        </Layout>
    );
}
