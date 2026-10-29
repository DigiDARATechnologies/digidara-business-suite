/** The "BizDARA Automation" product lockup (line-art mark + two-line name), the same one shown in the landing page's
 *  product bar. `onDark` swaps the navy parts for white so it reads on the dark dashboard sidebar. */
export function AutomationLockup({ onDark = false, className = "" }: { onDark?: boolean; className?: string }) {
  const ink = onDark ? "#ffffff" : "#0b2058";
  const blue = onDark ? "#5aa2ff" : "#006bfe";
  return (
    <span className={`inline-flex items-center gap-3 ${className}`} aria-label="BizDARA Automation">
      <svg className="h-11 w-11 shrink-0" viewBox="0 0 48 48" fill="none" aria-hidden>
        <path d="M10 8h28a6 6 0 016 6v16a6 6 0 01-6 6H25l-9 7v-7h-6a6 6 0 01-6-6V14a6 6 0 016-6z" stroke={ink} strokeWidth="3.2" strokeLinejoin="round" />
        <path d="M26 14l-8 11h6l-2 8 9-12h-6l1-7z" fill={blue} stroke={blue} strokeWidth="1.6" strokeLinejoin="round" />
        <circle cx="41" cy="9" r="4" fill="#ff8a00" />
      </svg>
      <span className="grid gap-[3px] leading-none">
        <span className="flex text-[12.5px] font-black uppercase tracking-[0.16em]"><span style={{ color: ink }}>BIZ</span><span style={{ color: blue }}>DARA</span></span>
        <span className="text-[24px] font-extrabold tracking-[-0.03em]" style={{ color: ink }}>Automation</span>
      </span>
    </span>
  );
}
