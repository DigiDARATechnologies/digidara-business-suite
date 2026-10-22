import { IconFileDescription, IconX } from "@tabler/icons-react";
import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";

export const POLICY_EFFECTIVE_DATE = "22 October 2026";

export function LegalPolicyModal({ open, activePolicy, onPolicyChange, onClose }) {
  const scrollRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const previous = document.body.style.overflow;
    const close = (event) => { if (event.key === "Escape") onClose(); };
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", close);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", close);
    };
  }, [open, onClose]);

  useEffect(() => {
    if (open) scrollRef.current?.scrollTo({ top: 0 });
  }, [activePolicy, open]);

  if (!open) return null;
  return createPortal(<div className="modal-backdrop legal-policy-backdrop" role="presentation" onClick={onClose}>
    <section className="legal-policy-modal" role="dialog" aria-modal="true" aria-label="DigiDARA AI Powered CRM legal policies" onClick={(event) => event.stopPropagation()}>
      <header>
        <div className="legal-policy-heading">
          <span className="legal-policy-heading-icon"><IconFileDescription size={22} /></span>
          <span><strong>Legal &amp; privacy</strong><small>DigiDARA AI Powered CRM policies and data information</small></span>
        </div>
        <button className="legal-policy-close" type="button" onClick={onClose} aria-label="Close legal policies"><IconX size={20} /></button>
        <PolicyTabs activePolicy={activePolicy} onPolicyChange={onPolicyChange} />
      </header>
      <div className="legal-policy-scroll" ref={scrollRef}><LegalPolicyDocument policy={activePolicy} /></div>
    </section>
  </div>, document.body);
}

export function LegalPolicyPage({ activePolicy, onPolicyChange }) {
  return <main className="legal-public-page">
    <header><a href="/">DigiDARA AI Powered CRM</a><PolicyTabs activePolicy={activePolicy} onPolicyChange={onPolicyChange} /></header>
    <LegalPolicyDocument policy={activePolicy} />
  </main>;
}

function PolicyTabs({ activePolicy, onPolicyChange }) {
  return <div className="legal-policy-tabs" role="tablist" aria-label="Legal policies">
    <button type="button" role="tab" aria-selected={activePolicy === "terms"} className={activePolicy === "terms" ? "active" : ""} onClick={() => onPolicyChange("terms")}>Terms of Service</button>
    <button type="button" role="tab" aria-selected={activePolicy === "privacy"} className={activePolicy === "privacy" ? "active" : ""} onClick={() => onPolicyChange("privacy")}>Privacy Policy</button>
  </div>;
}

export function LegalPolicyDocument({ policy }) {
  return policy === "privacy" ? <PrivacyPolicy /> : <TermsOfService />;
}

function TermsOfService() {
  return <article className="legal-policy-document">
    <h1>DigiDARA AI Powered CRM Terms of Service</h1>
    <p className="legal-effective-date">Effective date: {POLICY_EFFECTIVE_DATE}</p>

    <LegalSection title="1. Acceptance of these terms">
      <p>These Terms govern access to DigiDARA AI Powered CRM, a workspace-based service provided by DigiDARA Technologies Private Limited for managing leads, customers, tasks, calendars, communications, campaigns, reports, employees and AI-assisted workflows. By creating an account, accepting an invitation or using the CRM, you agree to these Terms and the Privacy Policy.</p>
    </LegalSection>
    <LegalSection title="2. Accounts and workspace administration">
      <p>You must provide accurate account information, keep credentials confidential and promptly report suspected unauthorised access. Workspace administrators control user invitations, roles, permissions, integrations and subscription choices. Administrators are responsible for granting appropriate access and removing access when it is no longer required.</p>
    </LegalSection>
    <LegalSection title="3. Your business data and responsibilities">
      <p>Your organisation remains responsible for the accuracy and lawful use of information entered into the CRM, including lead and customer contact details, notes, documents and communication history. You must have the required authority, notice or consent to collect, upload, process and contact those individuals.</p>
      <ul><li>Respect opt-outs and applicable marketing or communications rules.</li><li>Review recipients, message content and campaign settings before sending.</li><li>Do not upload information or documents you are not authorised to process.</li></ul>
    </LegalSection>
    <LegalSection title="4. Acceptable use">
      <p>You may use the CRM only for authorised business purposes. You must not attempt to access another workspace, bypass permissions or security controls, introduce malicious content, interfere with service operation, send unlawful or abusive communications, or use the service to infringe another person’s rights.</p>
    </LegalSection>
    <LegalSection title="5. AI-assisted features">
      <p>AI chat, scoring, follow-up suggestions and generated content may be incomplete or inaccurate. AI output is assistance, not professional advice or a guaranteed business result. Your organisation must review proposed actions, customer-facing messages and business decisions before relying on or sending them.</p>
    </LegalSection>
    <LegalSection title="6. Integrations and third-party services">
      <p>Email, WhatsApp, payment and AI features depend on services configured by your organisation. Those providers may apply their own terms, fees, approval processes, rate limits and availability rules. DigiDARA AI Powered CRM is not responsible for outages, rejections or restrictions controlled by a third-party provider.</p>
    </LegalSection>
    <LegalSection title="7. Plans, billing and service changes">
      <p>Available features, user limits and support levels depend on the selected plan. Prices and plan details shown in the CRM at the time of purchase apply to that transaction. We may improve, replace or discontinue features where reasonably necessary for security, reliability, provider compatibility or product development.</p>
    </LegalSection>
    <LegalSection title="8. Suspension and termination">
      <p>Access may be restricted or suspended for non-payment, security risk, unlawful activity or material breach of these Terms. Workspace administrators may deactivate users. For workspace closure, data export or account-access requests, contact support; identity and authority may need to be verified.</p>
    </LegalSection>
    <LegalSection title="9. Availability and responsibility">
      <p>We work to keep the CRM secure and available, but uninterrupted operation or error-free results cannot be guaranteed. To the extent permitted by applicable law, each party remains responsible for its own acts, decisions, data, integrations and communications.</p>
    </LegalSection>
    <LegalSection title="10. Contact">
      <p>Questions about these Terms, account access or service use can be sent to <a href="mailto:support@digidaraaiagents.com">support@digidaraaiagents.com</a>. Please do not include passwords or unnecessary confidential customer information in the initial email.</p>
    </LegalSection>
  </article>;
}

