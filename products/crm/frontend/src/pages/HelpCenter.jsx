import {
  IconArrowRight,
  IconBook2,
  IconBulb,
  IconHelpCircle,
  IconLifebuoy,
  IconSearch,
  IconShieldCheck,
  IconUsers,
} from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const SECTIONS = [
  {
    id: "getting-started",
    title: "Getting started",
    summary: "Understand your workspace, role and the safest daily CRM routine.",
    articles: [
      {
        title: "What is DigiDARA AI Powered CRM?",
        text: "DigiDARA AI Powered CRM is your company workspace for collecting leads, converting them into customers, assigning work, communicating, automating follow-ups and reviewing results. Information is shared only with users who have permission in the same workspace.",
        steps: ["Sign in with the workspace code supplied by your administrator.", "Open Dashboard to review priorities and overdue work.", "Use Leads for new opportunities and Customers for converted relationships.", "Create Tasks or Calendar events for every promised next action.", "Use Reports to review results and Settings to configure the workspace."],
        note: "The pages and actions you see depend on your role and subscription plan. A missing page is usually an access setting, not lost data.",
      },
      {
        title: "Tenant, administrator and staff roles",
        text: "A tenant is one company workspace. The tenant administrator controls company setup, employees, permissions, integrations and billing. Staff members work with the pages and actions their assigned role permits.",
        steps: ["Administrator: configure the workspace before inviting the team.", "Manager or custom role: supervise permitted records and team activity.", "Staff: manage assigned leads, customers, tasks and communication.", "Super administrator: manages tenants and platform access; this is not a normal company role."],
      },
      {
        title: "Navigation, search, alerts and account menu",
        text: "The left navigation opens CRM modules. The top search finds supported records. The bell shows notifications. The moon or sun changes theme. Your profile menu contains profile, Settings when permitted, Help, legal policies, support, bug reporting and Log Out.",
        note: "Use Log Out on shared computers. Closing the browser alone may leave the session active.",
      },
      {
        title: "What the common buttons do",
        text: "Buttons use the same meaning across the CRM. Access to a button can still depend on your role.",
        steps: ["Add or Create opens a new blank record; nothing is stored until you save.", "Save applies the current changes. Wait for the success message before leaving the page.", "Edit changes an existing record. Cancel discards the unfinished edit.", "Delete removes the selected item after confirmation; read the confirmation because some deletions can also remove related data.", "Import adds many records from a supported file. Export downloads the permitted records for review or backup.", "Refresh reloads current server data. Restore defaults replaces customization with the original workspace choices.", "Publish makes saved form configuration available to CRM users; saving a draft alone may not change the live form."],
      },
    ],
  },
  {
    id: "daily-work",
    title: "Daily work: dashboard, leads and customers",
    summary: "Capture every opportunity, keep records accurate and move qualified people forward.",
    articles: [
      {
        title: "Dashboard",
        text: "Dashboard is the daily control centre. It summarizes leads, customers, tasks, activity and alerts so users can decide what needs attention first.",
        steps: ["Review overdue tasks and follow-ups first.", "Open a summary card to reach the related records.", "Check recent activity for changes made by the team.", "Use filters or date controls when available before comparing totals."],
      },
      {
        title: "Leads",
        text: "A lead is a person or business that may become a customer. The Leads page is used to create, import, search, filter, assign, qualify and update opportunities.",
        steps: ["Select Add lead and choose the correct form type.", "Enter all required fields; the workspace can add custom fields.", "Choose an accurate source, owner, status and pipeline stage.", "Save the lead, then add notes, tasks and communication as work progresses.", "Use bulk actions carefully and review selected rows before updating or deleting."],
        note: "Search before creating a lead to avoid duplicates. If a form or field is missing, ask an administrator to check Settings > Fields and Forms and publish the latest configuration.",
      },
      {
        title: "Customers",
        text: "Customers are active or converted relationships. Use this page for customer details, ownership, history and ongoing service work rather than unqualified sales opportunities.",
        steps: ["Open a customer to review contact and business details.", "Keep phone, email and assigned employee current.", "Create a task or event for the next commitment.", "Use Customer Communication for messages and Reports for customer-level trends."],
      },
      {
        title: "Search, filters, columns and record actions",
        text: "Search narrows records by supported identifying fields. Filters refine the list by values such as owner, source, stage or status. Table columns control what users see without deleting stored data.",
        steps: ["Clear old filters if an expected record disappears.", "Use Edit to update a record and Save to commit the change.", "Use Cancel to leave without applying an unfinished edit.", "Treat Delete as permanent unless a confirmation explicitly says data will be preserved."],
      },
    ],
  },
  {
    id: "planning",
    title: "Tasks and calendar",
    summary: "Turn every promise into owned, dated work.",
    articles: [
      {
        title: "Tasks",
        text: "Tasks track follow-ups and internal work. A useful task has a clear title, owner, due date, priority and related lead or customer when applicable.",
        steps: ["Create the task from Tasks or from a related record.", "Assign the person responsible and set a realistic due date.", "Update status as work changes.", "Mark Complete only after the action is finished; do not delete completed work simply to clear the list."],
      },
      {
        title: "Calendar",
        text: "Calendar displays scheduled meetings, reminders and dated work. Use it to understand workload and avoid missed appointments.",
        steps: ["Choose the required date or view.", "Create the event with time, owner and related record.", "Check the date, time zone and attendee details before saving.", "Update or cancel the event when plans change so the team sees the correct schedule."],
      },
    ],
  },
  {
    id: "communication",
    title: "Customer Communication and WhatsApp",
    summary: "Send messages through configured channels and keep conversations connected to CRM records.",
    articles: [
      {
        title: "Customer communication",
        text: "Customer Communication is used for individual or permitted bulk messages. Select recipients carefully, choose the correct channel and review the final message before sending.",
        steps: ["Confirm the customer has a valid phone number or email.", "Select recipients and the appropriate message method.", "Personalize and preview the content.", "Send, then check delivery or failure status when available."],
        note: "Only contact people who may legally receive the message. Do not include passwords, access tokens or unnecessary sensitive data.",
      },
      {
        title: "WhatsApp messages",
        text: "This page shows WhatsApp conversations, bot activity and available AI summaries by contact. It depends on a working WhatsApp Business integration.",
        steps: ["Open a conversation to read the complete context.", "Check delivery indicators before sending the same message again.", "Use approved templates when WhatsApp requires a template.", "If no conversations load, ask an administrator to verify Company & Integrations."],
      },
      {
        title: "WhatsApp templates",
        text: "Templates are reusable messages reviewed by Meta. Ready-made templates can be adapted, Your Meta templates shows workspace submissions, and Automatic messages connects approved content to CRM automation.",
        steps: ["Finish WhatsApp setup in Company & Integrations.", "Choose a suitable ready-made template or select Create your own.", "Keep variables such as customer name in the correct format and provide valid examples.", "Submit to Meta and wait for approval.", "Use only an approved template in campaigns or automation."],
        note: "A rejected template must be corrected and submitted again. The CRM cannot bypass Meta review or WhatsApp messaging rules.",
      },
    ],
  },
  {
    id: "automation",
    title: "AI, follow-ups, workflows and campaigns",
    summary: "Use automation with clear inputs, approval rules and safety limits.",
    articles: [
      {
        title: "AI chat",
        text: "AI chat answers questions using CRM data the signed-in user is permitted to access. Use precise questions, include a time period and verify important decisions against the source records.",
        steps: ["Ask one clear business question at a time.", "Mention the record type, owner, status or period you mean.", "Open underlying records when an answer affects customers, money or compliance.", "Do not use AI output as the only source for a critical decision."],
      },
      {
        title: "AI follow-ups",
        text: "AI follow-ups help identify and contact leads according to the workspace policy. Users review status and outcomes; administrators configure cadence, working hours, channels, limits and stop conditions.",
        steps: ["Ensure the lead has a valid owner and contact method.", "Confirm the preferred channel integration is configured.", "Review generated content and follow-up state.", "Pause or stop outreach when the customer responds, opts out or no longer qualifies."],
      },
      {
        title: "Workflows",
        text: "A workflow performs actions when defined conditions are met. It is best for repeatable processes such as assignment, task creation, notifications or stage changes.",
        steps: ["Name the workflow after the outcome it produces.", "Choose a narrow trigger and verify every condition.", "Add actions in the intended order.", "Test with a non-critical record before enabling it broadly.", "Review workflow history when an action does not run."],
        note: "Avoid two active workflows that repeatedly update each other. Disable an automation before redesigning its trigger or actions.",
      },
      {
        id: "lead-campaigns",
        title: "Lead Campaigns: complete end-to-end guide",
        text: "Lead Campaigns send planned WhatsApp outreach to an eligible lead audience. Follow these sections in order to configure delivery, create and submit a Meta template, choose content and recipients, test the message, launch safely and monitor every recipient.",
        guideSections: [
          {
            title: "1. Connect your WhatsApp Business account",
            summary: "Campaign sending needs valid Meta credentials for this workspace.",
            steps: ["Open Settings > Company & Integrations.", "Enter the WhatsApp Business Account ID, Meta phone number ID and permanent access token.", "Save the configuration, return to Lead Campaigns and confirm the setup card says WhatsApp connected."],
            action: ["Configure WhatsApp", "/settings?tab=integrations#whatsapp-integration"],
          },
          {
            title: "2. Create the message template",
            summary: "Start with a ready-made message or create content for your exact campaign.",
            steps: ["Open Settings > WhatsApp Templates and choose a ready-made template, or select Create your own.", "Use a lowercase template name with numbers or underscores, then choose Marketing or Utility and a language.", "Write the message body with numbered variables in order, such as {{1}}, {{2}} and {{3}}.", "Provide a realistic example for every variable. You may also add an image header, footer and up to three buttons."],
            action: ["Open WhatsApp Templates", "/settings?tab=whatsapp_templates"],
          },
          {
            title: "3. Submit the template to Meta",
            summary: "Meta reviews the template name, category, content, examples and optional media.",
            steps: ["Review the phone preview and confirm every example value is correct.", "Select Submit to Meta. The submission appears under Your Meta templates.", "Use Sync Meta to refresh its status. A Pending template cannot be used in a live campaign.", "If Meta rejects it, read the rejection reason, revise the content and resubmit."],
            note: "Approval is controlled by Meta. The CRM cannot make a pending or rejected template available for campaign sending.",
          },
          {
            title: "4. Choose an eligible audience",
            summary: "Select the intended leads and review which records the CRM excludes.",
            steps: ["Choose All Leads, Hot Leads, Warm Leads, Cold Leads or Custom Filters.", "For a custom audience, filter by status, source, service, destination, city, owner, branch or created date.", "Review Selected, Eligible and Skipped totals before continuing.", "The CRM excludes recipients with invalid contact data, missing consent, an opt-out or a duplicate phone number."],
          },
          {
            title: "5. Choose the approved template and content",
            summary: "Only campaign-eligible templates with an Approved status can be selected.",
            steps: ["Search templates by name or message, or filter by category, language and image requirement.", "Choose the approved template whose purpose matches your audience.", "Map each numbered variable to the correct CRM field, such as name, service, company or a custom field.", "If the approved template uses an image header, upload the actual campaign image before review."],
          },
          {
            title: "6. Preview and send a test",
            summary: "Verify the completed message before it reaches the full audience.",
            steps: ["Check the WhatsApp preview after variables and media are filled.", "Enter a test recipient with the correct country code and select Send test message.", "Confirm the wording, variable values, image, footer and buttons on the receiving phone.", "Correct the source CRM data or choose another template if the preview is inaccurate."],
          },
          {
            title: "7. Save, schedule or launch",
            summary: "Name the campaign clearly and complete the final compliance check.",
            steps: ["Review the audience, eligible count, skipped count, template, language, category and header.", "Select the consent confirmation only after verifying that the recipients are eligible.", "Use Save Draft to finish later, Schedule campaign for a future time, or Launch campaign to queue it now.", "If the page responds slowly, refresh Campaign Analytics before trying again so you do not create duplicates."],
            action: ["Open Lead Campaigns", "/campaigns"],
          },
          {
            title: "8. Monitor delivery and control the campaign",
            summary: "Use real recipient events to understand what happened after launch.",
            steps: ["Sent means Meta accepted the send; Delivered means it reached the device; Read means the recipient opened it.", "Open the campaign to inspect recipient-level status and failure information.", "Pause or resume an active campaign, cancel one that should stop and export results when required.", "Use Refresh to retrieve the latest campaign and delivery totals."],
          },
        ],
        troubleshooting: [
          ["No approved templates", "Open WhatsApp Templates, select Sync Meta and check whether the template is Pending or Rejected."],
          ["Recipients are skipped", "Check phone format, marketing consent, WhatsApp opt-in, opt-out state and duplicate records."],
          ["Variables look incorrect", "Return to Prepare message and map every template variable to the correct CRM field."],
          ["Campaign cannot launch", "Confirm WhatsApp is connected, the template is approved, required media exists and consent confirmation is selected."],
          ["Delivery is not updating", "Refresh Campaign Analytics, then verify recipient details before attempting another send."],
        ],
      },
    ],
  },
  {
    id: "team-reports",
    title: "Reports, employees and organization",
    summary: "Measure work accurately and give each team member the correct access.",
    articles: [
      {
        title: "Reports",
        text: "Reports summarize conversion, demand, sources and team activity from saved CRM records. Report totals are only as accurate as the underlying dates, stages, owners and statuses.",
        steps: ["Select the intended report and date range.", "Apply the same filters when comparing two periods.", "Investigate unexpected totals by opening the source records.", "Correct the record data rather than manually changing a report result."],
      },
      {
        title: "Employees",
        text: "Employees controls team accounts, assignments and role membership. Administrators can add staff, choose branch and department, activate or deactivate access and assign an appropriate role.",
        steps: ["Create an employee with a unique, correct email or login ID.", "Assign the correct branch, department and role.", "Send the workspace code and sign-in instructions securely.", "Deactivate former employees promptly and reassign their open work."],
      },
      {
        title: "Roles and permissions",
        text: "Permissions decide which pages a role can view and which actions it can create, update, delete or manage. Changes affect every active employee assigned to that role.",
        steps: ["Start with the minimum access needed for the job.", "Enable page access before enabling actions on that page.", "Reserve employee, permission, integration and billing management for trusted administrators.", "Test the role with a suitable staff account after saving."],
      },
    ],
  },
  {
    id: "settings",
    title: "Settings: complete guide",
    summary: "Configure company identity, integrations, forms, organization, automation, access and billing.",
    articles: [
      {
        title: "Company Profile",
        text: "Company Profile stores the identity used throughout the CRM and in reports. Workspace code identifies the tenant at sign-in and is managed by the server.",
        steps: ["Enter company name, tagline, website, email, phone, city and GST number where applicable.", "Upload a PNG, JPEG or WebP logo no larger than 1 MB.", "Select Save profile and wait for confirmation.", "Use Copy beside Workspace code when securely sharing sign-in details with staff."],
        note: "Do not publish the workspace code publicly. Removing a logo changes branding but does not remove the company workspace.",
      },
      {
        title: "Company & Integrations",
        text: "This tab combines company identity with delivery channels and connected products. An integration is workspace-wide and should normally be configured once by an administrator.",
        steps: ["WhatsApp: enter the Business Account ID, App ID, Phone Number ID and current access token.", "Gmail: enter the sending address and an app password, not the normal mailbox password.", "Google Reviews: add the correct public review URL.", "Incoming webhook: copy the workspace URL and credentials into the trusted source that will create leads.", "Save each integration separately and confirm its badge changes to Configured."],
        note: "Never paste API tokens into notes, chat, screenshots or support messages. Replace a compromised token immediately.",
      },
      {
        title: "Branches & Departments",
        text: "Branches represent locations or operating units. Departments represent functional teams. These values appear when administrators create or edit employees and help organize assignments and reporting.",
        steps: ["Add a clear, unique name.", "Save it before assigning employees.", "Update employee assignments when the organization changes.", "Before deleting an option, confirm no active employee still depends on it."],
      },
      {
        title: "Fields and Forms overview",
        text: "Fields define the information stored for a lead. Forms decide which fields appear during data entry. Table columns control list display, Sources record origin, and Pipeline stages record progress.",
        steps: ["Open Forms & Fields and select or create a form type.", "Give the form a name and a description explaining when staff should use it.", "Drag available fields into the form or use the add control.", "Reorder fields, set visible labels and placeholders, and mark optional fields as required when appropriate.", "Review the interactive preview, then select Publish lead forms."],
        note: "The seven core mandatory columns are preserved in newly created forms. They protect the minimum information required by CRM records and cannot be removed like optional fields.",
      },
      {
        title: "Deleting a form safely",
        text: "Deleting a form definition and deleting its saved record data are different operations. The confirmation dialog explains both choices so data is not removed accidentally.",
        steps: ["Select the delete icon beside the form.", "Leave the data checkbox clear to delete only the form while preserving its table and saved data.", "Select the checkbox only when you intentionally want to delete both the form and its associated data.", "Confirm the deletion, publish if requested, then refresh to verify the form does not return."],
        note: "Deleting form and data is permanent. Export or back up required records first.",
      },
      {
        title: "Table columns, sources and pipeline stages",
        text: "Table columns choose the information visible in CRM lists. Sources identify where opportunities came from. Pipeline stages describe the current step toward conversion.",
        steps: ["Use stable, understandable names that all staff recognize.", "Do not create duplicate choices with different spelling.", "Before removing a source or stage, decide how existing records should be classified.", "Publish changes and verify them in Leads."],
      },
      {
        id: "ai-followup-policy",
        title: "AI Follow-up Policy",
        text: "This policy controls automatic outreach at the workspace level: lead-temperature cadence, local business hours, working days, maximum attempts, no-response limits, delivery channel and AI model.",
        steps: ["Choose conservative intervals for hot, warm and cold leads.", "Set the correct local operating window and working days.", "Set maximum follow-ups and stop-after-no-response safeguards.", "Choose only a configured delivery channel.", "Save policy, then monitor initial results before expanding use."],
      },
      {
        title: "Plan & Billing",
        text: "Plan & Billing shows the current subscription, included users, feature limits, extra-user pricing and secure payment options. Only authorized administrators should make billing changes.",
        steps: ["Compare included pages, automation limits and user seats.", "Choose an upgrade only after confirming the workspace requirement.", "Use the secure payment action; do not send card data to support.", "After payment, refresh the page and confirm the plan and limits have updated."],
      },
    ],
  },
  {
    id: "troubleshooting",
    title: "Troubleshooting and support",
    summary: "Resolve common problems safely before reporting a bug.",
    articles: [
      {
        title: "A page, button or record is missing",
        text: "Most visibility problems are caused by filters, permissions, plan access or unpublished configuration.",
        steps: ["Clear search and filters and reload the page once.", "Confirm you are signed into the correct workspace.", "Ask an administrator to check your role's page and action permissions.", "Check whether the feature belongs to the current subscription plan.", "For fields or forms, confirm the administrator selected Publish lead forms."],
      },
      {
        title: "A save, integration or message fails",
        text: "Read the on-screen error first; it usually identifies a missing required value, invalid credential or delivery restriction.",
        steps: ["Preserve your entered text before refreshing.", "Check required fields and valid phone/email formats.", "For integrations, verify credentials have not expired and required provider setup is complete.", "For WhatsApp, confirm the template is approved and the recipient is eligible.", "Try once more; repeated sending can create duplicates."],
      },
      {
        title: "How to contact support or report a bug",
        text: "Use Contact Support for setup, account, billing and usage questions. Use Report a Bug when existing functionality does not work as designed.",
        steps: ["Describe what you tried, what happened and what you expected.", "Include the page, record type and approximate time, but never passwords or tokens.", "For a bug, use Help > Report a Bug so browser and screen details are included automatically.", "Send the prepared message through Gmail, Outlook or Copy Message to support@digidaraaiagents.com."],
      },
    ],
  },
];

