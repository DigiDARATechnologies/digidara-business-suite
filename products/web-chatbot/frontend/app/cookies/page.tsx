import { CookiesBody } from "./body";
import { LegalShell } from "../../components/LegalShell";

export const metadata = { title: "Cookie Policy — DigiDARA Automation" };

export default function CookiesPage() {
  return (
    <LegalShell
      title="Cookie Policy"
      updated="October 21, 2026"
      intro="DigiDARA Automation keeps cookies and browser storage to the minimum the product needs to work. We do not use advertising cookies."
    >
      <CookiesBody />
    </LegalShell>
  );
}
