import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { IconBook2, IconCheck, IconChevronRight, IconInfoCircle, IconRocket, IconX } from "@tabler/icons-react";
import api from "../../api/client";
import { useAuth } from "../../context/AuthContext.jsx";
import { can } from "../../permissions.js";
import { planAllowsFeature } from "../../planAccess.js";


const ADMIN_STEPS = [
  { key: "company_profile", title: "Complete your company profile", detail: "Add the company identity used across messages and reports.", guide: ["Open Company & Integrations.", "Enter the company name, email and phone number.", "Save the company profile."], to: "/settings?tab=integrations", page: "settings" },
  { key: "lead_customization", title: "Prepare your lead workspace", detail: "Review forms, fields, sources and pipeline stages.", guide: ["Open Fields and Forms.", "Review the form fields, sources and pipeline stages.", "Publish the lead forms when they match your process."], to: "/settings?tab=lead_customization", page: "settings" },
  { key: "first_lead", title: "Add or import your first lead", detail: "Start building the pipeline your team will work from.", guide: ["Open Leads.", "Choose Add lead or Import CSV.", "Save at least one lead to complete this step."], to: "/leads", page: "leads" },
  { key: "email_setup", title: "Connect the company email", detail: "Enable email delivery and the fallback staff login code.", guide: ["Open Company & Integrations.", "Enter the Gmail address and Google app password.", "Save and confirm the email shows as configured."], to: "/settings?tab=integrations", page: "settings" },
  { key: "whatsapp_setup", title: "Connect WhatsApp (optional)", detail: "Configure WhatsApp now, or mark this step complete to skip it.", guide: ["Open Company & Integrations.", "Enter the WhatsApp Phone Number ID and access token.", "Save the connection, or click the numbered circle to skip this optional step."], to: "/settings?tab=integrations", page: "settings", optional: true },
  { key: "team_setup", title: "Add employees and assign roles", detail: "Invite the team and give each person the correct access.", guide: ["Open Employees.", "Add an employee and choose their role.", "The step completes when a second active CRM user exists."], to: "/employees", page: "employees" },
  { key: "dashboard_review", title: "Review your business dashboard", detail: "See the pipeline, activity, tasks and performance overview.", guide: ["Open Dashboard.", "Review the summary cards, pipeline and upcoming work.", "Visiting the dashboard completes this step."], to: "/dashboard", page: "dashboard", completeOnVisit: true },
];

const STAFF_STEPS = [
  { key: "staff_workspace", title: "Review your CRM workspace", detail: "Learn which pages and actions are available for your role.", guide: ["Open your Dashboard.", "Review the pages available in the sidebar.", "Visiting the dashboard completes this step."], to: "/dashboard", page: "dashboard", completeOnVisit: true },
  { key: "assigned_leads", title: "Open your assigned leads", detail: "Review enquiries assigned to you and keep their status current.", guide: ["Open Leads.", "Review the leads assigned to you.", "Open a record and check its current status."], to: "/leads", page: "leads", completeOnVisit: true },
  { key: "tasks_review", title: "Review your tasks", detail: "Check due work, reminders and completed activities.", guide: ["Open Tasks.", "Review pending and overdue work.", "Visiting the task list completes this step."], to: "/tasks", page: "tasks", completeOnVisit: true },
];

export default function OnboardingGuide() {
  const { user, subscription } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [guide, setGuide] = useState(null);
  const [welcomeOpen, setWelcomeOpen] = useState(false);
  const [panelOpen, setPanelOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [expandedStep, setExpandedStep] = useState(null);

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

  useEffect(() => {
    if (!panelOpen) return undefined;
    let active = true;
    const refreshProgress = () => api.get("/onboarding").then(({ data }) => {
      if (active) setGuide(data);
    }).catch(() => {});
    refreshProgress();
    const timer = window.setInterval(refreshProgress, 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [panelOpen, user?.id, location.pathname, location.search]);

  const steps = useMemo(() => {
    const source = guide?.role === "staff" ? STAFF_STEPS : ADMIN_STEPS;
    return source.filter((step) => can(user, step.page));
  }, [guide?.role, user]);
  const savedCompleted = guide?.state?.completed_steps || [];
  const completed = [...new Set([...savedCompleted, ...(guide?.detected_steps || [])])];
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

  useEffect(() => {
    if (!guide || saving) return;
    const visited = steps.find((step) => step.completeOnVisit && location.pathname === step.to.split("?")[0]);
    if (!visited || savedCompleted.includes(visited.key)) return;
    save({ completed_steps: [...savedCompleted, visited.key] });
  }, [location.pathname, guide?.state?.completed_steps]); // eslint-disable-line react-hooks/exhaustive-deps

  async function restart() {
    const data = await save({ restart: true });
    if (data) setPanelOpen(true);
  }

  return <>
    <button className="onboarding-launcher" type="button" onClick={() => guide?.completed_at ? restart() : startGuide()} aria-label="Open CRM guide" title="CRM Guide">
      <IconBook2 size={20} />
    </button>

    {welcomeOpen && <div className="onboarding-overlay" role="presentation">
      <section className="onboarding-welcome" role="dialog" aria-modal="true" aria-labelledby="onboarding-welcome-title">
        <button className="onboarding-close" type="button" onClick={exploreLater} aria-label="Close welcome guide"><IconX size={18} /></button>
        <div className="onboarding-welcome-icon"><IconRocket size={30} /></div>
        <span className="eyebrow">Your CRM is ready</span>
        <h2 id="onboarding-welcome-title">Welcome to DigiDARA AI Powered CRM</h2>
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
      <p className="onboarding-progress-help"><IconInfoCircle size={15} /> Progress updates automatically. Click a step to see how to complete it.</p>
      <div className="onboarding-step-list">
        {steps.map((step, index) => {
          const done = completed.includes(step.key);
          const automatic = (guide?.detected_steps || []).includes(step.key);
          const expanded = expandedStep === step.key;
          return <article className={`${done ? "done" : ""} ${expanded ? "expanded" : ""}`} key={step.key}>
            <button className="onboarding-check" type="button" onClick={() => toggleStep(step)} disabled={saving || automatic} title={automatic ? "Completed automatically from CRM data" : "Click to mark this step complete"} aria-label={`${done ? "Mark incomplete" : "Mark complete"}: ${step.title}`}>
              {done ? <IconCheck size={15} /> : index + 1}
            </button>
            <button className="onboarding-step-copy" type="button" onClick={() => setExpandedStep(expanded ? null : step.key)}>
              <strong>{step.title}</strong><span>{step.detail}</span>
            </button>
            <button className="onboarding-step-open" type="button" onClick={() => setExpandedStep(expanded ? null : step.key)} aria-label={`Show guide for ${step.title}`}><IconChevronRight className={expanded ? "rotated" : ""} size={17} /></button>
            {expanded && <div className="onboarding-step-guide"><strong>How to complete this</strong><ol>{step.guide.map((item) => <li key={item}>{item}</li>)}</ol><button className="btn primary" type="button" onClick={() => openStep(step)}>Open this page <IconChevronRight size={15} /></button></div>}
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
