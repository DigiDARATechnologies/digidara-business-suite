import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type RequestType = "Permission" | "Out of Office";

export interface WorkRequest {
    id: number;
    request_type: RequestType | string;
    start_date: string;
    end_date: string;
    start_time?: string | null;
    end_time?: string | null;
    duration_hours?: number | null;
    location?: string | null;
    reason: string;
    status: "Pending" | "Approved" | "Rejected" | "Cancelled";
    admin_remark?: string | null;
}

export const TYPE_LABEL: Record<string, string> = {
    Permission: "Short Permission",
    "Out of Office": "Out of Office",
    WFH: "Work From Home",
};

const TYPE_TONE: Record<string, string> = {
    Permission: "bg-amber-50 text-amber-700 border-amber-200",
    "Out of Office": "bg-violet-50 text-violet-700 border-violet-200",
    WFH: "bg-blue-50 text-blue-700 border-blue-200",
};

export const STATUS_TONE: Record<string, string> = {
    Pending: "bg-amber-50 text-amber-700 border-amber-200",
    Approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Rejected: "bg-red-50 text-red-700 border-red-200",
    Cancelled: "bg-gray-50 text-gray-600 border-gray-200",
};

export const todayStr = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

export const fmtDate = (s: string) => {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
    return m ? new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : s;
};

export function describeRequest(r: Pick<WorkRequest, "request_type" | "start_date" | "end_date" | "start_time" | "end_time" | "duration_hours">): string {
    const dates = r.start_date === r.end_date ? fmtDate(r.start_date) : `${fmtDate(r.start_date)} – ${fmtDate(r.end_date)}`;
    if (r.request_type === "Permission") return `${dates}, ${r.start_time}–${r.end_time} (${r.duration_hours}h)`;
    if (r.start_time && r.end_time) return `${dates}, ${r.start_time}–${r.end_time}`;
    return dates;
}

export function TypeBadge({ type }: { type: string }) {
    return (
        <Badge variant="outline" className={cn("shadow-none font-medium", TYPE_TONE[type] || "bg-gray-50 text-gray-700 border-gray-200")}>
            {TYPE_LABEL[type] || type}
        </Badge>
    );
}
