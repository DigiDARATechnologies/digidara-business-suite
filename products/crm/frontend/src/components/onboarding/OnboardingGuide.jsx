import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { IconBook2, IconCheck, IconChevronRight, IconRocket, IconX } from "@tabler/icons-react";
import api from "../../api/client";
import { useAuth } from "../../context/AuthContext.jsx";
import { can } from "../../permissions.js";
import { planAllowsFeature } from "../../planAccess.js";


const ADMIN_STEPS = [
  { key: "company_profile", title: "Complete your company profile", detail: "Add the company identity used across messages and reports.", to: "/settings?tab=integrations", page: "settings" },
  { key: "lead_customization", title: "Prepare your lead workspace", detail: "Review forms, fields, sources and pipeline stages.", to: "/settings?tab=lead_customization", page: "settings" },
  { key: "first_lead", title: "Add or import your first lead", detail: "Start building the pipeline your team will work from.", to: "/leads", page: "leads" },
  { key: "email_setup", title: "Connect the company email", detail: "Enable email delivery and the fallback staff login code.", to: "/settings?tab=integrations", page: "settings" },
  { key: "whatsapp_setup", title: "Connect WhatsApp (optional)", detail: "Configure WhatsApp now, or mark this step complete to skip it.", to: "/settings?tab=integrations", page: "settings", optional: true },
  { key: "team_setup", title: "Add employees and assign roles", detail: "Invite the team and give each person the correct access.", to: "/employees", page: "employees" },
  { key: "dashboard_review", title: "Review your business dashboard", detail: "See the pipeline, activity, tasks and performance overview.", to: "/dashboard", page: "dashboard" },
];

const STAFF_STEPS = [
  { key: "staff_workspace", title: "Review your CRM workspace", detail: "Learn which pages and actions are available for your role.", to: "/dashboard", page: "dashboard" },
  { key: "assigned_leads", title: "Open your assigned leads", detail: "Review enquiries assigned to you and keep their status current.", to: "/leads", page: "leads" },
  { key: "tasks_review", title: "Review your tasks", detail: "Check due work, reminders and completed activities.", to: "/tasks", page: "tasks" },
];

