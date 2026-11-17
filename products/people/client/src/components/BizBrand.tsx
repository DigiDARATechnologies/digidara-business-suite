import "./BizBrand.css";
/** BizDARA People product mark, styled like the BizDARA Voice AI brand. */
export function BizBrand({ onDark = false, markOnly = false, className = "" }: { onDark?: boolean; markOnly?: boolean; className?: string }) {
  return (
    <span className={`biz-brand${onDark ? " biz-brand--on-dark" : ""} ${className}`} role="img" aria-label="BizDARA People">
      <svg viewBox="0 0 48 48" fill="none" aria-hidden="true">
        <rect x="4" y="7" width="38" height="36" rx="7" stroke="currentColor" strokeWidth="3.2" />
        <circle cx="18" cy="20" r="4.5" fill="#006bfe" />
        <circle cx="30" cy="22" r="3.6" fill="#006bfe" />
        <path d="M10 35c.8-5 4-7.5 8-7.5s7.2 2.5 8 7.5M25 35c.5-3.8 2.6-5.6 5-5.6s4.5 1.8 5 5.6" stroke="#006bfe" strokeWidth="2.8" strokeLinecap="round" />
        <circle cx="41" cy="9" r="4" fill="#ff8a00" />
      </svg>
      {!markOnly && (
        <span className="biz-brand__name">
          <span className="biz-brand__company">BIZ<span>DARA</span></span>
          <span className="biz-brand__product">People</span>
        </span>
      )}
    </span>
  );
}
