import { DataDeletionBody } from "./body";
import { LegalShell } from "../../components/LegalShell";

export const metadata = { title: "Data Deletion Instructions — DigiDARA Automation" };

export default function DataDeletionPage() {
  return (
    <LegalShell title="Data Deletion Instructions" updated="October 21, 2026">
      {/* the policy text was written for a dark page; .tn-dark re-themes it for light */}
      <div className="tn-dark">
        <DataDeletionBody />
      </div>
    </LegalShell>
  );
}
