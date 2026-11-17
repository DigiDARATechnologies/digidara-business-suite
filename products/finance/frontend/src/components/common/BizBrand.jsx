import "./BizBrand.css";
/** BizDARA Finance mark: the same icon and colour bizdara.com uses for this product. */
export function BizBrand({ onDark = false, markOnly = false, className = "" }) {
  return (
    <span className={`biz-brand${onDark ? " biz-brand--on-dark" : ""} ${className}`} role="img" aria-label="BizDARA Finance">
      <span className="biz-brand__icon" style={{ color: "#eab308", background: "#eab3081f" }}>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1" />
          <path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4" />
        </svg>
      </span>
      {!markOnly && (
        <span className="biz-brand__name">
          <span className="biz-brand__company">BIZ<span>DARA</span></span>
          <span className="biz-brand__product">Finance</span>
        </span>
      )}
    </span>
  );
}
