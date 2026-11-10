export const POLICY_DATE = "22 October 2026";
export const MAIL = "support@digidaratechnologies.com";

/* Plans mirror products/crm (plan_service.py, approved per-license pricing, effective 03 Nov 2026). Prices exclude 18% GST. */
export const PLANS = [
  {
    code: "starter", name: "Basic", price: "₹799", unit: "/ license / month", desc: "For one person getting every lead into one tidy place.",
    cta: "Start free trial",
    features: ["1 CRM user license", "Visual lead pipeline and customer records", "Tasks, reminders and calendar", "1 lead source", "Reports and dashboards", "Email support"],
  },
  {
    code: "pro", name: "Pro", price: "₹2,499", unit: "/ license / month", desc: "For small teams that follow up consistently and automate the routine.", popular: true,
    cta: "Start free trial",
    features: ["Everything in Basic", "WhatsApp and email campaigns", "AI lead classification and scoring", "AI follow-ups", "Voice AI and webhook integrations", "10 workflow automations", "3 lead sources", "Email + chat support"],
  },
  {
    code: "premium", name: "Premium", price: "₹4,999", unit: "/ license / month", desc: "For growing teams that want AI and control across the business.",
    cta: "Start free trial",
    features: ["Everything in Pro", "AI Chat — ask your CRM in plain language", "Custom roles and permissions", "50 workflow automations", "10 lead sources", "Priority support and onboarding call"],
  },
];

/* Enterprise is contact-led (no online checkout), as in the CRM app's Plan & Billing screen. */
export const ENTERPRISE = {
  name: "Enterprise", badge: "Custom", price: "Contact us", unit: "tailored pricing",
  desc: "For larger teams that need custom capacity, rollout support, security planning and integrations.",
  intro: "Everything in Premium, plus:",
  features: ["Custom integrations", "Advanced security", "Data migration", "Enterprise limits", "Dedicated setup", "Priority support"],
  cta: "Contact enterprise sales",
};

export const COMPARE = [
  ["Visual pipeline, records, tasks and reports", true, true, true],
  ["CRM user licenses included", "1", "1", "1"],
  ["Extra users", "Same price per license", "Same price per license", "Same price per license"],
  ["Lead sources", "1", "3", "10"],
  ["Workflow automations", false, "10", "50"],
  ["WhatsApp and email campaigns", false, true, true],
  ["AI lead classification and scoring", false, true, true],
  ["AI follow-ups", false, true, true],
  ["Voice AI and webhook integrations", false, true, true],
  ["AI Chat (ask your CRM)", false, false, true],
  ["Custom roles", false, false, true],
  ["Support", "Email", "Email + chat", "Priority + onboarding call"],
];

export const FAQS = [
  { q: "How does the free trial work?", a: "New workspaces start with a 7-day trial that includes every Premium feature. Pick any plan before it ends to keep going without interruption." },
  { q: "How is pricing calculated?", a: "Each price is for one active CRM user license, including the administrator, per month. Prices exclude 18% GST. Annual billing — 12 months for the price of 10 — is available on request." },
  { q: "What happens when my trial ends?", a: "Your workspace becomes read-only until you choose a plan, so your data stays safe. Billing, login and settings keep working." },
  { q: "Can I add more team members?", a: "Yes. Add extra user licenses at the same per-license price as your plan, and manage roles and access from your workspace." },
  { q: "Does it work with WhatsApp?", a: "Yes. Send personal or bulk WhatsApp messages and review delivery history without leaving your CRM. You connect your own WhatsApp Business account, and Meta’s own rules and fees apply." },
  { q: "Is my customer data safe?", a: "Each organisation’s records stay in its own workspace, protected by sign-in, role-based permissions and activity records. AI answers stay within the records a person is allowed to see." },
  { q: "Can I try the AI assistant?", a: "AI Chat is part of Premium, which is included in your trial. Ask things like “Who needs a follow-up today?” and get a focused view of your own records." },
  { q: "Will the AI send messages without my review?", a: "Your organisation stays in control. AI output is assistance, so review customer-facing messages and automated follow-up settings before turning them on." },
];

