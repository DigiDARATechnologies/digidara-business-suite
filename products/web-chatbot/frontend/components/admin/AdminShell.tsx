"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useState } from "react";
import { ThemeToggle } from "../ThemeToggle";
import { Spinner } from "../ui";
import { clearAdminSession } from "../../lib/admin";

const NAV: { href: string; label: string; detail: string; icon: string }[] = [
  { href: "/admin", label: "Overview", detail: "Platform at a glance", icon: "M4 19V9m6 10V5m6 14v-7m4 7H2" },
  { href: "/admin/customers", label: "Customers", detail: "Every business & its health", icon: "M17 20h5v-1a4 4 0 00-3-3.87M9 20H4v-1a4 4 0 013-3.87m5-5.13a4 4 0 100-8 4 4 0 000 8zm6 3a4 4 0 10-8 0h8z" },
  { href: "/admin/revenue", label: "Revenue", detail: "Payments & credit sales", icon: "M12 8c-1.66 0-3 .9-3 2s1.34 2 3 2 3 .9 3 2-1.34 2-3 2m0-8V6m0 12v-2m9-4a9 9 0 11-18 0 9 9 0 0118 0z" },
  { href: "/admin/usage", label: "AI usage", detail: "Tokens & model calls", icon: "M13 2L4 14h7l-1 8 9-12h-7l1-8z" },
  { href: "/admin/channels", label: "Channels", detail: "Website, WhatsApp, Meta", icon: "M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z" },
  { href: "/admin/system", label: "System health", detail: "Services & integrations", icon: "M9 12l2 2 4-4m5.6-2A9 9 0 113 12a9 9 0 0118 0z" },
];

export default function AdminShell({
  title,
  subtitle,
  actions,
  loading,
  error,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  loading?: boolean;
  error?: string | null;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);

  function logout() {
    clearAdminSession();
    router.push("/login");
  }

  const isActive = (href: string) => (href === "/admin" ? pathname === "/admin" : pathname.startsWith(href));

  return (
    <div className="flex min-h-screen bg-slate-50">
      <div aria-hidden className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute left-72 top-0 h-[500px] w-[700px] rounded-full bg-indigo-200/40 blur-[120px] dark:bg-indigo-600/20" />
        <div className="absolute right-0 top-[40%] h-[300px] w-[400px] rounded-full bg-fuchsia-200/30 blur-[100px] dark:bg-fuchsia-600/15" />
      </div>

      {open && <div aria-hidden onClick={() => setOpen(false)} className="fixed inset-0 z-20 bg-slate-900/50 md:hidden" />}

      <aside
        className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col border-r border-white/5 bg-[#09091f] transition-transform duration-200 md:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="border-b border-white/5 p-4">
          <div className="flex items-center gap-3 rounded-2xl bg-white/5 px-3 py-3">
            <img src="/dilogo.png" alt="Digidara" className="h-10 w-10 shrink-0 rounded-full object-contain drop-shadow-md" />
            <div>
              <p className="text-sm font-bold tracking-wide text-white">DIGIDARA</p>
              <p className="text-xs text-fuchsia-300/80">Admin Console</p>
            </div>
          </div>
        </div>

        <div className="sidebar-scroll flex-1 overflow-y-auto p-3">
          <p className="mb-2 px-3 pt-2 text-[10px] font-bold uppercase tracking-widest text-white/50">Manage</p>
          <nav className="flex flex-col gap-1">
            {NAV.map((item) => {
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setOpen(false)}
                  className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 transition-all duration-200 ${
                    active
                      ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                      : "text-white/50 hover:bg-white/5 hover:text-white/80"
                  }`}
                >
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center transition-transform group-hover:scale-110">
                    <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                      <path strokeLinecap="round" strokeLinejoin="round" d={item.icon} />
                    </svg>
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className={`block truncate text-xs font-semibold ${active ? "text-white" : ""}`}>{item.label}</span>
                    <span className="block truncate text-[10px] text-white/55">{item.detail}</span>
                  </span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-white/5 p-3">
          <div className="flex items-center gap-3 rounded-xl bg-white/5 px-3 py-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-xs font-bold text-white">A</span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-white">Platform admin</p>
              <p className="truncate text-[10px] text-white/50">Full access</p>
            </div>
            <button type="button" onClick={logout} title="Log out" className="rounded-lg p-1.5 text-white/50 transition hover:bg-white/10 hover:text-white">
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M15 12H3m0 0l4-4m-4 4l4 4M9 5V4a1 1 0 011-1h8a1 1 0 011 1v16a1 1 0 01-1 1h-8a1 1 0 01-1-1v-1" />
              </svg>
            </button>
          </div>
        </div>
      </aside>

      <div className="relative z-10 flex min-w-0 flex-1 flex-col md:pl-64">
        <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-line bg-surface px-4 py-3 backdrop-blur-xl sm:px-8">
          <button type="button" onClick={() => setOpen(true)} className="rounded-lg p-2 text-fg-2 hover:bg-hover md:hidden" aria-label="Open menu">
            <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
            </svg>
          </button>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-lg font-bold text-fg">{title}</h1>
            {subtitle && <p className="truncate text-xs text-fg-3">{subtitle}</p>}
          </div>
          {actions}
          <ThemeToggle />
        </header>

        <main className="flex-1 px-4 py-6 sm:px-8">
          {loading ? (
            <div className="flex items-center gap-2 py-20 text-sm text-fg-3"><Spinner className="h-4 w-4" /> Loading...</div>
          ) : error ? (
            <p className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-600 dark:text-rose-300">{error}</p>
          ) : (
            <div className="flex flex-col gap-6 animate-fade-in-up">{children}</div>
          )}
        </main>
      </div>
    </div>
  );
}
