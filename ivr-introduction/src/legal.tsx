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
  const items = ["Acceptance of these terms", "Accounts and workspace administration", "Your business data and responsibilities", "Acceptable use", "AI-assisted features", "Telephony and third-party services", "Wallet, billing and service changes", "Suspension and termination", "Availability and responsibility", "Contact"];
  return (
    <Shell title="Terms of Service" kind="terms" items={items} lead="The rules for using BizDARA IVR, in plain language.">
      <S n={1} title={items[0]}><p>These Terms govern access to BizDARA IVR, a workspace-based service provided by DigiDARA Technologies Private Limited for answering and routing business calls, recording calls, reviewing them with AI, running call lists and reporting on team performance. By creating an account, accepting an invitation or using BizDARA IVR, you agree to these Terms and the Privacy Policy.</p></S>
      <S n={2} title={items[1]}><p>You must provide accurate account information, keep credentials confidential and promptly report suspected unauthorised access. Workspace administrators control staff invitations, roles, permissions and wallet top-ups. Administrators are responsible for granting appropriate access and removing access when it is no longer required.</p></S>
      <S n={3} title={items[2]}>
        <p>Your organisation remains responsible for the accuracy and lawful use of information entered into BizDARA IVR, including customer contact details, notes, call lists and call recordings. You must have the required authority, notice or consent to collect, upload, process, record and contact those individuals.</p>
        <ul><li>Respect opt-outs and applicable telecom and marketing rules, including calling-hour restrictions.</li><li>Tell callers when calls are recorded and obtain any permission the law requires.</li><li>Do not upload information you are not authorised to process.</li></ul>
      </S>
      <S n={4} title={items[3]}><p>You may use BizDARA IVR only for authorised business purposes. You must not attempt to access another workspace, bypass permissions or security controls, introduce malicious content, interfere with service operation, make unlawful or abusive calls, or use the service to infringe another person’s rights.</p></S>
      <S n={5} title={items[4]}><p>Call summaries, interest ratings, staff scores, suggestions during calls and other AI output may be incomplete or inaccurate. AI output is assistance, not professional advice or a guaranteed business result. Your organisation must review it before relying on it for customer-facing or business decisions.</p></S>
      <S n={6} title={items[5]}><p>Calling, recording and speech features depend on telephony and AI providers. Those providers may apply their own terms, fees, approval processes, rate limits and availability rules. Some features, such as live suggestions during calls, depend on the calling setup in use. BizDARA IVR is not responsible for outages, rejections or restrictions controlled by a third-party provider.</p></S>
      <S n={7} title={items[6]}><p>Calling is charged from your wallet for the minutes you use, at the rate agreed with you. Recording, AI review and the dashboard are included. We may improve, replace or discontinue features where reasonably necessary for security, reliability, provider compatibility or product development.</p></S>
      <S n={8} title={items[7]}><p>Access may be restricted or suspended for non-payment, security risk, unlawful activity or material breach of these Terms. Workspace administrators may deactivate users. For workspace closure, data export or account-access requests, contact support; identity and authority may need to be verified.</p></S>
      <S n={9} title={items[8]}><p>We work to keep BizDARA IVR secure and available, but uninterrupted operation or error-free results cannot be guaranteed. To the extent permitted by applicable law, each party remains responsible for its own acts, decisions, data, integrations and communications.</p></S>
      <S n={10} title={items[9]}><p>Questions about these Terms, account access or service use can be sent to {MAIL}. Please do not include passwords or unnecessary confidential customer information in the initial email.</p></S>
    </Shell>
  );
}

export function PrivacyPage() {
  const items = ["Scope and roles", "Information processed", "How information is used", "Workspace control and lawful communications", "Service providers and integrations", "Security", "Retention and deletion", "Access, correction, export and deletion requests", "Cookies and sessions", "Updates and contact"];
  return (
    <Shell title="Privacy Policy" kind="privacy" items={items} lead="What we collect, why we collect it and the choices you have.">
      <S n={1} title={items[0]}><p>This Privacy Policy explains how DigiDARA Technologies Private Limited handles personal data through BizDARA IVR. For business records uploaded by a workspace, the customer organisation decides why and how that information is used. BizDARA IVR processes it to provide the service and the features selected by that organisation.</p></S>
      <S n={2} title={items[1]}>
        <ul><li><strong>Account information:</strong> name, email, phone number, login identifier, workspace and role.</li><li><strong>Call content:</strong> caller phone numbers, call recordings, voicemails, summaries, interest ratings, staff scores, follow-up notes and call lists.</li><li><strong>Call and wallet data:</strong> call times, durations, routing and outcomes, missed calls, top-up and payment references.</li><li><strong>AI activity:</strong> call content and workspace context sent to AI providers when review and suggestion features are used.</li><li><strong>Technical and security data:</strong> session, authentication, audit, device, error and operational records.</li></ul>
      </S>
      <S n={3} title={items[2]}><p>We process information to authenticate users; answer, route and record calls; provide AI review, reporting and dashboard features; maintain workspace permissions; prevent abuse; diagnose errors; improve reliability; administer wallets and billing; and respond to support, security and data requests.</p></S>
      <S n={4} title={items[3]}><p>Your organisation controls which customer information is added, which staff may access it and which calls are made. The organisation is responsible for providing appropriate notices, obtaining required consent for calls and recordings, and respecting opt-outs and calling-hour rules.</p></S>
      <S n={5} title={items[4]}><p>Information may be shared with configured providers only as needed to perform a requested feature. This can include hosting and infrastructure providers, telephony and speech providers, payment services, and AI providers. Each provider processes information under its own terms and privacy practices.</p></S>
      <S n={6} title={items[5]}><p>Your data is kept private and is only visible to your business, and each staff member sees only what they need. We use measures including password hashing, HTTPS, authenticated sessions, workspace separation and role-based permissions. No service can guarantee absolute security. Users must protect their credentials, and administrators should promptly remove unnecessary access and report suspected incidents.</p></S>
      <S n={7} title={items[6]}><p>Account, call and workspace records are retained while needed to provide the service, meet legitimate operational or legal requirements, resolve disputes and maintain security. Deleted information may remain temporarily in restricted backups until those backups are rotated. Retention may also depend on your organisation’s instructions and configured third-party providers.</p></S>
      <S n={8} title={items[7]}><p>Staff should first contact their workspace administrator for corrections or access to call records. For account, export, deletion, privacy or consent-related requests, contact us using the address below. We may verify identity, workspace membership and authority before completing a request.</p></S>
      <S n={9} title={items[8]}><p>BizDARA IVR uses essential browser storage and authentication cookies or tokens to keep users signed in, protect sessions and operate security controls. These mechanisms are required for the authenticated service.</p></S>
      <S n={10} title={items[9]}><p>We may update this Policy when the product, providers or legal requirements change. The effective date above identifies the current version. Privacy questions or requests can be sent to {MAIL}. Do not send passwords or unnecessary private customer information in an initial email.</p></S>
    </Shell>
  );
}
