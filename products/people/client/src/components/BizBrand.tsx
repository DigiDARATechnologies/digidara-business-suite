import "./BizBrand.css";
/** BizDARA People mark: the same icon and colour bizdara.com uses for this product. */
export function BizBrand({ onDark = false, markOnly = false, className = "" }: { onDark?: boolean; markOnly?: boolean; className?: string }) {
  return (
    <span className={`biz-brand${onDark ? " biz-brand--on-dark" : ""} ${className}`} role="img" aria-label="BizDARA People">
      <span className="biz-brand__icon" style={{ color: "#14b8a6", background: "#14b8a61f" }}>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="18" cy="15" r="3" />
          <circle cx="9" cy="7" r="4" />
          <path d="M10 15H6a4 4 0 0 0-4 4v2" />
          <path d="m21.7 16.4-.9-.3" /><path d="m15.2 13.9-.9-.3" /><path d="m16.6 18.7.3-.9" /><path d="m19.1 12.2.3-.9" />
          <path d="m19.6 18.7-.4-1" /><path d="m16.8 12.3-.4-1" /><path d="m14.3 16.6 1-.4" /><path d="m20.7 13.8 1-.4" />
        </svg>
      </span>
      {!markOnly && (
        <span className="biz-brand__name">
          <span className="biz-brand__company">BIZ<span>DARA</span></span>
          <span className="biz-brand__product">People</span>
        </span>
      )}
    </span>
  );
}
