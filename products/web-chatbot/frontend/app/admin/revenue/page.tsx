"use client";

import Link from "next/link";
import { useState } from "react";
import AdminShell from "../../../components/admin/AdminShell";
import { Table, TxBadge, td } from "../../../components/admin/bits";
import { AreaChart, Delta, Glass, HBars, ICONS, Panel, RangeSelect, StatCard } from "../../../components/dashboard/charts";
import { formatCompact } from "../../../lib/billing";
import { fetchAdminRevenue, fmtDate, inr, useAdminData } from "../../../lib/admin";

const ICON_RUPEE = (
  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
    <path strokeLinecap="round" strokeLinejoin="round" d="M6 5h12M6 9h12M9 5c4 0 6 2 6 4s-2 4-6 4H6l8 6" />
  </svg>
);

export default function AdminRevenuePage() {
  const [days, setDays] = useState(30);
  const { data: r, loading, error } = useAdminData((t) => fetchAdminRevenue(t, days), [days]);

  return (
    <AdminShell title="Revenue" subtitle="Prepaid credit sales through Razorpay" loading={loading && !r} error={error} actions={<RangeSelect value={days} onChange={setDays} />}>
      {r && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Total revenue" icon={ICON_RUPEE} value={inr(r.total_paise)} hint={<span className="text-[11px] text-fg-3">{r.paid_count} paid order{r.paid_count === 1 ? "" : "s"}</span>} />
            <StatCard label={`Last ${r.days} days`} icon={ICON_RUPEE} value={inr(r.period_paise)} hint={<Delta current={r.period_paise} previous={r.prev_paise} />} spark={r.series.map((p) => Number(p.revenue_paise))} />
            <StatCard label="Average order" icon={ICONS.bolt} value={inr(r.avg_order_paise)} hint={<span className="text-[11px] text-fg-3">{r.paying_customers} paying customer{r.paying_customers === 1 ? "" : "s"}</span>} />
            <StatCard label="Tokens sold" icon={ICONS.bolt} value={formatCompact(r.tokens_sold)} hint={<span className="text-[11px] text-fg-3">{r.pending_count} pending · {r.failed_count} failed</span>} />
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <Panel className="xl:col-span-2" title="Revenue over time" subtitle={`Daily, last ${r.days} days`}>
              <AreaChart points={r.series.map((p) => ({ date: String(p.date), value: Number(p.revenue_paise) }))} unit="₹" format={(n) => inr(n)} />
            </Panel>
            <Panel title="Orders by pack" subtitle="Paid orders">
              <HBars items={r.by_pack.map((p) => ({ key: p.key, label: p.key, value: p.count }))} empty="No paid orders yet" />
              {r.by_pack.length > 0 && (
                <ul className="mt-5 space-y-1.5 border-t border-line pt-4 text-xs text-fg-2">
                  {r.by_pack.map((p) => (
                    <li key={p.key} className="flex justify-between"><span>{p.key}</span><span className="font-semibold tabular-nums text-fg">{inr(p.amount_paise)}</span></li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>

          <Glass>
            <div className="border-b border-line px-5 py-4">
              <h3 className="text-sm font-semibold text-fg">Latest transactions</h3>
              <p className="text-xs text-fg-3">The 50 most recent orders, including pending and failed</p>
            </div>
            <Table head={["Date", "Customer", "Pack", "Tokens", "Amount", "Status", "Razorpay order"]} empty={r.transactions.length === 0 ? "No transactions yet." : undefined}>
              {r.transactions.map((t) => (
                <tr key={t.id} className="transition hover:bg-hover">
                  <td className={td}>{fmtDate(t.paid_at ?? t.created_at)}</td>
                  <td className={td}><Link href={`/admin/customers/${t.tenant_id}`} className="font-semibold text-fg hover:text-indigo-500">{t.customer}</Link></td>
                  <td className={td}>{t.pack}</td>
                  <td className={`${td} tabular-nums`}>{formatCompact(t.tokens)}</td>
                  <td className={`${td} font-semibold tabular-nums text-fg`}>{inr(t.amount_paise)}</td>
                  <td className={td}><TxBadge status={t.status} /></td>
                  <td className={`${td} font-mono text-xs text-fg-3`}>{t.order_id}</td>
                </tr>
              ))}
            </Table>
          </Glass>
        </>
      )}
    </AdminShell>
  );
}