export const TERMS = [
  ["Acceptance of these terms", [["p", "These Terms govern access to BizDARA AI CRM, a workspace-based service provided by DigiDARA Technologies Private Limited for managing leads, customers, tasks, calendars, communications, campaigns, reports, employees and AI-assisted workflows. By creating an account, accepting an invitation or using the CRM, you agree to these Terms and the Privacy Policy."]]],
  ["Accounts and workspace administration", [["p", "You must provide accurate account information, keep credentials confidential and promptly report suspected unauthorised access. Workspace administrators control user invitations, roles, permissions, integrations and subscription choices. Administrators are responsible for granting appropriate access and removing access when it is no longer required."]]],
  ["Your business data and responsibilities", [
    ["p", "Your organisation remains responsible for the accuracy and lawful use of information entered into the CRM, including lead and customer contact details, notes, documents and communication history. You must have the required authority, notice or consent to collect, upload, process and contact those individuals."],
    ["ul", ["Respect opt-outs and applicable marketing or communications rules.", "Review recipients, message content and campaign settings before sending.", "Do not upload information or documents you are not authorised to process."]],
  ]],
  ["Acceptable use", [["p", "You may use the CRM only for authorised business purposes. You must not attempt to access another workspace, bypass permissions or security controls, introduce malicious content, interfere with service operation, send unlawful or abusive communications, or use the service to infringe another person’s rights."]]],
  ["AI-assisted features", [["p", "AI chat, scoring, follow-up suggestions and generated content may be incomplete or inaccurate. AI output is assistance, not professional advice or a guaranteed business result. Your organisation must review proposed actions, customer-facing messages and business decisions before relying on or sending them."]]],
  ["Integrations and third-party services", [["p", "Email, WhatsApp, payment and AI features depend on services configured by your organisation. Those providers may apply their own terms, fees, approval processes, rate limits and availability rules. BizDARA AI CRM is not responsible for outages, rejections or restrictions controlled by a third-party provider."]]],
  ["Plans, billing and service changes", [["p", "Available features, user limits and support levels depend on the selected plan. Prices and plan details shown in the CRM at the time of purchase apply to that transaction. We may improve, replace or discontinue features where reasonably necessary for security, reliability, provider compatibility or product development."]]],
  ["Suspension and termination", [["p", "Access may be restricted or suspended for non-payment, security risk, unlawful activity or material breach of these Terms. Workspace administrators may deactivate users. For workspace closure, data export or account-access requests, contact support; identity and authority may need to be verified."]]],
  ["Availability and responsibility", [["p", "We work to keep the CRM secure and available, but uninterrupted operation or error-free results cannot be guaranteed. To the extent permitted by applicable law, each party remains responsible for its own acts, decisions, data, integrations and communications."]]],
  ["Contact", [["mail", "Questions about these Terms, account access or service use can be sent to "]]],
];

export const PRIVACY = [
  ["Scope and roles", [["p", "This Privacy Policy explains how DigiDARA Technologies Private Limited handles personal data through BizDARA AI CRM. For business records uploaded by a workspace, the customer organisation decides why and how that information is used. The CRM processes it to provide the service and the features selected by that organisation."]]],
  ["Information processed", [["ul", [
    "Account information: name, email, phone number, login identifier, workspace, role, branch and department.",
    "CRM content: lead and customer details, notes, tasks, appointments, documents, pipeline activity and communication history.",
    "Campaign and integration data: recipients, templates, delivery records and configuration details for connected services.",
    "AI activity: prompts, selected workspace context and generated responses when AI features are used.",
    "Technical and security data: session, authentication, audit, device, error and operational records.",
  ]]]],
  ["How information is used", [["p", "We process information to authenticate users; provide CRM, communication, reporting and automation features; maintain workspace permissions; deliver invitations and recovery messages; prevent abuse; diagnose errors; improve reliability; administer subscriptions; and respond to support, security and data requests."]]],
  ["Workspace control and lawful communications", [["p", "Your organisation controls which business and customer information is added, which staff may access it and which communications are sent. The organisation is responsible for providing appropriate notices, obtaining required consent and respecting opt-outs or other applicable rights."]]],
  ["Service providers and integrations", [["p", "Information may be shared with configured providers only as needed to perform a requested feature. This can include hosting and infrastructure providers, email services, Meta/WhatsApp, payment services, and enabled AI providers. Each provider processes information under its own terms and privacy practices."]]],
  ["Security", [["p", "We use measures including password hashing, HTTPS, authenticated sessions, workspace separation, role-based permissions and activity records. No service can guarantee absolute security. Users must protect their credentials, and administrators should promptly remove unnecessary access and report suspected incidents."]]],
  ["Retention and deletion", [["p", "Account and workspace records are retained while needed to provide the service, meet legitimate operational or legal requirements, resolve disputes and maintain security. Deleted information may remain temporarily in restricted backups until those backups are rotated. Retention may also depend on the workspace organisation’s instructions and configured third-party providers."]]],
  ["Access, correction, export and deletion requests", [["p", "Users should first contact their workspace administrator for corrections or access to CRM records. For account, export, deletion, privacy or consent-related requests, contact us using the address below. We may verify identity, workspace membership and authority before completing a request."]]],
  ["Cookies and sessions", [["p", "The CRM uses essential browser storage and authentication cookies or tokens to keep users signed in, protect sessions, remember necessary preferences and operate security controls. These mechanisms are required for the authenticated service."]]],
  ["Updates and contact", [["mail", "We may update this Policy when the product, providers or legal requirements change. The effective date above identifies the current version. Privacy questions or requests can be sent to "]]],
];
