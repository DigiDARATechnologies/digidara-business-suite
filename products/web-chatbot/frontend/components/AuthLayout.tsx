import { ReactNode } from "react";
import { Card } from "./ui";
import { SiteNavbar } from "./SiteNavbar";
import "./marketing/zoho.css";

const HIGHLIGHTS = [
  { title: "Set up an AI agent in minutes", desc: "Give it a name, tone, and rules — no code required." },
  { title: "Teach it your business", desc: "Paste FAQs or upload a PDF and it answers from your own content." },
  { title: "Every chat becomes a lead", desc: "Conversations land straight in your pipeline, automatically." },
];

export function AuthLayout({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="zl flex min-h-screen flex-col bg-slate-50">
      <SiteNavbar />
      <main className="relative flex flex-1">
      {/* Left: brand / value-prop panel (hidden on small screens) */}
      <div className="relative hidden w-[46%] max-w-2xl flex-col justify-between overflow-hidden bg-gradient-to-br zl-band zl-dark px-12 py-14 text-white lg:flex">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-40"
          style={{
            backgroundImage:
              "radial-gradient(30rem 20rem at 20% 10%, rgba(255,255,255,0.18), transparent 60%), radial-gradient(24rem 18rem at 90% 90%, rgba(255,255,255,0.12), transparent 55%)",
          }}
        />
        <div aria-hidden />

        <div className="relative flex flex-col gap-8">
          <h2 className="text-5xl leading-[1.1]">
            Turn every conversation into a lead.
          </h2>
          <div className="flex flex-col gap-6">
            {HIGHLIGHTS.map((h) => (
              <div key={h.title} className="flex items-start gap-3">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white/15 ring-1 ring-white/25">
                  <svg className="h-3.5 w-3.5 text-white" viewBox="0 0 20 20" fill="currentColor">
                    <path
                      fillRule="evenodd"
                      d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z"
                      clipRule="evenodd"
                    />
                  </svg>
                </span>
                <div>
                  <p className="text-lg font-semibold text-white">{h.title}</p>
                  <p className="mt-1 text-base leading-7 text-blue-50/90">{h.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-xs text-white/50">&copy; {new Date().getFullYear()} DigiDARA Automation. All rights reserved.</p>
      </div>

      {/* Right: form panel */}
      <div className="relative flex flex-1 items-center justify-center overflow-hidden px-4 py-12">
        <div
          aria-hidden
          className="pointer-events-none absolute left-1/2 top-[-12rem] h-[28rem] w-[42rem] -translate-x-1/2 rounded-full bg-indigo-200/40 blur-3xl dark:bg-indigo-600/20 lg:hidden"
        />
        <div className="relative flex w-full max-w-md flex-col gap-6 animate-fade-in-up">
          <Card className="p-9 [&_input]:py-3 [&_input]:text-base [&_label]:text-[15px] [&_button]:text-[15px] [&_p]:text-[15px]">
            <div className="mb-6 text-center">
              <h1 className="text-3xl text-slate-900">{title}</h1>
              {subtitle && <p className="mt-2 text-base text-slate-500">{subtitle}</p>}
            </div>
            {children}
          </Card>
        </div>
      </div>
    </main>
    </div>
  );
}