export default function OnboardingGuide() {
  const { user, subscription } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [guide, setGuide] = useState(null);
  const [welcomeOpen, setWelcomeOpen] = useState(false);
  const [panelOpen, setPanelOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    api.get("/onboarding").then(({ data }) => {
      if (!active) return;
      setGuide(data);
      if (data.eligible && !data.completed_at && !data.state?.welcome_seen) setWelcomeOpen(true);
      else if (data.eligible && !data.completed_at && !data.state?.dismissed) setPanelOpen(true);
    }).catch(() => {});
    return () => { active = false; };
  }, [user?.id]);

  const steps = useMemo(() => {
    const source = guide?.role === "staff" ? STAFF_STEPS : ADMIN_STEPS;
    return source.filter((step) => can(user, step.page));
  }, [guide?.role, user]);
  const completed = guide?.state?.completed_steps || [];
  const doneCount = steps.filter((step) => completed.includes(step.key)).length;
  const progress = steps.length ? Math.round((doneCount / steps.length) * 100) : 0;
  const tenantName = user?.tenant?.name || "your workspace";
  const aiAvailable = planAllowsFeature(subscription, "ai_chat");

  async function save(changes) {
    setSaving(true);
    try {
      const { data } = await api.patch("/onboarding", changes);
      setGuide(data);
      return data;
    } catch {
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function startGuide() {
    const data = await save(guide?.eligible
      ? { welcome_seen: true, dismissed: false }
      : { restart: true, dismissed: false });
    if (!data) return;
    setWelcomeOpen(false);
    setPanelOpen(true);
  }

  async function exploreLater() {
    await save({ welcome_seen: true, dismissed: true });
    setWelcomeOpen(false);
    setPanelOpen(false);
  }

  async function toggleStep(step) {
    const next = completed.includes(step.key)
      ? completed.filter((key) => key !== step.key)
      : [...completed, step.key];
    const allDone = steps.length > 0 && steps.every((item) => next.includes(item.key));
    await save({ completed_steps: next, completed: allDone });
    if (allDone) setPanelOpen(false);
  }

  async function openStep(step) {
    if (location.pathname + location.search !== step.to) navigate(step.to);
  }

  async function restart() {
    const data = await save({ restart: true });
    if (data) setPanelOpen(true);
  }

  return <>
    <button className="onboarding-launcher" type="button" onClick={() => guide?.completed_at ? restart() : startGuide()} aria-label="Open CRM guide">
      <IconBook2 size={18} /><span>CRM Guide</span>
      {!guide?.completed_at && guide?.eligible && <b>{doneCount}/{steps.length}</b>}
    </button>

    {welcomeOpen && <div className="onboarding-overlay" role="presentation">
      <section className="onboarding-welcome" role="dialog" aria-modal="true" aria-labelledby="onboarding-welcome-title">
        <button className="onboarding-close" type="button" onClick={exploreLater} aria-label="Close welcome guide"><IconX size={18} /></button>
        <div className="onboarding-welcome-icon"><IconRocket size={30} /></div>
        <span className="eyebrow">Your CRM is ready</span>
        <h2 id="onboarding-welcome-title">Welcome to DigiDARA CRM</h2>
        <p>Let’s prepare {tenantName} for its first lead. This short guide explains each step in simple language and never blocks normal CRM work.</p>
        <div className="onboarding-welcome-points">
          <span><IconCheck size={16} /> About five minutes</span>
          <span><IconCheck size={16} /> Resume whenever you want</span>
          <span><IconCheck size={16} /> Based on your permissions</span>
        </div>
        <div className="onboarding-welcome-actions">
          <button className="btn ghost" type="button" onClick={exploreLater} disabled={saving}>Explore later</button>
          <button className="btn primary" type="button" onClick={startGuide} disabled={saving}>{saving ? "Starting..." : "Start setup"}<IconChevronRight size={17} /></button>
        </div>
      </section>
    </div>}

    {panelOpen && !welcomeOpen && <aside className="onboarding-panel" aria-label="CRM setup guide">
      <header>
        <div><span className="eyebrow">Getting started</span><h2>{guide?.role === "staff" ? "Your workspace guide" : "Set up your CRM"}</h2></div>
        <button className="onboarding-close" type="button" onClick={exploreLater} aria-label="Close CRM guide"><IconX size={18} /></button>
      </header>
      <div className="onboarding-progress-copy"><span>{doneCount} of {steps.length} completed</span><strong>{progress}%</strong></div>
      <div className="onboarding-progress"><span style={{ width: `${progress}%` }} /></div>
      <div className="onboarding-step-list">
        {steps.map((step, index) => {
          const done = completed.includes(step.key);
          return <article className={done ? "done" : ""} key={step.key}>
            <button className="onboarding-check" type="button" onClick={() => toggleStep(step)} disabled={saving} aria-label={`${done ? "Mark incomplete" : "Mark complete"}: ${step.title}`}>
              {done ? <IconCheck size={15} /> : index + 1}
            </button>
            <button className="onboarding-step-copy" type="button" onClick={() => openStep(step)}>
              <strong>{step.title}</strong><span>{step.detail}</span>
            </button>
            <button className="onboarding-step-open" type="button" onClick={() => openStep(step)} aria-label={`Open ${step.title}`}><IconChevronRight size={17} /></button>
          </article>;
        })}
      </div>
      <footer>
        <span>{aiAvailable ? "Tip: AI Chat can help you understand CRM data after setup." : "You can reopen this guide at any time."}</span>
        {doneCount === steps.length && steps.length > 0 && <button className="btn primary" type="button" onClick={() => save({ completed: true }).then(() => setPanelOpen(false))}>Finish guide</button>}
      </footer>
    </aside>}
  </>;
}
