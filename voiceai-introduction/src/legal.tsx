import type { ReactNode } from "react";
import { Layout, PageHero, href } from "./site";
import { POLICY_DATE } from "./content";

const Section = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="vx-legal-sec"><h2>{title}</h2>{children}</section>
);

const TOC = ({ items }: { items: string[] }) => (
  <aside className="vx-toc" aria-label="On this page">
    <b>On this page</b>
    {items.map((t, i) => <a key={t} href={`#s${i + 1}`}>{t}</a>)}
  </aside>
);

const Shell = ({ title, lead, kind, items, children }: { title: string; lead: string; kind: "privacy" | "terms"; items: string[]; children: ReactNode }) => (
  <Layout title={title}>
    <PageHero eyebrow={title} title={title} lead={lead}>
      <p className="vx-legal-date">Effective date: {POLICY_DATE}</p>
      <div className="vx-legal-tabs">
        <a className={kind === "privacy" ? "on" : ""} href={href("privacy")}>Privacy Policy</a>
        <a className={kind === "terms" ? "on" : ""} href={href("terms")}>Terms of Service</a>
      </div>
    </PageHero>
    <section className="vx-sec vx-legal">
      <div className="vx-wrap vx-legal-grid">
        <TOC items={items} />
        <article className="vx-legal-doc">{children}</article>
      </div>
    </section>
  </Layout>
);

/** The section ids must match the table of contents. */
const S = ({ n, title, children }: { n: number; title: string; children: ReactNode }) => (
  <div id={`s${n}`}><Section title={`${n}. ${title}`}>{children}</Section></div>
);

const MAIL = <a href="mailto:support@digidaratechnologies.com">support@digidaratechnologies.com</a>;

export function TermsPage() {
  const items = ["Acceptance of these terms", "Accounts and workspace administration", "Your business data and responsibilities", "Acceptable use", "AI-assisted features", "Integrations and third-party services", "Plans, billing and service changes", "Suspension and termination", "Availability and responsibility", "Contact"];
  return (
    <Shell title="Terms of Service" kind="terms" items={items} lead="The rules for using BizDARA Voice AI, in plain language.">
      <S n={1} title={items[0]}><p>These Terms govern access to BizDARA Voice AI, a workspace-based service provided by DigiDARA Technologies Private Limited for managing customer contacts, AI voice conversations, outbound calling campaigns, recordings, transcripts, knowledge content, reports and workspace members. By creating an account, accepting an invitation or using Voice AI, you agree to these Terms and the Privacy Policy.</p></S>
      <S n={2} title={items[1]}><p>You must provide accurate account information, keep credentials confidential and promptly report suspected unauthorised access. Workspace administrators control user invitations, roles, permissions, integrations and subscription choices. Administrators are responsible for granting appropriate access and removing access when it is no longer required.</p></S>
      <S n={3} title={items[2]}>
        <p>Your organisation remains responsible for the accuracy and lawful use of information entered into Voice AI, including lead and customer contact details, notes, documents and communication history. You must have the required authority, notice or consent to collect, upload, process and contact those individuals.</p>
        <ul><li>Respect opt-outs and applicable marketing or communications rules.</li><li>Review recipients, conversation instructions and campaign settings before calling. Provide required notices and obtain required permissions for calls and recording.</li><li>Do not upload information or documents you are not authorised to process.</li></ul>
      </S>
      <S n={4} title={items[3]}><p>You may use Voice AI only for authorised business purposes. You must not attempt to access another workspace, bypass permissions or security controls, introduce malicious content, interfere with service operation, send unlawful or abusive communications, or use the service to infringe another person’s rights.</p></S>
      <S n={5} title={items[4]}><p>AI conversations, transcripts, summaries, lead classifications and generated content may be incomplete or inaccurate. AI output is assistance, not professional advice or a guaranteed business result. Your organisation must review proposed actions, customer-facing messages and business decisions before relying on or sending them.</p></S>
      <S n={6} title={items[5]}><p>Telephony, speech, payment and AI features depend on services configured by your organisation. Those providers may apply their own terms, fees, approval processes, rate limits and availability rules. BizDARA Voice AI is not responsible for outages, rejections or restrictions controlled by a third-party provider.</p></S>
      <S n={7} title={items[6]}><p>Available features, user limits and support levels depend on the selected plan. Prices and plan details shown in Voice AI at the time of purchase apply to that transaction. We may improve, replace or discontinue features where reasonably necessary for security, reliability, provider compatibility or product development.</p></S>
      <S n={8} title={items[7]}><p>Access may be restricted or suspended for non-payment, security risk, unlawful activity or material breach of these Terms. Workspace administrators may deactivate users. For workspace closure, data export or account-access requests, contact support; identity and authority may need to be verified.</p></S>
      <S n={9} title={items[8]}><p>We work to keep Voice AI secure and available, but uninterrupted operation or error-free results cannot be guaranteed. To the extent permitted by applicable law, each party remains responsible for its own acts, decisions, data, integrations and communications.</p></S>
      <S n={10} title={items[9]}><p>Questions about these Terms, account access or service use can be sent to {MAIL}. Please do not include passwords or unnecessary confidential customer information in the initial email.</p></S>
    </Shell>
  );
}

