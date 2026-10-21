import { LegalShell } from "../../components/LegalShell";
import { HelpCentre } from "./HelpCentre";

export const metadata = { title: "Help Centre — DigiDARA Automation" };

export default function HelpPage() {
  return (
    <LegalShell title="Help centre" intro="Answers to the most common questions about setting up and running your AI agents.">
      <HelpCentre />
    </LegalShell>
  );
}
