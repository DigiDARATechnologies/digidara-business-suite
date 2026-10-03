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

export const fallbackLeadCustomization = {
  version: 2,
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
    { key: "course_enquiry", name: "Course Enquiry", description: "Course and training enquiries", enabled: true, kind: "course", is_default: true, fields: mandatoryFields },
    { key: "internship_enquiry", name: "Internship Enquiry", description: "Internship and practical training enquiries", enabled: true, kind: "internship", is_default: true, fields: mandatoryFields },
    { key: "project_enquiry", name: "Project Enquiry", description: "Business and client project enquiries", enabled: true, kind: "business", is_default: true, fields: mandatoryFields },
  ],
  form_fields: mandatoryFields,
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
