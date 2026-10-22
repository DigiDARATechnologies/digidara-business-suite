import { IconHelpCircle } from "@tabler/icons-react";

export default function ContextHelp({ label, children, align = "left" }) {
  return <span className={`context-help context-help-${align}`} tabIndex="0" aria-label={label}>
    <IconHelpCircle size={17} aria-hidden="true" />
    <span className="context-help-popup" role="tooltip"><strong>{label}</strong>{children}</span>
  </span>;
}
