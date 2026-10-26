import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { IconBook2, IconChevronLeft, IconChevronRight, IconCompass, IconX } from "@tabler/icons-react";
import api from "../../api/client";
import { useAuth } from "../../context/AuthContext.jsx";
import { can } from "../../permissions.js";
import { planAllowsFeature } from "../../planAccess.js";

const TOUR_ACTIVE_KEY = "crm_quick_tour_active";
const TOUR_STEP_KEY = "crm_quick_tour_step";

const TOUR_STEPS = [
  { route: "/dashboard", selector: ".dashboard-welcome", title: "Welcome to your CRM", body: "Start here for a live summary of your workspace, the work that needs attention, and your team’s progress." },
  { route: "/dashboard", selector: "#crm-navigation nav, .mobile-menu-button", title: "Move around your workspace", body: "Use the main navigation to open leads, customers, tasks, communication, reports, employees, and settings." },
  { route: "/dashboard", selector: ".global-search", title: "Find anything quickly", body: "Search across CRM records from any page without leaving your current workflow." },
  { route: "/dashboard", selector: ".control-health-panel", title: "Check business health", body: "This score combines live pipeline, conversion, and execution signals so you can see what needs attention." },
  { route: "/dashboard", selector: ".control-kpi-row", title: "Track the numbers that matter", body: "Open leads, customers, tasks, and other key totals link directly to the records behind each number." },
  { route: "/dashboard", selector: ".control-main-grid", title: "Understand performance", body: "Charts, pipeline stages, recent activity, and recommendations help you decide what to do next." },
  { route: "/leads", selector: ".lead-workspace-head", title: "Work every opportunity", body: "The Leads workspace keeps enquiries, ownership, priority, stage, and follow-up activity together." },
  { route: "/leads", selector: ".lead-add-button", title: "Add your first lead", body: "Create a lead manually here. Your customized fields and forms are used automatically.", permission: ["leads", "create"] },
  { route: "/leads", selector: ".smart-lead-controls", title: "Focus with quick filters", body: "Search and filter by source, status, dates, or switch between the table and visual pipeline." },
  { route: "/leads", selector: ".lead-results, .pipeline-board", title: "Manage the live pipeline", body: "Open a record to review its details, communicate, assign work, update its stage, or record the outcome." },
  { route: "/settings?tab=integrations", selector: ".settings-hero", title: "Control your CRM settings", body: "This workspace brings company identity, communication connections, lead forms, automation, employee access, and billing together. The status indicators show whether important services are ready.", permission: ["settings", "view"] },
  { route: "/settings?tab=integrations", selector: ".settings-nav", title: "Open each settings section", body: "Use these tabs to move between Company & Integrations, WhatsApp Templates, Branches & Departments, Fields and Forms, AI Follow-ups, Permissions, and Plan & Billing. Your plan and role determine which tabs are available.", permission: ["settings", "view"] },
  { route: "/settings?tab=integrations", selector: ".company-profile-settings", title: "Complete your company profile", body: "Save the official company name, email, phone, website, city, GST number, tagline, and logo. The workspace code identifies this company when employees sign in or products connect.", permission: ["settings", "view"] },
  { route: "/settings?tab=integrations", selector: "#whatsapp-integration", title: "Connect WhatsApp Business", body: "Connect the correct Meta business account and phone number so the CRM can send approved templates, campaign messages, login codes, and customer communication. Administrators can use guided setup or advanced credentials.", permission: ["settings", "view"] },
  { route: "/settings?tab=integrations", selector: "#gmail-integration", title: "Connect the company Gmail", body: "Configure the company sender address and Google app password for email follow-ups and login-code delivery when WhatsApp is unavailable. Credentials are stored securely and are never displayed again.", permission: ["settings", "view"] },
  { route: "/settings?tab=integrations", selector: "#connect-products", title: "Connect DigiDARA products", body: "Generate a secure workspace connection for Voice AI or Automation. Connected products can send approved leads and activity into the correct CRM workspace without sharing employee passwords.", permission: ["settings", "view"] },
  { route: "/settings?tab=whatsapp_templates", selector: ".wa-template-toolbar", title: "Manage WhatsApp templates", body: "Start with a ready-made message or create your own. Templates are submitted to Meta for approval before they can be used for campaigns or business-initiated conversations.", permission: ["settings", "view"], feature: "campaigns" },
  { route: "/settings?tab=whatsapp_templates", selector: ".wa-template-tabs", title: "Review templates and automation", body: "Ready-made Templates contains reusable starting points. Your Meta Templates shows approval status and rejection reasons. Automatic Messages connects approved templates to CRM events.", permission: ["settings", "view"], feature: "campaigns" },
  { route: "/settings?tab=employee_setup", selector: ".employee-setup-settings", title: "Organize branches and departments", body: "Create the location and team choices used in employee profiles, assignments, filters, and reporting. Existing employee records remain safe when these lists are updated.", permission: ["settings", "view"] },
  { route: "/settings?tab=lead_customization", selector: ".lead-customization-card", title: "Make lead capture fit your business", body: "Fields and Forms controls what employees collect for every enquiry. Create form types, add questions, change labels, choose required fields, preview the result, and publish when it is ready.", permission: ["settings", "view"] },
  { route: "/settings?tab=lead_customization", selector: ".customization-tabs", title: "Configure the complete lead workflow", body: "Forms & Fields designs data entry. Table Columns controls the Leads table. Sources records where enquiries came from. Pipeline Stages defines the journey from a new lead to won, lost, or closed.", permission: ["settings", "view"] },
  { route: "/settings?tab=lead_customization", selector: ".form-builder-shell", title: "Build and preview each form", body: "Choose a form type on the left, add or reorder fields in the centre, and test the live preview on the right. Publishing updates future lead screens without deleting data already saved in records.", permission: ["settings", "view"] },
  { route: "/settings?tab=ai_followups", selector: ".ai-followup-settings", title: "Set safe AI follow-up rules", body: "Control whether automation runs, the cadence for hot, warm and cold leads, working days and hours, maximum messages, stop conditions, delivery channel, and AI model.", permission: ["settings", "view"], feature: "ai_followups" },
  { route: "/settings?tab=permissions", selector: ".permission-workspace", title: "Protect access with roles", body: "Choose a role and enable only the pages and actions its employees need. Administrator access is protected, while custom roles can be reviewed and updated here.", permission: ["settings", "manage"] },
  { route: "/settings?tab=billing", selector: ".billing-catalog-head, .billing-plans", title: "Compare CRM plans", body: "Review the current subscription and compare every plan's users, features, limits, and monthly price. Administrators can securely choose the next available plan here.", permission: ["settings", "view"] },
  { route: "/settings?tab=billing", selector: ".member-addon-section", title: "Add CRM members when needed", body: "Each paid add-on member receives an individual CRM login. Select the number of additional members, review the monthly total, and complete billing without changing existing records or access history.", permission: ["settings", "view"] },
];

