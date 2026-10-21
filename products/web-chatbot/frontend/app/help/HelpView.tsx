"use client";

import { useState } from "react";
import { ContactBody } from "../contact/body";
import { CookiesBody } from "../cookies/body";
import { DataDeletionBody } from "../data-deletion/body";
import { PrivacyBody } from "../privacy/body";
import { RefundBody } from "../refund/body";
import { TermsBody } from "../terms/body";
import { PolicyNavContext } from "../../components/PolicyNav";
import { HelpCentre } from "./HelpCentre";

const DOCS: { id: string; label: string; title: string; updated: string; Body: () => React.JSX.Element }[] = [
  { id: "terms", label: "Terms", title: "Terms of Service", updated: "October 21, 2026", Body: TermsBody },
  { id: "privacy", label: "Privacy", title: "Privacy Policy", updated: "October 21, 2026", Body: PrivacyBody },
  { id: "refund", label: "Refunds", title: "Refund & Cancellation Policy", updated: "October 21, 2026", Body: RefundBody },
  { id: "cookies", label: "Cookies", title: "Cookie Policy", updated: "October 21, 2026", Body: CookiesBody },
  { id: "data-deletion", label: "Data deletion", title: "Data Deletion Instructions", updated: "October 21, 2026", Body: DataDeletionBody },
  { id: "contact", label: "Contact", title: "Contact us", updated: "", Body: ContactBody },
];

/** Help centre and all policy pages inside the dashboard, so the sidebar stays and nothing opens in a new page. */
export function HelpView() {
  const [tab, setTab] = useState("help");
  const doc = DOCS.find((d) => d.id === tab);
  const select = (id: string) => setTab(id === "help" ? "help" : id);

  return (
    <PolicyNavContext.Provider value={select}>
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6">
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Help and policies">
        {[{ id: "help", label: "Help centre" }, ...DOCS].map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => select(t.id)}
            className={`rounded-full border px-4 py-1.5 text-sm font-semibold transition ${
              tab === t.id ? "border-transparent bg-gradient-to-r from-indigo-600 to-fuchsia-600 text-white shadow-md shadow-indigo-500/25" : "border-line bg-surface text-fg-2 hover:text-fg"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {doc ? (
        <article className="tn-dark text-slate-300">
          <h1 className="text-2xl font-black text-white">{doc.title}</h1>
          {doc.updated && <p className="mt-1 text-sm text-slate-500">Last updated: {doc.updated}</p>}
          <div className="[&>div]:mt-6 [&>div]:text-[15px] [&>div]:leading-7"><doc.Body /></div>
        </article>
      ) : (
        <HelpCentre />
      )}
    </div>
    </PolicyNavContext.Provider>
  );
}
