import { COMPARE } from "../../lib/pricing";
import { Icon } from "./parts";

// The "Compare plans" table, shared by the public pricing page and the dashboard's Billing & usage page so the
// two always show the same rows (they come from COMPARE in lib/pricing.ts). `currentPlan` highlights the
// customer's own column inside the dashboard.
const COLUMNS = [
  { key: "trial", label: "Free trial" },
  { key: "starter", label: "Starter" },
  { key: "pro", label: "Pro" },
  { key: "social", label: "Social" },
  { key: "flex", label: "Flex" },
  { key: "premium", label: "Premium" },
] as const;

function Cell({ v }: { v: string | boolean }) {
  if (v === true) return <span className="mx-auto flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600" aria-label="Included"><Icon name="tick" className="h-3.5 w-3.5" /></span>;
  if (v === false) return <span className="text-fg-3" aria-label="Not included">—</span>;
  return <span className="font-semibold text-fg">{v}</span>;
}

export function PlansCompare({ currentPlan }: { currentPlan?: string | null }) {
  return (
    <div className="overflow-x-auto rounded-3xl border border-line bg-white shadow-card">
      <table className="w-full min-w-[720px] border-collapse text-left text-[15px]">
        <thead>
          <tr className="border-b border-line bg-slate-50 text-center">
            <th scope="col" className="px-6 py-5 text-left text-sm font-semibold text-fg-3"><span className="sr-only">Feature</span></th>
            {COLUMNS.map((c) => {
              const mine = currentPlan === c.key;
              return (
                <th key={c.key} scope="col" className={`px-4 py-5 text-base font-bold ${mine ? "bg-indigo-50 text-indigo-700" : c.key === "pro" ? "text-indigo-700" : "text-fg"}`}>
                  {c.label}
                  {mine && <span className="mt-1 block text-[10px] font-extrabold uppercase tracking-wider text-indigo-600">Your plan</span>}
                </th>
              );
            })}
          </tr>
        </thead>
        {COMPARE.map((g) => (
          <tbody key={g.group}>
            <tr><th colSpan={7} scope="colgroup" className="bg-indigo-500/5 px-6 py-2.5 text-xs font-extrabold uppercase tracking-wider text-indigo-800">{g.group}</th></tr>
            {g.rows.map((r) => (
              <tr key={r.label} className={`border-t border-line ${r.highlight ? "bg-gradient-to-r from-pink-500/[0.07] via-fuchsia-500/[0.05] to-indigo-500/[0.07]" : ""}`}>
                <th scope="row" className={`px-6 py-4 ${r.highlight ? "text-lg font-extrabold text-fg" : "font-medium text-fg"}`}>
                  {r.label}
                  {r.hint && (r.highlight
                    ? <span className="mt-1.5 block text-base font-extrabold leading-snug text-fuchsia-700">{r.hint}</span>
                    : <span className="mt-0.5 block text-xs font-normal text-fg-3">{r.hint}</span>)}
                </th>
                {COLUMNS.map((c) => (
                  <td key={c.key} className={`px-4 py-4 text-center ${currentPlan === c.key ? "bg-indigo-50/60" : ""}`}><Cell v={r[c.key]} /></td>
                ))}
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  );
}
