import { fetchWithAuth } from "@/lib/fetch-with-auth";

export type BoardRow = {
    employee_id: number;
    first_name: string;
    last_name: string;
    department: string | null;
    designation: string | null;
    date: string;
    category: "present" | "late" | "wfh" | "absent" | "leave" | "out_of_office" | "holiday" | "weekly_off" | "upcoming";
    status: string;
    check_in_time: string | null;
    check_out_time: string | null;
    total_hours: number;
    remarks: string | null;
    currently_present: boolean;
    has_permission: boolean;
    permission_hours: number | null;
    permission_time: string | null;
};

export type CalendarDay = {
    date: string;
    weekday: string;
    present: number;
    late: number;
    wfh: number;
    absent: number;
    leave: number;
    out_of_office: number;
    permission: number;
    is_holiday: boolean;
    is_weekly_off: boolean;
    is_future: boolean;
    total: number;
};

export const localDateValue = (date = new Date()) => {
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

export const formatDay = (value: string) =>
    new Date(`${value}T00:00:00`).toLocaleDateString("en-GB", {
        weekday: "long", day: "2-digit", month: "short", year: "numeric",
    });

export const formatTime = (value: unknown) => {
    if (!value) return "—";
    const match = String(value).match(/(?:T|\s|^)(\d{1,2}):(\d{2})/);
    if (!match) return "—";
    const hours = Number(match[1]);
    return `${hours % 12 || 12}:${match[2]} ${hours >= 12 ? "PM" : "AM"}`;
};

export const formatHours = (value: number) => {
    if (!value || value <= 0) return "0h 0m";
    const h = Math.floor(value);
    return `${h}h ${Math.round((value - h) * 60)}m`;
};

export const fullName = (row: BoardRow) => `${row.first_name || ""} ${row.last_name || ""}`.trim() || "Unknown Employee";

export const categoryStyle = (category: string) => {
    switch (category) {
        case "present": return "border-emerald-200 bg-emerald-50 text-emerald-700";
        case "late": return "border-amber-200 bg-amber-50 text-amber-700";
        case "wfh": return "border-sky-200 bg-sky-50 text-sky-700";
        case "absent": return "border-red-200 bg-red-50 text-red-700";
        case "leave": return "border-violet-200 bg-violet-50 text-violet-700";
        case "out_of_office": return "border-orange-200 bg-orange-50 text-orange-700";
        case "holiday": return "border-blue-200 bg-blue-50 text-blue-700";
        default: return "border-gray-200 bg-gray-100 text-gray-700";
    }
};

export async function fetchBoard(date: string): Promise<BoardRow[]> {
    const response = await fetchWithAuth(`/api/attendance/board?date=${encodeURIComponent(date)}`);
    const result = await response.json();
    return response.ok && result.success && Array.isArray(result.data) ? result.data : [];
}

export async function fetchCalendar(month: string, department = ""): Promise<{ days: CalendarDay[]; holidays: any[] }> {
    const params = new URLSearchParams({ month });
    if (department) params.set("department", department);
    const response = await fetchWithAuth(`/api/attendance/calendar?${params.toString()}`);
    const result = await response.json();
    if (response.ok && result.success && result.data) {
        return { days: result.data.days || [], holidays: result.data.holidays || [] };
    }
    return { days: [], holidays: [] };
}

/** Text search + department filter shared by every attendance page. */
export const matchesCommon = (row: BoardRow, search: string, department: string) => {
    const q = search.trim().toLowerCase();
    if (q && !(`${fullName(row)} ${row.employee_id} ${row.designation || ""}`.toLowerCase().includes(q))) return false;
    if (department !== "all" && String(row.department || "").toLowerCase() !== department.toLowerCase()) return false;
    return true;
};

export const exportRowsCsv = (rows: BoardRow[], filename: string) => {
    if (!rows.length) return;
    const esc = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const lines = rows.map((r) => [
        r.employee_id, esc(fullName(r)), esc(r.department || ""), r.date, esc(r.status),
        esc(formatTime(r.check_in_time)), esc(formatTime(r.check_out_time)), esc(formatHours(r.total_hours)),
        esc(r.has_permission ? (r.permission_time || `${r.permission_hours ?? ""}h`) : ""), esc(r.remarks || ""),
    ].join(","));
    const csv = ["Employee ID,Name,Department,Date,Status,Check-In,Check-Out,Hours,Permission,Remarks", ...lines].join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url; a.download = filename; a.click();
    URL.revokeObjectURL(url);
};
