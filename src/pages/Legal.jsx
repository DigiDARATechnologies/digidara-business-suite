import PageShell from './PageShell'
import { BRAND } from '../data'

const UPDATED = 'October 2026'

function Doc({ eyebrow, title, intro, sections }) {
  return (
    <PageShell eyebrow={eyebrow} title={title} subtitle={`Last updated: ${UPDATED}`} narrow>
      <article className="legal">
        <p>{intro}</p>
        {sections.map(([h, ...ps], i) => (
          <section key={h}>
            <h2>{i + 1}. {h}</h2>
            {ps.map((p, j) => (Array.isArray(p)
              ? <ul key={j}>{p.map(li => <li key={li}>{li}</li>)}</ul>
              : <p key={j}>{p}</p>))}
          </section>
        ))}
      </article>
    </PageShell>
  )
}

export function Privacy() {
  return (
    <Doc
      eyebrow="Legal"
      title="Privacy Policy"
      intro={`DigiDARA Technologies ("DigiDARA", "we", "us") respects your privacy. This policy explains what information we collect when you use the DigiDARA AI Business Suite and this website, how we use it, and the choices you have.`}
      sections={[
        ['Information we collect', 'We collect information you give us and information generated when you use our services:', [
          'Account details such as your name, business name, email address and phone number.',
          'Content you connect or upload, such as website URLs, documents and FAQs used to train your AI.',
          'Conversation data processed on your behalf through channels you connect (website chat, WhatsApp, Instagram, Messenger and voice).',
          'Technical data such as device, browser, IP address and usage information.',
        ]],
        ['How we use information', 'We use the information we collect:', [
          'To provide, operate and improve our products.',
          'To respond to your requests and provide support.',
          'To send service updates and, where permitted, product information you can opt out of.',
          'To keep our services secure and prevent misuse.',
        ]],
        ['Customer conversation data', 'When you use our products, you decide which channels to connect and which data flows through them. For that data we act as a processor on your behalf, and you are responsible for having a lawful basis to process your customers’ information. We do not sell conversation data.'],
        ['Third-party platforms', 'Our features rely on platforms such as Meta (WhatsApp, Instagram, Facebook Messenger) and telephony or cloud providers. Their use of data is governed by their own policies.'],
        ['Cookies', 'We use cookies and similar technologies to keep the site working, remember preferences such as light or dark theme, and understand how the site is used. You can control cookies in your browser settings.'],
        ['Sharing', 'We share information only with service providers who help us run the services, when required by law, or to protect our rights and users. We do not sell personal information.'],
        ['Retention and security', 'We keep information for as long as needed to provide the services or as the law requires, and use reasonable technical and organisational safeguards to protect it. No system can be guaranteed completely secure.'],
        ['Your rights', 'Subject to applicable law, including India’s Digital Personal Data Protection Act, 2023, you may request access to, correction of, or deletion of your personal data, and withdraw consent where we rely on it.'],
        ['Children', 'Our services are intended for businesses and are not directed at children.'],
        ['Changes to this policy', 'We may update this policy from time to time. We will post the new version here with a revised date.'],
        ['Contact us', `Questions or requests about privacy? Write to ${BRAND.email}.`],
      ]}
    />
  )
}

export function Terms() {
  return (
    <Doc
      eyebrow="Legal"
      title="Terms of Service"
      intro="These terms govern your use of the DigiDARA AI Business Suite and this website provided by DigiDARA Technologies. By using our services you agree to them."
      sections={[
        ['Using the services', 'You must be able to form a binding contract and use the services for lawful business purposes. You are responsible for your account, its credentials and all activity under it.'],
        ['Acceptable use', 'You agree not to:', [
          'Send spam, unsolicited bulk messages or messages without the required consent.',
          'Break the rules of connected platforms, including the WhatsApp Business and Meta policies.',
          'Use the services for unlawful, deceptive, harassing or harmful content.',
          'Attempt to disrupt, reverse engineer or gain unauthorised access to the services.',
        ]],
        ['Your content and data', 'You keep ownership of the content and data you provide. You give us permission to process it only as needed to provide the services. You are responsible for having the rights and consents required for the data you connect.'],
        ['AI output', 'AI-generated replies may occasionally be inaccurate or incomplete. You are responsible for reviewing how the AI is configured and for how its output is used in your business.'],
        ['Plans, billing and trials', 'Paid plans are billed in advance on the cycle you choose. Free trials convert only if you choose a paid plan. Fees are non-refundable except where required by law or stated otherwise. Taxes may apply.'],
        ['Third-party services', 'The services work with third-party platforms. We do not control them and are not responsible for their availability or changes to their terms.'],
        ['Intellectual property', 'DigiDARA and its licensors own the services, software, branding and related materials. These terms do not give you any right to use our trademarks without permission.'],
        ['Availability', 'We work to keep the services available but do not guarantee uninterrupted or error-free operation. We may update or change features over time.'],
        ['Disclaimer and liability', 'The services are provided “as is”. To the fullest extent permitted by law, DigiDARA is not liable for indirect, incidental or consequential losses, and our total liability is limited to the fees you paid in the three months before the claim.'],
        ['Suspension and termination', 'You may stop using the services at any time. We may suspend or end access if you breach these terms or put the services or other users at risk.'],
        ['Governing law', 'These terms are governed by the laws of India. Courts in Tamil Nadu will have jurisdiction over disputes.'],
        ['Changes and contact', `We may update these terms and will post the new version here. Questions? Write to ${BRAND.email}.`],
      ]}
    />
  )
}
