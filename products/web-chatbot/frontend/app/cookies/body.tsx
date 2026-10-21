import { Bullets, MailLink, Section } from "../../components/LegalShell";

export function CookiesBody() {
  return (
    <div className="flex flex-col gap-9">
      <Section title="1. What we store">
        <Bullets items={[
          <><strong className="text-fg">Session cookie:</strong> keeps you signed in to your dashboard. It is essential and ends when your session expires or you log out.</>,
          <><strong className="text-fg">Theme preference:</strong> remembers whether you chose light or dark mode, in your browser&apos;s local storage.</>,
          <><strong className="text-fg">Chat widget storage:</strong> on a website that uses a DigiDARA chat widget, the widget stores a conversation identifier so a visitor&apos;s chat continues after a page reload.</>,
        ]} />
      </Section>
      <Section title="2. What we do not do">
        <Bullets items={[
          "No third-party advertising or cross-site tracking cookies.",
          "We do not sell cookie or browser data.",
        ]} />
      </Section>
      <Section title="3. Your choices">
        <p>You can clear cookies and local storage in your browser settings at any time. If you block the session cookie you will not be able to stay signed in.</p>
      </Section>
      <Section title="4. Questions">
        <p>Write to us at <MailLink />.</p>
      </Section>
    </div>
  );
}
