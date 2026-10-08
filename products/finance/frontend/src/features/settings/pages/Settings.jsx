import React from "react";
import { Link } from "react-router-dom";
import {
  FiActivity,
  FiBell,
  FiBriefcase,
  FiCheckCircle,
  FiChevronRight,
  FiFileText,
  FiLock,
  FiSettings,
  FiSun,
  FiUser,
  FiBox,
  FiBookOpen,
} from "react-icons/fi";
import PageHeader from "../../../components/ui/PageHeader";
import { useAuth } from "../../../context/AuthContext";

const settingCards = [
  {
    icon: FiBriefcase,
    label: "Company Profile",
    description: "Controls the business name, GST, address, contact details, and logo shown on invoices and reports.",
    to: "/settings/company",
    group: "Business setup",
    priority: "Invoice identity",
    tone: "border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_62%,#EDE9FE_100%)] text-violet-700",
  },
  {
    icon: FiBookOpen,
    label: "Modules",
    description: "Enable the optional Students module for organizations that manage student fees and records.",
    to: "/settings/modules",
    group: "Organization",
    priority: "Optional capabilities",
    tone: "border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_62%,#EDE9FE_100%)] text-violet-700",
    adminOnly: true,
  },
  {
    icon: FiUser,
    label: "User Profile",
    description: "Manage your name, email, phone number, and role visibility for account-level actions.",
    to: "/settings/user",
    group: "Account",
    priority: "Personal details",
    tone: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_62%,#D1FAE5_100%)] text-emerald-700",
  },
  {
    icon: FiBox,
    label: "Plan & Usage",
    description: "View your current SaaS plan, feature limits, and track your workspace usage.",
    to: "/settings/plan",
    group: "Account",
    priority: "Subscription details",
    tone: "border-fuchsia-200 bg-[linear-gradient(135deg,#FDF4FF_0%,#FFFFFF_62%,#FAE8FF_100%)] text-fuchsia-700",
  },
  {
    icon: FiFileText,
    label: "Invoice Settings",
    description: "Set invoice defaults such as numbering, payment terms, currency, and footer messages.",
    to: "/settings/invoice",
    group: "Finance controls",
    priority: "Billing defaults",
    tone: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_62%,#FEF3C7_100%)] text-amber-700",
  },
  {
    icon: FiBell,
    label: "Notification Settings",
    description: "Control reminder rules for due invoices, overdue follow-ups, and finance email alerts.",
    to: "/settings/notifications",
    group: "Finance controls",
    priority: "Reminder rules",
    tone: "border-cyan-200 bg-[linear-gradient(135deg,#ECFEFF_0%,#FFFFFF_62%,#CFFAFE_100%)] text-cyan-700",
  },
  {
    icon: FiSun,
    label: "Theme Settings",
    description: "Choose workspace appearance so finance screens stay comfortable for daily use.",
    to: "/settings/theme",
    group: "Workspace",
    priority: "Visual preference",
    tone: "border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_62%,#DBEAFE_100%)] text-sky-700",
  },
  {
    icon: FiLock,
    label: "Security Settings",
    description: "Update password controls and review active sessions connected to the finance account.",
    to: "/settings/security",
    group: "Security",
    priority: "Account protection",
    tone: "border-rose-200 bg-[linear-gradient(135deg,#FFF1F2_0%,#FFFFFF_62%,#FFE4E6_100%)] text-rose-700",
  },
  {
    icon: FiUser,
    label: "Team Management",
    description: "Invite team members, manage roles, and review organization invitations.",
    to: "/settings/team",
    group: "Organization",
    priority: "Admin team control",
    tone: "border-purple-200 bg-[linear-gradient(135deg,#FAF5FF_0%,#FFFFFF_62%,#F3E8FF_100%)] text-purple-700",
    adminOnly: true,
  },
  {
    icon: FiActivity,
    label: "Audit Activity",
    description: "Review recorded security and financial actions with administrator visibility.",
    to: "/settings/audit",
    group: "Security",
    priority: "Admin audit log",
    tone: "border-indigo-200 bg-[linear-gradient(135deg,#EEF2FF_0%,#FFFFFF_62%,#E0E7FF_100%)] text-indigo-700",
    adminOnly: true,
  },
];

function SettingCard({ card }) {
  const Icon = card.icon;
  return (
    <Link to={card.to} className={`group block rounded-2xl border p-4 shadow-[0_12px_30px_rgba(15,23,42,0.07)] transition hover:-translate-y-0.5 hover:shadow-[0_18px_42px_rgba(15,23,42,0.11)] ${card.tone}`}>
      <div className="flex items-start justify-between gap-3">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-white shadow-sm">
          <Icon size={21} aria-hidden="true" />
        </span>
        <span className="inline-flex items-center gap-1 rounded-full bg-white/85 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500">
          Open <FiChevronRight aria-hidden="true" />
        </span>
      </div>
      <p className="mt-4 text-xs font-black uppercase tracking-wide text-slate-500">{card.group}</p>
      <h2 className="mt-1 text-lg font-black text-slate-950">{card.label}</h2>
      <p className="mt-2 min-h-[60px] text-sm leading-5 text-slate-600">{card.description}</p>
      <div className="mt-4 flex items-center gap-2 border-t border-white/80 pt-3 text-xs font-black text-slate-700">
        <FiCheckCircle className="text-emerald-600" aria-hidden="true" />
        {card.priority}
      </div>
    </Link>
  );
}

export default function Settings() {
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const visibleCards = settingCards.filter((card) => !card.adminOnly || isAdmin);

  return (
    <div className="space-y-6">
      <PageHeader
        tone="sky"
        eyebrow="Administration"
        title="Settings Center"
        description="Manage the finance workspace details that affect invoices, reminders, user access, reports, and daily operating controls."
      />

      <section>
        <div className="mb-3 flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="text-lg font-black text-slate-950">Configuration Areas</h2>
            <p className="text-sm text-slate-500">Choose the area you want to maintain.</p>
          </div>
          <span className="inline-flex w-fit items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-black text-slate-600">
            <FiSettings aria-hidden="true" />
            {isAdmin ? "Admin controls enabled" : "Standard user access"}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 xl:grid-cols-3">
          {visibleCards.map((card) => <SettingCard key={card.to} card={card} />)}
        </div>
      </section>
    </div>
  );
}
