import "./VoiceBrand.css";

/** Voice AI product mark shared with bizdara.com/voiceai. */
export function VoiceBrand({ onDark = false }: { onDark?: boolean }) {
  return <span className={`voice-brand${onDark ? " voice-brand--on-dark" : ""}`} role="img" aria-label="BizDARA Voice AI">
    <svg viewBox="0 0 48 48" fill="none" aria-hidden="true">
      <path d="M10 8h28a6 6 0 016 6v16a6 6 0 01-6 6H25l-9 7v-7h-6a6 6 0 01-6-6V14a6 6 0 016-6z" stroke="currentColor" strokeWidth="3.2" strokeLinejoin="round"/>
      <path d="M16 15.5c0-.8.6-1.5 1.4-1.5h2.2c.7 0 1.2.4 1.4 1l.9 2.7c.2.6 0 1.2-.5 1.6l-1.2.9a9.5 9.5 0 004.3 4.3l.9-1.2c.4-.5 1-.7 1.6-.5l2.7.9c.6.2 1 .7 1 1.4v2.2c0 .8-.7 1.4-1.5 1.4C21.7 29.8 16 24.1 16 15.5z" fill="#006bfe" stroke="#006bfe" strokeWidth="1.2" strokeLinejoin="round"/>
      <path d="M29 14.5a6.5 6.5 0 014.5 4.5M29 10.5a10.5 10.5 0 017.5 7.5" stroke="#006bfe" strokeWidth="2.2" strokeLinecap="round"/>
      <circle cx="41" cy="9" r="4" fill="#ff8a00"/>
    </svg>
    <span className="voice-brand__name"><span className="voice-brand__company">BIZ<span>DARA</span></span><span className="voice-brand__product">Voice AI</span></span>
  </span>;
}