const emptyRect = { top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0 };

export default function OnboardingGuide() {
  const { user, subscription } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [active, setActive] = useState(() => window.sessionStorage.getItem(TOUR_ACTIVE_KEY) === "true");
  const [stepIndex, setStepIndex] = useState(() => Number(window.sessionStorage.getItem(TOUR_STEP_KEY)) || 0);
  const [targetRect, setTargetRect] = useState(emptyRect);
  const [targetReady, setTargetReady] = useState(false);
  const [saving, setSaving] = useState(false);

  const steps = useMemo(() => TOUR_STEPS.filter((step) => (
    (!step.permission || can(user, ...step.permission))
    && (!step.feature || planAllowsFeature(subscription, step.feature))
    && (!subscription?.read_only || !step.route.startsWith("/settings") || step.route.includes("tab=billing"))
  )), [user, subscription]);
  const safeIndex = Math.min(stepIndex, Math.max(steps.length - 1, 0));
  const step = steps[safeIndex];

  useEffect(() => {
    let mounted = true;
    api.get("/onboarding").then(({ data }) => {
      if (!mounted) return;
      const sessionActive = window.sessionStorage.getItem(TOUR_ACTIVE_KEY) === "true";
      if (sessionActive || (data.eligible && !data.completed_at && !data.state?.dismissed)) {
        window.sessionStorage.setItem(TOUR_ACTIVE_KEY, "true");
        setActive(true);
      }
    }).catch(() => {});
    return () => { mounted = false; };
  }, [user?.id]);

  useEffect(() => {
    const restart = async () => {
      setSaving(true);
      window.sessionStorage.setItem(TOUR_ACTIVE_KEY, "true");
      window.sessionStorage.setItem(TOUR_STEP_KEY, "0");
      setStepIndex(0);
      setActive(true);
      try {
        await api.patch("/onboarding", { restart: true });
      } catch {
        // The local tour can still run if progress persistence is temporarily unavailable.
      } finally {
        setSaving(false);
      }
    };
    window.addEventListener("crm:restart-tour", restart);
    return () => window.removeEventListener("crm:restart-tour", restart);
  }, []);

  useEffect(() => {
    if (!active || !step) return;
    window.sessionStorage.setItem(TOUR_ACTIVE_KEY, "true");
    window.sessionStorage.setItem(TOUR_STEP_KEY, String(safeIndex));
    if (`${location.pathname}${location.search}` !== step.route) navigate(step.route);
  }, [active, safeIndex, step, location.pathname, location.search, navigate]);

  useEffect(() => {
    if (!active || !step || location.pathname !== step.route.split("?")[0]) return undefined;
    let attempts = 0;
    let timer;
    const locate = () => {
      const candidates = [...document.querySelectorAll(step.selector)];
      const element = candidates.find((candidate) => {
        const candidateRect = candidate.getBoundingClientRect();
        return candidateRect.width > 0 && candidateRect.height > 0
          && candidateRect.right > 0 && candidateRect.bottom > 0
          && candidateRect.left < window.innerWidth && candidateRect.top < window.innerHeight;
      });
      if (!element) {
        setTargetReady(false);
        if (attempts++ < 50) timer = window.setTimeout(locate, 100);
        return;
      }
      element.scrollIntoView({ behavior: "auto", block: "center", inline: "nearest" });
      const rect = element.getBoundingClientRect();
      const padding = 6;
      const top = Math.max(8, rect.top - padding);
      const left = Math.max(8, rect.left - padding);
      const right = Math.min(window.innerWidth - 8, rect.right + padding);
      const bottom = Math.min(window.innerHeight - 8, rect.bottom + padding);
      setTargetRect({
        top,
        left,
        right,
        bottom,
        width: Math.max(0, right - left),
        height: Math.max(0, bottom - top),
      });
      setTargetReady(rect.width > 0 && rect.height > 0);
    };
    timer = window.setTimeout(locate, 80);
    window.addEventListener("resize", locate);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", locate);
    };
  }, [active, step, location.pathname, location.search]);

  async function closeTour(completed = false) {
    setSaving(true);
    try {
      await api.patch("/onboarding", completed ? { completed: true } : { welcome_seen: true, dismissed: true });
    } catch {
      // Closing the tour should never trap the user if the progress API is unavailable.
    } finally {
      window.sessionStorage.removeItem(TOUR_ACTIVE_KEY);
      window.sessionStorage.removeItem(TOUR_STEP_KEY);
      setActive(false);
      setSaving(false);
    }
  }

  function move(direction) {
    const next = Math.max(0, Math.min(steps.length - 1, safeIndex + direction));
    window.sessionStorage.setItem(TOUR_STEP_KEY, String(next));
    setTargetReady(false);
    setStepIndex(next);
  }

  function launch() {
    window.dispatchEvent(new CustomEvent("crm:restart-tour"));
  }

  if (!active || !step) {
    return <button className="onboarding-launcher" type="button" onClick={launch} disabled={saving} aria-label="Start CRM quick tour" title="CRM quick tour"><IconBook2 size={20} /></button>;
  }

  const progress = ((safeIndex + 1) / steps.length) * 100;
  return <div className="product-tour" aria-live="polite">
    {targetReady && <>
      <div className="tour-dimmer tour-dimmer-top" style={{ height: targetRect.top }} />
      <div className="tour-dimmer tour-dimmer-left" style={{ top: targetRect.top, width: targetRect.left, height: targetRect.height }} />
      <div className="tour-dimmer tour-dimmer-right" style={{ top: targetRect.top, left: targetRect.right, height: targetRect.height }} />
      <div className="tour-dimmer tour-dimmer-bottom" style={{ top: targetRect.bottom }} />
      <div className="tour-spotlight" style={{ top: targetRect.top, left: targetRect.left, width: targetRect.width, height: targetRect.height }} />
    </>}
    {!targetReady && <div className="tour-dimmer tour-dimmer-full" />}
    <section className="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-title">
      <header><span><IconCompass size={20} /> CRM GUIDED TOUR</span><button type="button" onClick={() => closeTour(false)} disabled={saving} aria-label="Close tour"><IconX size={20} /></button></header>
      <small>Step {safeIndex + 1} of {steps.length}</small>
      <h2 id="tour-title">{step.title}</h2>
      <p>{step.body}</p>
      <div className="tour-progress"><span style={{ width: `${progress}%` }} /></div>
      <footer>
        <button className="tour-skip" type="button" onClick={() => closeTour(false)} disabled={saving}>Skip tour</button>
        <div>
          <button className="tour-back" type="button" onClick={() => move(-1)} disabled={saving || safeIndex === 0}><IconChevronLeft size={17} />Back</button>
          {safeIndex === steps.length - 1
            ? <button className="tour-next" type="button" onClick={() => closeTour(true)} disabled={saving}>{saving ? "Finishing..." : "Finish"}</button>
            : <button className="tour-next" type="button" onClick={() => move(1)} disabled={saving}>Next<IconChevronRight size={17} /></button>}
        </div>
      </footer>
    </section>
  </div>;
}
