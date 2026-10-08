"use client";

import Link from "next/link";
import AdminShell from "../../../components/admin/AdminShell";
import { Pill, Table, td } from "../../../components/admin/bits";
import { Glass } from "../../../components/dashboard/charts";
import { ChannelIcon } from "../../../components/ui";
import { CHANNEL_LABEL, fetchAdminChannels, fmtDate, useAdminData } from "../../../lib/admin";

export default function AdminChannelsPage() {
  const { data, loading, error } = useAdminData(fetchAdminChannels);

  return (
    <AdminShell title="Channels" subtitle="Website, WhatsApp, Messenger and Instagram adoption" loading={loading} error={error}>
      {data && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {data.summary.map((s) => (
              <Glass key={s.channel} className="p-5">
                <div className="flex items-center gap-3">
                  <ChannelIcon channel={s.channel} className="h-10 w-10" />
                  <div>
                    <p className="text-sm font-bold text-fg">{CHANNEL_LABEL[s.channel]}</p>
                    <p className="text-xs text-fg-3">{s.connected} connected · {s.agents} agent{s.agents === 1 ? "" : "s"}</p>
                  </div>
                </div>
                <dl className="mt-5 grid grid-cols-2 gap-3 border-t border-line pt-4 text-center">
                  <div>
                    <dt className="text-[11px] uppercase tracking-wider text-fg-3">Chats 30d</dt>
                    <dd className="text-xl font-black tabular-nums text-fg">{s.conversations_30d.toLocaleString()}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] uppercase tracking-wider text-fg-3">Leads 30d</dt>
                    <dd className="text-xl font-black tabular-nums text-fg">{s.leads_30d.toLocaleString()}</dd>
                  </div>
                </dl>
              </Glass>
            ))}
          </div>

          <Glass>
            <div className="border-b border-line px-5 py-4">
              <h3 className="text-sm font-semibold text-fg">Connected accounts</h3>
              <p className="text-xs text-fg-3">Every WhatsApp number, Facebook Page and Instagram account linked by a customer</p>
            </div>
            <Table head={["Channel", "Account", "Customer", "Connected"]} empty={data.connections.length === 0 ? "No customer has connected an external channel yet." : undefined}>
              {data.connections.map((c) => (
                <tr key={c.channel + c.label + c.tenant_id} className="transition hover:bg-hover">
                  <td className={td}><span className="flex items-center gap-2"><ChannelIcon channel={c.channel} className="h-5 w-5" />{CHANNEL_LABEL[c.channel]}</span></td>
                  <td className={`${td} font-semibold text-fg`}>{c.label}</td>
                  <td className={td}><Link href={`/admin/customers/${c.tenant_id}`} className="hover:text-indigo-500">{c.customer}</Link></td>
                  <td className={`${td} text-fg-3`}>{fmtDate(c.connected_at)}</td>
                </tr>
              ))}
            </Table>
          </Glass>
          <p className="text-xs text-fg-3"><Pill tone="slate">Note</Pill> Access tokens are encrypted and never shown here.</p>
        </>
      )}
    </AdminShell>
  );
}