function PrivacyPolicy() {
  return <article className="legal-policy-document">
    <h1>DigiDARA AI Powered CRM Privacy Policy</h1>
    <p className="legal-effective-date">Effective date: {POLICY_EFFECTIVE_DATE}</p>

    <LegalSection title="1. Scope and roles">
      <p>This Privacy Policy explains how DigiDARA Technologies Private Limited handles personal data through DigiDARA AI Powered CRM. For business records uploaded by a workspace, the customer organisation decides why and how that information is used. DigiDARA AI Powered CRM processes it to provide the service and the features selected by that organisation.</p>
    </LegalSection>
    <LegalSection title="2. Information processed">
      <ul><li><strong>Account information:</strong> name, email, phone number, login identifier, workspace, role, branch and department.</li><li><strong>CRM content:</strong> lead and customer details, notes, tasks, appointments, documents, pipeline activity and communication history.</li><li><strong>Campaign and integration data:</strong> recipients, templates, delivery records and configuration details for connected services.</li><li><strong>AI activity:</strong> prompts, selected workspace context and generated responses when AI features are used.</li><li><strong>Technical and security data:</strong> session, authentication, audit, device, error and operational records.</li></ul>
    </LegalSection>
    <LegalSection title="3. How information is used">
      <p>We process information to authenticate users; provide CRM, communication, reporting and automation features; maintain workspace permissions; deliver invitations and recovery messages; prevent abuse; diagnose errors; improve reliability; administer subscriptions; and respond to support, security and data requests.</p>
    </LegalSection>
    <LegalSection title="4. Workspace control and lawful communications">
      <p>Your organisation controls which business and customer information is added, which staff may access it and which communications are sent. The organisation is responsible for providing appropriate notices, obtaining required consent and respecting opt-outs or other applicable rights.</p>
    </LegalSection>
    <LegalSection title="5. Service providers and integrations">
      <p>Information may be shared with configured providers only as needed to perform a requested feature. This can include hosting and infrastructure providers, email services, Meta/WhatsApp, payment services, and enabled AI providers such as OpenAI or Groq. Each provider processes information under its own terms and privacy practices.</p>
    </LegalSection>
    <LegalSection title="6. Security">
      <p>We use measures including password hashing, HTTPS, authenticated sessions, workspace separation, role-based permissions and activity records. No service can guarantee absolute security. Users must protect their credentials, and administrators should promptly remove unnecessary access and report suspected incidents.</p>
    </LegalSection>
    <LegalSection title="7. Retention and deletion">
      <p>Account and workspace records are retained while needed to provide the service, meet legitimate operational or legal requirements, resolve disputes and maintain security. Deleted information may remain temporarily in restricted backups until those backups are rotated. Retention may also depend on the workspace organisation’s instructions and configured third-party providers.</p>
    </LegalSection>
    <LegalSection title="8. Access, correction, export and deletion requests">
      <p>Users should first contact their workspace administrator for corrections or access to CRM records. For account, export, deletion, privacy or consent-related requests, contact us using the address below. We may verify identity, workspace membership and authority before completing a request.</p>
    </LegalSection>
    <LegalSection title="9. Cookies and sessions">
      <p>The CRM uses essential browser storage and authentication cookies or tokens to keep users signed in, protect sessions, remember necessary preferences and operate security controls. These mechanisms are required for the authenticated service.</p>
    </LegalSection>
    <LegalSection title="10. Updates and contact">
      <p>We may update this Policy when the product, providers or legal requirements change. The effective date above identifies the current version. Privacy questions or requests can be sent to <a href="mailto:support@digidaraaiagents.com">support@digidaraaiagents.com</a>. Do not send passwords or unnecessary private customer documents in an initial email.</p>
    </LegalSection>
  </article>;
}

function LegalSection({ title, children }) {
  return <section><h2>{title}</h2>{children}</section>;
}
