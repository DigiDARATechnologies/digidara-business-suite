import "./BizBrand.css";
import { UserCog } from "lucide-react";

/** DigiDARA People official brand mark and typography */
export function BizBrand({ 
  onDark = false, 
  markOnly = false, 
  className = "" 
}: { 
  onDark?: boolean; 
  markOnly?: boolean; 
  className?: string;
}) {
  return (
    <span 
      className={`biz-brand inline-flex items-center gap-2.5 ${onDark ? "biz-brand--on-dark" : ""} ${className}`} 
      role="img" 
      aria-label="DigiDARA People"
    >
      <span className="biz-brand__icon w-9 h-9 rounded-xl flex items-center justify-center shrink-0 bg-[#E0F7F6] dark:bg-teal-950/60 border border-teal-200/70 dark:border-teal-800/50 shadow-xs transition-colors">
        <UserCog className="w-5 h-5 text-teal-600 dark:text-teal-400 stroke-[2.2]" />
      </span>
      {!markOnly && (
        <span className="biz-brand__name flex flex-col justify-center leading-none text-left">
          <span className="biz-brand__company text-[10px] font-bold tracking-widest uppercase text-text-muted">
            DIGI<span className="text-teal-600 dark:text-teal-400">DARA</span>
          </span>
          <span className="biz-brand__product text-[16px] font-extrabold tracking-tight text-text-primary">
            People
          </span>
        </span>
      )}
    </span>
  );
}
