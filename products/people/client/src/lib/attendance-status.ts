/**
 * Status filtering for the Detailed Attendance page.
 *
 * "Present" means on-time attendance only ("Present"/"Active"). Late arrivals
 * have their own "Late" option, so they must never be listed under "Present".
 */

export const ATTENDANCE_STATUS_FILTERS = [
    "all",
    "present",
    "late",
    "absent",
    "leave",
    "wfh",
    "holiday",
] as const;

export type AttendanceStatusFilter = (typeof ATTENDANCE_STATUS_FILTERS)[number];

const PRESENT_STATUS_VALUES = ["present", "active"];

export const normalizeAttendanceStatus = (value: unknown) => String(value ?? "").trim().toLowerCase();

export const isAttendanceStatusFilter = (value: unknown): boolean =>
    (ATTENDANCE_STATUS_FILTERS as readonly string[]).includes(normalizeAttendanceStatus(value));

export const matchesAttendanceStatus = (recordStatus: unknown, filter: unknown) => {
    const status = normalizeAttendanceStatus(recordStatus);
    const activeFilter = normalizeAttendanceStatus(filter) || "all";

    if (activeFilter === "all") return true;
    if (activeFilter === "present") return PRESENT_STATUS_VALUES.some((value) => status.includes(value));

    return status.includes(activeFilter);
};
