const mandatoryFields = [
  { key: "name", label: "Name", type: "text", visible: true, required: true, placeholder: "", options: [] },
  { key: "phone", label: "Phone Number", type: "tel", visible: true, required: true, placeholder: "", options: [] },
  { key: "email", label: "Email ID", type: "email", visible: true, required: true, placeholder: "", options: [] },
  { key: "source", label: "Source", type: "source", visible: true, required: true, placeholder: "", options: [] },
  { key: "status", label: "Status", type: "status", visible: true, required: true, placeholder: "", options: [] },
  { key: "city", label: "City", type: "text", visible: true, required: true, placeholder: "", options: [] },
  { key: "notes", label: "Notes", type: "textarea", visible: true, required: true, placeholder: "", options: [] },
  { key: "lead_type", label: "Lead Type", type: "readonly", visible: true, required: true, placeholder: "", options: [] },
];

const defaultCourseFields = [
  ...mandatoryFields.filter((field) => ["name", "phone", "email", "source", "status"].includes(field.key)).map((field) => ({ ...field, required: ["name", "phone"].includes(field.key) })),
  { key: "assigned_to", label: "Owner", type: "assignee", visible: true, required: false, placeholder: "", options: [] },
  { key: "next_follow_up_date", label: "Follow-up date", type: "date", visible: true, required: false, placeholder: "", options: [] },
];

export const fallbackLeadCustomization = {
  version: 3,
  business_neutral: true,
  entities: { customers: { fields: [] }, tasks: { fields: [] } },
  sources: [
    { key: "website", label: "Website", active: true },
    { key: "chatbot", label: "Chatbot", active: true },
    { key: "whatsapp", label: "WhatsApp", active: true },
    { key: "email", label: "Email", active: true },
    { key: "inperson", label: "In Person", active: true },
  ],
  statuses: [
    { key: "new", label: "New" }, { key: "contacted", label: "Contacted" },
    { key: "qualified", label: "Qualified" }, { key: "won", label: "Won" },
    { key: "lost", label: "Lost" }, { key: "closed", label: "Closed" },
    { key: "not_interested", label: "Not Interested" },
  ],
  forms: [
    { key: "lead", name: "Lead", description: "Contact and sales information", enabled: true, kind: "generic", is_default: true, fields: defaultCourseFields },
  ],
  form_fields: defaultCourseFields,
  table_columns: [],
};

export function labelMap(rows = []) {
  return Object.fromEntries(rows.map((row) => [row.key, row.label]));
}

export function activeSources(config) {
  return (config?.sources || fallbackLeadCustomization.sources).filter((row) => row.active);
}

export function fieldValue(lead, key) {
  if (key === "assigned_to") return lead.assigned_name || "Unassigned";
  return lead[key];
}

// Pipeline stage types ("open", "won", "lost", "closed") come from Settings.
// Mirrors DEFAULT_STAGE_TYPES in the backend so older configs behave as before.
const DEFAULT_STAGE_TYPES = { new: "open", contacted: "open", qualified: "open", won: "won", lost: "lost", closed: "closed", not_interested: "closed", converted: "closed" };
let registeredStageTypes = {};

export function defaultStageType(key) {
  return DEFAULT_STAGE_TYPES[key] || "open";
}

export function registerStageTypes(statuses = []) {
  registeredStageTypes = Object.fromEntries(statuses.map((item) => [item.key, item.type || defaultStageType(item.key)]));
}

export function stageTypeOf(key) {
  if (key === "won") return "won";
  return registeredStageTypes[key] || defaultStageType(key);
}

// "Why Lost" is asked only for a stage the tenant still has and typed Lost.
export const isLostStage = (key) => Object.keys(registeredStageTypes).length ? registeredStageTypes[key] === "lost" : key === "lost";
export const isInactiveStage = (key) => ["lost", "closed"].includes(stageTypeOf(key));
export const stageTone = (key) => ({ won: "teal", lost: "red", closed: "gray" })[stageTypeOf(key)] || "purple";
