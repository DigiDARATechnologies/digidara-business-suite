import { ContactBody } from "./body";
import { LegalShell } from "../../components/LegalShell";

export const metadata = { title: "Contact — DigiDARA Automation" };

export default function ContactPage() {
  return (
    <LegalShell title="Contact us" intro="We read every message. Pick the topic that fits and we will get back to you.">
      <ContactBody />
    </LegalShell>
  );
}
