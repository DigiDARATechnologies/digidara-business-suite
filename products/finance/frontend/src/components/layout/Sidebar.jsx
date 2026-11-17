import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { FiBarChart2, FiBriefcase, FiChevronLeft, FiChevronRight, FiFileText, FiFolder, FiHome, FiLogOut, FiMail, FiRepeat, FiSettings, FiShield, FiTrendingDown, FiUsers, FiX } from "react-icons/fi";
import { BizBrand } from "../common/BizBrand";
import { useAuth } from "../../context/AuthContext";

export default function Sidebar({ collapsed, setCollapsed, mobileOpen, onMobileClose }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const handleLogout = () => { logout(); navigate("/login"); };

  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const navGroups = [
    { title: "Finance", items: [
      { to: "/dashboard", label: "Dashboard", Icon: FiHome },
      ...(studentsModuleEnabled ? [{ to: "/student-finance", label: "Students", Icon: FiUsers }] : []),
      { to: "/client-finance", label: "Clients", Icon: FiBriefcase },
      { to: "/projects", label: "Projects", Icon: FiFolder },
      { to: "/contracts", label: "Contracts", Icon: FiShield },
      { to: "/invoice", label: "Invoices", Icon: FiFileText },
      { to: "/expenses", label: "Expenses", Icon: FiTrendingDown },
      { to: "/subscriptions", label: "Subscriptions", Icon: FiRepeat },
      { to: "/payment-reminders", label: "Payment Reminders", Icon: FiMail },
    ]},
    { title: "AI & Insights", items: [
      { to: "/reports", label: "AI Reports", Icon: FiBarChart2 },
    ]},
    { title: "Administration", items: [
      { to: "/settings", label: "Settings", Icon: FiSettings, end: true },
    ]},
  ];

  return (
    <>
      {mobileOpen && <button type="button" className="fixed inset-0 z-[79] bg-slate-950/35 backdrop-blur-[2px] lg:hidden" onClick={onMobileClose} aria-label="Close navigation" />}
      <aside className={`fixed inset-y-0 left-0 z-[80] flex w-60 flex-col overflow-hidden border-r border-white/10 bg-[#24133F] text-white shadow-[18px_0_40px_-30px_rgba(22,12,39,.72)] transition-[width,transform] duration-300 ${collapsed ? "lg:w-20" : "lg:w-60"} ${mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"}`}>
        <div className="flex h-[72px] items-center gap-3 border-b border-white/12 px-4">
          <a className="biz-brand-link shrink-0" href="https://finance.bizdara.com/" aria-label="BizDARA Finance home"><BizBrand onDark markOnly /></a>
          {!collapsed && <div className="min-w-0 flex-1"><p className="truncate text-sm font-bold">BizDARA Finance</p><p className="mt-0.5 text-[11px] font-medium tracking-[.05em] text-white/65">Finance Intelligence</p></div>}
          <button type="button" className="grid h-9 w-9 place-items-center rounded-lg text-white/70 hover:bg-white/10 hover:text-white lg:hidden" onClick={onMobileClose} aria-label="Close navigation"><FiX /></button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-5" aria-label="Product navigation">
          {navGroups.map((group) => <div className="mb-6 last:mb-0" key={group.title}>
            {!collapsed && <p className="mb-2.5 px-3 text-[11px] font-semibold uppercase tracking-[.13em] text-white/58">{group.title}</p>}
            <div className="space-y-1">{group.items.map(({ to, label, Icon, end }) => <NavLink key={to} to={to} end={end} onClick={onMobileClose} title={collapsed ? label : ""} className={({ isActive }) => `group relative flex min-h-11 items-center gap-3 rounded-xl px-2.5 text-[14px] font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/70 ${isActive ? "bg-[#6D4AFF] text-white shadow-[0_10px_24px_-15px_rgba(109,74,255,.85)] before:absolute before:left-0 before:h-5 before:w-[3px] before:rounded-r-full before:bg-white" : "text-white/82 hover:bg-white/10 hover:text-white"} ${collapsed ? "justify-center" : ""}`}>
              <span className="relative grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-white/8 transition group-hover:bg-white/12"><Icon size={18} /></span>{!collapsed && <span className="leading-4 flex-1">{label}</span>}
            </NavLink>)}</div>
          </div>)}
        </nav>

        <div className="border-t border-white/10 p-3">
          <div className={`mb-2 flex items-center gap-3 rounded-xl bg-white/8 p-2.5 ${collapsed ? "justify-center" : ""}`}>
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-[#7254DA] text-xs font-black">{user?.username?.charAt(0).toUpperCase() || "U"}</span>
            {!collapsed && <div className="min-w-0"><p className="truncate text-xs font-bold">{user?.username || "User"}</p><p className="truncate text-[10px] text-white/55">{user?.email || user?.role || "Finance Admin"}</p></div>}
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={() => setCollapsed(!collapsed)} className="hidden h-9 flex-1 place-items-center rounded-lg bg-white/8 text-white/75 hover:bg-white/14 hover:text-white lg:grid" title={collapsed ? "Expand sidebar" : "Collapse sidebar"}>{collapsed ? <FiChevronRight /> : <FiChevronLeft />}</button>
            <button type="button" onClick={handleLogout} className="grid h-9 flex-1 place-items-center rounded-lg bg-white/8 text-white/75 hover:bg-rose-400/20 hover:text-white" title="Sign out"><FiLogOut /></button>
          </div>
        </div>
      </aside>
    </>
  );
}
