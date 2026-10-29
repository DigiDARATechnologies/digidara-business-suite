import { PrivacyBody } from "./body";
import { LegalShell } from "../../components/LegalShell";

export const metadata = { title: "Privacy Policy — DigiDARA Automation" };

export default function PrivacyPage() {
  return (
    <LegalShell title="Privacy Policy" updated="October 21, 2026">
      {/* the policy text was written for a dark page; .tn-dark re-themes it for light */}
      <div className="tn-dark">
        <PrivacyBody />
      </div>
    </LegalShell>
  );
}
