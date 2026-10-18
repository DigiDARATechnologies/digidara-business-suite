import { Fragment } from "react";
import { fieldApplies, fieldDisplay } from "../../utils/customFields.js";

export function CustomField({ field, value, onChange, disabled = false }) {
  const common = { value: value ?? "", onChange: (e) => onChange(e.target.value), required: field.required, disabled, placeholder: field.placeholder || "" };
  let control;
  if (["select", "multiselect"].includes(field.type)) {
    const multiple = field.type === "multiselect";
    const selected = multiple ? value || [] : [value];
    control = <select {...common} multiple={multiple} value={multiple ? value || [] : value ?? ""} onChange={(e) => onChange(multiple ? [...e.target.selectedOptions].map((option) => option.value) : e.target.value)}>
      {!multiple && <option value="">{field.placeholder || "Select option"}</option>}
      {(field.options || []).filter((option) => typeof option === "string" || option.active !== false || selected.includes(option.key)).map((option) => <option key={option.key || option} value={option.key || option} disabled={option.active === false}>{option.label || option}{option.active === false ? " (disabled)" : ""}</option>)}
    </select>;
  } else if (field.type === "checkbox") control = <input type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} disabled={disabled} />;
  else if (field.type === "textarea") control = <textarea {...common} rows={3} />;
  else control = <input {...common} type={{ number: "number", currency: "number", date: "date", datetime: "datetime-local" }[field.type] || "text"} step={field.type === "currency" ? "0.01" : field.type === "number" ? "any" : undefined} />;
  return <label className={`field custom-field custom-field-${field.type} ${field.type === "textarea" ? "wide" : ""}`}><span>{field.label}{field.required ? " *" : ""}</span>{control}{field.help_text && <small>{field.help_text}</small>}</label>;
}

export default function CustomFields({ fields = [], values = {}, onChange, details = false, disabled = false }) {
  if (details) return <dl className="custom-record-details">{fields.filter((field) => field.show_detail !== false && values[field.key] !== undefined).map((field) => <div key={field.key}><dt>{field.label}{field.active === false ? " (archived)" : ""}</dt><dd>{fieldDisplay(field, values[field.key])}</dd></div>)}</dl>;
  let section = "";
  return fields.filter((field) => fieldApplies(field, values, fields)).map((field) => {
    const heading = field.section && section !== field.section;
    section = field.section;
    return <Fragment key={field.key}>
      {heading && <h4 className="custom-field-section wide">{field.section}</h4>}
      <div className={`custom-field-cell ${field.type === "textarea" ? "wide" : ""}`}>
        <CustomField field={field} value={values[field.key]} onChange={(value) => onChange(field.key, value)} disabled={disabled} />
      </div>
    </Fragment>;
  });
}
