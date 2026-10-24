export default function HoverExplanation({ children, className = "" }) {
  if (!children) return null;

  return <span className={`hover-explanation hover-explanation-tooltip ${className}`.trim()} role="tooltip">{children}</span>;
}
