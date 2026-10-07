function randomKeyPart() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID().replaceAll("-", "");
  if (globalThis.crypto?.getRandomValues) {
    const bytes = globalThis.crypto.getRandomValues(new Uint8Array(16));
    return [...bytes].map((value) => value.toString(16).padStart(2, "0")).join("");
  }
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 14)}`;
}

export const newFieldKey = () => `cf_${randomKeyPart()}`;
export const newOptionKey = () => `opt_${randomKeyPart()}`;
export const fieldTypes = { text: "Short text", textarea: "Long text", number: "Number", currency: "Currency", date: "Date", datetime: "Date and time", select: "Dropdown", multiselect: "Multiple choices", checkbox: "Checkbox" };
export function fieldApplies(field, values, fields = [], visited = []) {
  if (field.active === false || field.visible === false) return false;
  const rule = field.condition;
  if (!rule) return true;
  if (visited.includes(field.key)) return false;
  const dependency = fields.find((item) => item.key === rule.field);
  if (dependency && !fieldApplies(dependency, values, fields, [...visited, field.key])) return false;
  let actual = values[rule.field];
  let expected = rule.value;
  if (["number", "currency"].includes(dependency?.type) && actual !== "" && actual != null && expected !== "") { actual = Number(actual); expected = Number(expected); }
  if (dependency?.type === "checkbox" && typeof expected === "string") expected = expected === "true";
  if (rule.operator === "is_set") return actual !== undefined && actual !== null && actual !== "" && (!Array.isArray(actual) || actual.length > 0);
  if (rule.operator === "contains") return Array.isArray(actual) ? actual.includes(rule.value) : String(actual ?? "").includes(String(rule.value ?? ""));
  return rule.operator === "not_equals" ? actual !== expected : actual === expected;
}
export function applicableValues(fields, values) {
  return Object.fromEntries(Object.entries(values || {}).filter(([key]) => { const field = fields.find((item) => item.key === key); return field && fieldApplies(field, values, fields); }));
}
export function fieldDisplay(field, value) {
  if (value === undefined || value === null || value === "") return "—";
  if (field?.type === "checkbox") return value ? "Yes" : "No";
  const label = (key) => field?.options?.find((option) => typeof option === "object" && option.key === key)?.label || key;
  return Array.isArray(value) ? value.map(label).join(", ") : String(label(value));
}
export function defaultValues(fields) {
  return Object.fromEntries(fields.filter((field) => field.active !== false && (field.type === "checkbox" || (field.default !== null && field.default !== undefined))).map((field) => [field.key, field.default ?? false]));
}
