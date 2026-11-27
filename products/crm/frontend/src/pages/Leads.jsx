import { Fragment, useEffect, useId, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { IconBrandWhatsapp, IconBriefcase, IconColumns3, IconDownload, IconEdit, IconEye, IconFileImport, IconFilter, IconLayoutList, IconMail, IconPhoneCall, IconPlus, IconSchool, IconSearch, IconSend, IconTrash, IconUserCheck, IconX } from "@tabler/icons-react";
import api from "../api/client";
import { pollAutomationSync } from "../utils/automationSync.js";
import Badge from "../components/UI/Badge.jsx";
import Button from "../components/UI/Button.jsx";
import Card from "../components/UI/Card.jsx";
import Drawer from "../components/UI/Drawer.jsx";
import { useLeadCall, LeadCallPanel, LeadCallCard } from "../components/shared/LeadCall.jsx";
import Toast from "../components/UI/Toast.jsx";
import Modal from "../components/UI/Modal.jsx";
import HoverExplanation from "../components/UI/HoverExplanation.jsx";
import DataTable from "../components/shared/DataTable.jsx";
import PhoneInput from "../components/shared/PhoneInput.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { can } from "../permissions.js";
import { lostReasonOptions } from "../constants/leadOptions.js";
import { sentenceCase } from "../utils/text.js";
import { activeSources, fallbackLeadCustomization, fieldValue, labelMap } from "../utils/leadCustomization.js";
import CustomFields, { CustomField } from "../components/shared/CustomFields.jsx";
import CustomFilters from "../components/shared/CustomFilters.jsx";
import { defaultValues, fieldApplies, fieldDisplay, applicableValues } from "../utils/customFields.js";
import { planAllowsFeature } from "../planAccess.js";

const KANBAN_INITIAL_RECORDS = 10;
const statusLabelsDefault = {
  new: "New",
  contacted: "Contacted",
  qualified: "Qualified",
  won: "Won",
  lost: "Lost",
  closed: "Closed",
  converted: "Converted",
  not_interested: "Not Interested",
};
const categories = [
  { value: "course", label: "Course Lead" },
  { value: "internship", label: "Internship Lead" },
  { value: "business", label: "Client Project Lead" },
];
const durations = ["2 weeks", "4 weeks"];
const emptyLead = {
  lead_form_key: "course_enquiry",
  lead_category: "course",
  name: "",
  phone: "",
  email: "",
  qualification: "",
  program_duration: "",
  course_name: "",
  internship_name: "",
  business_name: "",
  business_requirement: "",
  deal_value: 0,
  probability: 10,
  expected_close_date: "",
  lost_reason: "",
  lost_reason_detail: "",
  status: "new",
  source: "website",
  assigned_to: "",
  notes: "",
  city: "",
  company: "",
  lead_type: "Unclassified",
  industry: "",
  contact_role: "",
  specific_requirement: "",
  quantity_seats: "",
  budget_range: "",
  preferred_contact_method: "",
  preferred_contact_time: "",
  next_follow_up_date: "",
  campaign_referral_detail: "",
  marketing_opt_in: true,
  whatsapp_opt_in: true,
  opted_out: false,
  destination: "",
  travel_date: "",
};
const emptyAdvanced = {
  assigned_to: "",
  lost_reason: "",
  city: "",
  service: "",
  tag: "",
  min_value: "",
  max_value: "",
};
const removedAdvancedFilterKeys = ["expected_from", "expected_to"];
const emptySmartFilters = {
  search: "",
  source: "",
  status: "",
  created_from: "",
  created_to: "",
};
const smartFilterParamKeys = ["search", "source", "source_system", "status", "stage", "created_from", "created_to"];
const smartFilterFields = [
  { key: "search", label: "Search leads" },
  { key: "source", label: "Source" },
  { key: "status", label: "Status" },
  { key: "created_from", label: "From date" },
  { key: "created_to", label: "To date" },
];
const smartFilterFieldKeys = new Set(smartFilterFields.map((field) => field.key));
const advancedFilterKeys = Object.keys(emptyAdvanced);
const leadFilterParamKeys = new Set([...smartFilterParamKeys, ...advancedFilterKeys, ...removedAdvancedFilterKeys, "segment", "lead_category"]);
const isBlankLeadValue = (value) => value === null || value === undefined || String(value).trim() === "";
function formatLeadCreatedAt(value) {
  if (!value) return "Not available";
  // Backend timestamps are stored in UTC but serialized without a timezone.
  const timestamp = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`;
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return "Not available";
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }).format(date);
}

export function telyCallUrl(lead, staffEmail) {
  const values = [
    ["to", lead?.phone],
    ["lead", lead?.id],
    ["name", lead?.name],
    ["staff", staffEmail],
  ].filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== "");
  const query = values
    .map(([key, value]) => `${key}=${encodeURIComponent(String(value).trim())}`)
    .join("&");
  return `https://tely.bizdara.com/dial?${query}`;
}

export function canUseTely(user) {
  return user?.tenant?.products?.tely === true;
}

export default function Leads() {
  const { user, subscription } = useAuth();
  const hasAIScoring = planAllowsFeature(subscription, "ai.lead_scoring");
  const hasAIFollowups = planAllowsFeature(subscription, "ai.followups");
  const hasVoiceAI = planAllowsFeature(subscription, "integrations.voice_ai");
  const [searchParams, setSearchParams] = useSearchParams();
  const [leads, setLeads] = useState([]);
  const [overview, setOverview] = useState({ total: 0, forms: {}, statuses: {} });
  const [resultTotal, setResultTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState([]);
  const [syncingSources, setSyncingSources] = useState(false);
  const [syncingAutomation, setSyncingAutomation] = useState({});
  const [automationSync, setAutomationSync] = useState(null);
  const automationSummaryController = useRef(null);
  const automationSyncControllers = useRef({});
  const advancedPanelRef = useRef(null);
  useEffect(() => {
    const controllers = automationSyncControllers.current;
    return () => {
      Object.values(controllers).forEach((controller) => controller.abort());
      automationSummaryController.current?.abort();
    };
  }, []);
  const [voiceSync, setVoiceSync] = useState(null);
  const [importOpen, setImportOpen] = useState(false);
  const [importFormKey, setImportFormKey] = useState("");
  const [importFile, setImportFile] = useState(null);
  const [importBusy, setImportBusy] = useState(false);
  const [importError, setImportError] = useState("");
  const [exporting, setExporting] = useState(false);
  const [duplicates, setDuplicates] = useState([]);
  const [leadTimeline, setLeadTimeline] = useState([]);
  const [followupData, setFollowupData] = useState({ history: [] });
  const [followupDraft, setFollowupDraft] = useState("");
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [advanced, setAdvanced] = useState(emptyAdvanced);
  const [smartFilters, setSmartFilters] = useState(() => smartFiltersFromSearch(searchParams));
  const [editingSmartFilters, setEditingSmartFilters] = useState(false);
  const [hiddenSmartFilters, setHiddenSmartFilters] = useState(() => readHiddenSmartFilters(user));
  const [savedViews, setSavedViews] = useState([]);
  const [viewName, setViewName] = useState("");
  const [confirmDeleteViewId, setConfirmDeleteViewId] = useState(null);
  const [deletingViewId, setDeletingViewId] = useState(null);
  const [view, setView] = useState("table");
  const [expandedPipelineStages, setExpandedPipelineStages] = useState({});
  const [bulkLostOpen, setBulkLostOpen] = useState(false);
  const [bulkDeleteOpen, setBulkDeleteOpen] = useState(false);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [drawer, setDrawer] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [messageOpen, setMessageOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [messageLead, setMessageLead] = useState(null);
  const [messageChannel, setMessageChannel] = useState("WhatsApp");
  const [messageSubject, setMessageSubject] = useState("");
  const [messageBody, setMessageBody] = useState("");
  const [messageSending, setMessageSending] = useState(false);
  const [form, setForm] = useState(emptyLead);
  const [leadFormError, setLeadFormError] = useState("");
  const [leadSaving, setLeadSaving] = useState(false);
  const leadSavingRef = useRef(false);
  const [assignees, setAssignees] = useState([]);
  const [toast, setToast] = useState(null);
  const [leadCustomization, setLeadCustomization] = useState(fallbackLeadCustomization);
  const canCreateLead = can(user, "leads", "create");
  const canUpdateLead = can(user, "leads", "update");
  const canDeleteLead = can(user, "leads", "delete");
  const canAssignLead = can(user, "leads", "assign");
  const canBulkLead = canUpdateLead || canAssignLead || canDeleteLead;
  const categoryFilter = searchParams.get("form_key") || "all";
  const filter = statusFromSearch(searchParams);
  const perPage = view === "table" ? 20 : 200;
  const appliedAdvanced = advancedFromSearch(searchParams);
  const appliedFilterCount = advancedFilterKeys.filter((key) => appliedAdvanced[key]).length;
  const hasActiveLeadFilters = [...searchParams].some(([key, value]) => value && (leadFilterParamKeys.has(key) || key.startsWith("cf_")));
  const filterQueryKey = `${searchParams.toString()}|${view}`;
  const previousFilterQuery = useRef(filterQueryKey);
  const sources = activeSources(leadCustomization).map((item) => ({ value: item.key, label: item.label }));
  const sourceFilters = sources.map((item) => ({ ...item, label: AUTOMATION_CHANNEL_LABELS[item.value] || item.label }));
  for (const [value, label] of Object.entries(AUTOMATION_CHANNEL_LABELS)) {
    if (!sourceFilters.some((item) => item.value === value)) sourceFilters.push({ value, label });
  }
  const statuses = (leadCustomization.statuses || fallbackLeadCustomization.statuses).map((item) => item.key);
  const statusLabels = { ...statusLabelsDefault, ...labelMap(leadCustomization.statuses) };
  const configuredForms = leadCustomization.forms || fallbackLeadCustomization.forms;
  const selectedImportForm = configuredForms.find((item) => item.key === importFormKey);
  const categoryTabs = [
    { value: "all", label: "All Leads" },
    ...configuredForms.filter((form) => form.enabled || Number(overview.forms?.[form.key] || 0) > 0).map((form) => ({ value: form.key, label: form.name, kind: form.kind })),
  ];

  const downloadImportTemplate = async () => {
    try {
      const { data } = await api.get("/leads/import-template", { params: { form_key: importFormKey }, responseType: "blob" });
      const url = URL.createObjectURL(data);
      const link = document.createElement("a"); link.href = url; link.download = `${importFormKey}-lead-import-template.csv`; link.click(); URL.revokeObjectURL(url);
    } catch (error) { setToast({ type: "error", message: "Could not download the import template" }); }
  };
  const exportLeads = async () => {
    if (exporting) return;
    setExporting(true);
    try {
      const params = Object.fromEntries([...searchParams].filter(([, value]) => value !== ""));
      const response = await api.get("/leads/export", { params, responseType: "blob", timeout: 120_000 });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = `leads-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setToast({ type: "success", message: `Exported ${resultTotal} matching lead${resultTotal === 1 ? "" : "s"}` });
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Could not export the filtered leads" });
    } finally {
      setExporting(false);
    }
  };
  const openImport = () => {
    const enabledForm = configuredForms.find((item) => item.enabled);
    if (!enabledForm) {
      setToast({ type: "error", message: "Enable at least one lead form in Settings before importing." });
      return;
    }
    setImportFormKey(enabledForm.key);
    setImportFile(null);
    setImportError("");
    setImportOpen(true);
  };
  const importLeads = async (event) => {
    event.preventDefault();
    if (!importFile || importBusy) return;
    setImportBusy(true);
    setImportError("");
    const data = new FormData(); data.append("file", importFile); data.append("form_key", importFormKey);
    try {
      const response = await api.post("/leads/import", data);
      setToast({ type: "success", message: response.data.message }); setImportOpen(false); setImportFile(null); load();
    } catch (error) {
      const message = error.response?.data?.message || "The CSV could not be imported. Check that it uses the downloaded template and try again.";
      setImportError(message);
      setToast({ type: "error", message });
    }
    finally { setImportBusy(false); }
  };

  const load = (pageOverride = page) => {
    const params = Object.fromEntries(Object.entries({
      ...appliedAdvanced,
      ...Object.fromEntries([...searchParams].filter(([key]) => key.startsWith("cf_"))),
      search: searchParams.get("search") || "",
      source: searchParams.get("source") || "",
      source_system: searchParams.get("source_system") || "",
      status: searchParams.get("status") || "",
      assigned_to: searchParams.get("assigned_to") || "",
      segment: searchParams.get("segment") || "",
      stage: searchParams.get("stage") || "",
      form_key: searchParams.get("form_key") || "",
      lost_reason: searchParams.get("lost_reason") || "",
      created_from: searchParams.get("created_from") || "",
      created_to: searchParams.get("created_to") || "",
      page: pageOverride,
      per_page: perPage,
    }).filter(([, value]) => value !== "" && value !== null && value !== undefined));
    const overviewParams = { ...params };
    ["page", "per_page", "form_key", "segment", "lead_category"].forEach((key) => delete overviewParams[key]);
    return Promise.all([api.get("/leads", { params }), api.get("/leads/overview", { params: overviewParams })])
      .then(([listResponse, overviewResponse]) => {
        setLeads(listResponse.data.items);
        setResultTotal(listResponse.data.total || 0);
        setOverview(overviewResponse.data);
        setSelectedIds([]);
      })
      .catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Could not load leads" }));
  };

  useEffect(() => {
    const filtersChanged = previousFilterQuery.current !== filterQueryKey;
    previousFilterQuery.current = filterQueryKey;
    if (filtersChanged && page !== 1) {
      setPage(1);
      return;
    }
    load();
  }, [filterQueryKey, page]);

  useEffect(() => {
    setAdvanced(advancedFromSearch(searchParams));
    setSmartFilters(smartFiltersFromSearch(searchParams));
  }, [searchParams]);

  useEffect(() => {
    setHiddenSmartFilters(readHiddenSmartFilters(user));
    setEditingSmartFilters(false);
  }, [user?.id, user?.tenant?.id]);

  useEffect(() => {
    setExpandedPipelineStages({});
  }, [filterQueryKey]);

  useEffect(() => {
    if (!advancedOpen) return undefined;
    const frame = window.requestAnimationFrame(() => {
      advancedPanelRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [advancedOpen]);

  useEffect(() => {
    api.get("/settings/lead-options")
      .then(({ data }) => {
        if (data.lead_customization) setLeadCustomization(data.lead_customization);
      })
      .catch(() => {});
    api.get("/saved-views", { params: { module: "leads" } })
      .then(({ data }) => {
        setSavedViews(data);
        const def = data.find((item) => item.is_default);
        if (def?.filters && !advancedFilterKeys.some((key) => searchParams.get(key))) {
          applyAdvancedFilters(def.filters);
        }
      })
      .catch(() => setSavedViews([]));
  }, []);

  useEffect(() => {
    if (!canAssignLead) return;
    api.get("/leads/assignees")
      .then(({ data }) => setAssignees(data))
      .catch(() => setToast({ type: "error", message: "Could not load staff list" }));
  }, [canAssignLead]);

  const pipelineMetrics = useMemo(() => statuses.reduce((acc, status) => {
    const rows = leads.filter((lead) => lead.status === status);
    acc[status] = { count: rows.length };
    return acc;
  }, {}), [leads]);

  const set = (key, value) => {
    setLeadFormError("");
    setForm((old) => ({ ...old, [key]: value }));
  };
  const toggleSelected = (id) => setSelectedIds((ids) => ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id]);
  const selectedCount = selectedIds.length;
  const setAdvancedField = (key, value) => setAdvanced((old) => ({ ...old, [key]: value }));
  const setSmartFilter = (key, value) => setSmartFilters((old) => ({ ...old, [key]: value }));

  const selectCategory = (value) => {
    const next = new URLSearchParams(searchParams);
    next.delete("segment");
    next.delete("lead_category");
    next.delete("form_key");
    if (value !== "all") next.set("form_key", value);
    setSearchParams(next);
  };

  const applySmartFilters = (event) => {
    event?.preventDefault();
    if (smartFilters.created_from && smartFilters.created_to && smartFilters.created_from > smartFilters.created_to) {
      setToast({ type: "error", message: "The From date must be before the To date" });
      return;
    }
    const next = new URLSearchParams(searchParams);
    ["search", "source", "source_system", "status", "stage", "created_from", "created_to"].forEach((key) => next.delete(key));
    const search = smartFilters.search.trim();
    if (search) next.set("search", search);
    if (smartFilters.source === VOICE_AI_SOURCE) next.set("source_system", "voice_ai");
    else if (smartFilters.source === AUTOMATION_SOURCE) next.set("source_system", "chatbot");
    else if (smartFilters.source) next.set("source", smartFilters.source);
    if (smartFilters.status === "open") next.set("stage", "open");
    else if (smartFilters.status) next.set("status", smartFilters.status);
    if (smartFilters.created_from) next.set("created_from", smartFilters.created_from);
    if (smartFilters.created_to) next.set("created_to", smartFilters.created_to);
    setSearchParams(next);
  };

  const clearSmartFilters = () => {
    const next = new URLSearchParams(searchParams);
    smartFilterParamKeys.forEach((key) => next.delete(key));
    setSmartFilters(emptySmartFilters);
    setSearchParams(next);
  };

  const clearAllFilters = () => {
    const next = new URLSearchParams(searchParams);
    [...next.keys()].forEach((key) => {
      if (leadFilterParamKeys.has(key) || key.startsWith("cf_")) next.delete(key);
    });
    setSmartFilters(emptySmartFilters);
    setAdvanced(emptyAdvanced);
    setPage(1);
    setSearchParams(next);
  };

  const saveHiddenSmartFilters = (keys) => {
    setHiddenSmartFilters(keys);
    localStorage.setItem(smartFilterPreferenceKey(user), JSON.stringify(keys));
  };

  const hideSmartFilter = (key) => {
    if (!smartFilterFieldKeys.has(key)) return;
    saveHiddenSmartFilters([...new Set([...hiddenSmartFilters, key])]);
    setSmartFilters((current) => ({ ...current, [key]: "" }));
    const next = new URLSearchParams(searchParams);
    if (key === "source") {
      next.delete("source");
      next.delete("source_system");
    } else if (key === "status") {
      next.delete("status");
      next.delete("stage");
    } else {
      next.delete(key);
    }
    setSearchParams(next);
  };

  const restoreSmartFilter = (key) => saveHiddenSmartFilters(hiddenSmartFilters.filter((item) => item !== key));
  const restoreAllSmartFilters = () => saveHiddenSmartFilters([]);

  const applyAdvancedFilters = (filters = advanced) => {
    const minimum = String(filters?.min_value ?? "").trim();
    const maximum = String(filters?.max_value ?? "").trim();
    if ((minimum && !/^\d+$/.test(minimum)) || (maximum && !/^\d+$/.test(maximum))) {
      setToast({ type: "error", message: "Deal values must be whole numbers of zero or more" });
      return false;
    }
    if (minimum && maximum && Number(minimum) > Number(maximum)) {
      setToast({ type: "error", message: "The minimum deal value cannot be greater than the maximum" });
      return false;
    }
    const next = new URLSearchParams(searchParams);
    removedAdvancedFilterKeys.forEach((key) => next.delete(key));
    advancedFilterKeys.forEach((key) => {
      const value = String(filters?.[key] ?? "").trim();
      if (value) next.set(key, value);
      else next.delete(key);
    });
    setSearchParams(next);
    setAdvanced(advancedFromSearch(next));
    return true;
  };

  const clearMoreFilters = () => {
    const next = new URLSearchParams(searchParams);
    [...advancedFilterKeys, ...removedAdvancedFilterKeys].forEach((key) => next.delete(key));
    setSearchParams(next);
    setAdvanced(emptyAdvanced);
  };

  const saveView = (event) => {
    event?.preventDefault();
    const name = viewName.trim();
    if (!name) {
      setToast({ type: "error", message: "Enter a saved view name" });
      return;
    }
    if (savedViews.some((item) => item.name.trim().toLocaleLowerCase() === name.toLocaleLowerCase())) {
      setToast({ type: "error", message: "A saved view with this name already exists" });
      return;
    }
    const filters = Object.fromEntries(advancedFilterKeys
      .map((key) => [key, String(advanced[key] || "").trim()])
      .filter(([, value]) => value));
    api.post("/saved-views", { module: "leads", name, filters })
      .then(({ data }) => {
        setSavedViews((items) => [...items, data].sort((a, b) => a.name.localeCompare(b.name)));
        setViewName("");
        setToast({ type: "success", message: "Saved view created" });
      })
      .catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Could not save view" }));
  };

  const applySavedView = (item) => {
    applyAdvancedFilters(item.filters || {});
    setAdvancedOpen(true);
  };

  const activeSavedView = appliedFilterCount > 0
    ? savedViews.find((item) => advancedFilterKeys.every((key) => String(appliedAdvanced[key] || "") === String(item.filters?.[key] || "")))
    : null;
  const activeSavedViewId = activeSavedView ? String(activeSavedView.id) : "";

  const selectSavedViewQuick = (id) => {
    if (!id) {
      clearMoreFilters();
      return;
    }
    const item = savedViews.find((viewItem) => String(viewItem.id) === id);
    if (item) applyAdvancedFilters(item.filters || {});
  };

  const deleteSavedView = (item) => {
    if (deletingViewId) return;
    setDeletingViewId(item.id);
    api.delete(`/saved-views/${item.id}`)
      .then(() => {
        setSavedViews((items) => items.filter((viewItem) => viewItem.id !== item.id));
        setConfirmDeleteViewId(null);
        setToast({ type: "success", message: `Deleted saved view “${item.name}”` });
      })
      .catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Could not delete saved view" }))
      .finally(() => setDeletingViewId(null));
  };

  const openAdd = async () => {
    setLeadFormError("");
    let currentCustomization = leadCustomization;
    try {
      const { data } = await api.get("/settings/lead-customization");
      currentCustomization = data;
      setLeadCustomization(data);
    } catch {
      setToast({ type: "error", message: "Could not refresh lead form settings. Using the last loaded choices." });
    }
    const currentForms = currentCustomization.forms || fallbackLeadCustomization.forms;
    const currentSources = activeSources(currentCustomization);
    const leadForm = currentForms.find((item) => item.enabled) || currentForms[0];
    setEditing(null);
    setForm({
      ...emptyLead,
      ...defaultValues(leadForm?.fields || []),
      lead_form_key: leadForm?.key || "",
      lead_category: leadForm?.kind || "generic",
      source: currentSources.some((item) => item.key === emptyLead.source) ? emptyLead.source : currentSources[0]?.key || "",
      assigned_to: canAssignLead ? "" : String(user?.id || ""),
    });
    setFormOpen(true);
  };

  const openEdit = (lead) => {
    setLeadFormError("");
    const legacyForm = configuredForms.find((item) => item.kind === lead.lead_category);
    setEditing(lead);
    setForm({ ...emptyLead, ...lead, lead_form_key: lead.lead_form_key || legacyForm?.key || "", assigned_to: String(lead.assigned_to || (canAssignLead ? "" : user?.id || "")) });
    setDrawer(null);
    setFormOpen(true);
  };

  const clearLeadForm = () => {
    if (editing || leadSaving) return;
    setLeadFormError("");
    const currentForms = leadCustomization.forms || fallbackLeadCustomization.forms;
    const selectedForm = currentForms.find((item) => item.key === form.lead_form_key)
      || currentForms.find((item) => item.enabled)
      || currentForms[0];
    const currentSources = activeSources(leadCustomization);
    setForm({
      ...emptyLead,
      ...defaultValues(selectedForm?.fields || []),
      lead_form_key: selectedForm?.key || "",
      lead_category: selectedForm?.kind || "generic",
      source: currentSources.some((item) => item.key === emptyLead.source) ? emptyLead.source : currentSources[0]?.key || "",
      assigned_to: canAssignLead ? "" : String(user?.id || ""),
    });
  };

  const openMessage = (lead, channel) => {
    const text = defaultMessage(lead);
    setMessageLead(lead);
    setMessageChannel(channel);
    setMessageSubject(`Lead follow-up - ${interestName(lead)}`);
    setMessageBody(text);
    setMessageOpen(true);
  };

  const payload = () => {
    const data = { ...form };
    if (data.customer_custom_fields) data.customer_custom_fields = applicableValues(leadCustomization.entities?.customers?.fields || [], data.customer_custom_fields);
    const fields = configuredForms.find((item) => item.key === form.lead_form_key)?.fields || [];
    Object.keys(data).filter((key) => key.startsWith("cf_")).forEach((key) => { const field = fields.find((item) => item.key === key); if (!field || !fieldApplies(field, data, fields)) delete data[key]; });
    // Lead type is owned by the AI classifier and is never entered or changed
    // from the Leads page.
    delete data.lead_type;
    delete data.lead_type_status;
    delete data.lead_type_error;
    delete data.lead_type_classified_at;
    data.deal_value = Number(data.deal_value || 0);
    data.probability = Number(data.probability || 0);
    data.assigned_to = data.assigned_to ? Number(data.assigned_to) : null;
    if (data.status !== "lost") {
      data.lost_reason = "";
      data.lost_reason_detail = "";
    }
    if (data.lead_category === "course") {
      data.service = data.course_name || "Course Enquiry";
    }
    if (data.lead_category === "internship") {
      data.service = data.internship_name || "Internship Enquiry";
      data.program_duration = data.program_duration || "2 weeks";
    }
    if (data.lead_category === "business") {
      data.service = data.business_requirement || "Business Enquiry";
      data.company = data.business_name || data.company;
    }
    return data;
  };

  const save = (e) => {
    e.preventDefault();
    if (leadSavingRef.current) return;
    const selectedForm = configuredForms.find((item) => item.key === form.lead_form_key);
    const required = (selectedForm?.fields || []).filter((field) => fieldApplies(field, form, selectedForm.fields) && field.required && field.key !== "lead_type");
    const missing = required.find((field) => isBlankLeadValue(form[field.key]) && (!editing || !isBlankLeadValue(editing[field.key])));
    if (missing) {
      setLeadFormError(`${missing.label} is required`);
      return;
    }
    leadSavingRef.current = true;
    setLeadSaving(true);
    const request = editing ? api.put(`/leads/${editing.id}`, payload()) : api.post("/leads", payload());
    request.then(() => {
      setLeadFormError("");
      setToast({ type: "success", message: form.status === "won" ? (editing ? "Converted to customer; lead retained with Won status" : "Lead added and converted to customer") : editing ? "Lead updated" : "Lead added and acknowledgement queued" });
      setFormOpen(false);
      load();
    }).catch((error) => setLeadFormError(error.response?.data?.message || "Lead save failed"))
      .finally(() => {
        leadSavingRef.current = false;
        setLeadSaving(false);
      });
  };

  const sendMessage = (e) => {
    e.preventDefault();
    setMessageSending(true);
    api.post("/communication/quick-send", {
      recipient_type: "lead",
      recipient_id: messageLead.id,
      channel: messageChannel,
      template_used: `${messageChannel} lead follow-up`,
      subject: messageChannel === "Email" ? messageSubject : undefined,
      message_body: messageBody,
    }).then(({ data }) => {
      setToast({ type: "success", message: `${messageChannel} message ${data.status === "sent" ? "sent" : "accepted"}` });
      setMessageOpen(false);
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || `${messageChannel} send failed` }))
      .finally(() => setMessageSending(false));
  };

  const classify = (lead) => {
    api.post(`/leads/${lead.id}/classify`)
      .then(({ data }) => {
        setLeads(leads.map((x) => x.id === data.id ? data : x));
        if (drawer?.id === data.id) setDrawer(data);
        setToast({ type: "success", message: "Lead classified" });
      })
      .catch(() => setToast({ type: "error", message: "AI classification failed" }));
  };

  const scoreAll = () => {
    api.post("/leads/score-all")
      .then(({ data }) => {
        setToast({ type: "success", message: `${data.updated} leads scored` });
        load();
      })
      .catch(() => setToast({ type: "error", message: "Bulk AI scoring failed" }));
  };

  const openLead = (lead) => {
    setDrawer(lead);
    api.get(`/leads/${lead.id}/timeline`)
      .then(({ data }) => setLeadTimeline(data))
      .catch(() => setLeadTimeline([]));
    if (hasAIFollowups) loadFollowups(lead.id);
    else {
      setFollowupData({ history: [] });
      setFollowupDraft("");
    }
  };

  const loadFollowups = (leadId) => {
    api.get(`/ai-followups/lead/${leadId}`)
      .then(({ data }) => {
        setFollowupData(data);
        const latest = data.history?.find((item) => item.status === "generated");
        setFollowupDraft(latest?.edited_message || latest?.generated_message || "");
      })
      .catch(() => setFollowupData({ history: [] }));
  };

  const moveLeadStatus = (lead, status) => {
    if (!can(user, "leads", "update") || lead.status === status) return;
    if (status === "won" && leadCustomization.entities?.customers?.fields?.some((field) => field.active !== false && field.required)) {
      openEdit({ ...lead, status: "won", customer_custom_fields: defaultValues(leadCustomization.entities.customers.fields) });
      setToast({ type: "info", message: "Complete the customer fields before confirming this win." });
      return;
    }
    if (status === "lost") {
      openEdit({ ...lead, status: "lost", lost_reason: "", lost_reason_detail: "" });
      setToast({ type: "info", message: "Choose why this lead was lost before saving." });
      return;
    }
    const body = { status };
    if (status === "won") body.probability = 100;
    const updatePipeline = async () => {
      try {
        return await api.put(`/leads/${lead.id}`, body);
      } catch (error) {
        const retryable = !error.response || [502, 503, 504].includes(error.response.status);
        if (!retryable) throw error;
        await new Promise((resolve) => window.setTimeout(resolve, 750));
        return api.put(`/leads/${lead.id}`, body);
      }
    };
    updatePipeline()
      .then(({ data }) => {
        setLeads(leads.map((item) => item.id === data.id ? data : item));
        setDrawer((old) => old?.id === data.id ? data : old);
        setToast({ type: "success", message: status === "won" ? "Converted to customer; lead retained with Won status" : `Moved to ${statusLabels[status]}` });
        if (status === "won") load();
      })
      .catch((error) => {
        load();
        setToast({ type: "error", message: error.response?.data?.message || "Pipeline update failed. The board has been refreshed; please try again." });
      });
  };

  const remove = (lead) => {
    api.delete(`/leads/${lead.id}`).then(() => {
      setToast({ type: "success", message: "Lead deleted" });
      setDrawer(null);
      load();
    }).catch(() => setToast({ type: "error", message: "Delete failed" }));
  };

  const bulk = async (action, value, lostReason = "") => {
    if (!selectedIds.length) return;
    setBulkBusy(true);
    try {
      const { data } = await api.post("/leads/bulk", { ids: selectedIds, action, value, lost_reason: lostReason });
      const affected = action === "delete" ? data.deleted ?? data.updated : data.updated;
      setToast({ type: "success", message: action === "delete" ? `${affected} leads deleted` : `${affected} leads updated` });
      setBulkLostOpen(false);
      setBulkDeleteOpen(false);
      load();
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || (action === "delete" ? "Could not delete the selected leads" : "Bulk action failed") });
    } finally {
      setBulkBusy(false);
    }
  };

  const syncConnectedSources = () => {
    setSyncingSources(true);
    Promise.allSettled([
      api.post("/communication/sync-whatsapp-leads"),
      api.post("/external-sources/sync-website-leads"),
    ]).then((results) => {
      const completed = results.filter((result) => result.status === "fulfilled");
      if (!completed.length) throw new Error("No connected source could be reached");
      const totals = completed.reduce((summary, result) => ({
        created: summary.created + Number(result.value.data.created || 0),
        updated: summary.updated + Number(result.value.data.updated || 0),
      }), { created: 0, updated: 0 });
      setToast({ type: "success", message: `${totals.created} new and ${totals.updated} updated leads synchronized` });
      load();
    }).catch(() => setToast({ type: "error", message: "Connected lead sources are unavailable" }))
      .finally(() => setSyncingSources(false));
  };

  const closeAutomationSync = () => {
    if (automationSync?.stage === "syncing") return;
    automationSummaryController.current?.abort();
    setAutomationSync(null);
  };

  const openAutomationSync = async (channel, label) => {
    automationSummaryController.current?.abort();
    const controller = new AbortController();
    automationSummaryController.current = controller;
    setAutomationSync({ channel, label, stage: "loading", tiers: { hot: true, warm: true, cold: true, unrated: true, not_chatted: false } });
    try {
      const { data } = await api.get(`/integrations/sync/automation/${channel}/summary`, { signal: controller.signal });
      if (!controller.signal.aborted) setAutomationSync((old) => old && { ...old, stage: "choose", counts: data });
    } catch (error) {
      if (!controller.signal.aborted) setAutomationSync((old) => old && { ...old, stage: "error", error: error?.response?.data?.message || `Could not check ${label} leads` });
    }
  };

  const runAutomationSync = async () => {
    const { channel, label, tiers } = automationSync;
    if (automationSyncControllers.current[channel]) return;
    const selected = Object.entries(tiers).filter(([, on]) => on).map(([tier]) => tier);
    const controller = new AbortController();
    automationSyncControllers.current[channel] = controller;
    setSyncingAutomation((old) => ({ ...old, [channel]: true }));
    setAutomationSync((old) => ({ ...old, stage: "syncing" }));
    const url = `/integrations/sync/automation/${channel}`;
    try {
      let data;
      if (automationSync.jobId) {
        data = { job_id: automationSync.jobId, status: "running" };
      } else {
        ({ data } = await api.post(url, { tiers: selected }, { signal: controller.signal }));
      }
      if (data.job_id) {
        const jobId = data.job_id;
        setAutomationSync((old) => old && { ...old, jobId });
        data = await pollAutomationSync(data,
          async () => (await api.get(`${url}/jobs/${jobId}`, { signal: controller.signal })).data,
          (progress, reconnecting) => setAutomationSync((old) => old && { ...old, progress, reconnecting }),
          { signal: controller.signal });
        if (!data) return;
        if (data.status === "failed") throw new Error(data.error || `${label} sync failed`);
      }
      setAutomationSync((old) => old && { ...old, stage: "done", result: data });
      // Automation job versions use different success counters. Always
      // refresh after a terminal successful job so accepted/created/updated
      // results cannot leave the All Leads table showing stale data.
      setPage(1);
      await load(1);
    } catch (error) {
      if (!controller.signal.aborted) setAutomationSync((old) => old && { ...old, stage: "error", error: error?.response?.data?.message || error?.message || `${label} sync failed` });
    } finally {
      delete automationSyncControllers.current[channel];
      if (!controller.signal.aborted) setSyncingAutomation((old) => ({ ...old, [channel]: false }));
    }
  };

  const viewAutomationLeads = () => {
    const channel = automationSync?.channel;
    const next = new URLSearchParams();
    if (channel) next.set("source", channel);
    setAdvanced(emptyAdvanced);
    setSmartFilters({ ...emptySmartFilters, source: channel || "" });
    setPage(1);
    setSearchParams(next);
    closeAutomationSync();
  };

  const openVoiceSync = () => {
    setVoiceSync({ stage: "loading", tiers: { hot: true, warm: true, cold: true, unrated: true, not_called: false } });
    api.get("/integrations/sync/voice-ai/summary")
      .then(({ data }) => setVoiceSync((old) => old && { ...old, stage: "choose", counts: data }))
      .catch((error) => setVoiceSync((old) => old && { ...old, stage: "error", error: error?.response?.data?.message || "Could not reach Voice AI" }));
  };

  const runVoiceSync = () => {
    const tiers = Object.entries(voiceSync.tiers).filter(([, on]) => on).map(([tier]) => tier);
    setVoiceSync((old) => ({ ...old, stage: "syncing" }));
    api.post("/integrations/sync/voice-ai", { tiers })
      .then(({ data }) => {
        setVoiceSync((old) => ({ ...old, stage: "done", result: data }));
        if (data.delivered > 0) load();
      })
      .catch((error) => setVoiceSync((old) => ({ ...old, stage: "error", error: error?.response?.data?.message || "Voice AI sync failed" })));
  };

  const viewVoiceLeads = () => {
    const next = new URLSearchParams(searchParams);
    next.set("source_system", "voice_ai");
    setSearchParams(next);
    setVoiceSync(null);
  };

  const callControl = useLeadCall(drawer?.id, user?.id);
  useEffect(() => {
    const leadId = sessionStorage.getItem(`crm-active-call-${user?.id}`);
    if (leadId) api.get(`/leads/${leadId}`).then(({ data }) => openLead(data)).catch(() => {});
  }, [user?.id]);
  const refreshCallTimeline = () => {
    if (drawer?.id) api.get(`/leads/${drawer.id}/timeline`).then(({ data }) => setLeadTimeline(data)).catch(() => {});
  };
  useEffect(() => {
    if (callControl.call) refreshCallTimeline();
  }, [callControl.call?.id, callControl.call?.status, callControl.call?.processing_status, callControl.call?.recording_status]);

  const [callingLeadId, setCallingLeadId] = useState(null);
  const callViaTely = (lead) => {
    setCallingLeadId(lead.id);
    api.post(`/integrations/leads/${lead.id}/tely-call`)
      .then(({ data }) => setToast({ type: "success", message: data.message || "Tely is ringing your phone" }))
      .catch((error) => setToast({ type: "error", message: error?.response?.data?.message || "Could not start the Tely call" }))
      .finally(() => setCallingLeadId(null));
  };

  const findDuplicates = () => {
    api.get("/leads/duplicates")
      .then(({ data }) => {
        setDuplicates(data);
        setToast({ type: data.length ? "success" : "success", message: data.length ? `${data.length} duplicate groups found` : "No duplicates found" });
      })
      .catch(() => setToast({ type: "error", message: "Duplicate check failed" }));
  };

  const generateFollowup = () => {
    api.post(`/ai-followups/lead/${drawer.id}/generate`)
      .then(({ data }) => {
        setFollowupDraft(data.generated_message || "");
        loadFollowups(drawer.id);
        setToast({ type: "success", message: "AI follow-up generated" });
      })
      .catch(() => setToast({ type: "error", message: "AI follow-up generation failed" }));
  };

  const sendFollowup = () => {
    const latest = followupData.history?.find((item) => item.status === "generated");
    if (!latest) return;
    api.post(`/ai-followups/history/${latest.id}/send`, { message: followupDraft })
      .then(() => {
        loadFollowups(drawer.id);
        setToast({ type: "success", message: "AI follow-up sent" });
      })
      .catch(() => setToast({ type: "error", message: "AI follow-up send failed" }));
  };

  const pauseFollowup = () => {
    api.post(`/ai-followups/lead/${drawer.id}/pause`, { reason: "Paused from lead details" })
      .then(({ data }) => {
        setDrawer(data);
        loadFollowups(data.id);
        setToast({ type: "success", message: "AI follow-up paused" });
      });
  };

  const resumeFollowup = () => {
    api.post(`/ai-followups/lead/${drawer.id}/resume`)
      .then(({ data }) => {
        setDrawer(data);
        loadFollowups(data.id);
        setToast({ type: "success", message: "AI follow-up resumed" });
      });
  };

  const markManualFollowup = () => {
    api.post(`/ai-followups/lead/${drawer.id}/manual`, { note: "Manual follow-up completed", outcome: "manual_followup" })
      .then(() => {
        loadFollowups(drawer.id);
        setToast({ type: "success", message: "Manual follow-up marked" });
      });
  };

  const configuredColumns = (leadCustomization.table_columns || []).filter((column) => column.visible && column.key !== "lead_type").map((column) => ({
    label: column.label,
    key: column.key,
    render: (row) => renderLeadCell(row, column.key, sources, statusLabels, configuredForms, assignees),
  }));
  const columns = [
    ...(canBulkLead ? [{ label: "", key: "select", render: (r) => <input type="checkbox" aria-label={`Select ${r.name}`} checked={selectedIds.includes(r.id)} onChange={(e) => { e.stopPropagation(); toggleSelected(r.id); }} onClick={(e) => e.stopPropagation()} /> }] : []),
    ...configuredColumns,
    { label: "Actions", key: "actions", render: (r) => <div className="row-actions icon-actions">
      <button type="button" title="View lead details" aria-label={`View details for ${r.name}`} onClick={(e) => { e.stopPropagation(); openLead(r); }}><IconEye size={16} /></button>
      {canUpdateLead && <button title="Edit lead" onClick={(e) => { e.stopPropagation(); openEdit(r); }}><IconEdit size={16} /></button>}
      {can(user, "communication", "send") && <button title="Send WhatsApp" onClick={(e) => { e.stopPropagation(); openMessage(r, "WhatsApp"); }}><IconBrandWhatsapp size={16} /></button>}
      {can(user, "communication", "send") && <button title="Send Email" onClick={(e) => { e.stopPropagation(); openMessage(r, "Email"); }}><IconMail size={16} /></button>}
    </div> },
  ];
  const totalPages = Math.max(1, Math.ceil(resultTotal / perPage));
  const categoryCount = (value) => value === "all" ? overview.total : overview.forms?.[value] || 0;

  return (
    <div className="page leads-page">
      <section className="lead-workspace-head">
        <div><span>Lead workspace</span><div className="title-with-explanation"><h2>{leadCustomization.business_neutral ? "Leads and opportunities" : "Course, internship and project enquiries"}</h2><HoverExplanation label="About the lead workspace">Move every enquiry from first contact to a clear outcome.</HoverExplanation></div></div>
        <div className="lead-header-actions">
          {can(user, "campaigns", "export") && <button type="button" className="lead-export-button" onClick={exportLeads} disabled={exporting}><IconDownload size={17} />{exporting ? "Exporting…" : "Export"}</button>}
          <button type="button" className={`lead-page-edit-button ${editingSmartFilters ? "active" : ""}`} aria-pressed={editingSmartFilters} onClick={() => setEditingSmartFilters((value) => !value)}><IconEdit size={17} />{editingSmartFilters ? "Done editing" : "Edit page"}</button>
          {canCreateLead && <Button type="button" className="btn primary lead-add-button" onClick={openAdd}><IconPlus size={17} />Add lead</Button>}
        </div>
      </section>

      <nav className="lead-segment-tabs" aria-label="Lead category">
        {categoryTabs.map((tab) => <button type="button" className={categoryFilter === tab.value ? "active" : ""} onClick={() => selectCategory(tab.value)} key={tab.value}>{categoryTabIcon(tab.kind || tab.value)}<span>{tab.label}</span><b>{categoryCount(tab.value)}</b></button>)}
      </nav>

      <section className={`lead-control-bar smart-lead-controls ${editingSmartFilters ? "editing-filters" : ""}`}>
        <div className="lead-filter-edit-head">
          <div><strong>Quick filters</strong><span>{editingSmartFilters ? "Remove any filter field with X. Table and Pipeline always stay available." : "Keep only the fields you use most."}</span></div>
        </div>
        {editingSmartFilters && hiddenSmartFilters.length > 0 && <div className="hidden-smart-filters"><span>Hidden filters</span>{smartFilterFields.filter((field) => hiddenSmartFilters.includes(field.key)).map((field) => <button type="button" onClick={() => restoreSmartFilter(field.key)} key={field.key}><IconPlus size={14} />{field.label}</button>)}<button type="button" className="restore-all-filters" onClick={restoreAllSmartFilters}>Restore all</button></div>}
        <form className="lead-smart-filter" onSubmit={applySmartFilters}>
          {!hiddenSmartFilters.includes("search") && <div className="editable-smart-filter smart-search-wrap"><label className="smart-search-field"><span>Search leads</span><div><IconSearch size={17} /><input value={smartFilters.search} onChange={(e) => setSmartFilter("search", e.target.value)} placeholder="Lead name or phone number" /></div></label>{editingSmartFilters && <button type="button" className="remove-smart-filter" onClick={() => hideSmartFilter("search")} aria-label="Hide Search leads filter" title="Hide Search leads"><IconX size={13} /></button>}</div>}
          {!hiddenSmartFilters.includes("source") && <div className="editable-smart-filter"><label><span>Source</span><select value={smartFilters.source} onChange={(e) => setSmartFilter("source", e.target.value)}><option value="">All sources</option>{sourceFilters.map((source) => <option value={source.value} key={source.value}>{source.label}</option>)}{hasVoiceAI && <option value={VOICE_AI_SOURCE}>Voice AI</option>}<option value={AUTOMATION_SOURCE}>Automation (all channels)</option></select></label>{editingSmartFilters && <button type="button" className="remove-smart-filter" onClick={() => hideSmartFilter("source")} aria-label="Hide Source filter" title="Hide Source"><IconX size={13} /></button>}</div>}
          {!hiddenSmartFilters.includes("status") && <div className="editable-smart-filter"><label><span>Status</span><select value={smartFilters.status} onChange={(e) => setSmartFilter("status", e.target.value)}><option value="">All statuses</option><option value="open">Open leads</option>{leadCustomization.statuses.map((status) => <option value={status.key} key={status.key}>{status.label}</option>)}</select></label>{editingSmartFilters && <button type="button" className="remove-smart-filter" onClick={() => hideSmartFilter("status")} aria-label="Hide Status filter" title="Hide Status"><IconX size={13} /></button>}</div>}
          {!hiddenSmartFilters.includes("created_from") && <div className="editable-smart-filter"><label><span>From date</span><input type="date" value={smartFilters.created_from} onChange={(e) => setSmartFilter("created_from", e.target.value)} /></label>{editingSmartFilters && <button type="button" className="remove-smart-filter" onClick={() => hideSmartFilter("created_from")} aria-label="Hide From date filter" title="Hide From date"><IconX size={13} /></button>}</div>}
          {!hiddenSmartFilters.includes("created_to") && <div className="editable-smart-filter"><label><span>To date</span><input type="date" value={smartFilters.created_to} onChange={(e) => setSmartFilter("created_to", e.target.value)} /></label>{editingSmartFilters && <button type="button" className="remove-smart-filter" onClick={() => hideSmartFilter("created_to")} aria-label="Hide To date filter" title="Hide To date"><IconX size={13} /></button>}</div>}
          <div className="smart-filter-actions">
            <Button><IconSearch size={17} />Search</Button>
            <button type="button" className="smart-clear" onClick={clearSmartFilters}>Clear</button>
          </div>
          <div className="lead-view-actions">
            <button type="button" className={view === "table" ? "active" : ""} onClick={() => setView("table")}><IconLayoutList size={16} />Table</button>
            <button type="button" className={view === "pipeline" ? "active" : ""} onClick={() => setView("pipeline")}><IconColumns3 size={16} />Pipeline</button>
            <label className="saved-view-quick-select" title="Saved views">
              <IconFilter size={15} aria-hidden="true" />
              <select value={activeSavedViewId} onChange={(e) => selectSavedViewQuick(e.target.value)} aria-label="Saved views" disabled={!savedViews.length}>
                <option value="">{savedViews.length ? `Saved views (${savedViews.length})` : "No saved views"}</option>
                {savedViews.map((item) => <option value={String(item.id)} key={item.id}>{item.name}</option>)}
              </select>
            </label>
            <button type="button" className={advancedOpen ? "active" : ""} aria-expanded={advancedOpen} aria-controls="lead-more-filters" onClick={() => setAdvancedOpen((value) => !value)}><IconFilter size={16} />More filters{appliedFilterCount > 0 && <b className="filter-count">{appliedFilterCount}</b>}</button>
            <button type="button" onClick={clearAllFilters} disabled={!hasActiveLeadFilters}><IconX size={16} />Clear filters</button>
          </div>
        </form>
        {advancedOpen && <div id="lead-more-filters" className="advanced-filter-region" ref={advancedPanelRef}>
          <div className="filter-head">
            <div>
              <h2>More filters</h2>
              <span>Narrow results by assigned staff, priority, loss category, location, interest or deal value.</span>
            </div>
            <div className="filter-head-actions">
              <button type="button" className="ghost-action compact" onClick={clearMoreFilters} disabled={!appliedFilterCount && !advancedFilterKeys.some((key) => advanced[key])}>Clear filters</button>
              <button type="button" className="ghost-action compact filter-close-button" onClick={() => setAdvancedOpen(false)}><IconX size={15} />Close</button>
            </div>
          </div>
          <div className="lead-filter-grid">
            {canAssignLead && <label className="field"><span>Assigned staff</span><select value={advanced.assigned_to} onChange={(e) => setAdvancedField("assigned_to", e.target.value)}><option value="">All staff</option>{assignees.map((staff) => <option value={staff.id} key={staff.id}>{staff.name}{staff.department ? ` - ${staff.department}` : ""}</option>)}</select></label>}
            <label className="field"><span>Priority</span><select value={advanced.tag} onChange={(e) => setAdvancedField("tag", e.target.value)}><option value="">All priorities</option>{["new", "hot", "warm", "cold"].map((value) => <option value={value} key={value}>{sentenceCase(value)}</option>)}</select></label>
            <label className="field"><span>Why Lost</span><select value={advanced.lost_reason} onChange={(e) => setAdvancedField("lost_reason", e.target.value)}><option value="">All loss categories</option>{lostReasonOptions.map((reason) => <option value={reason} key={reason}>{reason}</option>)}</select></label>
            <label className="field"><span>City</span><input value={advanced.city} onChange={(e) => setAdvancedField("city", e.target.value)} placeholder="Any city" /></label>
            <label className="field"><span>Service or interest</span><input value={advanced.service} onChange={(e) => setAdvancedField("service", e.target.value)} placeholder="Any interest" /></label>
            <label className="field"><span>Minimum deal value</span><input type="number" min="0" value={advanced.min_value} onChange={(e) => setAdvancedField("min_value", e.target.value)} placeholder="No minimum" /></label>
            <label className="field"><span>Maximum deal value</span><input type="number" min="0" value={advanced.max_value} onChange={(e) => setAdvancedField("max_value", e.target.value)} placeholder="No maximum" /></label>
            <CustomFilters fields={[...new Map(configuredForms.flatMap((item) => item.fields).map((field) => [field.key, field])).values()]} values={Object.fromEntries(searchParams)} onChange={(key, value) => { const next = new URLSearchParams(searchParams); if (value) next.set(key, value); else next.delete(key); setSearchParams(next); }} />
          </div>
          <div className="filter-apply-row">
            <span>{appliedFilterCount ? `${appliedFilterCount} filter${appliedFilterCount === 1 ? "" : "s"} applied` : "No additional filters applied"}</span>
            <Button type="button" onClick={() => applyAdvancedFilters()}>Apply filters</Button>
          </div>
          <div className="saved-view-manager">
            <form className="saved-view-create" onSubmit={saveView}>
              <input maxLength={150} value={viewName} onChange={(e) => setViewName(e.target.value)} placeholder="Name this view" aria-label="Saved view name" />
              <Button disabled={!viewName.trim()}>Save view</Button>
            </form>
            {savedViews.length > 0 ? <div className="saved-view-list">
              {savedViews.map((item) => {
                const active = advancedFilterKeys.every((key) => String(appliedAdvanced[key] || "") === String(item.filters?.[key] || ""));
                const filterCount = advancedFilterKeys.filter((key) => item.filters?.[key]).length;
                const confirming = confirmDeleteViewId === item.id;
                return <div className={`saved-view-item ${active ? "active" : ""}`} key={item.id}>
                  <button type="button" className="saved-view-apply" onClick={() => applySavedView(item)} title={`${filterCount} saved filter${filterCount === 1 ? "" : "s"}`}><span>{item.name}</span>{active && <small>Applied</small>}</button>
                  <div className="saved-view-actions">
                    {confirming ? <><button type="button" className="saved-view-cancel" onClick={() => setConfirmDeleteViewId(null)} disabled={deletingViewId === item.id}>Cancel</button><button type="button" className="saved-view-delete-confirm" onClick={() => deleteSavedView(item)} disabled={deletingViewId === item.id}>{deletingViewId === item.id ? "Deleting…" : "Delete"}</button></> : <button type="button" className="saved-view-delete" onClick={() => setConfirmDeleteViewId(item.id)} aria-label={`Delete saved view ${item.name}`} title={`Delete ${item.name}`}><IconTrash size={16} /></button>}
                  </div>
                </div>;
              })}
            </div> : <span className="saved-view-empty">No saved views yet</span>}
          </div>
        </div>}
      </section>

      <div className="lead-utility-actions">
        {canCreateLead && <button type="button" className="lead-import-action" onClick={openImport}><IconFileImport size={16} />Import CSV</button>}
        {can(user, "leads", "create") && <button type="button" onClick={syncConnectedSources} disabled={syncingSources}>{syncingSources ? "Synchronizing..." : "Sync connected sources"}</button>}
        {hasVoiceAI && can(user, "leads", "create") && <button type="button" onClick={openVoiceSync}>Sync Voice AI</button>}
        {can(user, "leads", "create") && [["chatbot", "Chatbot"], ["whatsapp", "WhatsApp"], ["instagram", "Instagram"], ["messenger", "Messenger"]].map(([channel, label]) => (
          <button key={channel} type="button" title={`Sync ${label} leads from the connected Automation workspace`} onClick={() => openAutomationSync(channel, label)} disabled={Boolean(syncingAutomation[channel])}>
            {syncingAutomation[channel] ? `Syncing ${label}...` : `Sync ${label}`}
          </button>
        ))}
        <button type="button" onClick={findDuplicates}>Find duplicates</button>
        {hasAIScoring && can(user, "leads", "classify") && <button type="button" onClick={scoreAll}>AI rescore</button>}
      </div>
      {searchParams.get("source_system") === "voice_ai" && <div className="filter-chip-row"><Badge tone="teal">Showing Voice AI leads</Badge> <button type="button" className="link-btn" onClick={() => { const next = new URLSearchParams(searchParams); next.delete("source_system"); setSearchParams(next); }}>Show all leads</button></div>}

      {canBulkLead && selectedCount > 0 && <Card className="lead-bulk-bar">
        <div className="lead-bulk-summary"><div><strong>{selectedCount} lead{selectedCount === 1 ? "" : "s"} selected</strong><span>Apply one action to this selection</span></div><button type="button" onClick={() => { setSelectedIds([]); setBulkLostOpen(false); }}>Clear</button></div>
        <div className="lead-bulk-controls">
          {canUpdateLead && <select disabled={bulkBusy} aria-label="Change selected lead stage" onChange={(e) => { if (e.target.value === "lost") setBulkLostOpen(true); else if (e.target.value) bulk("status", e.target.value); e.target.value = ""; }} defaultValue=""><option value="">Change stage</option>{statuses.map((x) => <option key={x} value={x}>{statusLabels[x]}</option>)}</select>}
          {canUpdateLead && bulkLostOpen && <select disabled={bulkBusy} aria-label="Why Lost category for selected leads" defaultValue="" onChange={(e) => e.target.value && bulk("status", "lost", e.target.value)}><option value="">Choose why lost</option>{lostReasonOptions.filter((reason) => reason !== "Other").map((reason) => <option value={reason} key={reason}>{reason}</option>)}</select>}
          {canUpdateLead && <select disabled={bulkBusy} aria-label="Change selected lead priority" onChange={(e) => e.target.value && bulk("tag", e.target.value)} defaultValue=""><option value="">Change priority</option>{["new", "hot", "warm", "cold"].map((x) => <option key={x}>{sentenceCase(x)}</option>)}</select>}
          {canAssignLead && <select disabled={bulkBusy} aria-label="Assign selected leads" onChange={(e) => e.target.value && bulk("assign", e.target.value)} defaultValue=""><option value="">Assign staff</option>{assignees.map((staff) => <option value={staff.id} key={staff.id}>{staff.name}</option>)}</select>}
          {canDeleteLead && <button type="button" className="lead-bulk-delete" disabled={bulkBusy} onClick={() => setBulkDeleteOpen(true)}><IconTrash size={17} />Delete</button>}
        </div>
      </Card>}

      {!!duplicates.length && <Card className="duplicate-list"><div className="card-head"><div><h2>Possible duplicates</h2><small>Review leads sharing the same phone or email.</small></div><button className="ghost-action compact" onClick={() => setDuplicates([])}>Close</button></div>{duplicates.map((group) => <div key={group.match}><strong>{group.match}</strong><span>{group.leads.map((lead) => lead.name).join(", ")}</span></div>)}</Card>}

      {view === "table" ? (
        <section className="lead-results">
          <div className="lead-results-head"><div><strong>{resultTotal} matching lead{resultTotal === 1 ? "" : "s"}</strong><span>{categoryTabs.find((item) => item.value === categoryFilter)?.label || "All Leads"} · {filter === "all" ? "All statuses" : filter === "open" ? "Open leads" : (statusLabels[filter] || sentenceCase(filter))}</span></div><small>Page {page} of {totalPages}</small></div>
          <div className="desktop-lead-table"><DataTable columns={columns} data={leads} empty="No leads match these filters." /></div>
          <div className="mobile-lead-list">
            {leads.map((lead) => <article className="mobile-lead-card" key={lead.id}>
              <header><div><strong>{lead.name}</strong><span>{interestName(lead)}</span></div><Badge tone={lead.status === "won" ? "teal" : lead.status === "lost" ? "red" : "purple"}>{statusLabels[lead.status] || lead.status}</Badge></header>
              <div className="mobile-lead-badges"><Badge tone={lead.lead_category === "business" ? "teal" : lead.lead_category === "internship" ? "amber" : "purple"}>{formLabel(lead, configuredForms)}</Badge><LeadPriorityBadge lead={lead} /></div>
              <dl><div><dt>Phone</dt><dd>{lead.phone}</dd></div><div><dt>Source</dt><dd>{sourceLabel(lead.source, lead.source_system, sources, lead.source_channel)}</dd></div><div><dt>Assigned Staff</dt><dd>{assignedStaffName(lead, assignees)}</dd></div><div><dt>Date and Time</dt><dd><time dateTime={lead.created_at}>{formatLeadCreatedAt(lead.created_at)}</time></dd></div></dl>
              <footer>{canBulkLead && <label onClick={(event) => event.stopPropagation()}><input type="checkbox" checked={selectedIds.includes(lead.id)} onChange={() => toggleSelected(lead.id)} />Select</label>}<div className="row-actions icon-actions"><button type="button" title="View lead details" aria-label={`View details for ${lead.name}`} onClick={(event) => { event.stopPropagation(); openLead(lead); }}><IconEye size={16} /></button>{canUpdateLead && <button title="Edit lead" onClick={(event) => { event.stopPropagation(); openEdit(lead); }}><IconEdit size={16} /></button>}{can(user, "communication", "send") && <button title="Send WhatsApp" onClick={(event) => { event.stopPropagation(); openMessage(lead, "WhatsApp"); }}><IconBrandWhatsapp size={16} /></button>}</div></footer>
            </article>)}
            {!leads.length && <div className="empty">No leads match these filters.</div>}
          </div>
          {totalPages > 1 && <div className="lead-pagination"><button type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span>{(page - 1) * perPage + 1}-{Math.min(page * perPage, resultTotal)} of {resultTotal}</span><button type="button" disabled={page >= totalPages} onClick={() => setPage((value) => value + 1)}>Next</button></div>}
        </section>
      ) : (
        <div className="pipeline-board">
          {statuses.map((status) => {
            const stageLeads = leads.filter((lead) => lead.status === status);
            const isExpanded = Boolean(expandedPipelineStages[status]);
            const visibleLeads = isExpanded ? stageLeads : stageLeads.slice(0, KANBAN_INITIAL_RECORDS);
            const remainingCount = stageLeads.length - visibleLeads.length;

            return <section
            className="pipeline-column"
            key={status}
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              const id = Number(event.dataTransfer.getData("lead/id"));
              const lead = leads.find((item) => item.id === id);
              if (lead) moveLeadStatus(lead, status);
            }}
          >
            <div className="pipeline-head">
              <div>
                <strong>{statusLabels[status]}</strong>
                <span>{pipelineMetrics[status]?.count || 0} leads</span>
              </div>
              <Badge tone={status === "won" ? "teal" : status === "lost" ? "red" : "purple"}>{pipelineMetrics[status]?.count || 0}</Badge>
            </div>
            {visibleLeads.map((lead) => <article
              className="kanban-card deal-card"
              draggable={can(user, "leads", "update")}
              key={lead.id}
              onClick={() => openLead(lead)}
              onDragStart={(event) => event.dataTransfer.setData("lead/id", String(lead.id))}
            >
              <div className="deal-card-head">
                <strong>{lead.name}</strong>
                <LeadPriorityBadge lead={lead} />
              </div>
              <span>{interestName(lead)}</span>
              <div className="pipeline-card-meta"><Badge tone={lead.lead_category === "business" ? "teal" : lead.lead_category === "internship" ? "amber" : "purple"}>{formLabel(lead, configuredForms)}</Badge><small>{sourceLabel(lead.source, lead.source_system, sources, lead.source_channel)}</small></div>
              <small>{lead.phone} · {assignedStaffName(lead, assignees)}</small>
              {(configuredForms.find((item) => item.key === lead.lead_form_key)?.fields || []).filter((field) => field.key.startsWith("cf_") && field.show_detail !== false && lead[field.key] !== undefined).slice(0, 3).map((field) => <small className="kanban-custom-detail" key={field.key}>{field.label}: {fieldDisplay(field, lead[field.key])}</small>)}
              <small className="lead-created-time">Date and Time: <time dateTime={lead.created_at}>{formatLeadCreatedAt(lead.created_at)}</time></small>
              {lead.status === "lost" && <small>Reason: {lead.lost_reason || "Not specified"}</small>}
            </article>)}
            {!stageLeads.length && <div className="pipeline-empty">No leads in this stage</div>}
            {remainingCount > 0 && <button
              type="button"
              className="pipeline-show-more"
              onClick={() => setExpandedPipelineStages((current) => ({ ...current, [status]: true }))}
              aria-label={`Show ${remainingCount} more ${statusLabels[status]} leads`}
            >
              <span>Show More</span>
              <small>{remainingCount} more lead{remainingCount === 1 ? "" : "s"}</small>
            </button>}
          </section>;
          })}
        </div>
      )}

      <Drawer open={formOpen && (editing ? canUpdateLead : canCreateLead)} title={editing ? "Edit Lead" : "Add Lead"} onClose={() => setFormOpen(false)} closeOnBackdrop={Boolean(editing)} closeOnEscape={Boolean(editing)}>
        {(editing ? canUpdateLead : canCreateLead) && <LeadForm form={form} set={set} save={save} saving={leadSaving} editing={editing} error={leadFormError} onClear={clearLeadForm} onCancel={() => { setLeadFormError(""); setFormOpen(false); }} canConvert={can(user, "leads", "convert")} canAssign={canAssignLead} assignees={assignees} customization={leadCustomization} />}
      </Drawer>

      <Drawer open={messageOpen} title={`Send ${messageChannel}`} onClose={() => setMessageOpen(false)}>
        {messageLead && <form className="lead-form" onSubmit={sendMessage}>
          <div className={`message-hero ${messageChannel === "WhatsApp" ? "whatsapp" : "email"}`}>
            <div className="message-icon">{messageChannel === "WhatsApp" ? <IconBrandWhatsapp size={22} /> : <IconMail size={22} />}</div>
            <div>
              <strong>{messageChannel} Composer</strong>
              <span>{messageLead.name} - {messageChannel === "Email" ? messageLead.email || "No email available" : messageLead.phone}</span>
            </div>
          </div>
          {messageChannel === "Email" && <label className="field wide"><span>Subject</span><input value={messageSubject} onChange={(e) => setMessageSubject(e.target.value)} required /></label>}
          <label className="field wide"><span>Message Body</span><textarea className="message-box" value={messageBody} onChange={(e) => setMessageBody(e.target.value)} required /></label>
          <div className="composer-actions">
            <button type="button" className="ghost-action" onClick={() => setMessageOpen(false)} disabled={messageSending}>Cancel</button>
            <Button disabled={messageSending}><IconSend size={16} />{messageSending ? "Sending..." : `Send ${messageChannel}`}</Button>
          </div>
        </form>}
      </Drawer>

      <Drawer open={drawer} title={drawer?.name} onClose={() => setDrawer(null)} closeDisabled={Boolean(callControl.locked)}>
        {drawer && <div className="detail">
          <Badge tone={drawer.lead_category === "business" ? "teal" : "purple"}>{formLabel(drawer, configuredForms)}</Badge>
          {drawer.opted_out && <Badge tone="red">Do Not Message</Badge>}
          <p><strong>Phone:</strong> {drawer.phone}</p>
          <p><strong>Gmail:</strong> {drawer.email || "-"}</p>
          <p><strong>Interest:</strong> {interestName(drawer)}</p>
          <p><strong>Source:</strong> {sourceLabel(drawer.source, drawer.source_system, sources, drawer.source_channel)}</p>
          <p><strong>Assigned Staff:</strong> {assignedStaffName(drawer, assignees)}</p>
          {configuredLeadDetails(drawer, configuredForms).map((field) => <p key={field.key}><strong>{field.label}:</strong> {field.value}</p>)}
          <p><strong>WhatsApp marketing consent:</strong> {drawer.marketing_opt_in || drawer.whatsapp_opt_in ? "Granted" : "Pending"}</p>
          {drawer.opted_out_at && <p><strong>Opted out:</strong> {formatLeadCreatedAt(drawer.opted_out_at)} · {drawer.opted_out_reason || "Customer request"}</p>}
          {drawer.status === "lost" && <p><strong>Why Lost:</strong> {drawer.lost_reason || "-"}</p>}
          {drawer.status === "lost" && drawer.lost_reason_detail && <p><strong>Loss Details:</strong> {drawer.lost_reason_detail}</p>}
          {drawer.lead_category !== "business" && <p><strong>Qualification:</strong> {drawer.qualification || "-"}</p>}
          {drawer.lead_category === "internship" && <p><strong>Internship Duration:</strong> {drawer.program_duration || "-"}</p>}
          {drawer.lead_category === "business" && <p><strong>Client / Company:</strong> {drawer.business_name || drawer.company || "-"}</p>}
          <p><strong>Notes:</strong> {drawer.notes || "-"}</p>
          {hasAIScoring && <><Badge tone="teal">AI {drawer.ai_score || "not scored"}</Badge>
          <p>{drawer.ai_reason}</p>
          {drawer.ai_score_factors && <p><strong>Score Factors:</strong> {drawer.ai_score_factors}</p>}
          {drawer.ai_next_best_action && <p><strong>Next Best Action:</strong> {drawer.ai_next_best_action}</p>}
          {drawer.ai_scored_at && <p><strong>Scored At:</strong> {drawer.ai_scored_at.slice(0, 16).replace("T", " ")}</p>}</>}
          <div className="drawer-actions">
            {!callControl.locked && drawer.phone && canUseTely(user) && user?.tenant?.products?.tely_direct && can(user, "communication", "send") && <Button className="btn primary tely-call-button" onClick={() => callViaTely(drawer)} disabled={callingLeadId === drawer.id}><IconPhoneCall size={17} />{callingLeadId === drawer.id ? "Ringing..." : "Call with Tely"}</Button>}
            {!callControl.locked && drawer.phone && canUseTely(user) && !user?.tenant?.products?.tely_direct && <a className="btn tely-call-button" href={telyCallUrl(drawer, user.email)} target="_blank" rel="noopener noreferrer"><IconPhoneCall size={17} />Call with Tely</a>}
            {can(user, "leads", "update") && <Button disabled={callControl.locked} onClick={() => openEdit(drawer)}>Edit Lead</Button>}
            {can(user, "communication", "send") && <Button onClick={() => openMessage(drawer, "WhatsApp")}>WhatsApp</Button>}
            {can(user, "communication", "send") && <Button onClick={() => openMessage(drawer, "Email")}>Email</Button>}
            {hasAIScoring && can(user, "leads", "classify") && <Button onClick={() => classify(drawer)}>AI Classify</Button>}
            {can(user, "communication", "send") && <Button onClick={callControl.start} disabled={callControl.sending || callControl.checking || callControl.call?.active || callControl.failures > 0}>Call Lead</Button>}
            {can(user, "leads", "delete") && <button className="danger-btn" disabled={callControl.locked} onClick={() => remove(drawer)}>Delete</button>}
          </div>
          {(callControl.checking || callControl.call || callControl.error) && <LeadCallPanel control={callControl} canCall={can(user, "communication", "send")} showStart={false} />}
          {hasAIFollowups && <div className="customer-section relation-list">
            <h3>AI follow-up automation</h3>
            <div className="customer-facts">
              <div><span>Status</span><strong>{drawer.ai_followup_enabled ? "Active" : "Paused"}</strong></div>
              <div><span>Temperature</span><strong>{leadPriorityLabel(drawer)}</strong></div>
              <div><span>Last Follow-up</span><strong>{drawer.ai_last_followup_at?.slice(0, 10) || "-"}</strong></div>
              <div><span>Next Follow-up</span><strong>{drawer.ai_next_followup_at?.slice(0, 10) || "-"}</strong></div>
              <div><span>Sent</span><strong>{drawer.ai_followup_count || 0}</strong></div>
              <div><span>Engagement</span><strong>{drawer.ai_engagement_score || 0}%</strong></div>
            </div>
            <label className="field wide"><span>Generated Message Preview</span><textarea value={followupDraft} onChange={(e) => setFollowupDraft(e.target.value)} placeholder="Generate a message to preview and edit before sending." /></label>
            <div className="drawer-actions">
              {can(user, "ai_followups", "generate") && <Button onClick={generateFollowup}>Regenerate Message</Button>}
              {can(user, "ai_followups", "send") && <Button onClick={sendFollowup} disabled={!followupDraft}>Send Now</Button>}
              {can(user, "ai_followups", "generate") && (drawer.ai_followup_enabled ? <button className="danger-btn" onClick={pauseFollowup}>Pause Automation</button> : <Button onClick={resumeFollowup}>Resume Automation</Button>)}
              {can(user, "ai_followups", "generate") && <button className="ghost-action" onClick={markManualFollowup}>Mark Manual Follow-up</button>}
            </div>
            {(followupData.history || []).slice(0, 6).map((item) => <div key={item.id}>
              <strong>{sentenceCase(item.status)} - {sentenceCase(item.delivery_status)}</strong>
              <span>{item.sent_at || item.created_at}</span>
              <p>{item.edited_message || item.generated_message || item.skip_reason || "-"}</p>
            </div>)}
          </div>}
          <div className="customer-section timeline-list">
            <h3>Lead timeline</h3>
            {leadTimeline.map((item, index) => item.kind === "call" ? <LeadCallCard key={item.call.id} call={item.call} canCall={can(user, "communication", "send")} onRefresh={refreshCallTimeline} /> : <div key={`${item.kind}-${index}`}><Badge>{item.kind}</Badge><strong>{item.title}</strong><span>{item.timestamp || "-"}</span><p>{item.body || "-"}{item.error && <small className="error-text">Delivery problem: {item.error}</small>}</p></div>)}
            {!leadTimeline.length && <div className="empty compact-empty">No timeline yet.</div>}
          </div>
        </div>}
      </Drawer>

      <Modal open={Boolean(automationSync)} title={`Sync ${automationSync?.label || "Automation"} leads`} onClose={closeAutomationSync}>
        {automationSync && <AutomationSyncPanel state={automationSync} setState={setAutomationSync} onSync={runAutomationSync} onClose={closeAutomationSync} onView={viewAutomationLeads} />}
      </Modal>
      <Modal open={Boolean(voiceSync)} title="Sync Voice AI leads" onClose={() => voiceSync?.stage !== "syncing" && setVoiceSync(null)}>
        {voiceSync && <VoiceSyncPanel state={voiceSync} setState={setVoiceSync} onSync={runVoiceSync} onView={viewVoiceLeads} />}
      </Modal>

      <Modal open={bulkDeleteOpen} title="Delete selected leads" onClose={() => !bulkBusy && setBulkDeleteOpen(false)}>
        <div className="bulk-delete-confirm">
          <div className="bulk-delete-icon"><IconTrash size={24} /></div>
          <div><strong>Delete {selectedCount} selected lead{selectedCount === 1 ? "" : "s"}?</strong><p>Related customer details and follow-up records will also be removed. This action cannot be undone.</p></div>
          <div className="bulk-delete-actions"><Button variant="secondary" onClick={() => setBulkDeleteOpen(false)} disabled={bulkBusy}>Cancel</Button><button className="danger-btn" onClick={() => bulk("delete")} disabled={bulkBusy}>{bulkBusy ? "Deleting..." : `Delete ${selectedCount} lead${selectedCount === 1 ? "" : "s"}`}</button></div>
        </div>
      </Modal>

      <Toast toast={toast} />
      <Modal open={importOpen} title="Import leads" onClose={() => !importBusy && setImportOpen(false)}><form className="form-grid" onSubmit={importLeads}><p className="wide">Choose a form and download its matching CSV template. Keep the first row unchanged, fill one lead per row, then upload the completed file while the same form is selected. Only Name and Phone Number are required; every other CSV field is optional. Notes are used to classify the lead as Hot, Warm, or Cold. Leads without notes default to Warm. Headers include the field identifier in brackets. Dropdowns accept active option names or identifiers; separate multiple choices with |. All imported leads start in New and no external messages are sent.</p><label className="field"><span>Lead form</span><select value={importFormKey} onChange={(event) => { setImportFormKey(event.target.value); setImportFile(null); setImportError(""); }}>{configuredForms.filter((item) => item.enabled).map((item) => <option key={item.key} value={item.key}>{item.name}</option>)}</select></label><Button type="button" variant="secondary" onClick={downloadImportTemplate} disabled={!importFormKey}>Download {selectedImportForm?.name || "form"} template</Button><label className="field wide"><span>Completed CSV file (no CRM row limit)</span><input key={importFormKey} type="file" accept=".csv,text/csv" required onChange={(event) => { setImportFile(event.target.files?.[0] || null); setImportError(""); }} /></label>{importError && <div className="import-validation-error wide" role="alert"><strong>Correct the CSV and try again</strong><span>{importError}</span></div>}<Button disabled={importBusy || !importFile || !importFormKey}>{importBusy ? "Importing…" : "Import leads"}</Button></form></Modal>
    </div>
  );
}

function LeadForm({ form, set, save, saving, editing, error, onClear, onCancel, canConvert, canAssign, assignees, customization }) {
  const forms = customization.forms || fallbackLeadCustomization.forms;
  const selectedForm = forms.find((item) => item.key === form.lead_form_key) || forms.find((item) => item.kind === form.lead_category) || forms[0];
  const visibleForms = editing ? forms.filter((item) => item.key === selectedForm?.key) : forms.filter((item) => item.enabled);
  const sourceChoices = activeSources(customization).map((item) => ({ value: item.key, label: item.label }));
  if (editing && form.source && !sourceChoices.some((item) => item.value === form.source)) {
    sourceChoices.push({ value: form.source, label: AUTOMATION_CHANNEL_LABELS[form.source] || sentenceCase(form.source) });
  }
  const statusChoices = customization.statuses || fallbackLeadCustomization.statuses;
  const fields = withAssignmentField((selectedForm?.fields || []).filter((field) => fieldApplies(field, form, selectedForm.fields) && field.key !== "lead_type"), canAssign);
  const chooseForm = (next) => {
    if (editing) return;
    set("lead_form_key", next.key);
    set("lead_category", next.kind);
  };
  return (
    <form className="lead-form" onSubmit={save}>
      <div className="lead-form-banner">
        <div className="lead-form-icon">{iconFor(selectedForm?.kind)}</div>
        <div className="lead-form-banner-copy">
          <strong>{editing ? "Update Lead Profile" : "Create New Lead"}</strong>
          <span>Capture accurate details and notes. AI assigns the hot, warm or cold priority after saving.</span>
        </div>
        {!editing && <button type="button" className="ghost-action compact lead-form-clear" onClick={onClear} disabled={saving}>Clear form</button>}
      </div>

      <div className="category-picker lead-form-picker">
        {visibleForms.map((item) => <button type="button" className={selectedForm?.key === item.key ? "active" : ""} key={item.key} onClick={() => chooseForm(item)}>{iconFor(item.kind)}<span>{item.name}</span></button>)}
      </div>

      {selectedForm?.description && <p className="lead-form-description">{selectedForm.description}</p>}

      <div className="form-section wide">
        <h3>Lead information</h3>
        <div className="lead-form-grid">
          {fields.map((field, index) => <Fragment key={field.key}>{field.section && field.section !== fields[index - 1]?.section && <h4 className="wide">{field.section}</h4>}<ConfiguredLeadField field={field} form={form} set={set} sources={sourceChoices} statuses={statusChoices} canConvert={canConvert} canAssign={canAssign} assignees={assignees} editing={Boolean(editing)} /></Fragment>)}
          {(form.status || "new") === "lost" && <label className="field wide"><span>Why Lost *</span><select value={form.lost_reason || ""} onChange={(e) => { set("lost_reason", e.target.value); if (e.target.value !== "Other") set("lost_reason_detail", ""); }} required><option value="">Choose a loss category</option>{lostReasonOptions.map((reason) => <option value={reason} key={reason}>{reason}</option>)}</select></label>}
          {(form.status || "new") === "lost" && form.lost_reason === "Other" && <label className="field wide"><span>Why Lost Details *</span><textarea value={form.lost_reason_detail || ""} onChange={(e) => set("lost_reason_detail", e.target.value)} required /></label>}
        </div>
      </div>

      <div className="form-section wide">
        <h3>Communication consent</h3>
        <div className="lead-form-grid">
          <div className="lead-consent-options wide">
            <label className="lead-consent-option"><input type="checkbox" checked={Boolean(form.marketing_opt_in)} onChange={(e) => set("marketing_opt_in", e.target.checked)} /><span>Marketing consent recorded</span></label>
            <label className="lead-consent-option"><input type="checkbox" checked={Boolean(form.whatsapp_opt_in)} onChange={(e) => set("whatsapp_opt_in", e.target.checked)} /><span>WhatsApp opt-in recorded</span></label>
          </div>
          {editing && <label className="toggle wide"><input type="checkbox" checked={Boolean(form.opted_out)} onChange={(e) => set("opted_out", e.target.checked)} />Do Not Message / opted out</label>}
        </div>
      </div>

      {form.status === "won" && customization.entities?.customers?.fields?.length > 0 && <div className="form-section wide"><h3>Customer information</h3><div className="lead-form-grid"><CustomFields fields={customization.entities.customers.fields} values={form.customer_custom_fields || defaultValues(customization.entities.customers.fields)} onChange={(key, value) => set("customer_custom_fields", { ...defaultValues(customization.entities.customers.fields), ...form.customer_custom_fields, [key]: value })} /></div></div>}

      {error && <p className="lead-form-error wide" role="alert">{error}</p>}

      <div className="composer-actions wide">
        <button type="button" className="ghost-action" onClick={onCancel} disabled={saving}>Cancel</button>
        <Button disabled={saving}>{saving ? (editing ? "Updating Lead..." : "Adding Lead...") : (editing ? "Update Lead" : form.whatsapp_opt_in ? "Add Lead and Send Message" : "Add Lead")}</Button>
      </div>
    </form>
  );
}

// Assignment is an essential lead field. Some tenant forms (e.g. Internship)
// omit or hide it, which left admins unable to assign those leads at all.
function withAssignmentField(fields, canAssign) {
  if (!canAssign || fields.some((field) => field.key === "assigned_to")) return fields;
  const assignment = { key: "assigned_to", label: "Assigned Staff", type: "assignee", required: false, visible: true };
  const statusIndex = fields.findIndex((field) => field.key === "status");
  if (statusIndex < 0) return [...fields, assignment];
  return [...fields.slice(0, statusIndex + 1), { ...assignment, section: fields[statusIndex].section }, ...fields.slice(statusIndex + 1)];
}

function formLabel(lead, forms) {
  return forms.find((item) => item.key === lead.lead_form_key)?.name || forms.find((item) => item.kind === lead.lead_category)?.name || categories.find((item) => item.value === lead.lead_category)?.label || "Lead";
}

function ConfiguredLeadField({ field, form, set, sources, statuses, canConvert, canAssign, assignees, editing }) {
  if (field.key.startsWith("cf_")) return <CustomField field={field} value={form[field.key]} onChange={(value) => set(field.key, value)} />;
  const { key, label, required } = field;
  const common = { value: form[key] ?? "", onChange: (event) => set(key, event.target.value), required, placeholder: field.placeholder || "" };
  if (key === "source") return <label className="field"><span>{label}{required ? " *" : ""}</span><select {...common}>{sources.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>;
  if (key === "status") return <label className="field"><span>{label}{required ? " *" : ""}</span><select {...common}>{statuses.filter((item) => canConvert || item.key !== "won").map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}</select></label>;
  if (key === "assigned_to") return canAssign ? <label className="field"><span>{label}{required ? " *" : ""}</span><select {...common}><option value="">Unassigned</option>{assignees.map((staff) => <option value={staff.id} key={staff.id}>{staff.name}{staff.department ? ` - ${staff.department}` : ""}</option>)}</select></label> : null;
  if (key === "tag") return <label className="field"><span>{label}{required ? " *" : ""}</span><select {...common}><option value="">AI assigned after saving</option>{["hot", "warm", "cold"].map((value) => <option value={value} key={value}>{sentenceCase(value)}</option>)}</select></label>;
  if (field.type === "select") return <label className="field"><span>{label}{required ? " *" : ""}</span><select {...common}><option value="">{field.placeholder || "Select option"}</option>{(field.options || []).map((option) => <option value={option} key={option}>{option}</option>)}</select></label>;
  if (["notes", "specific_requirement"].includes(key)) return <label className="field wide"><span>{label}{required ? " *" : ""}</span><textarea {...common} /></label>;
  if (["expected_close_date", "next_follow_up_date"].includes(key)) return <label className="field"><span>{label}{required ? " *" : ""}</span><input type="date" {...common} /></label>;
  if (key === "preferred_contact_time") return <label className="field"><span>{label}{required ? " *" : ""}</span><input type="time" {...common} /></label>;
  if (key === "preferred_contact_method") return <label className="field"><span>{label}{required ? " *" : ""}</span><select {...common}><option value="">Select method</option><option>Phone</option><option>WhatsApp</option><option>Email</option><option>In Person</option></select></label>;
  if (["deal_value", "quantity_seats"].includes(key)) return <label className="field"><span>{label}{required ? " *" : ""}</span><input type="number" min="0" {...common} /></label>;
  if (key === "email") return <EmailField label={label} required={required} value={form[key] ?? ""} onChange={(value) => set(key, value)} placeholder={field.placeholder || ""} />;
  if (key === "phone") return <label className="field"><span>{label}{required ? " *" : ""}</span><PhoneInput value={form[key] ?? ""} onChange={(value) => set(key, value)} required={required} placeholder={field.placeholder || "98765 43210"} /></label>;
  return <label className="field"><span>{label}{required ? " *" : ""}</span><input {...common} /></label>;
}

function EmailField({ label, required, value, onChange, placeholder }) {
  const [touched, setTouched] = useState(false);
  const inputId = useId();
  const errorId = `${inputId}-error`;
  const trimmedValue = String(value || "").trim();
  const isValid = !trimmedValue || /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(trimmedValue);
  const showError = touched && Boolean(trimmedValue) && !isValid;

  return <label className="field">
    <span>{label}{required ? " *" : ""}</span>
    <input
      id={inputId}
      type="email"
      value={value}
      onChange={(event) => onChange(event.target.value)}
      onBlur={() => setTouched(true)}
      onInvalid={() => setTouched(true)}
      required={required}
      placeholder={placeholder}
      pattern="[^\s@]+@[^\s@]+\.[^\s@]{2,}"
      aria-invalid={showError}
      aria-describedby={showError ? errorId : undefined}
    />
    {showError && <small className="field-error" id={errorId} role="alert">Enter a valid email address.</small>}
  </label>;
}

function assignedStaffName(lead, assignees = []) {
  if (lead.assigned_name) return lead.assigned_name;
  const assigned = assignees.find((staff) => String(staff.id) === String(lead.assigned_to));
  return assigned?.name || "Unassigned";
}

function leadPriorityLabel(lead) {
  return ["lost", "closed", "not_interested"].includes(lead?.status) ? "Inactive" : sentenceCase(lead?.tag, "-");
}

function LeadPriorityBadge({ lead }) {
  const inactive = ["lost", "closed", "not_interested"].includes(lead?.status);
  return <Badge tone={inactive ? "gray" : lead.tag === "hot" ? "red" : lead.tag === "warm" ? "amber" : "purple"}>{leadPriorityLabel(lead)}</Badge>;
}

function renderLeadCell(lead, key, sources, statusLabels, forms, assignees) {
  if (key === "name") return <><strong>{lead.name}</strong><small>{lead.email || "No email"} - {lead.phone}</small></>;
  if (key === "lead_category") return <Badge tone={lead.lead_category === "business" ? "teal" : lead.lead_category === "internship" ? "amber" : "purple"}>{formLabel(lead, forms)}</Badge>;
  if (key === "service") return interestName(lead);
  if (key === "source") return sourceLabel(lead.source, lead.source_system, sources, lead.source_channel);
  if (key === "status") return <Badge tone={lead.status === "won" ? "teal" : lead.status === "lost" ? "red" : "purple"}>{statusLabels[lead.status] || sentenceCase(lead.status)}</Badge>;
  if (key === "tag") return <LeadPriorityBadge lead={lead} />;
  if (key === "created_at") return <time dateTime={lead.created_at}>{formatLeadCreatedAt(lead.created_at)}</time>;
  if (key === "assigned_to") return assignedStaffName(lead, assignees);
  const value = fieldValue(lead, key);
  const definition = forms.flatMap((form) => form.fields).find((field) => field.key === key);
  return fieldDisplay(definition, value);
}

function configuredLeadDetails(lead, forms) {
  const form = forms.find((item) => item.key === lead.lead_form_key) || forms.find((item) => item.kind === lead.lead_category);
  const alreadyShown = new Set([
    "name", "phone", "email", "source", "assigned_to", "status", "notes", "lead_type",
    "course_name", "internship_name", "business_requirement", "service",
  ]);
  if (lead.lead_category !== "business") alreadyShown.add("qualification");
  if (lead.lead_category === "internship") alreadyShown.add("program_duration");
  if (lead.lead_category === "business") {
    alreadyShown.add("business_name");
    alreadyShown.add("company");
  }
  return (form?.fields || []).filter((field) => {
    const value = fieldValue(lead, field.key);
    return (field.key.startsWith("cf_") ? field.show_detail !== false : field.visible) && !alreadyShown.has(field.key) && value !== null && value !== undefined && value !== "";
  }).map((field) => ({
    key: field.key,
    label: field.label,
    value: fieldDisplay(field, fieldValue(lead, field.key)),
  }));
}

function categoryFromSearch(searchParams) {
  const category = searchParams.get("lead_category");
  const segment = searchParams.get("segment");
  if (category === "course" || category === "internship") return category;
  if (segment === "academic" || segment === "project") return segment;
  return "all";
}

function statusFromSearch(searchParams) {
  if (searchParams.get("tag") === "hot" && searchParams.get("stage") === "open") return "hot";
  if (searchParams.get("stage") === "open") return "open";
  const status = searchParams.get("status");
  return typeof status === "string" && /^[a-z0-9_]{1,30}$/.test(status) ? status : "all";
}

function advancedFromSearch(searchParams) {
  return Object.fromEntries(advancedFilterKeys.map((key) => [key, searchParams.get(key) || ""]));
}

function smartFiltersFromSearch(searchParams) {
  const status = statusFromSearch(searchParams);
  return {
    search: searchParams.get("search") || "",
    source: searchParams.get("source_system") === "voice_ai" ? VOICE_AI_SOURCE : searchParams.get("source") || (searchParams.get("source_system") === "chatbot" ? AUTOMATION_SOURCE : ""),
    status: status === "all" ? "" : status === "hot" ? "open" : status,
    created_from: searchParams.get("created_from") || "",
    created_to: searchParams.get("created_to") || "",
  };
}

function smartFilterPreferenceKey(user) {
  return `crm_lead_hidden_filters:${user?.tenant?.id || "tenant"}:${user?.id || "user"}`;
}

function readHiddenSmartFilters(user) {
  try {
    const saved = JSON.parse(localStorage.getItem(smartFilterPreferenceKey(user)) || "[]");
    return Array.isArray(saved) ? saved.filter((key) => smartFilterFieldKeys.has(key)) : [];
  } catch {
    return [];
  }
}

function categoryTabIcon(value) {
  if (value === "project") return <IconBriefcase size={19} />;
  if (value === "internship") return <IconUserCheck size={19} />;
  if (value === "course" || value === "academic") return <IconSchool size={19} />;
  return <IconLayoutList size={19} />;
}

// Voice AI leads are identified by source_system (their source is "inperson").
const VOICE_AI_SOURCE = "__voice_ai";
const AUTOMATION_SOURCE = "__automation";
const AUTOMATION_CHANNEL_LABELS = { chatbot: "Chatbot", whatsapp: "WhatsApp", instagram: "Instagram", messenger: "Messenger" };
const VOICE_TIER_LABELS = { hot: "Hot", warm: "Warm", cold: "Cold", unrated: "Unrated", not_called: "Not called yet" };

function SyncSelectAll({ tiers, setState, available, disabled }) {
  const checkbox = useRef(null);
  const all = available.every((tier) => Boolean(tiers[tier]));
  const some = available.some((tier) => Boolean(tiers[tier]));
  useEffect(() => {
    if (checkbox.current) checkbox.current.indeterminate = some && !all;
  }, [some, all]);
  return <label className="wide checkbox-field">
    <input ref={checkbox} type="checkbox" checked={all} disabled={disabled}
      onChange={(event) => {
        const selected = event.target.checked;
        setState((old) => ({ ...old, tiers: Object.fromEntries(Object.keys(old.tiers).map((tier) => [tier, selected && available.includes(tier)])) }));
      }} />
    <span>Select all</span>
  </label>;
}

function AutomationSyncPanel({ state, setState, onSync, onClose, onView }) {
  if (state.stage === "loading") return <p>Checking {state.label} for waiting leads?</p>;
  if (state.stage === "error") return <div className="form-grid"><p className="wide" role="alert">{state.error}</p>{state.jobId && <><p className="wide">The sync may still be running. Check its progress without starting another sync.</p><Button type="button" onClick={onSync}>Check progress again</Button></>}<Button type="button" variant="secondary" onClick={onClose}>Close</Button></div>;
  if (state.stage === "done") {
    const { delivered = 0, created = 0, updated = 0, accepted = delivered, rejected = 0, failed = 0, gave_up = 0, remaining = 0, remaining_selected = 0, missing_phone = 0 } = state.result;
    const synchronized = Math.max(delivered, accepted, created + updated);
    return <div className="form-grid">
      <p className="wide" role="status">CRM accepted <strong>{synchronized}</strong> {state.label} lead{synchronized === 1 ? "" : "s"}: {created} new, {updated} updated. Rejected: {rejected}; Failed: {failed}; Gave up: {gave_up}.</p>
      {remaining > 0 && <p className="wide">{remaining} lead{remaining === 1 ? " remains" : "s remain"} waiting in this channel. {remaining_selected > 0 ? `${remaining_selected} are in your selected groups and may need a retry.` : "The groups you left out remain available for a later sync."}</p>}
      {missing_phone > 0 && <p className="wide">{missing_phone} lead{missing_phone === 1 ? " needs" : "s need"} a phone number added in Automation before they can sync.</p>}
      <Button type="button" onClick={onView}>View synced {state.label} leads</Button>
      <Button type="button" variant="secondary" onClick={onClose}>Done</Button>
    </div>;
  }
  const counts = state.counts || {};
  const selected = Object.entries(state.tiers).reduce((sum, [tier, on]) => sum + (on ? counts[tier] || 0 : 0), 0);
  const syncing = state.stage === "syncing";
  return <div className="form-grid">
    <p className="wide">Choose which {state.label} leads to bring into CRM. Leads you leave out stay waiting in Automation for a later sync.</p>
    <SyncSelectAll tiers={state.tiers} setState={setState} disabled={syncing}
      available={["hot", "warm", "cold", "unrated", ...(counts.not_chatted > 0 ? ["not_chatted"] : [])]} />
    {[["hot", "Hot"], ["warm", "Warm"], ["cold", "Cold"], ["unrated", "Unrated"]].map(([tier, label]) => <label key={tier} className="checkbox-field">
      <input type="checkbox" checked={state.tiers[tier]} disabled={syncing} onChange={(event) => setState((old) => ({ ...old, tiers: { ...old.tiers, [tier]: event.target.checked } }))} />
      <span>{label} <strong>({counts[tier] || 0})</strong></span>
    </label>)}
    {<div className="wide voice-not-called">
      <p><strong>{counts.not_chatted || 0}</strong> {state.label} lead{counts.not_chatted === 1 ? " has" : "s have"} not sent a chat message yet. They join Hot, Warm, Cold or Unrated after their first message.</p>
      <label className="checkbox-field">
        <input type="checkbox" checked={state.tiers.not_chatted} disabled={syncing || !counts.not_chatted} onChange={(event) => setState((old) => ({ ...old, tiers: { ...old.tiers, not_chatted: event.target.checked } }))} />
        <span>Also bring them in now as contact-only leads <strong>({counts.not_chatted || 0})</strong> — No conversation yet.</span>
      </label>
    </div>}
    {counts.missing_phone > 0 && <p className="wide">{counts.missing_phone} lead{counts.missing_phone === 1 ? " is" : "s are"} missing a phone number. Add one in Automation before syncing them.</p>}
    <div className="wide">
      <Button type="button" disabled={!selected || syncing} onClick={onSync}>{syncing ? "Syncing?" : `Sync ${selected} lead${selected === 1 ? "" : "s"}`}</Button>
      {syncing && <p role="status">{state.progress?.total ? `${state.progress.accepted ?? state.progress.delivered ?? 0} accepted; ${state.progress.rejected || 0} rejected; ${state.progress.failed || 0} failed; ${state.progress.processed || 0}/${state.progress.total} checked` : "Starting your selected sync…"}</p>}
      {syncing && state.reconnecting && <p role="status">Reconnecting to sync progress. Your sync can continue in the background.</p>}
    </div>
  </div>;
}

function VoiceSyncPanel({ state, setState, onSync, onView }) {
  if (state.stage === "loading") return <p>Checking Voice AI for waiting leads…</p>;
  if (state.stage === "error") return <div className="form-grid"><p className="wide" role="alert">{state.error}</p><Button type="button" variant="secondary" onClick={() => setState(null)}>Close</Button></div>;
  if (state.stage === "done") {
    const { delivered, created, updated, remaining, accepted = delivered, skipped = 0, rejected = skipped, gave_up = 0, failed = 0 } = state.result;
    return (
      <div className="form-grid">
        <p className="wide">
          {delivered > 0 ? <>Synced <strong>{delivered}</strong> lead{delivered === 1 ? "" : "s"} from Voice AI — {created} new, {updated} updated (same caller again).</> : (rejected || failed || gave_up ? "No leads were accepted." : "No leads matched your selection.")}
          <span role="status"> Accepted: <strong>{accepted}</strong>; Rejected: <strong>{rejected}</strong>; Failed: <strong>{failed}</strong>; Gave up: <strong>{gave_up}</strong>.</span>
          {remaining > 0 && <> <strong>{remaining}</strong> still waiting — open Sync Voice AI again to send them.</>}
        </p>
        <Button type="button" onClick={onView}>View Voice AI leads</Button>
        <Button type="button" variant="secondary" onClick={() => setState(null)}>Close</Button>
      </div>
    );
  }
  const counts = state.counts || {};
  const chosen = Object.entries(state.tiers).filter(([, on]) => on).map(([tier]) => tier);
  const selected = chosen.reduce((sum, tier) => sum + (counts[tier] || 0), 0);
  return (
    <div className="form-grid">
      <p className="wide">Choose which Voice AI leads to bring into CRM. Leads you leave out stay waiting in Voice AI for a later sync.</p>
      <SyncSelectAll tiers={state.tiers} setState={setState} disabled={state.stage === "syncing"}
        available={["hot", "warm", "cold", "unrated", ...(counts.not_called > 0 ? ["not_called"] : [])]} />
      {Object.keys(VOICE_TIER_LABELS).filter((tier) => tier !== "not_called").map((tier) => (
        <label key={tier} className="checkbox-field">
          <input type="checkbox" checked={state.tiers[tier]} disabled={state.stage === "syncing"} onChange={(e) => setState((old) => ({ ...old, tiers: { ...old.tiers, [tier]: e.target.checked } }))} />
          <span>{VOICE_TIER_LABELS[tier]} <strong>({counts[tier] || 0})</strong></span>
        </label>
      ))}
      {counts.not_called > 0 && <div className="wide voice-not-called">
        <p><strong>{counts.not_called}</strong> Voice AI customer{counts.not_called === 1 ? " has" : "s have"} not been called yet (for example Bulk Calling rows still in the queue). They join Hot, Warm, Cold or Unrated after their first call.</p>
        <label className="checkbox-field">
          <input type="checkbox" checked={state.tiers.not_called} disabled={state.stage === "syncing"} onChange={(e) => setState((old) => ({ ...old, tiers: { ...old.tiers, not_called: e.target.checked } }))} />
          <span>Also bring them in now as contact-only leads <strong>({counts.not_called})</strong> — their call details are added to the same lead later.</span>
        </label>
      </div>}
      <div className="wide">
        <Button type="button" disabled={!chosen.length || !selected || state.stage === "syncing"} onClick={onSync}>
          {state.stage === "syncing" ? "Syncing…" : selected ? `Sync ${selected} lead${selected === 1 ? "" : "s"}` : counts.total ? "Nothing selected to sync" : "No leads waiting in Voice AI"}
        </Button>
      </div>
    </div>
  );
}

function sourceLabel(value, sourceSystem, choices = fallbackLeadCustomization.sources.map((item) => ({ value: item.key, label: item.label })), sourceChannel = null) {
  if (sourceSystem === "google_form") return "Google Form";
  if (sourceSystem === "voice_ai") return "Voice AI";
  if (sourceSystem === "chatbot") return AUTOMATION_CHANNEL_LABELS[sourceChannel] || "Automation";
  if (sourceSystem === "webhook") return "Webhook";
  return choices.find((item) => item.value === value)?.label || sentenceCase(value || "Unknown");
}

function interestName(lead) {
  return lead.course_name || lead.internship_name || lead.business_requirement || lead.service || "-";
}

function defaultMessage(lead) {
  if (lead.lead_category === "course") return `Hi ${lead.name}, thank you for your interest in ${interestName(lead)}. Our Digidara team will share the course details shortly.`;
  if (lead.lead_category === "internship") return `Hi ${lead.name}, thank you for your interest in the ${lead.program_duration || ""} ${interestName(lead)} internship. Our team will guide you with the next steps.`;
  return `Hi ${lead.name}, thank you for contacting Digidara Technologies about ${interestName(lead)}. Our business team will reach out shortly.`;
}

function iconFor(category) {
  if (category === "internship") return <IconUserCheck size={18} />;
  if (category === "business") return <IconBriefcase size={18} />;
  return <IconSchool size={18} />;
}
