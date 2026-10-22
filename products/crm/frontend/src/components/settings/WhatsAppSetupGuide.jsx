import { IconExternalLink, IconInfoCircle } from "@tabler/icons-react";
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import "./WhatsAppSetupGuide.css";

export function WhatsAppFieldHelp({ label, children }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const root = useRef(null);
  useLayoutEffect(() => {
    if (!open) return;
    const position = () => {
      const tooltip = root.current?.querySelector('[role="tooltip"]');
      if (!tooltip) return;
      tooltip.style.marginLeft = "0px";
      const rect = tooltip.getBoundingClientRect();
      const shift = Math.max(12 - rect.left, Math.min(0, document.documentElement.clientWidth - 12 - rect.right));
      tooltip.style.marginLeft = `${shift}px`;
    };
    position();
    window.addEventListener("resize", position);
    return () => window.removeEventListener("resize", position);
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const close = (event) => { if (!root.current?.contains(event.target)) setOpen(false); };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, [open]);
  return <span className="whatsapp-field-help" ref={root} onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
    <button type="button" aria-label={`Help for ${label}`} aria-describedby={open ? id : undefined}
      onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
      onClick={(event) => { event.preventDefault(); setOpen(true); }}
      onKeyDown={(event) => { if (event.key === "Escape") { event.preventDefault(); setOpen(false); } }}>
      <IconInfoCircle size={16} aria-hidden="true" />
    </button>
    {open && <span id={id} role="tooltip" className="whatsapp-help-tooltip">{children}</span>}
  </span>;
}

export default function WhatsAppSetupGuide() {
  return <a className="whatsapp-meta-link" href="https://developers.facebook.com/apps/" target="_blank" rel="noopener noreferrer">
    Open Meta App Dashboard <IconExternalLink size={14} aria-hidden="true" />
  </a>;
}
