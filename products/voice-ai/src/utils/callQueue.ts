import type { Customer } from "../types";

/**
 * Builds the CSV "lead list" that /calls/run-upload accepts, from customers
 * already in the workspace. The backend matches them back to the existing
 * customers by phone and calls them one after another (the Bulk Calling
 * queue) -- used by Customers multi-select and the Lead Pipeline "Call all".
 */
export function buildCallListFile(customers: Customer[], label: string): { file: File; count: number } {
  const callable = customers.filter((customer) => customer.phone);
  const cell = (value?: string | null) => `"${String(value ?? "").replace(/"/g, '""')}"`;
  const header = "name,phone,language,investigated_course,internship_or_course,course_duration";
  const rows = callable.map((c) =>
    [c.name, c.phone, c.language, c.investigated_course, c.internship_or_course, c.course_duration].map(cell).join(",")
  );
  const file = new File([[header, ...rows].join("\n")], `${label}-${callable.length}.csv`, { type: "text/csv" });
  return { file, count: callable.length };
}