const FAQS = [
  ["Why can another employee see a page that I cannot?", "Your accounts may have different roles, permissions or plan access. Ask an administrator to compare the assigned roles in Employees and Settings > Permissions."],
  ["Why did my new field or form not appear in Leads?", "Return to Settings > Fields and Forms, confirm the form contains the field, and select Publish lead forms. Then reload Leads and choose the correct form type."],
  ["Will deleting a form delete lead data?", "Not by default. In the confirmation, leave the data-deletion checkbox clear to remove only the form. Select it only when both the form and its associated data must be permanently removed."],
  ["Why does a deleted form return after refresh?", "The deletion was not persisted or published. Complete the confirmation, publish the configuration if shown and wait for the success message before refreshing."],
  ["Why can I not send a WhatsApp template?", "The WhatsApp integration may be incomplete, the template may still be under Meta review, or the recipient may not be eligible. Check Company & Integrations and the template status."],
  ["Why does a report total look wrong?", "Confirm the date range and filters, then inspect source records for missing or incorrect owner, stage, source, status or date values."],
  ["What should I do before enabling a workflow?", "Use a narrow trigger, verify conditions and action order, test with a non-critical record and ensure another workflow cannot create a loop."],
  ["How do new staff sign in?", "An administrator creates the employee, assigns a role and securely shares the workspace code and login details. The employee should change or protect their password and never share it."],
  ["Can support ask for my password or access token?", "No. Do not include passwords, app passwords, API tokens, payment-card data or one-time codes in a support request."],
  ["When should I report a bug?", "Report a bug after clearing filters, checking permissions and retrying once, when the CRM still behaves differently from the documented function. Include exact steps and the result."],
];

