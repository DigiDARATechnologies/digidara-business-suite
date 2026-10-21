import { Bullets, MailLink, Section } from "../../components/LegalShell";
import { PolicyLink } from "../../components/PolicyNav";

const LINK = "font-semibold text-indigo-600 underline dark:text-indigo-300";

export function ContactBody() {
  return (
    <div className="flex flex-col gap-9">
      <Section title="Support">
        <p>
          Setup help, channel connection problems and billing questions: <MailLink />. We reply within 2 business days. For faster answers, the{" "}
          <PolicyLink id="help" className={LINK}>Help centre</PolicyLink> covers the common questions.
        </p>
      </Section>
      <Section title="Privacy and data requests">
        <p>
          To access, correct or delete your data, email <MailLink /> with the subject &quot;Data request&quot;. See also{" "}
          <PolicyLink id="data-deletion" className={LINK}>Data deletion instructions</PolicyLink>.
        </p>
      </Section>
      <Section title="Grievances">
        <p>To raise a complaint about the service or about how your data is handled, email <MailLink /> with the subject &quot;Grievance&quot;. We acknowledge within 48 hours and aim to resolve within 30 days.</p>
      </Section>
      <Section title="Company">
        <p>DigiDARA Automation is a product of Digidara Technologies, India.</p>
      </Section>
    </div>
  );
}
