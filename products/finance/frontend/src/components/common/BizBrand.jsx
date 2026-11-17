import "./BizBrand.css";
/** BizDARA Finance product mark, styled like the BizDARA Voice AI brand. */
export function BizBrand({ onDark = false, markOnly = false, className = "" }) {
  return (
    <span className={`biz-brand${onDark ? " biz-brand--on-dark" : ""} ${className}`} role="img" aria-label="BizDARA Finance">
      <svg viewBox="0 0 48 48" fill="none" aria-hidden="true">
        <rect x="4" y="7" width="38" height="36" rx="7" stroke="currentColor" strokeWidth="3.2" />
        <path d="M13 34V27M20 34V21M27 34V24M34 34V16" stroke="#006bfe" strokeWidth="3.4" strokeLinecap="round" />
        <circle cx="41" cy="9" r="4" fill="#ff8a00" />
      </svg>
      {!markOnly && (
        <span className="biz-brand__name">
          <span className="biz-brand__company">BIZ<span>DARA</span></span>
          <span className="biz-brand__product">Finance</span>
        </span>
      )}
    </span>
  );
}
