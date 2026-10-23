import WhatsAppConnect from "../components/settings/WhatsAppConnect.jsx";
import WhatsAppSetupGuide, { WhatsAppFieldHelp } from "../components/settings/WhatsAppSetupGuide.jsx";
import { IconCheck, IconCopy, IconExternalLink, IconHelpCircle, IconPhoto, IconTrash } from "@tabler/icons-react";
import { cloneElement, useEffect, useId, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import api from "../api/client";
import Badge from "../components/UI/Badge.jsx";
import Button from "../components/UI/Button.jsx";
import Card from "../components/UI/Card.jsx";
import Toast from "../components/UI/Toast.jsx";
import LeadCustomizationEditor from "../components/settings/LeadCustomizationEditor.jsx";
import WhatsAppTemplateManager from "../components/settings/WhatsAppTemplateManager.jsx";
import PhoneInput from "../components/shared/PhoneInput.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { can } from "../permissions.js";
import PlanBilling from "../components/settings/PlanBilling.jsx";
import { planAllowsFeature } from "../planAccess.js";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TABS = [
  ["integrations", "Company & Integrations", "Identity and delivery channels", "Update your company profile, logo and contact details, then connect services such as WhatsApp, Gmail and Google Reviews."],
  ["whatsapp_templates", "WhatsApp Templates", "Create, submit and automate messages", "Create reusable WhatsApp messages, submit templates for approval and manage the content used by campaigns and automations."],
  ["employee_setup", "Branches & Departments", "Manage employee organization", "Create the branch and department choices used when adding employees, assigning work and organizing your CRM team."],
  ["lead_customization", "Fields and Forms", "Configure your CRM from scratch", "Customize lead and customer fields, pipeline choices, sources and forms so the CRM matches your business process."],
  ["ai_followups", "AI Follow-ups", "Cadence, timing and safeguards", "Control automatic follow-ups, including timing, working days, preferred channels, message limits and stop conditions."],
  ["permissions", "Permissions", "Role-based page and action access", "Choose which CRM pages each role can see and whether users may create, update, delete or manage records."],
  ["billing", "Plan & Billing", "Your plan, usage and payments", "Review your current subscription, compare available plans, manage paid user seats and open secure payment options."],
];

const PAYMENT_PAGE_PLANS = new Set(["starter", "pro", "premium"]);

function initialSettingsTab() {
  const requestedTab = new URLSearchParams(window.location.search).get("tab");
  if (requestedTab && TABS.some(([key]) => key === requestedTab)) return requestedTab;

  const pendingPaymentPlan = window.localStorage.getItem("crm_payment_page_plan");
  return PAYMENT_PAGE_PLANS.has(pendingPaymentPlan) ? "billing" : "integrations";
}

export default function Settings() {
  const location = useLocation();
  const { user, subscription, planLoading, updateTenantBranding } = useAuth();
  const [tab, setTab] = useState(initialSettingsTab);
  const [form, setForm] = useState({});
  const [integrations, setIntegrations] = useState({});
  const [integrationDraft, setIntegrationDraft] = useState({});
  const [permissionConfig, setPermissionConfig] = useState({ roles: [], pages: [], permissions: {} });
  const [selectedRole, setSelectedRole] = useState("staff");
  const [employeeOptions, setEmployeeOptions] = useState({ branches: [], departments: [] });
  const [newEmployeeOption, setNewEmployeeOption] = useState({ branches: "", departments: "" });
  const [saving, setSaving] = useState("");
  const [toast, setToast] = useState(null);
  const mayUpdate = can(user, "settings", "update");
  const mayManage = can(user, "settings", "manage");
  const hasCustomRoles = planAllowsFeature(subscription, "custom_roles");
  const [workspaceCodeCopied, setWorkspaceCodeCopied] = useState(false);
  const [leadCustomization, setLeadCustomization] = useState(null);
  const [savedLeadCustomization, setSavedLeadCustomization] = useState(null);

  useEffect(() => {
    const requestedTab = new URLSearchParams(location.search).get("tab");
    if (requestedTab && TABS.some(([key]) => key === requestedTab)) {
      setTab(requestedTab);
      return;
    }

    const pendingPaymentPlan = window.localStorage.getItem("crm_payment_page_plan");
    if (PAYMENT_PAGE_PLANS.has(pendingPaymentPlan)) setTab("billing");
  }, [location.search]);

  useEffect(() => {
    if (planLoading) return;
    const blocked = (tab === "ai_followups" && !planAllowsFeature(subscription, "ai_followups"))
      || (tab === "whatsapp_templates" && !planAllowsFeature(subscription, "campaigns"));
    if (blocked) setTab("billing");
  }, [tab, planLoading, subscription]);

  useEffect(() => {
    if (tab !== "integrations" || !location.hash) return undefined;
    const timer = window.setTimeout(() => {
      document.getElementById(location.hash.slice(1))?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 80);
    return () => window.clearTimeout(timer);
  }, [location.hash, tab]);

  const load = async () => {
    try {
      const requests = [api.get("/settings/company"), api.get("/settings/integrations"), api.get("/settings/lead-customization"), api.get("/settings/employee-options")];
      if (mayManage) requests.push(api.get("/settings/permissions"));
      const responses = await Promise.all(requests);
      const [company, integrationStatus, customization, employeeSetup] = responses;
      const permissions = mayManage ? responses[4] : null;
      setForm(company.data);
      updateTenantBranding({
        name: company.data.company_name,
        logo_url: company.data.logo_url,
        website: company.data.website,
      });
      setIntegrations(integrationStatus.data);
      setLeadCustomization(customization.data);
      setSavedLeadCustomization(customization.data);
      setEmployeeOptions(employeeSetup.data);
      setIntegrationDraft({
        whatsapp_phone_number_id: integrationStatus.data.whatsapp?.phone_number_id || "",
        whatsapp_business_account_id: integrationStatus.data.whatsapp?.business_account_id || "",
        whatsapp_app_id: integrationStatus.data.whatsapp?.app_id || "",
        whatsapp_api_token: "",
        gmail_address: integrationStatus.data.gmail?.address || "",
        gmail_app_password: "",
        google_review_url: integrationStatus.data.google_reviews?.url || "",
        google_review_place_id: integrationStatus.data.google_reviews?.place_id || "",
        google_review_api_key: "",
      });
      if (permissions) {
        setPermissionConfig(permissions.data);
        const roles = permissions.data.roles || [];
        if (!roles.some((role) => role.key === selectedRole)) {
          setSelectedRole(roles.find((role) => role.key === "staff")?.key || roles[0]?.key || "");
        }
      }
    } catch (error) {
      notifyError(error, "Could not load settings", setToast);
    }
  };

  useEffect(() => { load(); }, [user?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (key, value) => setForm((old) => ({ ...old, [key]: value }));
  const setIntegration = (key, value) => setIntegrationDraft((old) => ({ ...old, [key]: value }));
  const saveCompany = () => {
    const missing = [
      ["company_name", "company name"], ["email", "company email"], ["phone", "phone"],
      ["website", "website"], ["city", "city"],
    ].find(([field]) => !String(form[field] || "").trim());
    if (missing) {
      setToast({ type: "error", message: `Enter the required ${missing[1]}` });
      return;
    }
    saveCompanyFields("company", ["company_name", "tagline", "website", "email", "phone", "city", "gst_number", "logo_url"], "Company profile saved");
  };
  const saveAI = () => saveCompanyFields("ai", [
    "ai_followups_enabled", "ai_followup_hot_interval_days", "ai_followup_warm_interval_days",
    "ai_followup_cold_interval_days", "ai_followup_business_hours", "ai_followup_working_days",
    "ai_followup_max_count", "ai_followup_stop_after_no_response", "ai_followup_preferred_channel",
    "ai_followup_llm_model",
  ], "AI follow-up policy saved");

  async function saveCompanyFields(key, fields, message) {
    setSaving(key);
    try {
      const payload = Object.fromEntries(fields.map((field) => [field, form[field]]));
      const { data } = await api.put("/settings/company", payload);
      setForm((old) => ({ ...old, ...data }));
      if (key === "company") {
        updateTenantBranding({ name: data.company_name, logo_url: data.logo_url, website: data.website });
      }
      setToast({ type: "success", message });
    } catch (error) {
      notifyError(error, "Settings save failed", setToast);
    } finally {
      setSaving("");
    }
  }

  async function copyWorkspaceCode() {
    const code = user?.tenant?.slug;
    if (!code) return;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(code);
      } else {
        const input = document.createElement("textarea");
        input.value = code;
        input.setAttribute("readonly", "");
        input.style.position = "fixed";
        input.style.opacity = "0";
        document.body.appendChild(input);
        input.select();
        const copied = document.execCommand("copy");
        document.body.removeChild(input);
        if (!copied) throw new Error("Copy failed");
      }
      setWorkspaceCodeCopied(true);
      setToast({ type: "success", message: "Workspace code copied" });
      window.setTimeout(() => setWorkspaceCodeCopied(false), 2000);
    } catch {
      setToast({ type: "error", message: "Could not copy the workspace code" });
    }
  }

  function selectCompanyLogo(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setToast({ type: "error", message: "Choose a PNG, JPEG or WebP logo" });
      return;
    }
    if (file.size > 1024 * 1024) {
      setToast({ type: "error", message: "Logo image must be 1 MB or smaller" });
      return;
    }
    const reader = new FileReader();
    reader.onload = () => set("logo_url", String(reader.result || ""));
    reader.onerror = () => setToast({ type: "error", message: "Could not read that logo file" });
    reader.readAsDataURL(file);
  }

  async function saveIntegration(provider) {
    const fields = {
      whatsapp: ["whatsapp_business_account_id", "whatsapp_app_id", "whatsapp_phone_number_id", "whatsapp_api_token"],
      gmail: ["gmail_address", "gmail_app_password"],
      google_reviews: ["google_review_url"],
    }[provider];
    setSaving(provider);
    try {
      const payload = { provider };
      fields.forEach((field) => { payload[field] = integrationDraft[field] || ""; });
      const { data } = await api.put("/settings/integrations", payload);
      setIntegrations(data);
      setIntegrationDraft((old) => ({
        ...old,
        whatsapp_api_token: "",
        gmail_app_password: "",
        google_review_api_key: "",
      }));
      setToast({ type: "success", message: `${integrationName(provider)} configuration saved` });
    } catch (error) {
      notifyError(error, "Integration save failed", setToast);
    } finally {
      setSaving("");
    }
  }

  async function saveLeadCustomization(nextCustomization = leadCustomization) {
    setSaving("lead_customization");
    try {
      const { data } = await api.put("/settings/lead-customization", { ...nextCustomization, setup_complete: true });
      setLeadCustomization(data);
      setSavedLeadCustomization(data);
      setToast({ type: "success", message: "Lead customization saved" });
      return data;
    } catch (error) {
      notifyError(error, "Lead customization save failed", setToast);
      return null;
    } finally {
      setSaving("");
    }
  }

  async function deleteLeadForm(formKey, deleteData, nextCustomization) {
    setSaving("lead_customization");
    try {
      const { data } = await api.delete(`/settings/lead-customization/forms/${encodeURIComponent(formKey)}`, {
        data: { delete_data: deleteData, customization: { ...nextCustomization, setup_complete: true } },
      });
      setLeadCustomization(data.configuration);
      setSavedLeadCustomization(data.configuration);
      setToast({
        type: "success",
        message: deleteData
          ? `Form and ${data.deleted_leads} associated lead${data.deleted_leads === 1 ? "" : "s"} deleted`
          : "Form deleted; existing lead data was preserved",
      });
      return data.configuration;
    } catch (error) {
      notifyError(error, "Form could not be deleted", setToast);
      return null;
    } finally {
      setSaving("");
    }
  }

  async function restoreLeadCustomization() {
    setSaving("lead_customization");
    try {
      const { data } = await api.post("/settings/lead-customization/restore");
      setLeadCustomization(data);
      setSavedLeadCustomization(data);
      setToast({ type: "success", message: "Default lead settings restored" });
    } catch (error) {
      notifyError(error, "Could not restore defaults", setToast);
    } finally {
      setSaving("");
    }
  }

  async function saveEmployeeOptions(key, values, message) {
    setSaving(`employee_${key}`);
    try {
      const { data } = await api.put("/settings/employee-options", { [key]: values });
      setEmployeeOptions(data);
      setToast({ type: "success", message });
      return true;
    } catch (error) {
      notifyError(error, "Employee setup could not be saved", setToast);
      return false;
    } finally {
      setSaving("");
    }
  }

  function addEmployeeOption(key, event) {
    event.preventDefault();
    const value = newEmployeeOption[key].trim();
    if (!value) return;
    if (employeeOptions[key].some((item) => item.toLowerCase() === value.toLowerCase())) {
      setToast({ type: "error", message: `That ${key === "branches" ? "branch" : "department"} already exists` });
      return;
    }
    saveEmployeeOptions(key, [...employeeOptions[key], value], `${value} added to employee setup`)
      .then((saved) => { if (saved) setNewEmployeeOption((old) => ({ ...old, [key]: "" })); });
  }

  function removeEmployeeOption(key, value) {
    if (employeeOptions[key].length === 1) {
      setToast({ type: "error", message: `Keep at least one ${key === "branches" ? "branch" : "department"}` });
      return;
    }
    if (!window.confirm(`Delete ${value} from the available ${key}? Existing employees will keep their saved value.`)) return;
    saveEmployeeOptions(key, employeeOptions[key].filter((item) => item !== value), `${value} deleted from employee setup`);
  }

  const visiblePermissionRoles = hasCustomRoles ? permissionConfig.roles : permissionConfig.roles.filter((role) => role.is_system);
  const selectedRoleInfo = visiblePermissionRoles.find((role) => role.key === selectedRole);
  useEffect(() => {
    if (visiblePermissionRoles.length && !selectedRoleInfo) {
      setSelectedRole(visiblePermissionRoles.find((role) => role.key === "staff")?.key || visiblePermissionRoles[0].key);
    }
  }, [visiblePermissionRoles, selectedRoleInfo]);
  const rolePermissions = permissionConfig.permissions?.[selectedRole] || {};
  const isAdminRole = selectedRole === "admin";
  const enabledPages = useMemo(
    () => permissionConfig.pages.filter((page) => rolePermissions?.[page.key]?.view).length,
    [permissionConfig.pages, rolePermissions],
  );

  const setPermission = (pageKey, action, checked) => {
    if (isAdminRole) return;
    setPermissionConfig((old) => {
      const page = { ...(old.permissions?.[selectedRole]?.[pageKey] || {}) };
      if (action === "view") {
        Object.keys(page).forEach((key) => { page[key] = checked ? page[key] : false; });
        page.view = checked;
      } else {
        page[action] = checked;
        if (checked) page.view = true;
      }
      return {
        ...old,
        permissions: {
          ...old.permissions,
          [selectedRole]: { ...(old.permissions?.[selectedRole] || {}), [pageKey]: page },
        },
      };
    });
  };

  const savePermissions = async () => {
    if (!selectedRole || isAdminRole) return;
    setSaving("permissions");
    try {
      const { data } = await api.put(`/settings/permissions/${selectedRole}`, { permissions: rolePermissions });
      setPermissionConfig(data);
      setToast({ type: "success", message: `${selectedRoleInfo?.label || "Role"} permissions saved` });
    } catch (error) {
      notifyError(error, "Permissions save failed", setToast);
    } finally {
      setSaving("");
    }
  };

  const hasCampaigns = planAllowsFeature(subscription, "campaigns");
  const hasAIFollowups = planAllowsFeature(subscription, "ai_followups");
  const hasVoiceWebhooks = planAllowsFeature(subscription, "voice_webhooks");
  const visibleTabs = TABS.filter(([key]) => {
    if (key === "permissions" && !mayManage) return false;
    if (key === "whatsapp_templates" && !hasCampaigns) return false;
    if (key === "ai_followups" && !hasAIFollowups) return false;
    return true;
  });
  const [startTime = "09:00", endTime = "18:00"] = String(form.ai_followup_business_hours || "09:00-18:00").split("-");
  const workingDays = String(form.ai_followup_working_days || "").split(",");

  return (
    <div className="page settings-page">
      <section className="settings-hero">
        <div>
          <span className="eyebrow">Administration control center</span>
          <h2>CRM settings</h2>
          <p>Manage business choices, connected channels, automation rules and employee access from one place.</p>
        </div>
        <div className="settings-health">
          <StatusPill good={integrations.whatsapp?.configured} label="WhatsApp" />
          <StatusPill good={integrations.gmail?.configured} label="Gmail" />
          {!planLoading && hasAIFollowups && <StatusPill good={form.ai_followups_enabled} label="AI follow-ups" />}
        </div>
      </section>

      <nav className="settings-nav" aria-label="Settings sections">
        {visibleTabs.map(([key, label, description, helpText]) => (
          <button key={key} className={tab === key ? "active" : ""} onClick={() => setTab(key)} aria-describedby={`settings-tab-help-${key}`}>
            <strong>{label}</strong><span className="settings-tab-summary">{description}</span>
            <span className="settings-tab-tooltip" id={`settings-tab-help-${key}`} role="tooltip"><b>{label}</b>{helpText}<small>Click to open this section</small></span>
          </button>
        ))}
      </nav>

      {tab === "integrations" && (
        <div className="settings-stack">
          <Card>
            <SettingsHead title="Company Profile" description="Core identity used in CRM communication and reports." action={mayUpdate && <Button disabled={saving === "company"} onClick={saveCompany}>{saving === "company" ? "Saving..." : "Save Profile"}</Button>} />
            <div className="settings-form profile-form">
              <div className="field wide">
                <span>Workspace code</span>
                <div className="workspace-code-field">
                  <input value={user?.tenant?.slug || ""} readOnly aria-readonly="true" aria-label="Workspace code" />
                  <Button type="button" variant="ghost" onClick={copyWorkspaceCode} disabled={!user?.tenant?.slug} aria-label="Copy workspace code">
                    {workspaceCodeCopied ? <IconCheck size={17} /> : <IconCopy size={17} />}
                    {workspaceCodeCopied ? "Copied" : "Copy"}
                  </Button>
                </div>
                <small>Share this code with staff who need to sign in. It is managed by the server and cannot be edited here.</small>
              </div>
              <div className="company-logo-setting field wide">
                <span>Company logo</span>
                <div className="company-logo-editor">
                  <div className="company-logo-preview">
                    <img src={form.logo_url || `${import.meta.env.BASE_URL}assets/digidara-company-logo.png`} alt="Company logo preview" />
                  </div>
                  <div><strong>Logo image</strong><small>PNG, JPEG or WebP. Maximum 1 MB.</small></div>
                  {mayUpdate && <label className="btn ghost logo-upload-button"><IconPhoto size={17} />Upload logo<input type="file" accept="image/png,image/jpeg,image/webp" onChange={selectCompanyLogo} /></label>}
                  {mayUpdate && form.logo_url && <button className="btn ghost logo-remove-button" type="button" onClick={() => set("logo_url", "")}><IconTrash size={17} />Remove</button>}
                </div>
              </div>
              <Field label="Company name *"><input required maxLength={150} value={form.company_name || ""} onChange={(e) => set("company_name", e.target.value)} /></Field>
              <Field label="Company email *"><input required type="email" value={form.email || ""} onChange={(e) => set("email", e.target.value)} /></Field>
              <Field label="Phone *"><PhoneInput required value={form.phone || ""} onChange={(value) => set("phone", value)} /></Field>
              <Field label="Website *">
                <div className="website-field">
                  <input required type="url" value={form.website || ""} onChange={(e) => set("website", e.target.value)} placeholder="https://example.com" />
                  {isHttpUrl(form.website) && <a href={form.website} target="_blank" rel="noreferrer" aria-label="Open company website"><IconExternalLink size={17} /></a>}
                </div>
              </Field>
              <Field label="City *"><input required value={form.city || ""} onChange={(e) => set("city", e.target.value)} /></Field>
              <Field label="GST number"><input value={form.gst_number || ""} onChange={(e) => set("gst_number", e.target.value)} /></Field>
              <Field label="Short tagline" wide><input value={form.tagline || ""} onChange={(e) => set("tagline", e.target.value)} placeholder="How your team describes the business" /></Field>
            </div>
            <p className="required-note">* Required company information. Logo, GST number and tagline are optional.</p>
          </Card>

          <div className="integration-grid">
            <IntegrationCard id="whatsapp-integration" title="WhatsApp Business" description="Lead and customer messaging through Meta." state={integrations.whatsapp} saving={saving === "whatsapp"} onSave={() => saveIntegration("whatsapp")} canSave={false}>
              <WhatsAppConnect state={integrations.whatsapp} canConnect={mayUpdate && user?.role === "admin"} onConnected={(data) => {
                setIntegrations(data);
                setIntegrationDraft((old) => ({...old, whatsapp_phone_number_id:data.whatsapp.phone_number_id, whatsapp_business_account_id:data.whatsapp.business_account_id, whatsapp_app_id:data.whatsapp.app_id, whatsapp_api_token:""}));
                setToast({type:"success", message:"WhatsApp connected. You can now create templates and campaigns."});
              }} />
              <details className="whatsapp-advanced"><summary>Advanced setup (manual credentials)</summary><div className="settings-form compact">
              <WhatsAppSetupGuide />
              <Field label="WhatsApp Business Account ID" help="Meta App Dashboard > your app > WhatsApp > API Setup. Copy WhatsApp Business Account ID, not the business portfolio ID."><input value={integrationDraft.whatsapp_business_account_id || ""} onChange={(e) => setIntegration("whatsapp_business_account_id", e.target.value.trim())} placeholder="123456789012345" /></Field>
              <Field label="Meta App ID" help="Your Meta app > App settings > Basic > App ID. Used for template sample images; not the App Secret."><input value={integrationDraft.whatsapp_app_id || ""} onChange={(e) => setIntegration("whatsapp_app_id", e.target.value.trim())} placeholder="Required for template sample images" /></Field>
              <Field label="Meta phone number ID" help="WhatsApp > API Setup > select your new verified number. Copy Phone number ID, not the actual phone number."><input value={integrationDraft.whatsapp_phone_number_id || ""} onChange={(e) => setIntegration("whatsapp_phone_number_id", e.target.value.trim())} placeholder="123456789012345" /></Field>
              <SecretField label="Access token" configured={integrations.whatsapp?.secret_configured} value={integrationDraft.whatsapp_api_token} onChange={(value) => setIntegration("whatsapp_api_token", value)} help="For testing: WhatsApp > API Setup > generate a temporary token. For ongoing use: Business Settings > System users > assign app and WhatsApp assets > Generate token, with WhatsApp messaging and management permissions. Check expiry; this is not the App Secret." />
              {mayUpdate && <Button type="button" disabled={saving === "whatsapp"} onClick={() => saveIntegration("whatsapp")}>{saving === "whatsapp" ? "Saving..." : "Save manual configuration"}</Button>}
              </div></details>
            </IntegrationCard>
            <IntegrationCard title="Gmail" description="Send email follow-ups and secure login codes from the company inbox." state={integrations.gmail} saving={saving === "gmail"} onSave={() => saveIntegration("gmail")} canSave={mayUpdate}>
              <Field label="Sender Gmail address"><input type="email" value={integrationDraft.gmail_address || ""} onChange={(e) => setIntegration("gmail_address", e.target.value.trim())} placeholder="team@gmail.com" /></Field>
              <SecretField label="Google app password" configured={integrations.gmail?.secret_configured} value={integrationDraft.gmail_app_password} onChange={(value) => setIntegration("gmail_app_password", value)} />
              <div className="integration-login-fallback-note"><strong>Email login fallback</strong><span>When WhatsApp is not configured, employees receive their six-digit login code at the email address saved in Employees.</span></div>
            </IntegrationCard>
            <IntegrationCard title="Google Reviews" description="Send customers directly to your Google review page." state={integrations.google_reviews} saving={saving === "google_reviews"} onSave={() => saveIntegration("google_reviews")} canSave={mayUpdate}>
              <Field label="Review URL"><input value={integrationDraft.google_review_url || ""} onChange={(e) => setIntegration("google_review_url", e.target.value.trim())} placeholder="https://g.page/.../review" /><small>Customer-facing link used when sending a review request.</small></Field>
            </IntegrationCard>
          </div>

          <ConnectedProducts isAdmin={user?.role === "admin"} includeVoiceAI={hasVoiceWebhooks} setToast={setToast} />
          {user?.role === "admin" && hasVoiceWebhooks && <InboundWebhookCard setToast={setToast} />}
        </div>
      )}

      {tab === "whatsapp_templates" && <Card><WhatsAppTemplateManager /></Card>}

      {tab === "employee_setup" && (
        <Card>
          <SettingsHead title="Branches & Departments" description="Manage the choices shown when administrators create or edit employees. Every change is saved to this workspace's database." />
          <div className="employee-option-grid">
            {[
              ["branches", "Branches", "Office, location or remote-work choices", "Example: Madurai"],
              ["departments", "Departments", "Teams used to organize CRM employees", "Example: Customer Success"],
            ].map(([key, title, hint, placeholder]) => (
              <section className="option-editor" key={key}>
                <div className="option-editor-head"><div><h3>{title}</h3><p>{hint}</p></div><Badge tone="teal">{employeeOptions[key].length}</Badge></div>
                <form className="option-add" onSubmit={(event) => addEmployeeOption(key, event)}>
                  <input disabled={!mayUpdate || saving === `employee_${key}`} maxLength={100} placeholder={placeholder} value={newEmployeeOption[key]} onChange={(event) => setNewEmployeeOption((old) => ({ ...old, [key]: event.target.value }))} />
                  {mayUpdate && <Button disabled={saving === `employee_${key}`}>{saving === `employee_${key}` ? "Saving..." : "Add"}</Button>}
                </form>
                <div className="option-list employee-option-list">
                  {employeeOptions[key].map((item) => <div key={item}><span>{item}</span>{mayUpdate && <button type="button" aria-label={`Delete ${item}`} title={`Delete ${item}`} disabled={saving === `employee_${key}` || employeeOptions[key].length === 1} onClick={() => removeEmployeeOption(key, item)}><IconTrash size={15} /></button>}</div>)}
                </div>
                <small className="employee-option-note">Deleting a choice removes it from future employee forms. Existing employee records are not changed.</small>
              </section>
            ))}
          </div>
        </Card>
      )}

      {tab === "lead_customization" && leadCustomization && (
        <Card className="lead-customization-card">
          <LeadCustomizationEditor
            value={leadCustomization}
            savedValue={savedLeadCustomization}
            onChange={setLeadCustomization}
            onSave={saveLeadCustomization}
            onDeleteForm={deleteLeadForm}
            onCancel={(saved) => setLeadCustomization(structuredClone(saved))}
            onRestore={restoreLeadCustomization}
            saving={saving === "lead_customization"}
            canEdit={mayUpdate && user.role === "admin"}
          />
        </Card>
      )}

      {tab === "ai_followups" && (
        <Card>
          <SettingsHead title="AI Follow-up Policy" description="Control when automation runs, how often it contacts leads, and when it must stop." helpHref="/help-center#ai-followup-policy" action={mayUpdate && <Button disabled={saving === "ai"} onClick={saveAI}>{saving === "ai" ? "Saving..." : "Save Policy"}</Button>} />
          <label className={`automation-switch ${form.ai_followups_enabled ? "on" : ""}`}>
            <input type="checkbox" checked={Boolean(form.ai_followups_enabled)} onChange={(e) => set("ai_followups_enabled", e.target.checked)} />
            <span><strong>{form.ai_followups_enabled ? "Automation enabled" : "Automation paused"}</strong><small>Existing lead follow-up data stays available when paused.</small></span>
          </label>
          <div className="ai-settings-grid">
            <section className="settings-subcard">
              <h3>Lead cadence</h3><p>Days between follow-ups by lead temperature.</p>
              <div className="cadence-grid">
                <NumberField label="Hot" value={form.ai_followup_hot_interval_days ?? 2} onChange={(value) => set("ai_followup_hot_interval_days", value)} />
                <NumberField label="Warm" value={form.ai_followup_warm_interval_days ?? 4} onChange={(value) => set("ai_followup_warm_interval_days", value)} />
                <NumberField label="Cold" value={form.ai_followup_cold_interval_days ?? 5} onChange={(value) => set("ai_followup_cold_interval_days", value)} />
              </div>
            </section>
            <section className="settings-subcard">
              <h3>Operating window</h3><p>Messages are scheduled only during this local business window.</p>
              <div className="time-grid">
                <Field label="Start"><input type="time" value={startTime} onChange={(e) => set("ai_followup_business_hours", `${e.target.value}-${endTime}`)} /></Field>
                <Field label="End"><input type="time" value={endTime} onChange={(e) => set("ai_followup_business_hours", `${startTime}-${e.target.value}`)} /></Field>
              </div>
              <div className="day-picker">{DAYS.map((day) => <label key={day} className={workingDays.includes(day) ? "selected" : ""}><input type="checkbox" checked={workingDays.includes(day)} onChange={(e) => set("ai_followup_working_days", toggleDay(workingDays, day, e.target.checked).join(","))} /><span>{day}</span></label>)}</div>
            </section>
            <section className="settings-subcard">
              <h3>Safety limits</h3><p>Prevent excessive outreach to unresponsive leads.</p>
              <div className="time-grid">
                <NumberField label="Maximum follow-ups (0 disables outreach)" min={0} max={10} unit="times" value={form.ai_followup_max_count ?? 10} onChange={(value) => set("ai_followup_max_count", value)} />
                <NumberField label="Stop after no response (0 runs full sequence)" min={0} max={10} unit="times" value={form.ai_followup_stop_after_no_response ?? 0} onChange={(value) => set("ai_followup_stop_after_no_response", value)} />
              </div>
            </section>
            <section className="settings-subcard">
              <h3>Delivery and AI</h3><p>Use a configured channel and the approved generation model.</p>
              <div className="settings-form compact">
                <Field label="Preferred channel"><select value={form.ai_followup_preferred_channel || "WhatsApp"} onChange={(e) => set("ai_followup_preferred_channel", e.target.value)}><option>WhatsApp</option><option>Email</option></select></Field>
                <Field label="AI model"><input value={form.ai_followup_llm_model || "llama3-8b-8192"} onChange={(e) => set("ai_followup_llm_model", e.target.value)} /></Field>
              </div>
            </section>
          </div>
        </Card>
      )}

      {tab === "billing" && <PlanBilling isAdmin={user?.role === "admin"} setToast={setToast} />}

      {tab === "permissions" && mayManage && (
        <div className="permission-workspace">
          <aside className="role-selector">
            <div><span className="eyebrow">Access roles</span><h3>Choose a role</h3><p>Permissions apply to every active user assigned to that role.</p>{user?.role === "admin" && <Link className="btn primary role-settings-add" to="/employees?tab=roles">+ Add role{hasCustomRoles ? "" : " · Premium"}</Link>}</div>
            <div className="role-selector-list">
              {visiblePermissionRoles.map((role) => (
                <button key={role.key} className={selectedRole === role.key ? "active" : ""} onClick={() => setSelectedRole(role.key)}>
                  <span><strong>{role.label}</strong><small>{role.user_count || 0} user{role.user_count === 1 ? "" : "s"}</small></span>
                  <Badge tone={role.key === "admin" ? "teal" : role.is_active ? "amber" : "red"}>{role.key === "admin" ? "Protected" : role.is_active ? "Active" : "Inactive"}</Badge>
                </button>
              ))}
            </div>
          </aside>
          <Card className="permission-editor">
            <SettingsHead
              title={selectedRoleInfo?.label || "Role permissions"}
              description={isAdminRole ? "Administrator access is protected and always includes every page and action." : selectedRoleInfo?.description || "Choose the pages and actions available to this role."}
              action={!isAdminRole && <Button disabled={saving === "permissions"} onClick={savePermissions}>{saving === "permissions" ? "Saving..." : "Save Role Access"}</Button>}
            />
            <div className="permission-summary">
              <span><strong>{enabledPages}</strong> of {permissionConfig.pages.length} pages enabled</span>
              <span><strong>{selectedRoleInfo?.user_count || 0}</strong> assigned users</span>
              {selectedRoleInfo?.permissions_updated_at && <span>Updated {formatDate(selectedRoleInfo.permissions_updated_at)}</span>}
            </div>
            {isAdminRole && <div className="protected-note"><strong>Administrator protection is active.</strong><span>Administrator permissions cannot be reduced from this screen or through the API.</span></div>}
            <div className="permission-page-list">
              {permissionConfig.pages.map((page) => {
                const pageAccess = rolePermissions?.[page.key] || {};
                const enabled = Boolean(pageAccess.view);
                return (
                  <section key={page.key} className={`permission-page ${enabled ? "enabled" : ""}`}>
                    <div className="permission-page-main">
                      <div><strong>{page.label}</strong><span>{pageDescription(page.key)}</span></div>
                      <label className="page-access-toggle"><input type="checkbox" disabled={isAdminRole} checked={enabled} onChange={(e) => setPermission(page.key, "view", e.target.checked)} /><span>{enabled ? "Page enabled" : "No page access"}</span></label>
                    </div>
                    <div className="permission-actions">
                      {page.actions.filter((action) => action !== "view").map((action) => (
                        <label key={action} className={pageAccess[action] ? "checked" : ""}>
                          <input type="checkbox" disabled={isAdminRole || !enabled} checked={Boolean(pageAccess[action])} onChange={(e) => setPermission(page.key, action, e.target.checked)} />
                          <span>{actionLabel(action)}</span>
                        </label>
                      ))}
                      {page.actions.length === 1 && <small>View-only page</small>}
                    </div>
                  </section>
                );
              })}
            </div>
          </Card>
        </div>
      )}

      <Toast toast={toast} />
    </div>
  );
}

function SettingsHead({ title, description, action, helpHref, help }) {
  return <div className="settings-header"><div className={help ? "connected-products-help-parent" : undefined}><div className={help ? "settings-title-with-help connected-products-help-heading" : "settings-title-with-help"}><h2>{title}</h2>{help && <WhatsAppFieldHelp label={title}>{help}</WhatsAppFieldHelp>}{helpHref && <Link className="settings-help-link" to={helpHref} aria-label={`Open help for ${title}`} title={`Learn how to use ${title}`}><IconHelpCircle size={18} /></Link>}</div><p>{description}</p></div>{action}</div>;
}

function Field({ label, children, wide = false, help }) {
  const id = useId();
  if (help) return <div className={`field ${wide ? "wide" : ""}`}>
    <div className="whatsapp-field-label"><label htmlFor={id}>{label}</label><WhatsAppFieldHelp label={label}>{help}</WhatsAppFieldHelp></div>
    {cloneElement(children, { id })}
  </div>;
  return <label className={`field ${wide ? "wide" : ""}`}><span>{label}</span>{children}</label>;
}

function SecretField({ label, configured, value, onChange, help }) {
  return <Field label={label} help={help}><input type="password" value={value || ""} onChange={(e) => onChange(e.target.value)} placeholder={configured ? "Configured — enter only to replace" : "Enter credential"} autoComplete="new-password" /></Field>;
}

function NumberField({ label, value, onChange, min = 1, max = 90, unit = "days" }) {
  return <Field label={label}><div className="number-with-unit"><input type="number" min={min} max={max} value={value} onChange={(e) => onChange(Number(e.target.value))} /><span>{unit}</span></div></Field>;
}

function IntegrationCard({ id, title, description, state, saving, onSave, canSave, children }) {
  return (
    <section id={id} className="card integration-card">
      <div className="integration-head"><div><h2>{title}</h2><p>{description}</p></div><Badge tone={state?.configured ? "teal" : "amber"}>{state?.configured ? "Configured" : "Setup needed"}</Badge></div>
      <div className="settings-form compact">{children}</div>
      {canSave && <Button disabled={saving} onClick={onSave}>{saving ? "Saving..." : "Save Configuration"}</Button>}
      <small className="credential-note">Secret credentials are stored securely and are never shown again after saving.</small>
    </section>
  );
}

function ConnectedProducts({ isAdmin, includeVoiceAI, setToast }) {
  const [connections, setConnections] = useState([]);
  const loadConnections = async () => {
    try {
      const { data } = await api.get("/integrations/connections");
      setConnections(data.items || []);
    } catch (error) {
      notifyError(error, "Could not load connected products", setToast);
    }
  };
  useEffect(() => { loadConnections(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return <Card>
    <SettingsHead title="Connected Products" description="Link each workspace once, then sync its leads from the CRM Leads page." help="An admin generates a single-use code below and enters it in the matching product workspace. Once linked, open CRM Leads and choose its Sync button. Linking alone does not import leads. If the code expires, generate a new one." />
    {[...(includeVoiceAI ? [{ product: "voice-ai", source: "voice_ai", label: "Voice AI" }] : []), { product: "automation", source: "chatbot", label: "Automation" }].map((item) =>
      <ProductConnection key={item.product} {...item} connection={connections.find((c) => c.source_system === item.source)} isAdmin={isAdmin} setToast={setToast} reload={loadConnections} />
    )}
  </Card>;
}

function ProductConnection({ product, label, connection, isAdmin, setToast, reload }) {
  const [code, setCode] = useState(null);
  const [busy, setBusy] = useState(false);
  const generate = async () => {
    setBusy(true);
    try { const { data } = await api.post(`/integrations/connections/${product}/code`); setCode(data); }
    catch (error) { notifyError(error, "Could not generate a connect code", setToast); }
    finally { setBusy(false); }
  };
  const disconnect = async () => {
    if (!window.confirm(`Disconnect ${label}? Its leads will stop syncing until you reconnect it.`)) return;
    setBusy(true);
    try { await api.delete(`/integrations/connections/${connection.id}`); setCode(null); await reload(); setToast({ type: "success", message: `${label} disconnected` }); }
    catch (error) { notifyError(error, "Disconnect failed", setToast); }
    finally { setBusy(false); }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(code.code); setToast({ type: "success", message: "Connect code copied" }); }
    catch { setToast({ type: "error", message: "Copy failed; select the code and copy it manually" }); }
  };
  return <section className="settings-form compact" aria-label={`${label} connection`}>
    <div className="integration-head"><div className="connected-products-help-parent"><div className="settings-title-with-help connected-products-help-heading"><h2>{label}</h2><WhatsAppFieldHelp label={label}>{product === "voice-ai" ? "Generate and copy the code here. In the intended Voice AI workspace, open Profile > Settings > Integrations > DigiDARA CRM, paste it and connect. Back in CRM, refresh this page, then open Leads > Sync Voice AI." : "Generate and copy the code here. In the intended Automation workspace, open Account > CRM connection, paste it and connect. Back in CRM, refresh this page, then open Leads and choose Sync Chatbot, WhatsApp, Instagram or Messenger."}</WhatsAppFieldHelp></div>
      {connection ? <>
        <p>Connected to <strong>{connection.source_tenant_name || `workspace ${connection.source_tenant_id}`}</strong></p>
        <p>{connection.last_sync?.at ? `Last synced ${formatDate(connection.last_sync.at + "Z")}: ${connection.last_sync.delivered || 0} accepted` : `Not synced yet; use Sync ${label} on the Leads page.`}</p>
      </> : <p>Generate a code here, then paste it into {label}&apos;s CRM connection settings.</p>}
    </div><Badge tone={connection ? "teal" : "amber"}>{connection ? "Connected" : "Not connected"}</Badge></div>
    {isAdmin && !connection && <>
      {code && <Field label="Connect code (single use)"><input readOnly value={code.code} onFocus={(e) => e.target.select()} /></Field>}
      {code && <small>Expires at {formatDate(code.expires_at)}.</small>}
      <div>{code && <Button type="button" onClick={copy}>Copy code</Button>} <Button type="button" disabled={busy} onClick={generate}>{busy ? "Generating..." : "Generate connect code"}</Button></div>
      {code && <small>After copying, <a className="product-connection-link" href={product === "voice-ai" ? "https://voiceai.digidaraaibusiness.com/settings?section=integrations" : "https://automation.digidaraaibusiness.com/dashboard?view=crm-connection"} target="_blank" rel="noopener noreferrer">{product === "voice-ai" ? "open Voice AI integration settings" : "open Automation CRM connection"} <IconExternalLink size={15} aria-hidden="true" /></a> and paste the code in the intended workspace. Opens in a new tab.</small>}
    </>}
    {isAdmin && connection && <Button type="button" disabled={busy} onClick={disconnect}>Disconnect</Button>}
    {!isAdmin && <small>Only an admin can connect or disconnect products.</small>}
  </section>;
}

function InboundWebhookCard({ setToast }) {
  const [status, setStatus] = useState(null);
  const [freshUrl, setFreshUrl] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => api.get("/integrations/inbound-webhook").then(({ data }) => setStatus(data)).catch((error) => notifyError(error, "Could not load the incoming webhook", setToast));
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const generate = async () => {
    if (status?.configured && !window.confirm("Generate a new URL? The current URL stops working immediately.")) return;
    setBusy(true);
    try {
      const { data } = await api.post("/integrations/inbound-webhook");
      setStatus(data);
      setFreshUrl(data.url);
    } catch (error) {
      notifyError(error, "Could not generate the webhook URL", setToast);
    } finally {
      setBusy(false);
    }
  };

  const disable = async () => {
    if (!window.confirm("Disable the incoming webhook? Tools posting to it will be rejected.")) return;
    setBusy(true);
    try {
      await api.delete("/integrations/inbound-webhook");
      setStatus({ configured: false });
      setFreshUrl("");
      setToast({ type: "success", message: "Incoming webhook disabled" });
    } catch (error) {
      notifyError(error, "Could not disable the webhook", setToast);
    } finally {
      setBusy(false);
    }
  };

  const copy = () => navigator.clipboard.writeText(freshUrl).then(() => setToast({ type: "success", message: "Webhook URL copied" }), () => setToast({ type: "error", message: "Copy failed — select the URL and copy it manually" }));
  const example = [
    `curl -X POST "${freshUrl || "<your webhook URL>"}" \\`,
    `  -H "Content-Type: application/json" \\`,
    `  -d '{"name": "Priya", "phone": "9876543210", "email": "priya@example.com", "course": "Data Analytics", "message": "Please call me"}'`,
  ].join("\n");

  return (
    <Card>
      <SettingsHead title="Incoming Webhook" description="Let website forms, Zapier, Make or any other tool send leads straight into this CRM workspace." />
      <div className="integration-head">
        <div>
          <h2>Lead webhook URL</h2>
          {status?.configured
            ? <p>Active · URL ends in …{status.token_hint}{status.last_used_at ? ` · last lead ${formatDate(status.last_used_at + "Z")} · ${status.use_count} request${status.use_count === 1 ? "" : "s"}` : " · not used yet"}</p>
            : <p>Not set up. Generate a private URL and paste it into your form or automation tool.</p>}
        </div>
        <Badge tone={status?.configured ? "teal" : "amber"}>{status?.configured ? "Active" : "Off"}</Badge>
      </div>
      {freshUrl && (
        <div className="settings-form compact">
          <Field label="Your private webhook URL (shown once)" wide><input readOnly value={freshUrl} onFocus={(e) => e.target.select()} /></Field>
          <small className="credential-note">Copy it now — for security it is not shown again. Anyone with this URL can add leads, so keep it private.</small>
          <div><Button onClick={copy}>Copy URL</Button></div>
        </div>
      )}
      <details className="credential-note">
        <summary>How to send leads</summary>
        <p>POST JSON with at least a phone number. Common field names are understood (name / full name, phone / mobile, email, course, internship, company, message). Send one lead, a list, or <code>{"{\"leads\": [...]}"}</code> — up to 100 per request. Leads arrive unassigned with source “Webhook”; the same phone or email updates the existing lead.</p>
        <pre className="code-sample">{example}</pre>
      </details>
      <div>
        <Button disabled={busy} onClick={generate}>{busy ? "Working..." : status?.configured ? "Generate new URL" : "Generate webhook URL"}</Button>{" "}
        {status?.configured && <Button variant="secondary" disabled={busy} onClick={disable}>Disable</Button>}
      </div>
    </Card>
  );
}

function StatusPill({ good, label }) {
  return <span className={good ? "good" : ""}><i />{label}: {good ? "On" : "Off"}</span>;
}

function isHttpUrl(value) {
  try {
    return ["http:", "https:"].includes(new URL(value).protocol);
  } catch {
    return false;
  }
}

function toggleDay(current, day, checked) {
  const next = checked ? [...current, day] : current.filter((item) => item !== day);
  return DAYS.filter((item) => next.includes(item));
}

function notifyError(error, fallback, setter) {
  setter({ type: "error", message: error?.response?.data?.message || fallback });
}

function integrationName(provider) {
  return { whatsapp: "WhatsApp", gmail: "Gmail", google_reviews: "Google Reviews", "voice-ai": "Voice AI", chatbot: "Web Chatbot" }[provider] || provider;
}

function formatDate(value) {
  return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

function actionLabel(action) {
  return ({ create: "Create", update: "Edit", delete: "Delete", assign: "Assign", convert: "Convert", classify: "AI classify", complete: "Complete", send: "Send", schedule: "Schedule", export: "Export", manage: "Manage access", generate: "Generate", run: "Run automation", ask: "Ask AI", send_review: "Send review", sync_review: "Sync review" })[action] || action.replaceAll("_", " ");
}

function pageDescription(key) {
  return ({
    dashboard: "Business and operational summaries", leads: "Course, internship and project enquiries", customers: "Converted customer records", tasks: "Assigned employee work", notifications: "Topbar bell notifications", calendar: "Task due dates and schedules", ai_chat: "Questions against live CRM data", ai_followups: "Automated lead follow-up workspace", workflows: "Automation rules", campaigns: "Lead outreach campaigns", communication: "Single and bulk customer communication", whatsapp_messages: "WhatsApp conversation history", reports: "Business reports and exports", employees: "Users, roles and employment access", settings: "Company, integrations and access controls",
  })[key] || "CRM workspace access";
}
