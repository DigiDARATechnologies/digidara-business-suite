import { RefundBody } from "./body";
import { LegalShell } from "../../components/LegalShell";

export const metadata = { title: "Refund & Cancellation Policy — DigiDARA Automation" };

export default function RefundPage() {
  return (
    <LegalShell
      title="Refund & Cancellation Policy"
      updated="October 21, 2026"
      intro="How cancellations, refunds and unused credits work on DigiDARA Automation. Please read it before you buy a plan or a token pack."
    >
      <RefundBody />
    </LegalShell>
  );
}
