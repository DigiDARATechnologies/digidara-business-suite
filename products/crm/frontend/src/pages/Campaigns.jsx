import { useEffect, useMemo, useRef, useState } from "react";
import { IconAlertTriangle, IconArrowLeft, IconChartBar, IconChecks, IconClockHour4, IconEye, IconMessageReply, IconUsers, IconX, IconArrowRight, IconBrandWhatsapp, IconCheck, IconDownload, IconHelpCircle, IconPhotoPlus, IconPlayerPause, IconPlayerPlay, IconRefresh, IconSearch, IconSend, IconTemplate } from "@tabler/icons-react";
import { Link } from "react-router-dom";
import api from "../api/client";
import Badge from "../components/UI/Badge.jsx";
import Button from "../components/UI/Button.jsx";
import Card from "../components/UI/Card.jsx";
import DataTable from "../components/shared/DataTable.jsx";
import Toast from "../components/UI/Toast.jsx";
import HoverExplanation from "../components/UI/HoverExplanation.jsx";
import PhoneInput from "../components/shared/PhoneInput.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { can } from "../permissions.js";
import { sentenceCase } from "../utils/text.js";
import CustomFilters from "../components/shared/CustomFilters.jsx";
import WhatsAppTemplateManager from "../components/settings/WhatsAppTemplateManager.jsx";

const audienceCards = [
  ["all", "All Leads", "Every lead in your permitted scope"],
  ["hot", "Hot Leads", "High-intent leads ready for action"],
  ["warm", "Warm Leads", "Engaged leads needing a nudge"],
  ["cold", "Cold Leads", "Re-engagement audience"],
  ["custom", "Custom Filters", "Build a precise audience"],
];
const emptyFilters = { search: "", status: "", source: "", service: "", destination: "", city: "", assigned_to: "", branch: "", created_from: "", created_to: "", marketing_consent: "", opted_out: "false" };
const emptyAudience = { total_count: 0, eligible_count: 0, excluded_count: 0, exclusion_reasons: {}, preview: [] };
function templateText(template, type) {
  return (template?.components || []).find((item) => item.type === type)?.text || "";
}

function variableNumbers(template) {
  return [...new Set((templateText(template, "BODY").match(/\{\{\d+\}\}/g) || []).map((item) => Number(item.replace(/\D/g, ""))))].sort((a, b) => a - b);
}