export function PrivacyPage() {
  const items = ["Scope and roles", "Information processed", "How information is used", "Workspace control and lawful communications", "Service providers and integrations", "Security", "Retention and deletion", "Access, correction, export and deletion requests", "Cookies and sessions", "Updates and contact"];
  return (
    <Shell title="Privacy Policy" kind="privacy" items={items} lead="What we collect, why we collect it and the choices you have.">
      <S n={1} title={items[0]}><p>This Privacy Policy explains how DigiDARA Technologies Private Limited handles personal data through BizDARA Voice AI. For business records uploaded by a workspace, the customer organisation decides why and how that information is used. Voice AI processes it to provide the service and the features selected by that organisation.</p></S>
      <S n={2} title={items[1]}>
        <ul><li><strong>Account information:</strong> name, email, phone number, login identifier, workspace and role.</li><li><strong>Voice AI content:</strong> customer and lead details, call recordings, transcripts, summaries, campaign instructions, uploaded calling lists and knowledge-base content.</li><li><strong>Campaign and integration data:</strong> calling recipients, call outcomes, payment references and configuration details for connected services.</li><li><strong>AI activity:</strong> prompts, selected workspace context and generated responses when AI features are used.</li><li><strong>Technical and security data:</strong> session, authentication, audit, device, error and operational records.</li></ul>
      </S>
      <S n={3} title={items[2]}><p>We process information to authenticate users; provide calling, conversation, reporting and workspace features; maintain workspace permissions; deliver invitations and recovery messages; prevent abuse; diagnose errors; improve reliability; administer subscriptions; and respond to support, security and data requests.</p></S>
      <S n={4} title={items[3]}><p>Your organisation controls which business and customer information is added, which staff may access it and which communications are sent. The organisation is responsible for providing appropriate notices, obtaining required consent and respecting opt-outs or other applicable rights.</p></S>
      <S n={5} title={items[4]}><p>Information may be shared with configured providers only as needed to perform a requested feature. This can include hosting and infrastructure providers, email services, telephony and speech providers, payment services, and enabled AI providers. Each provider processes information under its own terms and privacy practices.</p></S>
      <S n={6} title={items[5]}><p>We use measures including password hashing, HTTPS, authenticated sessions, workspace separation, role-based permissions and activity records. No service can guarantee absolute security. Users must protect their credentials, and administrators should promptly remove unnecessary access and report suspected incidents.</p></S>
      <S n={7} title={items[6]}><p>Account and workspace records are retained while needed to provide the service, meet legitimate operational or legal requirements, resolve disputes and maintain security. Deleted information may remain temporarily in restricted backups until those backups are rotated. Retention may also depend on the workspace organisation’s instructions and configured third-party providers.</p></S>
      <S n={8} title={items[7]}><p>Users should first contact their workspace administrator for corrections or access to Voice AI records. For account, export, deletion, privacy or consent-related requests, contact us using the address below. We may verify identity, workspace membership and authority before completing a request.</p></S>
      <S n={9} title={items[8]}><p>Voice AI uses essential browser storage and authentication cookies or tokens to keep users signed in, protect sessions, remember necessary preferences and operate security controls. These mechanisms are required for the authenticated service.</p></S>
      <S n={10} title={items[9]}><p>We may update this Policy when the product, providers or legal requirements change. The effective date above identifies the current version. Privacy questions or requests can be sent to {MAIL}. Do not send passwords or unnecessary private customer documents in an initial email.</p></S>
    </Shell>
  );
}
