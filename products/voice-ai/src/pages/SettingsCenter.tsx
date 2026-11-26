import { Bot, Building2, PhoneCall, Plug, Settings as SettingsIcon, ShieldCheck, Users } from "lucide-react";
import type { ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { CrmConnectionForm } from "../components/CrmConnectionForm";
import { PermissionsGrid } from "../components/PermissionsGrid";
import { TenantNameForm } from "../components/TenantNameForm";
import { WebhookForm } from "../components/WebhookForm";
import { AssistantAccessSettings } from "./Settings";
import { AdminPage } from "./ProductPages";
import { AccountDetails, ThemeChooser } from "./AdminPages";
import { AdminHero } from "../components/admin/AdminHero";
import { PlivoProvisioning } from "./PlivoProvisioning";
import "./SettingsCenter.css";

const SECTIONS = [
  { key: "general", label: "General", hint: "Business name and appearance", icon: Building2 },
  { key: "team", label: "Team & Roles", hint: "Workspace members and account roles", icon: Users },
  { key: "calling-number", label: "Calling Number", hint: "Dedicated number and business verification", icon: PhoneCall },
  { key: "integrations", label: "Integrations", hint: "DigiDARA CRM and lead webhook", icon: Plug },
  { key: "permissions", label: "Permissions", hint: "What each role can see and do", icon: ShieldCheck },
  { key: "assistant", label: "AI assistant", hint: "What Ask DigiDara can show", icon: Bot },
] as const;

type SectionKey = (typeof SECTIONS)[number]["key"];

function SettingsPanel({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <article className="panel settings-panel">
      <header className="settings-panel-head">
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </header>
      {children}
    </article>
  );
}

export function SettingsCenter() {
  const [params, setParams] = useSearchParams();
  const requested = params.get("section");
  const section: SectionKey = SECTIONS.some((item) => item.key === requested) ? (requested as SectionKey) : "general";

  return (
    <>
      <AdminHero icon={SettingsIcon} title="Settings" description="Manage your workspace, team, calling number, connections to other tools, role permissions and assistant access." />
      {params.get("setup") === "1" && <section className="settings-welcome" aria-label="Welcome setup"><h2>Welcome! Set up your business greeting</h2><p>Confirm the name customers should hear, listen to the greeting, then complete setup.</p></section>}
      <section className="settings-shell">
        <nav className="panel settings-menu" aria-label="Settings sections">
          {SECTIONS.map(({ key, label, hint, icon: Icon }) => (
            <button
              key={key}
              type="button"
              className={section === key ? "active" : ""}
              aria-current={section === key ? "page" : undefined}
              onClick={() => setParams({ section: key, ...(params.get("setup") === "1" ? {setup:"1"} : {}) }, { replace: true })}
            >
              <Icon size={18} />
              <span>
                <strong>{label}</strong>
                <small>{hint}</small>
              </span>
            </button>
          ))}
        </nav>

        <div className="settings-content">
          {section === "general" && (
            <>
              <SettingsPanel title="Organization">
                <TenantNameForm onboarding={params.get("setup") === "1"} />
              </SettingsPanel>
              <div className="settings-pair">
                <SettingsPanel title="Appearance" description="Saved in this browser. The sun/moon button in the top bar switches it too.">
                  <ThemeChooser />
                </SettingsPanel>
                <SettingsPanel title="Your account" description="The account you are signed in with.">
                  <AccountDetails />
                </SettingsPanel>
              </div>
            </>
          )}
          {section === "team" && <AdminPage type="team" />}
          {section === "calling-number" && <PlivoProvisioning />}
          {section === "integrations" && (
            <>
              <SettingsPanel title="DigiDARA CRM" description="Link this workspace to your DigiDARA CRM workspace once.">
                <CrmConnectionForm />
              </SettingsPanel>
              <SettingsPanel title="Lead webhook" description="Send leads to another CRM (Zoho, HubSpot…) or to Zapier, Make or n8n.">
                <WebhookForm />
              </SettingsPanel>
            </>
          )}
          {section === "permissions" && (
            <SettingsPanel title="Role permissions" description="Control which pages and actions Agents can use. Admins always have full access.">
              <PermissionsGrid />
            </SettingsPanel>
          )}
          {section === "assistant" && (
            <SettingsPanel title="Ask DigiDara assistant" description="The assistant is read-only. Admins always see customer names, phone numbers, call summaries and transcripts in its answers; choose whether other roles can too. Without access they get counts and stats only.">
              <AssistantAccessSettings />
            </SettingsPanel>
          )}
        </div>
      </section>
    </>
  );
}
