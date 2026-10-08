"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import AdminShell from "../../../components/admin/AdminShell";
import { Pill, StatusBadge, Table, td } from "../../../components/admin/bits";
import { Glass, Tabs } from "../../../components/dashboard/charts";
import { ChannelIcon } from "../../../components/ui";
import { formatCompact } from "../../../lib/billing";
import { AdminCustomer, CHANNEL_LABEL, CustomerStatus, fetchAdminCustomers, fmtDate, inr, timeAgo, useAdminData } from "../../../lib/admin";

type Filter = "all" | CustomerStatus;
type Sort = "newest" | "revenue" | "usage" | "activity" | "name";

function toCsv(rows: AdminCustomer[]): string {
  const head = ["Business", "Owner email", "Plan", "Status", "Agents", "Conversations", "Leads", "Tokens used", "Token balance", "Revenue (INR)", "Last active", "Joined"];
  const esc = (v: string | number | null) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = rows.map((c) =>
    [c.name, c.owner_email, c.plan, c.status, c.agents, c.conversations, c.leads, c.tokens_used, c.token_balance, c.revenue_paise / 100, c.last_active, c.created_at].map(esc).join(","),
  );
  return [head.map(esc).join(","), ...lines].join("\n");
}

export default function AdminCustomersPage() {
  const { data, loading, error } = useAdminData(fetchAdminCustomers);
  const [filter, setFilter] = useState<Filter>("all");
  const [sort, setSort] = useState<Sort>("newest");
  const [query, setQuery] = useState("");

  const counts = useMemo(() => {
    const c: Record<string, number> = { all: data?.length ?? 0, active: 0, inactive: 0, new: 0, out_of_credit: 0 };
    data?.forEach((r) => { c[r.status] += 1; });
    return c;
  }, [data]);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = (data ?? []).filter(
      (c) => (filter === "all" || c.status === filter) && (!q || c.name.toLowerCase().includes(q) || (c.owner_email ?? "").toLowerCase().includes(q)),
    );
    const by: Record<Sort, (a: AdminCustomer, b: AdminCustomer) => number> = {
      newest: (a, b) => b.created_at.localeCompare(a.created_at),
      revenue: (a, b) => b.revenue_paise - a.revenue_paise,
      usage: (a, b) => b.tokens_used - a.tokens_used,
      activity: (a, b) => (b.last_active ?? "").localeCompare(a.last_active ?? ""),
      name: (a, b) => a.name.localeCompare(b.name),
    };
    return [...list].sort(by[sort]);
  }, [data, filter, sort, query]);

  function exportCsv() {
    const blob = new Blob([toCsv(rows)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `digidara-customers-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <AdminShell
      title="Customers"
      subtitle={data ? `${data.length} business${data.length === 1 ? "" : "es"} on the platform` : undefined}
      loading={loading}
      error={error}
      actions={
        <button type="button" onClick={exportCsv} className="rounded-xl border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-fg transition hover:bg-hover">
          Export CSV
        </button>
      }
    >
      <Glass>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-4">
          <Tabs
            value={filter}
            onChange={setFilter}
            items={[
              { id: "all", label: `All ${counts.all}` },
              { id: "active", label: `Active ${counts.active}` },
              { id: "inactive", label: `Inactive ${counts.inactive}` },
              { id: "new", label: `New ${counts.new}` },
              { id: "out_of_credit", label: `Out of credit ${counts.out_of_credit}` },
            ]}
          />
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as Sort)}
              className="rounded-xl border border-line bg-surface px-3 py-2 text-xs font-semibold text-fg outline-none"
              aria-label="Sort customers"
            >
              <option value="newest">Newest first</option>
              <option value="revenue">Highest revenue</option>
              <option value="usage">Most AI usage</option>
              <option value="activity">Recently active</option>
              <option value="name">Name A–Z</option>
            </select>
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search name or email..."
              className="w-56 rounded-xl border border-line bg-surface px-3 py-2 text-xs text-fg outline-none placeholder:text-fg-3 focus:border-indigo-500"
            />
          </div>
        </div>

        <Table
          head={["Customer", "Plan", "Status", "Channels", "Agents", "Conversations", "Leads", "Tokens left", "Tokens used", "Revenue", "Last active", "Joined"]}
          empty={rows.length === 0 ? "No customers match." : undefined}
        >
          {rows.map((c) => (
            <tr key={c.id} className="transition hover:bg-hover">
              <td className={td}>
                <Link href={`/admin/customers/${c.id}`} className="flex items-center gap-3">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-sm font-bold text-white">
                    {c.name.charAt(0).toUpperCase()}
                  </span>
                  <span>
                    <span className="block font-semibold text-fg">{c.name}</span>
                    <span className="block text-xs text-fg-3">{c.owner_email ?? "—"}</span>
                  </span>
                </Link>
              </td>
              <td className={td}><Pill tone="slate">{c.plan}</Pill></td>
              <td className={td}><StatusBadge status={c.status} /></td>
              <td className={td}>
                <span className="flex items-center gap-1.5">
                  {c.channels.length === 0 ? <span className="text-fg-3">—</span> : c.channels.map((ch) => (
                    <span key={ch} title={CHANNEL_LABEL[ch] ?? ch}><ChannelIcon channel={ch} className="h-5 w-5" /></span>
                  ))}
                </span>
              </td>
              <td className={`${td} tabular-nums`}>{c.agents}</td>
              <td className={`${td} tabular-nums`}>{c.conversations.toLocaleString()}</td>
              <td className={`${td} tabular-nums`}>{c.leads.toLocaleString()}</td>
              <td className={`${td} tabular-nums ${c.token_balance <= 0 ? "font-semibold text-rose-500" : ""}`}>{formatCompact(c.token_balance)}</td>
              <td className={`${td} tabular-nums`}>{formatCompact(c.tokens_used)}</td>
              <td className={`${td} tabular-nums font-semibold text-fg`}>{inr(c.revenue_paise)}</td>
              <td className={`${td} text-fg-3`}>{timeAgo(c.last_active)}</td>
              <td className={`${td} text-fg-3`}>{fmtDate(c.created_at)}</td>
            </tr>
          ))}
        </Table>
      </Glass>
    </AdminShell>
  );
}