function downloadBlob(data, filename) {
  const url = URL.createObjectURL(data);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function reasonLabel(value) {
  return ({ invalid_or_missing_phone: "Missing / invalid phone", opted_out: "Opted out", consent_required: "Consent pending", duplicate_phone: "Duplicate phone", missing_template_variable: "Missing template value" })[value] || sentenceCase(value);
}

function reportTime(value) {
  return value ? new Date(value).toLocaleString("en-IN") : "Not yet";
}

function deliveryLabel(status) {
  return ({ accepted: "Sent to Meta", opted_out: "Opted out" })[status] || sentenceCase(status || "queued");
}

// One tile per recipient group; keys match the backend's RECIPIENT_GROUPS.
const recipientGroups = [
  { key: "all", label: "Audience", hint: "Everyone in this campaign", tone: "slate", icon: IconUsers, file: "all-recipients" },
  { key: "sent", label: "Sent", hint: "Accepted by WhatsApp", tone: "blue", icon: IconSend, file: "sent" },
  { key: "delivered", label: "Delivered", hint: "Reached the phone", tone: "teal", icon: IconChecks, file: "delivered" },
  { key: "read", label: "Read", hint: "Opened the message", tone: "green", icon: IconEye, file: "read" },
  { key: "replied", label: "Replied", hint: "Sent a reply", tone: "purple", icon: IconMessageReply, file: "replied" },
  { key: "not_delivered", label: "Sent, not delivered", hint: "No delivery confirmation yet", tone: "amber", icon: IconClockHour4, file: "sent-not-delivered" },
  { key: "failed", label: "Failed", hint: "WhatsApp rejected the send", tone: "red", icon: IconAlertTriangle, file: "failed" },
  { key: "not_sent", label: "Not sent", hint: "Skipped before sending", tone: "gray", icon: IconX, file: "not-sent" },
  { key: "pending", label: "Pending", hint: "Waiting in the send queue", tone: "slate", icon: IconClockHour4, file: "pending" },
];
const emptyAnalytics = { groups: {}, rates: {}, not_sent_reasons: [], failure_reasons: [] };

function percent(value, total) {
  return total ? Math.round((value / total) * 1000) / 10 : 0;
}

async function blobErrorMessage(error, fallback) {
  const data = error.response?.data;
  if (data instanceof Blob) {
    try { return JSON.parse(await data.text()).message || fallback; } catch { return fallback; }
  }
  return data?.message || fallback;
}

function deliveryTone(status) {
  if (["delivered", "read", "replied"].includes(status)) return "teal";
  if (status === "failed") return "red";
  return "purple";
}

export default function Campaigns() {
  const { user } = useAuth();
  const [campaigns, setCampaigns] = useState([]);
  const [step, setStep] = useState(1);
  const [audienceType, setAudienceType] = useState("all");
  const [filters, setFilters] = useState(emptyFilters);
  const [audience, setAudience] = useState(emptyAudience);
  const [templates, setTemplates] = useState([]);
  const [assignees, setAssignees] = useState([]);
  const [templateQuery, setTemplateQuery] = useState("");
  const [templateCategory, setTemplateCategory] = useState("");
  const [templateLanguage, setTemplateLanguage] = useState("");
  const [imageOnly, setImageOnly] = useState(false);
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [mapping, setMapping] = useState({});
  const [name, setName] = useState("");
  const [scheduleAt, setScheduleAt] = useState("");
  const [testPhone, setTestPhone] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [imageFile, setImageFile] = useState(null);
  const [campaignId, setCampaignId] = useState(null);
  const [selectedCampaign, setSelectedCampaign] = useState(null);
  const [recipients, setRecipients] = useState([]);
  const [recipientTotal, setRecipientTotal] = useState(0);
  const [recipientSearch, setRecipientSearch] = useState("");
  const [recipientStatus, setRecipientStatus] = useState("");
  const [reportLoading, setReportLoading] = useState(false);
  const [analytics, setAnalytics] = useState(emptyAnalytics);
  const [recipientGroup, setRecipientGroup] = useState("all");
  const [downloading, setDownloading] = useState("");
  const detailRef = useRef(null);
  const [loading, setLoading] = useState(false);
  const [templatesLoading, setTemplatesLoading] = useState(false);
  const [configuration, setConfiguration] = useState(null);
  const [toast, setToast] = useState(null);
  const [tenantFields, setTenantFields] = useState([]);
  const [showTemplateCreator, setShowTemplateCreator] = useState(false);
  useEffect(() => { api.get("/settings/lead-customization").then(({ data }) => setTenantFields([...new Map((data.forms || []).flatMap((form) => form.fields).filter((field) => field.key.startsWith("cf_") && field.active !== false).map((field) => [field.key, field])).values()])).catch(() => {}); }, []);

  const audienceFilters = useMemo(() => ({ ...filters, classification: audienceType === "custom" ? "all" : audienceType }), [filters, audienceType]);
  const vars = useMemo(() => variableNumbers(selectedTemplate), [selectedTemplate]);
  const filteredTemplates = useMemo(() => templates.filter((item) => {
    const query = templateQuery.trim().toLowerCase();
    const searchableText = [item.name, item.body_text, item.footer_text, item.category, item.language]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    if (query && !searchableText.includes(query)) return false;
    if (templateCategory && item.category !== templateCategory) return false;
    if (templateLanguage && item.language !== templateLanguage) return false;
    if (imageOnly && item.header_type !== "IMAGE") return false;
    return true;
  }), [templates, templateQuery, templateCategory, templateLanguage, imageOnly]);
  const templateFiltersActive = Boolean(templateQuery.trim() || templateCategory || templateLanguage || imageOnly);
  const sample = audience.preview.find((item) => !item.reason) || audience.preview[0] || {};
  const renderedPreview = useMemo(() => vars.reduce((body, number) => {
    const config = mapping[number] || {};
    let value = config.field === "fixed" ? config.value : sample[config.field];
    if (!value && config.fallback) value = config.fallback;
    return body.replaceAll(`{{${number}}}`, value || `Missing value ${number}`);
  }, templateText(selectedTemplate, "BODY")), [selectedTemplate, vars, mapping, sample]);

  const loadCampaigns = () => api.get("/campaigns").then(({ data }) => setCampaigns(data));
  const loadAudience = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/campaigns/audience", { params: audienceFilters });
      setAudience(data);
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Could not calculate the audience" });
    } finally { setLoading(false); }
  };
  const loadTemplates = async () => {
    setTemplatesLoading(true);
    try {
      const { data } = await api.get("/campaigns/templates");
      setTemplates(data.items || []);
      setConfiguration(data.configuration);
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Could not load approved templates" });
    } finally { setTemplatesLoading(false); }
  };
  useEffect(() => { loadCampaigns().catch(() => setToast({ type: "error", message: "Could not load campaigns" })); loadTemplates(); if (can(user, "leads", "assign")) api.get("/leads/assignees").then(({ data }) => setAssignees(data)).catch(() => {}); }, []);
  useEffect(() => { const timer = setTimeout(loadAudience, 250); return () => clearTimeout(timer); }, [audienceFilters]);

  const selectTemplate = (template) => {
    setSelectedTemplate(template);
    const defaults = {};
    variableNumbers(template).forEach((number, index) => { defaults[number] = { field: index === 0 ? "name" : index === 1 ? "service" : "assigned_name", fallback: "" }; });
    setMapping(defaults);
    setImageFile(null);
  };
  const refreshTemplates = async () => {
    setTemplatesLoading(true);
    try {
      await api.post("/campaigns/templates/refresh");
      await loadTemplates();
      setToast({ type: "success", message: "Approved Meta templates synchronized" });
    } catch (error) { setToast({ type: "error", message: error.response?.data?.message || "Template synchronization failed" }); setTemplatesLoading(false); }
  };
  const exportAudience = async () => {
    try {
      const { data } = await api.get("/campaigns/audience/export", { params: audienceFilters, responseType: "blob" });
      downloadBlob(data, "whatsapp-audience.csv");
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Audience export failed." });
    }
  };
  const payload = (campaignName = name) => ({
    name: campaignName, audience_type: audienceType, audience: audienceCards.find(([key]) => key === audienceType)?.[1], audience_filter: audienceFilters,
    template_name: selectedTemplate?.name, template_language: selectedTemplate?.language, template_category: selectedTemplate?.category,
    template_snapshot: selectedTemplate ? { ...selectedTemplate, components: selectedTemplate.components || [] } : null,
    header_type: selectedTemplate?.header_type, message_body: templateText(selectedTemplate, "BODY"), variable_mapping: { body: mapping },
  });
  const saveDraft = async ({ generateName = false } = {}) => {
    if (!selectedTemplate) throw new Error("Select an approved template first");
    const campaignName = name.trim() || (generateName ? `${sentenceCase(selectedTemplate.name)} campaign` : "");
    if (!campaignName) throw new Error("Enter a campaign name before saving or launching");
    if (!name.trim()) setName(campaignName);
    const response = campaignId ? await api.put(`/campaigns/${campaignId}`, payload(campaignName)) : await api.post("/campaigns", payload(campaignName));
    let id = response.data.id;
    setCampaignId(id);
    if (selectedTemplate.header_type === "IMAGE" && imageFile && !response.data.media_id) {
      const body = new FormData(); body.append("file", imageFile);
      await api.post(`/campaigns/${id}/media`, body);
    }
    await loadCampaigns();
    return id;
  };
  const saveOnly = async () => {
    setLoading(true);
    try { await saveDraft(); setToast({ type: "success", message: "Campaign saved as draft" }); }
    catch (error) { setToast({ type: "error", message: error.response?.data?.message || error.message || "Could not save campaign" }); }
    finally { setLoading(false); }
  };
  const sendTest = async () => {
    setLoading(true);
    try {
      const id = await saveDraft({ generateName: true });
      const bodyParams = vars.map((number) => {
        const config = mapping[number] || {};
        return config.field === "fixed" ? config.value : sample[config.field] || config.fallback || "Test";
      });
      await api.post(`/campaigns/${id}/test`, { phone: testPhone, body_params: bodyParams });
      setToast({ type: "success", message: "Test template message accepted by Meta" });
    } catch (error) {
      const providerError = error.response?.data?.recipient?.error_message;
      setToast({ type: "error", message: error.response?.data?.message || providerError || error.message || "Test send failed" });
    }
    finally { setLoading(false); }
  };
  const launch = async (scheduled = false) => {
    setLoading(true);
    try {
      const id = await saveDraft();
      if (scheduled) await api.post(`/campaigns/${id}/schedule`, { scheduled_at: scheduleAt, confirmed });
      else await api.post(`/campaigns/${id}/launch`, { confirmed });
      setToast({ type: "success", message: scheduled ? "Campaign scheduled" : "Campaign queued for the WhatsApp worker" });
      resetWizard(); await loadCampaigns();
    } catch (error) { setToast({ type: "error", message: error.response?.data?.message || error.message || "Could not launch campaign" }); }
    finally { setLoading(false); }
  };
  const resetWizard = () => { setStep(1); setCampaignId(null); setName(""); setSelectedTemplate(null); setConfirmed(false); setScheduleAt(""); setImageFile(null); };
  const control = async (campaign, action) => {
    try { await api.post(`/campaigns/${campaign.id}/${action}`); await loadCampaigns(); setToast({ type: "success", message: `Campaign ${action}d` }); }
    catch (error) { setToast({ type: "error", message: error.response?.data?.message || `Could not ${action} campaign` }); }
  };
  const loadRecipients = async (campaign = selectedCampaign) => {
    if (!campaign) return;
    try {
      setReportLoading(true);
      const { data } = await api.get(`/campaigns/${campaign.id}/recipients`, { params: { per_page: 200, search: recipientSearch, status: recipientStatus, group: recipientGroup } });
      setRecipients(data.items || []);
      setRecipientTotal(data.total || 0);
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Could not load the recipient delivery report" });
    } finally { setReportLoading(false); }
  };
  const inspectCampaign = async (campaign, reportFilters = { search: "", status: "", group: "all" }) => {
    const opening = selectedCampaign?.id !== campaign.id;
    setSelectedCampaign(campaign);
    setRecipientSearch(reportFilters.search); setRecipientStatus(reportFilters.status); setRecipientGroup(reportFilters.group || "all");
    if (opening) setAnalytics(emptyAnalytics);
    setReportLoading(true);
    if (opening) setTimeout(() => detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    try {
      const [analyticsResponse, recipientsResponse] = await Promise.all([
        api.get(`/campaigns/${campaign.id}/analytics`),
        api.get(`/campaigns/${campaign.id}/recipients`, { params: { per_page: 200, ...reportFilters } }),
      ]);
      const current = analyticsResponse.data.campaign;
      setAnalytics(analyticsResponse.data);
      setSelectedCampaign(current);
      setCampaigns((items) => items.map((item) => item.id === current.id ? current : item));
      setRecipients(recipientsResponse.data.items || []);
      setRecipientTotal(recipientsResponse.data.total || 0);
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Could not load the campaign delivery report" });
    } finally { setReportLoading(false); }
  };
  const showGroup = (group) => inspectCampaign(selectedCampaign, { search: "", status: "", group });
  const downloadGroup = async (group) => {
    if (!selectedCampaign) return;
    const meta = recipientGroups.find((item) => item.key === group) || recipientGroups[0];
    setDownloading(group);
    try {
      const { data } = await api.get(`/campaigns/${selectedCampaign.id}/export`, { params: group === "all" ? {} : { group }, responseType: "blob" });
      downloadBlob(data, `${selectedCampaign.name}-${meta.file}.csv`);
    } catch (error) {
      setToast({ type: "error", message: await blobErrorMessage(error, "Download failed") });
    } finally { setDownloading(""); }
  };

  const campaignColumns = [
    { label: "Campaign", key: "name", render: (row) => <button className="campaign-link" onClick={() => inspectCampaign(row)}>{row.name}</button> },
    { label: "Template", key: "template_name" }, { label: "Audience", key: "total_count" }, { label: "Sent", key: "sent_count" },
    { label: "Delivered", key: "delivered_count" }, { label: "Read", key: "read_count" }, { label: "Replied", key: "replied_count" },
    { label: "Status", key: "status", render: (row) => <Badge tone={row.status === "completed" ? "teal" : row.status === "failed" ? "red" : "purple"}>{sentenceCase(row.status)}</Badge> },
    { label: "Failed", key: "failed_count" },
    { label: "Controls", key: "controls", render: (row) => <div className="row-actions"><button onClick={() => inspectCampaign(row)}><IconChartBar size={15} />Analytics</button>{["queued", "sending", "scheduled"].includes(row.status) && can(user, "campaigns", "pause") && <button onClick={() => control(row, "pause")}><IconPlayerPause size={15} />Pause</button>}{row.status === "paused" && can(user, "campaigns", "pause") && <button onClick={() => control(row, "resume")}><IconPlayerPlay size={15} />Resume</button>}{!["completed", "cancelled", "sent"].includes(row.status) && can(user, "campaigns", "cancel") && <button onClick={() => control(row, "cancel")}>Cancel</button>}</div> },
  ];
  const recipientColumns = [
    { label: "Lead", key: "recipient_name", render: (row) => <div><strong>{row.recipient_name}</strong><small>{row.recipient_phone}</small></div> },
    { label: "Message sent", key: "rendered_message", render: (row) => <p className="campaign-message-report">{row.rendered_message || "No message was sent"}</p> },
    { label: "Delivery report", key: "status", render: (row) => <div className="campaign-delivery-report"><Badge tone={deliveryTone(row.status)}>{deliveryLabel(row.status)}</Badge><small><b>Sent:</b> {reportTime(row.sent_at)}</small><small><b>Delivered:</b> {reportTime(row.delivered_at)}</small><small><b>Read:</b> {reportTime(row.read_at)}</small>{row.provider_message_id && <small className="campaign-provider-id" title={row.provider_message_id}>Meta ID: {row.provider_message_id}</small>}</div> },
    { label: "Reason / error", key: "skip_reason", render: (row) => <div className={row.error_message ? "campaign-recipient-error" : ""}>{row.error_code && <strong>{reasonLabel(row.error_code)}</strong>}<span>{reasonLabel(row.skip_reason || row.error_message || "-")}</span></div> },
    { label: "Reply", key: "last_reply_text", render: (row) => <div><span>{row.last_reply_text || "No reply"}</span><small>{row.last_reply_at ? reportTime(row.last_reply_at) : ""}</small></div> },
  ];

  const totals = campaigns.reduce((sum, campaign) => ({ sent: sum.sent + (campaign.sent_count || 0), delivered: sum.delivered + (campaign.delivered_count || 0), read: sum.read + (campaign.read_count || 0), failed: sum.failed + (campaign.failed_count || 0) }), { sent: 0, delivered: 0, read: 0, failed: 0 });
  const groupCounts = analytics.groups || {};
  const activeGroup = recipientGroups.find((item) => item.key === recipientGroup) || recipientGroups[0];
  const funnel = [["Audience", groupCounts.all], ["Sent", groupCounts.sent], ["Delivered", groupCounts.delivered], ["Read", groupCounts.read], ["Replied", groupCounts.replied]];
  return <div className="page campaigns-page campaign-workspace">
    <section className="campaign-hero"><div><span>WHATSAPP CAMPAIGN OPERATIONS</span><div className="campaign-hero-title"><h2>Consent-safe outreach with real delivery tracking</h2><HoverExplanation label="About campaign delivery">Choose eligible leads, use an approved Meta template, review every detail, and track sent, delivered and read events.</HoverExplanation><Link className="campaign-help-link" to="/help-center#lead-campaigns" aria-label="Open the Campaign Guide in Help Center" title="Open Campaign Guide"><IconHelpCircle size={20} /></Link></div></div><div className={`campaign-live ${configuration?.configured ? "connected" : "setup-needed"}`}><IconBrandWhatsapp size={25} /><div><strong>{configuration?.configured ? "WhatsApp connected" : "WhatsApp setup required"}</strong><small>{configuration?.configured ? "Your workspace is ready to send approved campaigns." : "Connect Meta credentials before launching a campaign."}</small></div>{can(user, "settings", "view") ? <Link className="btn primary" to="/settings?tab=integrations#whatsapp-integration">{configuration?.configured ? "Manage WhatsApp" : "Configure WhatsApp"}</Link> : !configuration?.configured && <small>Ask your administrator to configure WhatsApp.</small>}</div></section>
    <div className="campaign-kpis">{[["Campaigns", campaigns.length, "Created in this workspace"], ["Sent", totals.sent, "Accepted by WhatsApp"], ["Delivered", totals.delivered, `${percent(totals.delivered, totals.sent)}% of sent`], ["Read", totals.read, `${percent(totals.read, totals.sent)}% of sent`], ["Failed", totals.failed, "Rejected by WhatsApp"]].map(([label, value, note]) => <Card key={label} className={`kpi-${label.toLowerCase()}`}><span>{label}</span><strong>{value}</strong><small>{note}</small></Card>)}</div>

    {can(user, "campaigns", "create") && step === 1 && audienceType === "custom" && tenantFields.some((field) => field.show_filter) && <Card><h3>Tenant-defined audience filters</h3><div className="form-grid"><CustomFilters fields={tenantFields} values={filters} onChange={(key, value) => setFilters((old) => ({ ...old, [key]: value }))} /></div></Card>}
    {can(user, "campaigns", "create") && step === 3 && vars.length > 0 && <Card><h3>Template values</h3><div className="form-grid">{vars.map((number) => <label className="field" key={number}><span>Template value {number}</span><select value={mapping[number]?.field || "name"} onChange={(event) => setMapping((old) => ({ ...old, [number]: { ...old[number], field: event.target.value } }))}>{["name", "phone", "email", "service", "company", "assigned_name"].map((key) => <option key={key} value={key}>{sentenceCase(key)}</option>)}{tenantFields.map((field) => <option value={field.key} key={field.key}>{field.label}</option>)}</select></label>)}</div></Card>}
    {can(user, "campaigns", "create") && <Card className="campaign-wizard">
      <nav className="wizard-steps" aria-label="Campaign creation steps">{[[1, "Select audience"], [2, "Approved template"], [3, "Prepare message"], [4, "Review & launch"]].map(([number, label]) => <button key={number} className={step === number ? "active" : step > number ? "done" : ""} onClick={() => number < step && setStep(number)}><i>{step > number ? <IconCheck size={15} /> : number}</i><span>{label}</span></button>)}</nav>
      {step === 1 && <section className="wizard-panel"><header><div><span>STEP 1</span><h3>Select a compliant audience</h3></div>{can(user, "campaigns", "export") && <Button className="ghost" onClick={exportAudience}><IconDownload size={17} />Download audience</Button>}</header>
        <div className="audience-cards">{audienceCards.map(([key, label, description]) => <button className={audienceType === key ? "active" : ""} onClick={() => setAudienceType(key)} key={key}><i>{key === "hot" ? "🔥" : key === "warm" ? "☀️" : key === "cold" ? "❄️" : key === "custom" ? "⚙️" : "👥"}</i><strong>{label}</strong><span>{description}</span></button>)}</div>
        <div className="campaign-filter-grid"><label><span>Search</span><div className="campaign-search"><IconSearch size={16} /><input value={filters.search} onChange={(event) => setFilters({ ...filters, search: event.target.value })} placeholder="Name, phone, email" /></div></label><label><span>Status</span><select value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}><option value="">All statuses</option>{["new", "contacted", "qualified", "won", "lost"].map((value) => <option key={value}>{value}</option>)}</select></label><label><span>Source</span><select value={filters.source} onChange={(event) => setFilters({ ...filters, source: event.target.value })}><option value="">All sources</option>{["website", "chatbot", "whatsapp", "email", "inperson"].map((value) => <option key={value}>{value}</option>)}</select></label><label><span>Service</span><input value={filters.service} onChange={(event) => setFilters({ ...filters, service: event.target.value })} placeholder="Any service" /></label><label><span>Destination</span><input value={filters.destination} onChange={(event) => setFilters({ ...filters, destination: event.target.value })} placeholder="Any destination" /></label><label><span>City</span><input value={filters.city} onChange={(event) => setFilters({ ...filters, city: event.target.value })} placeholder="Any city" /></label><label><span>Assigned staff</span><select value={filters.assigned_to} onChange={(event) => setFilters({ ...filters, assigned_to: event.target.value })}><option value="">All permitted staff</option>{assignees.map((staff) => <option value={staff.id} key={staff.id}>{staff.name}</option>)}</select></label><label><span>Branch</span><input value={filters.branch} onChange={(event) => setFilters({ ...filters, branch: event.target.value })} placeholder="Any branch" /></label><label><span>Created from</span><input type="date" value={filters.created_from} onChange={(event) => setFilters({ ...filters, created_from: event.target.value })} /></label><label><span>Created to</span><input type="date" value={filters.created_to} onChange={(event) => setFilters({ ...filters, created_to: event.target.value })} /></label><label><span>Consent</span><select value={filters.marketing_consent} onChange={(event) => setFilters({ ...filters, marketing_consent: event.target.value })}><option value="">Any</option><option value="granted">Granted</option><option value="pending">Pending</option></select></label></div>
        <div className="audience-summary"><div><strong>{loading ? "…" : audience.total_count}</strong><span>Selected</span></div><div className="eligible"><strong>{loading ? "…" : audience.eligible_count}</strong><span>Eligible WhatsApp</span></div><div className="excluded"><strong>{loading ? "…" : audience.excluded_count}</strong><span>Excluded</span></div>{Object.entries(audience.exclusion_reasons || {}).map(([reason, count]) => <small key={reason}>{reasonLabel(reason)}: <b>{count}</b></small>)}</div>
        <div className="campaign-preview-table"><DataTable columns={[{ label: "Lead", key: "name" }, { label: "Phone", key: "phone" }, { label: "Class", key: "classification", render: (row) => <Badge>{row.classification}</Badge> }, { label: "Service", key: "service" }, { label: "Staff", key: "assigned_name" }, { label: "Eligibility", key: "reason", render: (row) => row.reason ? <span className="campaign-excluded">{reasonLabel(row.reason)}</span> : <span className="campaign-eligible">Eligible</span> }]} data={audience.preview || []} empty={loading ? "Calculating audience…" : "No leads match this audience."} /></div>
        <footer><span>{audience.eligible_count} contacts can continue to template selection.</span><Button disabled={!audience.eligible_count} onClick={() => setStep(2)}>Continue <IconArrowRight size={17} /></Button></footer>
      </section>}

      {step === 2 && <section className="wizard-panel"><header><div><span>STEP 2</span><h3>Choose an approved Meta template</h3></div><div className="campaign-template-actions">{can(user, "campaigns", "manage_templates") && <Button className="ghost" onClick={() => setShowTemplateCreator((value) => !value)}><IconTemplate size={17} />{showTemplateCreator ? "Back to approved" : "Create new template"}</Button>}{can(user, "campaigns", "manage_templates") && <Button className="ghost" onClick={refreshTemplates} disabled={templatesLoading}><IconRefresh size={17} />{templatesLoading ? "Refreshing…" : "Refresh templates"}</Button>}</div></header>
        {showTemplateCreator && <div className="campaign-template-creator"><WhatsAppTemplateManager compact onSubmitted={() => { loadTemplates(); setShowTemplateCreator(false); setToast({ type: "success", message: "Template submitted. It will become selectable after Meta approves it." }); }} /></div>}
        {!showTemplateCreator && <>
        {!configuration?.configured && <div className="campaign-warning"><IconAlertTriangle size={18} />Configure the WhatsApp token and Phone Number ID in Settings or environment variables.</div>}
        <div className="template-workspace template-selection-only"><div className="template-library"><div className="template-filters"><input value={templateQuery} onChange={(event) => setTemplateQuery(event.target.value)} placeholder="Search name or message" /><select value={templateCategory} onChange={(event) => setTemplateCategory(event.target.value)}><option value="">All categories</option><option>MARKETING</option><option>UTILITY</option><option>AUTHENTICATION</option></select><select value={templateLanguage} onChange={(event) => setTemplateLanguage(event.target.value)}><option value="">All languages</option>{[...new Set(templates.map((item) => item.language))].map((value) => <option key={value}>{value}</option>)}</select><label><input type="checkbox" checked={imageOnly} onChange={(event) => setImageOnly(event.target.checked)} />Image only</label><div className="template-filter-summary"><span>{templatesLoading ? "Loading templates…" : `${filteredTemplates.length} of ${templates.length} approved templates`}</span>{templateFiltersActive && <button type="button" onClick={() => { setTemplateQuery(""); setTemplateCategory(""); setTemplateLanguage(""); setImageOnly(false); }}>Clear filters</button>}</div></div><div className="template-list">{templatesLoading ? <div className="campaign-empty">Loading approved templates…</div> : filteredTemplates.map((template) => <button className={selectedTemplate?.id === template.id ? "active" : ""} onClick={() => selectTemplate(template)} key={template.id}><div><IconTemplate size={18} /><strong>{template.name}</strong><Badge tone="teal">Approved</Badge></div><span>{template.category} · {template.language} · {template.header_type || "TEXT"}</span><p>{template.body_text || "No body preview"}</p></button>)}{!templatesLoading && !filteredTemplates.length && <div className="campaign-empty"><div><strong>No templates match the current filters.</strong><span>{templates.length ? "Clear the filters to view all approved Meta templates." : "Use Refresh templates after Meta approves a template."}</span>{templateFiltersActive && <Button className="ghost" onClick={() => { setTemplateQuery(""); setTemplateCategory(""); setTemplateLanguage(""); setImageOnly(false); }}>Clear filters</Button>}</div></div>}</div></div></div>
        <footer><Button className="ghost" onClick={() => setStep(1)}><IconArrowLeft size={17} />Back</Button><Button disabled={!selectedTemplate} onClick={() => setStep(3)}>Continue <IconArrowRight size={17} /></Button></footer></>}
      </section>}

      {step === 3 && <section className="wizard-panel prepare-message"><header><div><span>STEP 3</span><h3>Prepare your WhatsApp message</h3></div><Badge tone="teal">{selectedTemplate?.name}</Badge></header>
        <p className="prepare-message-intro">Preview the approved message and add its header image. Contact details are filled automatically from each CRM lead.</p>
        <div className="campaign-whatsapp-preview prepare-preview"><div className="campaign-preview-column"><div className="phone-frame"><header><IconBrandWhatsapp size={20} /><div><strong>DigiDARA Technologies</strong><span>WhatsApp Business</span></div></header><main><div className="wa-bubble">{selectedTemplate?.header_type === "IMAGE" && <div className="wa-image">{imageFile ? <img src={URL.createObjectURL(imageFile)} alt="Campaign header preview" /> : <span>Choose a header image below</span>}</div>}<p>{renderedPreview}</p>{templateText(selectedTemplate, "FOOTER") && <small>{templateText(selectedTemplate, "FOOTER")}</small>}{(selectedTemplate?.buttons || []).map((button, index) => <button key={index}>{button.text}</button>)}</div></main></div>{selectedTemplate?.header_type === "IMAGE" ? <label className="campaign-image-picker"><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setImageFile(event.target.files?.[0] || null)} /><IconPhotoPlus size={21} /><span><strong>WhatsApp header image</strong><small>{imageFile?.name || "JPG, PNG or WEBP up to 5 MB"}</small></span><b>{imageFile ? "Change" : "Choose image"}</b></label> : <div className="campaign-no-media"><IconCheck size={19} /><span><strong>No image required</strong><small>This approved template is ready to review.</small></span></div>}</div></div>
        <footer><Button className="ghost" onClick={() => setStep(2)}><IconArrowLeft size={17} />Back</Button><Button disabled={selectedTemplate?.header_type === "IMAGE" && !imageFile} onClick={() => setStep(4)}>Review campaign <IconArrowRight size={17} /></Button></footer>
      </section>}

      {step === 4 && <section className="wizard-panel review-launch"><header><div><span>STEP 4</span><h3>Review and launch</h3></div><Badge tone="teal">Approved template</Badge></header><div className="review-grid"><Card><label><span>Campaign name</span><input value={name} onChange={(event) => setName(event.target.value)} placeholder="September course follow-up" /></label><dl><div><dt>Audience</dt><dd>{audienceCards.find(([key]) => key === audienceType)?.[1]}</dd></div><div><dt>Selected</dt><dd>{audience.total_count}</dd></div><div><dt>Eligible</dt><dd>{audience.eligible_count}</dd></div><div><dt>Skipped</dt><dd>{audience.excluded_count}</dd></div><div><dt>Template</dt><dd>{selectedTemplate?.name}</dd></div><div><dt>Language</dt><dd>{selectedTemplate?.language}</dd></div><div><dt>Category</dt><dd>{selectedTemplate?.category}</dd></div><div><dt>Header</dt><dd>{selectedTemplate?.header_type}</dd></div></dl></Card><Card className="final-preview"><span>FINAL WHATSAPP PREVIEW</span>{selectedTemplate?.header_type === "IMAGE" && <div className="review-image">{imageFile ? imageFile.name : "Image is required"}</div>}<p>{renderedPreview}</p><small>{templateText(selectedTemplate, "FOOTER")}</small></Card></div><div className="test-send-row"><label><span>Test recipient</span><PhoneInput value={testPhone} onChange={setTestPhone} placeholder="98765 43210" /></label><Button className="ghost" onClick={sendTest} disabled={loading || !testPhone}>Send test message</Button><small>Send one approved-template test before enabling the production worker.</small></div><label className="launch-confirm"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span>I confirm that these contacts are eligible for promotional WhatsApp communication and that the selected Meta template is approved.</span></label><div className="schedule-row"><label><span>Optional schedule</span><input type="datetime-local" value={scheduleAt} onChange={(event) => setScheduleAt(event.target.value)} /></label><div><Button className="ghost" onClick={() => setStep(3)}><IconArrowLeft size={17} />Back</Button><Button className="ghost" onClick={saveOnly} disabled={loading}>Save Draft</Button>{can(user, "campaigns", "schedule") && <Button onClick={() => launch(true)} disabled={loading || !confirmed || !scheduleAt}>Schedule campaign</Button>}{can(user, "campaigns", "send") && <Button onClick={() => launch(false)} disabled={loading || !confirmed}><IconSend size={17} />Launch campaign</Button>}</div></div></section>}
    </Card>}

    <Card className="campaign-history"><header><div><span>CAMPAIGN ANALYTICS</span><h3>Real recipient delivery results</h3></div><Button className="ghost" onClick={loadCampaigns}><IconRefresh size={17} />Refresh</Button></header><DataTable columns={campaignColumns} data={campaigns} empty="No campaigns created yet." /></Card>
    {selectedCampaign && <div ref={detailRef} className="campaign-analytics-anchor"><Card className="campaign-detail campaign-analytics">
      <header><div><span>CAMPAIGN ANALYTICS</span><h3>{selectedCampaign.name}</h3><small>{selectedCampaign.template_name} · <Badge tone={selectedCampaign.status === "completed" ? "teal" : selectedCampaign.status === "failed" ? "red" : "purple"}>{sentenceCase(selectedCampaign.status)}</Badge>{selectedCampaign.started_at && <> · Launched {reportTime(selectedCampaign.started_at)}</>}</small></div><div><Button className="ghost" onClick={() => inspectCampaign(selectedCampaign, { search: recipientSearch, status: recipientStatus, group: recipientGroup })} disabled={reportLoading}><IconRefresh size={17} />{reportLoading ? "Refreshing…" : "Refresh"}</Button>{can(user, "campaigns", "export") && <Button className="ghost" onClick={() => downloadGroup("all")} disabled={downloading === "all"}><IconDownload size={17} />{downloading === "all" ? "Preparing…" : "Download all (CSV)"}</Button>}<button className="campaign-close" onClick={() => setSelectedCampaign(null)}>Close</button></div></header>

      <div className="analytics-tiles">{recipientGroups.map(({ key, label, hint, tone, icon: Icon }) => {
        const value = groupCounts[key] || 0;
        const base = ["delivered", "read", "replied", "not_delivered"].includes(key) ? groupCounts.sent : groupCounts.all;
        return <div key={key} className={`analytics-tile tone-${tone} ${recipientGroup === key ? "active" : ""}`}>
          <button type="button" className="analytics-tile-main" onClick={() => showGroup(key)} title={`Show ${label.toLowerCase()} recipients`}>
            <span className="analytics-tile-head"><Icon size={17} />{label}</span>
            <strong>{reportLoading && analytics === emptyAnalytics ? "…" : value}</strong>
            <small>{key === "all" ? hint : `${percent(value, base)}% · ${hint}`}</small>
          </button>
          {can(user, "campaigns", "export") && <button type="button" className="analytics-tile-download" onClick={() => downloadGroup(key)} disabled={!value || downloading === key} title={`Download ${label.toLowerCase()} list (CSV)`} aria-label={`Download ${label} CSV`}><IconDownload size={15} />{downloading === key ? "…" : "CSV"}</button>}
        </div>;
      })}</div>

      <div className="analytics-insights">
        <section className="analytics-funnel"><h4>Delivery funnel</h4>{funnel.map(([label, value]) => <div className="funnel-row" key={label}><span>{label}</span><div className="funnel-track"><i style={{ width: `${percent(value || 0, groupCounts.all)}%` }} /></div><b>{value || 0}</b><small>{percent(value || 0, groupCounts.all)}%</small></div>)}
          <div className="analytics-rates"><div><strong>{analytics.rates?.reach_rate || 0}%</strong><span>Reach (sent ÷ audience)</span></div><div><strong>{analytics.rates?.delivery_rate || 0}%</strong><span>Delivery rate</span></div><div><strong>{analytics.rates?.read_rate || 0}%</strong><span>Read rate</span></div><div><strong>{analytics.rates?.reply_rate || 0}%</strong><span>Reply rate</span></div></div>
        </section>
        <section className="analytics-reasons"><h4>Why people did not get it</h4>
          <div><h5>Not sent</h5>{analytics.not_sent_reasons?.length ? <ul>{analytics.not_sent_reasons.map((item) => <li key={item.reason}><span>{reasonLabel(item.reason)}</span><b>{item.count}</b></li>)}</ul> : <p>Everyone eligible was sent the message.</p>}</div>
          <div><h5>Failed</h5>{analytics.failure_reasons?.length ? <ul>{analytics.failure_reasons.map((item) => <li key={item.reason}><span>{item.reason}</span><b>{item.count}</b></li>)}</ul> : <p>No failures reported by WhatsApp.</p>}</div>
          {groupCounts.sent > 0 && !groupCounts.delivered && <div className="campaign-warning"><IconAlertTriangle size={18} />Messages were sent but no delivery confirmations have arrived. Check that the Meta webhook is subscribed to message status updates.</div>}
        </section>
      </div>

      <div className="analytics-recipients-head"><div><h4>{activeGroup.key === "all" ? "All recipients" : `${activeGroup.label} recipients`}</h4><small>Showing <b>{recipients.length}</b> of <b>{recipientTotal}</b>{recipientTotal > recipients.length ? " · download the CSV for the full list" : ""}</small></div>
        <div className="recipient-filters"><input value={recipientSearch} onChange={(event) => setRecipientSearch(event.target.value)} onKeyDown={(event) => event.key === "Enter" && loadRecipients()} placeholder="Search name or phone" /><Button className="ghost" onClick={() => loadRecipients()} disabled={reportLoading}><IconSearch size={16} />Search</Button>{can(user, "campaigns", "export") && <Button className="ghost" onClick={() => downloadGroup(recipientGroup)} disabled={!recipientTotal || downloading === recipientGroup}><IconDownload size={16} />{`Download ${activeGroup.key === "all" ? "all" : activeGroup.label.toLowerCase()} CSV`}</Button>}</div></div>
      <DataTable columns={recipientColumns} data={recipients} loading={reportLoading && !recipients.length} empty={activeGroup.key === "all" ? "No recipients yet." : `No ${activeGroup.label.toLowerCase()} recipients.`} />
    </Card></div>}
    <Toast toast={toast} />
  </div>;
}
