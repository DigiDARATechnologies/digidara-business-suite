import { TermsBody } from "./body";
import { LegalShell } from "../../components/LegalShell";

export const metadata = { title: "Terms of Service — DigiDARA Automation" };

export default function TermsPage() {
  return (
    <LegalShell title="Terms of Service" updated="October 21, 2026">
      {/* the policy text was written for a dark page; .tn-dark re-themes it for light */}
      <div className="tn-dark">
        <TermsBody />
      </div>
    </LegalShell>
  );
}