function Article({ article }) {
  return <article className="help-article" id={article.id}>
    <h3>{article.title}</h3>
    <p>{article.text}</p>
    {article.steps && <ol>{article.steps.map((step) => <li key={step}>{step}</li>)}</ol>}
    {article.guideSections && <div className="help-campaign-guide">
      {article.guideSections.map((section) => <section key={section.title}>
        <h4>{section.title}</h4>
        <p>{section.summary}</p>
        <ol>{section.steps.map((step) => <li key={step}>{step}</li>)}</ol>
        {section.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {section.note}</span></div>}
        {section.action && <Link to={section.action[1]}>{section.action[0]} <IconArrowRight size={16} /></Link>}
      </section>)}
    </div>}
    {article.troubleshooting && <div className="help-campaign-troubleshooting"><h4>Campaign troubleshooting</h4>{article.troubleshooting.map(([problem, solution]) => <details key={problem}><summary>{problem}</summary><p>{solution}</p></details>)}</div>}
    {article.note && <div className="help-note"><IconBulb size={18} /><span><strong>Important:</strong> {article.note}</span></div>}
  </article>;
}

export default function HelpCenter() {
  const { user } = useAuth();
  const location = useLocation();
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const sections = useMemo(() => {
    if (!normalizedQuery) return SECTIONS;
    return SECTIONS.map((section) => ({
      ...section,
      articles: section.articles.filter((article) => [section.title, section.summary, article.title, article.text, article.note, ...(article.steps || []), ...(article.guideSections || []).flatMap((guide) => [guide.title, guide.summary, guide.note, ...(guide.steps || [])]), ...(article.troubleshooting || []).flat()].join(" ").toLowerCase().includes(normalizedQuery)),
    })).filter((section) => section.articles.length);
  }, [normalizedQuery]);

  useEffect(() => {
    if (!location.hash) return;
    const target = document.getElementById(location.hash.slice(1));
    if (target) window.requestAnimationFrame(() => target.scrollIntoView({ behavior: "smooth", block: "start" }));
  }, [location.hash]);

  return <div className="page help-center-page">
    <section className="help-center-hero">
      <div>
        <span className="eyebrow">DigiDARA AI Powered CRM documentation</span>
        <h2>How can we help?</h2>
        <p>Complete guidance for {user?.tenant?.name || "your workspace"}: every main CRM area, administrator setup, staff workflows and common fixes.</p>
      </div>
      <IconBook2 size={52} />
      <label className="help-center-search">
        <IconSearch size={21} />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search pages, buttons, forms, WhatsApp, permissions..." aria-label="Search CRM help" />
        {query && <button type="button" onClick={() => setQuery("")}>Clear</button>}
      </label>
    </section>

    <section className="help-role-grid" aria-label="Help by role">
      <div><IconShieldCheck size={23} /><span><strong>Administrators</strong>Set up the company, team, integrations, forms, automation, permissions and billing.</span></div>
      <div><IconUsers size={23} /><span><strong>Staff members</strong>Learn daily lead, customer, task, calendar and communication workflows.</span></div>
      <div><IconHelpCircle size={23} /><span><strong>When something fails</strong>Follow the troubleshooting checks, then send useful details to support.</span></div>
    </section>

    <div className="help-center-layout">
      <aside className="help-toc">
        <strong>On this page</strong>
        {SECTIONS.map((section) => <a key={section.id} href={`#${section.id}`}>{section.title}</a>)}
        <a href="#frequently-asked-questions">Frequently asked questions</a>
        <Link to="/contact-support"><IconLifebuoy size={17} />Contact support</Link>
      </aside>

      <main className="help-center-content">
        {sections.length ? sections.map((section) => <section className="help-section" id={section.id} key={section.id}>
          <header><span>{String(SECTIONS.findIndex((item) => item.id === section.id) + 1).padStart(2, "0")}</span><div><h2>{section.title}</h2><p>{section.summary}</p></div></header>
          <div className="help-articles">{section.articles.map((article) => <Article article={article} key={article.title} />)}</div>
        </section>) : <section className="help-no-results"><IconSearch size={32} /><h2>No documentation matched “{query}”</h2><p>Try a page name such as Leads, Forms, WhatsApp, Permissions or Billing.</p><button className="btn ghost" type="button" onClick={() => setQuery("")}>Show all help</button></section>}

        {!normalizedQuery && <section className="help-section help-faq" id="frequently-asked-questions">
          <header><span>FAQ</span><div><h2>Frequently asked questions</h2><p>Quick answers to the issues users most often face.</p></div></header>
          <div>{FAQS.map(([question, answer], index) => <details key={question} open={index === 0}><summary>{question}</summary><p>{answer}</p></details>)}</div>
        </section>}

        <section className="help-contact-card">
          <div><IconLifebuoy size={28} /><span><strong>Still need help?</strong>Tell the DigiDARA team what you tried and what happened.</span></div>
          <Link className="btn primary" to="/contact-support">Contact support <IconArrowRight size={17} /></Link>
        </section>
      </main>
    </div>
  </div>;
}
