import { useEffect, useMemo, useState, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { EmptyState, ErrorState, TableSkeleton } from "./kit";

export type Column<T> = {
    key: string;
    header: string;
    /** Value used for sorting and searching. Defaults to row[key]. */
    value?: (row: T) => string | number | null | undefined;
    render?: (row: T) => ReactNode;
    sortable?: boolean;
    align?: "left" | "right" | "center";
    className?: string;
};

/**
 * Reusable data table: search, column sorting, pagination, loading / empty / error states.
 * Works on the rows it is given (client-side), so it can sit on top of any existing API response.
 */
export function DataTable<T>({
    columns, rows, rowKey, loading, error, onRetry, searchPlaceholder = "Search...", toolbar, pageSize = 10,
    emptyTitle = "No records found", emptyDescription = "Try changing the search or filters.", onRowClick, rowActions, searchValue,
}: {
    columns: Column<T>[];
    rows: T[];
    rowKey: (row: T) => string | number;
    loading?: boolean;
    error?: string | null;
    onRetry?: () => void;
    searchPlaceholder?: string;
    toolbar?: ReactNode;
    pageSize?: number;
    emptyTitle?: string;
    emptyDescription?: string;
    onRowClick?: (row: T) => void;
    rowActions?: (row: T) => ReactNode;
    searchValue?: string;
}) {
    const [query, setQuery] = useState(searchValue || "");
    const [sort, setSort] = useState<{ key: string; dir: "asc" | "desc" } | null>(null);
    const [page, setPage] = useState(1);

    useEffect(() => { if (searchValue !== undefined) setQuery(searchValue); }, [searchValue]);
    useEffect(() => { setPage(1); }, [query, rows.length, sort]);

    const val = (c: Column<T>, r: T) => (c.value ? c.value(r) : (r as any)[c.key]);

    const filtered = useMemo(() => {
        const q = query.trim().toLowerCase();
        let out = q ? rows.filter((r) => columns.some((c) => String(val(c, r) ?? "").toLowerCase().includes(q))) : rows;
        if (sort) {
            const col = columns.find((c) => c.key === sort.key);
            if (col) {
                out = [...out].sort((a, b) => {
                    const x = val(col, a), y = val(col, b);
                    const cmp = typeof x === "number" && typeof y === "number" ? x - y : String(x ?? "").localeCompare(String(y ?? ""), undefined, { numeric: true });
                    return sort.dir === "asc" ? cmp : -cmp;
                });
            }
        }
        return out;
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [rows, query, sort, columns]);

    const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
    const current = Math.min(page, pages);
    const visible = filtered.slice((current - 1) * pageSize, current * pageSize);
    const toggleSort = (key: string) => setSort((s) => (s?.key === key ? (s.dir === "asc" ? { key, dir: "desc" } : null) : { key, dir: "asc" }));
    const align = (a?: string) => (a === "right" ? "text-right" : a === "center" ? "text-center" : "text-left");

    return (
        <div className="kit-card overflow-hidden">
            <div className="flex flex-col gap-3 border-b border-[#E2E8F0] p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="relative w-full sm:w-72">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]" />
                    <input
                        type="search"
                        aria-label="Search table"
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        placeholder={searchPlaceholder}
                        className="h-10 w-full rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] pl-9 pr-3 text-sm outline-none transition focus:border-[#2456E5] focus:bg-white focus:ring-2 focus:ring-[#2456E5]/15"
                    />
                </div>
                {toolbar && <div className="flex flex-wrap items-center gap-2">{toolbar}</div>}
            </div>

            {loading ? (
                <TableSkeleton rows={6} cols={Math.min(columns.length, 5)} />
            ) : error ? (
                <ErrorState message={error} onRetry={onRetry} />
            ) : filtered.length === 0 ? (
                <EmptyState title={emptyTitle} description={emptyDescription} />
            ) : (
                <div className="overflow-x-auto">
                    <table className="w-full min-w-[640px] text-sm">
                        <thead>
                            <tr>
                                {columns.map((c) => (
                                    <th key={c.key} className={`px-4 py-3 ${align(c.align)} ${c.className || ""}`} aria-sort={sort?.key === c.key ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}>
                                        {c.sortable ? (
                                            <button type="button" onClick={() => toggleSort(c.key)} className="inline-flex items-center gap-1 uppercase tracking-wider hover:text-[#1C44C2]">
                                                {c.header}
                                                {sort?.key === c.key && (sort.dir === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
                                            </button>
                                        ) : c.header}
                                    </th>
                                ))}
                                {rowActions && <th className="px-4 py-3 text-right">Actions</th>}
                            </tr>
                        </thead>
                        <tbody>
                            {visible.map((r) => (
                                <tr key={rowKey(r)} onClick={onRowClick ? () => onRowClick(r) : undefined} className={`border-t border-[#EEF2F7] ${onRowClick ? "cursor-pointer" : ""}`}>
                                    {columns.map((c) => (
                                        <td key={c.key} className={`px-4 py-3 ${align(c.align)} ${c.className || ""}`}>
                                            {c.render ? c.render(r) : String(val(c, r) ?? "-")}
                                        </td>
                                    ))}
                                    {rowActions && <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>{rowActions(r)}</td>}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            {!loading && !error && filtered.length > 0 && (
                <div className="flex flex-col items-center justify-between gap-2 border-t border-[#E2E8F0] px-4 py-3 text-xs text-[#64748B] sm:flex-row">
                    <span>
                        Showing {(current - 1) * pageSize + 1}-{Math.min(current * pageSize, filtered.length)} of {filtered.length}
                    </span>
                    <div className="flex items-center gap-1">
                        <button type="button" onClick={() => setPage(current - 1)} disabled={current <= 1} aria-label="Previous page"
                            className="grid h-8 w-8 place-items-center rounded-lg border border-[#E2E8F0] bg-white disabled:opacity-40 hover:enabled:bg-[#EBF1FF]">
                            <ChevronLeft className="h-4 w-4" />
                        </button>
                        <span className="px-2 font-medium text-[#0F172A]">Page {current} of {pages}</span>
                        <button type="button" onClick={() => setPage(current + 1)} disabled={current >= pages} aria-label="Next page"
                            className="grid h-8 w-8 place-items-center rounded-lg border border-[#E2E8F0] bg-white disabled:opacity-40 hover:enabled:bg-[#EBF1FF]">
                            <ChevronRight className="h-4 w-4" />
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
}
