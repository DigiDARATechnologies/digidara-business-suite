import { useEffect, useMemo, useState } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Loader2, Send, X } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { STATUS_TONE, TypeBadge, describeRequest, todayStr, type RequestType, type WorkRequest } from "@/lib/work-requests";

const labelCls = "text-xs font-semibold uppercase tracking-wider text-[#6B7280]";
const inputCls = "h-11 bg-white border-[#E5E7EB]";

/** Request a 1/2/3 hour permission (or an out-of-office day) that the admin approves. */
export function PermissionRequestCard({ onClose }: { onClose?: () => void }) {
    const [type, setType] = useState<RequestType>("Permission");
    const [startDate, setStartDate] = useState(todayStr());
    const [endDate, setEndDate] = useState(todayStr());
    const [startTime, setStartTime] = useState("10:00");
    const [endTime, setEndTime] = useState("");
    const [hours, setHours] = useState(1);
    const [location, setLocation] = useState("");
    const [reason, setReason] = useState("");
    const [submitting, setSubmitting] = useState(false);
    const [requests, setRequests] = useState<WorkRequest[]>([]);
    const [monthHours, setMonthHours] = useState(0);
    const [loading, setLoading] = useState(true);

    const load = async () => {
        try {
            const res = await fetchWithAuth("/api/work-requests/mine");
            const json = await res.json();
            if (json.success) {
                setRequests(json.data || []);
                setMonthHours(json.stats?.permission_hours_this_month || 0);
            }
        } catch {
            /* history is non-critical */
        } finally {
            setLoading(false);
        }
    };
    useEffect(() => { load(); }, []);

    const permissionEnd = useMemo(() => {
        if (type !== "Permission" || !startTime) return "";
        const [h, m] = startTime.split(":").map(Number);
        const total = h * 60 + m + hours * 60;
        return total >= 24 * 60 ? "" : `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
    }, [type, startTime, hours]);

    const submit = async () => {
        if (!reason.trim()) return toast.error("Please give a reason");
        if (type === "Out of Office" && !location.trim()) return toast.error("Please say where you will be");
        if (type === "Permission" && !permissionEnd) return toast.error("Permission must finish on the same day");
        if (type === "Out of Office" && endDate < startDate) return toast.error("End date cannot be before start date");
        setSubmitting(true);
        try {
            const payload: any = { request_type: type, start_date: startDate, end_date: type === "Permission" ? startDate : endDate, reason: reason.trim() };
            if (type === "Permission") { payload.duration_hours = hours; payload.start_time = startTime; }
            else {
                payload.location = location.trim();
                if (startTime && endTime) { payload.start_time = startTime; payload.end_time = endTime; }
            }
            const res = await fetchWithAuth("/api/work-requests", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
            const json = await res.json();
            if (res.ok && json.success) {
                toast.success(json.message || "Request sent to admin");
                setReason(""); setLocation("");
                await load();
            } else {
                toast.error(json.message || "Could not submit request");
            }
        } catch {
            toast.error("Could not submit request");
        } finally {
            setSubmitting(false);
        }
    };

    const cancel = async (id: number) => {
        if (!window.confirm("Cancel this request?")) return;
        const res = await fetchWithAuth(`/api/work-requests/${id}`, { method: "DELETE" });
        const json = await res.json().catch(() => ({}));
        if (res.ok && json.success) { toast.success("Request cancelled"); load(); } else toast.error(json.message || "Could not cancel");
    };

    const recent = requests.slice(0, 4);
    const pending = requests.filter((r) => r.status === "Pending").length;

    return (
        <Card className="bg-white border-[#E5E7EB] rounded-[2rem] p-6 sm:p-8 space-y-5">
            <div className="flex items-start justify-between gap-2">
                <div>
                    <p className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Request to Admin</p>
                    <h3 className="text-lg font-bold text-[#1F2937]">Permission &amp; Out of Office</h3>
                </div>
                <div className="flex items-center gap-2">
                    {pending > 0 && <Badge className="bg-amber-100 text-amber-700 border-none">{pending} pending</Badge>}
                    {onClose && (
                        <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close permission form" className="h-8 w-8 p-0 text-[#6B7280]">
                            <X className="h-4 w-4" />
                        </Button>
                    )}
                </div>
            </div>

            <div className="inline-flex rounded-xl border border-[#E5E7EB] p-1 bg-[#F9FAFB]" role="radiogroup" aria-label="Request type">
                {(["Permission", "Out of Office"] as RequestType[]).map((t) => (
                    <button key={t} type="button" role="radio" aria-checked={type === t} onClick={() => { setType(t); setEndDate(startDate); }}
                        className={cn("px-4 py-1.5 text-sm font-medium rounded-lg transition-all", type === t ? "bg-white shadow-sm text-[#2456E5]" : "text-[#6B7280]")}>
                        {t === "Permission" ? "Short Permission" : "Out of Office"}
                    </button>
                ))}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                    <Label className={labelCls}>{type === "Permission" ? "Date" : "From"}</Label>
                    <Input type="date" min={todayStr()} value={startDate} className={inputCls}
                        onChange={(e) => { setStartDate(e.target.value); if (type === "Permission" || endDate < e.target.value) setEndDate(e.target.value); }} />
                </div>

                {type === "Permission" ? (
                    <>
                        <div className="space-y-1.5">
                            <Label className={labelCls}>Start time</Label>
                            <Input type="time" value={startTime} onChange={(e) => setStartTime(e.target.value)} className={inputCls} />
                        </div>
                        <div className="space-y-1.5 sm:col-span-2">
                            <Label className={labelCls}>Duration</Label>
                            <div className="flex gap-2" role="radiogroup" aria-label="Permission duration">
                                {[1, 2, 3].map((h) => (
                                    <button key={h} type="button" role="radio" aria-checked={hours === h} onClick={() => setHours(h)}
                                        className={cn("flex-1 h-11 rounded-xl border text-sm font-semibold transition-all", hours === h ? "border-[#2456E5] bg-[#2456E5] text-white" : "border-[#E5E7EB] bg-white text-[#374151] hover:border-[#2456E5]/40")}>
                                        {h} hour{h > 1 ? "s" : ""}
                                    </button>
                                ))}
                            </div>
                            <p className="text-xs text-[#6B7280]">
                                {permissionEnd ? `Away ${startTime} – ${permissionEnd}.` : "Choose a start time that finishes before midnight."} Requested this month: <strong>{monthHours}h</strong>
                            </p>
                        </div>
                    </>
                ) : (
                    <>
                        <div className="space-y-1.5">
                            <Label className={labelCls}>To</Label>
                            <Input type="date" min={startDate} value={endDate} onChange={(e) => setEndDate(e.target.value)} className={inputCls} />
                        </div>
                        <div className="space-y-1.5 sm:col-span-2">
                            <Label className={labelCls}>Where will you be?</Label>
                            <Input value={location} maxLength={255} onChange={(e) => setLocation(e.target.value)} placeholder="e.g. Client site, Chennai" className={inputCls} />
                        </div>
                        <div className="space-y-1.5">
                            <Label className={labelCls}>From time (optional)</Label>
                            <Input type="time" value={startTime} onChange={(e) => setStartTime(e.target.value)} className={inputCls} />
                        </div>
                        <div className="space-y-1.5">
                            <Label className={labelCls}>To time (optional)</Label>
                            <Input type="time" value={endTime} onChange={(e) => setEndTime(e.target.value)} className={inputCls} />
                        </div>
                    </>
                )}

                <div className="space-y-1.5 sm:col-span-2">
                    <Label className={labelCls}>Reason</Label>
                    <Textarea value={reason} onChange={(e) => setReason(e.target.value)} maxLength={2000} placeholder="Brief explanation for your admin" className="bg-white border-[#E5E7EB] min-h-[80px]" />
                </div>
            </div>

            <Button onClick={submit} disabled={submitting} className="w-full h-12 rounded-xl bg-[#2456E5] hover:bg-[#1C44C2] text-white font-semibold">
                {submitting ? <><Loader2 className="h-4 w-4 animate-spin mr-2" /> Sending…</> : <><Send className="h-4 w-4 mr-2" /> Send to Admin for Approval</>}
            </Button>

            <div className="border-t border-[#F3F4F6] pt-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#6B7280] mb-2">Recent requests</p>
                {loading ? (
                    <Loader2 className="h-4 w-4 animate-spin text-[#2456E5]" />
                ) : recent.length === 0 ? (
                    <p className="text-xs italic text-[#9CA3AF]">No requests yet.</p>
                ) : (
                    <ul className="space-y-2">
                        {recent.map((r) => (
                            <li key={r.id} className="rounded-xl border border-[#E5E7EB] p-3 text-sm space-y-1">
                                <div className="flex items-center justify-between gap-2">
                                    <TypeBadge type={r.request_type} />
                                    <Badge variant="outline" className={cn("shadow-none text-xs", STATUS_TONE[r.status])}>{r.status}</Badge>
                                </div>
                                <p className="font-medium text-[#1F2937]">{describeRequest(r)}</p>
                                {r.admin_remark && <p className="text-xs text-[#4B5563] bg-[#F9FAFB] rounded-lg p-2">Admin: {r.admin_remark}</p>}
                                {r.status === "Pending" && (
                                    <Button variant="ghost" size="sm" onClick={() => cancel(r.id)} className="h-7 px-2 text-xs text-red-600 hover:bg-red-50">
                                        <X className="h-3 w-3 mr-1" /> Cancel
                                    </Button>
                                )}
                            </li>
                        ))}
                    </ul>
                )}
            </div>
        </Card>
    );
}
