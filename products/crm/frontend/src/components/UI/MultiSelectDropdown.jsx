import { useEffect, useId, useRef, useState } from "react";
import { IconCheck, IconChevronDown } from "@tabler/icons-react";

// A dropdown whose options are checkboxes, so several values can be picked.
// `value` is an array of option values; `onChange` receives the new array in
// the same order as `options`, which keeps the saved URL/view string stable.
export default function MultiSelectDropdown({ options, value = [], onChange, placeholder, ariaLabel, disabled = false }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef(null);
  const listId = useId();
  const selected = new Set(value.map(String));
  const chosen = options.filter((option) => selected.has(String(option.value)));

  useEffect(() => {
    if (!open) return undefined;
    const closeOnOutside = (event) => {
      if (rootRef.current && !rootRef.current.contains(event.target)) setOpen(false);
    };
    const closeOnEscape = (event) => {
      if (event.key === "Escape") {
        setOpen(false);
        rootRef.current?.querySelector("button")?.focus();
      }
    };
    document.addEventListener("mousedown", closeOnOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", closeOnOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  const toggle = (optionValue) => {
    const next = new Set(selected);
    const key = String(optionValue);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    onChange(options.filter((option) => next.has(String(option.value))).map((option) => String(option.value)));
  };

  const summary = chosen.length === 0
    ? placeholder
    : chosen.length <= 2
      ? chosen.map((option) => option.label).join(", ")
      : `${chosen[0].label} +${chosen.length - 1} more`;

  return <div className={`multi-select ${open ? "open" : ""}`} ref={rootRef}>
    <button
      type="button"
      className="multi-select-trigger"
      aria-label={ariaLabel}
      aria-haspopup="listbox"
      aria-expanded={open}
      aria-controls={listId}
      disabled={disabled}
      title={chosen.length ? chosen.map((option) => option.label).join(", ") : placeholder}
      onClick={() => setOpen((current) => !current)}
    >
      <span className={chosen.length ? "" : "multi-select-placeholder"}>{summary}</span>
      {chosen.length > 1 && <b className="multi-select-count">{chosen.length}</b>}
      <IconChevronDown size={15} aria-hidden="true" />
    </button>
    {open && <div className="multi-select-menu" id={listId} role="listbox" aria-multiselectable="true" aria-label={ariaLabel}>
      <button type="button" className="multi-select-clear" onClick={() => onChange([])} disabled={!chosen.length}>{placeholder}</button>
      {options.map((option) => {
        const checked = selected.has(String(option.value));
        return <label className={`multi-select-option ${checked ? "checked" : ""}`} role="option" aria-selected={checked} key={option.value}>
          <input type="checkbox" checked={checked} onChange={() => toggle(option.value)} />
          <span className="multi-select-box" aria-hidden="true">{checked && <IconCheck size={12} stroke={3} />}</span>
          <span>{option.label}</span>
        </label>;
      })}
    </div>}
  </div>;
}

export const splitMultiValue = (value) => String(value || "").split(",").map((item) => item.trim()).filter(Boolean);
