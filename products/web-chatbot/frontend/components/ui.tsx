import { useId, ButtonHTMLAttributes, InputHTMLAttributes, LabelHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";
import { SYSTEM_PROMPT_EXAMPLES } from "../lib/agents";

const fieldClass =
  "w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-400";

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  const { className = "", ...rest } = props;
  return <input className={`${fieldClass} ${className}`} {...rest} />;
}

export function Textarea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const { className = "", ...rest } = props;
  return <textarea className={`${fieldClass} ${className}`} {...rest} />;
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  const { className = "", ...rest } = props;
  return (
    <div className="relative">
      <select className={`${fieldClass} appearance-none pr-9 ${className}`} {...rest} />
      <svg
        className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
        viewBox="0 0 20 20"
        fill="currentColor"
      >
        <path
          fillRule="evenodd"
          d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z"
          clipRule="evenodd"
        />
      </svg>
    </div>
  );
}

export function Label(props: LabelHTMLAttributes<HTMLLabelElement>) {
  const { className = "", ...rest } = props;
  return <label className={`mb-1.5 block text-sm font-medium text-slate-700 ${className}`} {...rest} />;
}

export function FieldError({ children }: { children?: ReactNode }) {
  if (!children) return null;
  return (
    <p className="flex items-center gap-1.5 text-sm text-red-600">
      <svg className="h-4 w-4 shrink-0" viewBox="0 0 20 20" fill="currentColor">
        <path
          fillRule="evenodd"
          d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495zM10 6a.75.75 0 01.75.75v3.5a.75.75 0 01-1.5 0v-3.5A.75.75 0 0110 6zm0 8a1 1 0 100-2 1 1 0 000 2z"
          clipRule="evenodd"
        />
      </svg>
      {children}
    </p>
  );
}

// Clickable example templates for the System Prompt field — most business
// owners have never written one before, so a faint textarea placeholder
// isn't enough (it vanishes the moment they click in). Clicking a chip
// replaces the field with that full example, ready to edit.
export function SystemPromptExamples({ onPick }: { onPick: (text: string) => void }) {
  return (
    <div className="mt-2 flex flex-col gap-1.5">
      <p className="text-xs text-slate-400">Not sure what to write? Start from an example, then edit it for your business:</p>
      <div className="flex flex-wrap gap-1.5">
        {SYSTEM_PROMPT_EXAMPLES.map((ex) => (
          <button
            key={ex.label}
            type="button"
            title={ex.text}
            onClick={() => onPick(ex.text)}
            className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-600 transition hover:border-indigo-300 hover:bg-indigo-100"
          >
            {ex.label}
          </button>
        ))}
      </div>
    </div>
  );
}

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "bg-gradient-to-b from-indigo-500 to-indigo-600 text-white shadow-md shadow-indigo-600/25 hover:shadow-lg hover:shadow-indigo-600/30 hover:from-indigo-500 hover:to-indigo-700 active:scale-[0.98]",
  secondary:
    "border border-slate-200 bg-white text-slate-700 shadow-sm hover:border-slate-300 hover:bg-slate-50 active:scale-[0.98]",
  ghost: "text-slate-600 hover:bg-slate-100 active:scale-[0.98]",
  danger: "text-red-600 hover:bg-red-50 active:scale-[0.98]",
};

// Exposed so links that should look like buttons (e.g. wrapped in next/link)
// can apply the same classes to their own <a> instead of nesting a <button>.
export function buttonClasses(variant: ButtonVariant = "primary", className = ""): string {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition duration-150 focus:outline-none focus-visible:ring-4 focus-visible:ring-indigo-500/30 disabled:cursor-not-allowed disabled:opacity-60 disabled:active:scale-100";
  return `${base} ${BUTTON_VARIANTS[variant]} ${className}`;
}

export function Button(
  props: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant; loading?: boolean }
) {
  const { variant = "primary", loading, className = "", children, disabled, ...rest } = props;
  return (
    <button className={buttonClasses(variant, className)} disabled={disabled || loading} {...rest}>
      {loading && <Spinner />}
      {children}
    </button>
  );
}

export function Spinner({ className = "" }: { className?: string }) {
  return (
    <svg className={`h-4 w-4 animate-spin ${className}`} viewBox="0 0 24 24" fill="none">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
    </svg>
  );
}

export function Card(props: { className?: string; children: ReactNode }) {
  const { className = "", children } = props;
  return (
    <div
      className={`rounded-2xl border border-slate-200/80 bg-white shadow-sm shadow-slate-900/[0.03] transition ${className}`}
    >
      {children}
    </div>
  );
}

const CHANNEL_STYLES: Record<string, string> = {
  website: "bg-indigo-50 text-indigo-600 ring-indigo-200",
  whatsapp: "bg-emerald-50 text-emerald-600 ring-emerald-200",
  messenger: "bg-blue-50 text-blue-600 ring-blue-200",
  instagram: "bg-pink-50 text-pink-600 ring-pink-200",
};

export function IconGlobe({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="24" cy="24" r="23" fill="#4F46E5" />
      <circle cx="24" cy="24" r="16" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" />
      <ellipse cx="24" cy="24" rx="7.5" ry="16" stroke="#FFFFFF" strokeWidth="2.5" />
      <path d="M8.5 24h31" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" />
      <path d="M12 16h24" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" strokeOpacity="0.9" />
      <path d="M12 32h24" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" strokeOpacity="0.9" />
    </svg>
  );
}

export function IconWhatsApp({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="24" cy="24" r="23" fill="#25D366" />
      <path
        fill="#FFFFFF"
        fillRule="evenodd"
        clipRule="evenodd"
        d="M24 9.5C16.007 9.5 9.5 16.007 9.5 24c0 2.812.805 5.438 2.215 7.643L10 38l6.55-1.718A14.364 14.364 0 0024 38.5c7.993 0 14.5-6.507 14.5-14.5S31.993 9.5 24 9.5zm0 26.544c-2.395 0-4.63-.733-6.48-1.986l-.464-.313-4.28 1.122 1.142-4.172-.303-.482A11.964 11.964 0 0112.04 24c0-6.606 5.374-11.98 11.98-11.98 6.606 0 11.98 5.374 11.98 11.98 0 6.606-5.374 11.98-11.98 11.98zm6.58-8.995c-.361-.18-2.135-1.054-2.466-1.174-.33-.12-.571-.18-.812.18-.24.361-.933 1.174-1.144 1.414-.21.241-.421.271-.782.09-.36-.18-1.523-.561-2.9-1.789-1.072-.956-1.796-2.138-2.007-2.499-.21-.361-.023-.556.158-.735.163-.162.361-.421.541-.632.18-.21.24-.361.361-.602.12-.24.06-.451-.03-.632-.09-.18-.812-1.956-1.113-2.678-.293-.703-.59-.607-.811-.618-.21-.011-.451-.013-.692-.013-.24 0-.632.09-.963.451-.33.361-1.263 1.234-1.263 3.011 0 1.777 1.293 3.493 1.474 3.734.18.241 2.545 3.886 6.166 5.447.862.372 1.534.594 2.057.76.864.275 1.651.236 2.274.143.694-.103 2.135-.873 2.436-1.716.3-.843.3-1.565.21-1.716-.09-.151-.33-.241-.691-.421z"
      />
    </svg>
  );
}

export function IconInstagram({ className = "h-5 w-5" }: { className?: string }) {
  // unique ids per instance: a shared id breaks every copy when the first one sits in a hidden (display:none) element
  const uid = useId().replace(/:/g, "");
  const corner = `ig-corner-${uid}`;
  const top = `ig-top-${uid}`;
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <radialGradient id={corner} cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(7 41) rotate(-45) scale(40)">
          <stop offset="0%" stopColor="#FFDD55" />
          <stop offset="25%" stopColor="#FF543E" />
          <stop offset="65%" stopColor="#C837AB" />
        </radialGradient>
        <radialGradient id={top} cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(41 7) rotate(135) scale(40)">
          <stop offset="0%" stopColor="#3771C8" />
          <stop offset="45%" stopColor="#6038B3" />
          <stop offset="100%" stopColor="#C837AB" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="48" height="48" rx="13" fill={`url(#${corner})`} />
      <rect width="48" height="48" rx="13" fill={`url(#${top})`} />
      <rect x="11.5" y="11.5" width="25" height="25" rx="7.5" stroke="#FFFFFF" strokeWidth="2.8" />
      <circle cx="24" cy="24" r="6.2" stroke="#FFFFFF" strokeWidth="2.8" />
      <circle cx="31.2" cy="16.8" r="1.6" fill="#FFFFFF" />
    </svg>
  );
}

export function IconMessenger({ className = "h-5 w-5" }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const grad = `fb-msg-${uid}`;
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id={grad} x1="0" y1="48" x2="48" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#006AFF" />
          <stop offset="45%" stopColor="#0084FF" />
          <stop offset="70%" stopColor="#A033FF" />
          <stop offset="100%" stopColor="#FF5280" />
        </linearGradient>
      </defs>
      <circle cx="24" cy="24" r="23" fill={`url(#${grad})`} />
      <path
        fill="#FFFFFF"
        fillRule="evenodd"
        clipRule="evenodd"
        d="M24 10C15.992 10 9.5 15.938 9.5 23.26c0 4.172 2.11 7.9 5.427 10.254V38l4.985-2.736c1.294.359 2.666.552 4.088.552 8.008 0 14.5-5.938 14.5-13.26S32.008 10 24 10zm1.412 17.854l-3.655-3.9-7.135 3.9 7.85-8.337 3.745 3.9 7.045-3.9-7.85 8.337z"
      />
    </svg>
  );
}

export function IconFacebook({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="24" cy="24" r="23" fill="#1877F2" />
      <path
        fill="#FFFFFF"
        d="M30 25.5l.8-5.5h-5.3v-3.6c0-1.5.7-3 3.1-3H31V8.2c-.5-.1-1.8-.2-3.1-.2-5.7 0-9.4 3.5-9.4 9.7V20H13v5.5h5.5V41h6.6V25.5H30z"
      />
    </svg>
  );
}

export function ChannelIcon({ channel, className = "h-4 w-4" }: { channel: string; className?: string }) {
  switch (channel.toLowerCase()) {
    case "whatsapp":
      return <IconWhatsApp className={className} />;
    case "instagram":
      return <IconInstagram className={className} />;
    case "messenger":
      return <IconMessenger className={className} />;
    case "facebook":
      return <IconFacebook className={className} />;
    default:
      return <IconGlobe className={className} />;
  }
}

export function ChannelBadge({ channel, label }: { channel: string; label: string }) {
  const style = CHANNEL_STYLES[channel] ?? "bg-slate-100 text-slate-600 ring-slate-200";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${style}`}>
      <ChannelIcon channel={channel} className="h-3.5 w-3.5 shrink-0" />
      {label}
    </span>
  );
}

export function Logo({
  className = "",
  light = false,
  size = "md",
}: {
  className?: string;
  light?: boolean;
  size?: "sm" | "md" | "lg";
}) {
  const imgSize = size === "sm" ? "h-6 w-6" : size === "lg" ? "h-10 w-10" : "h-8 w-8";
  const textSize = size === "sm" ? "text-xs" : size === "lg" ? "text-base font-black" : "text-sm font-bold";

  return (
    <div className={`flex items-center gap-2.5 ${className}`}>
      <img
        src="/dilogo.png"
        alt="Digidara"
        className={`${imgSize} rounded-full object-contain drop-shadow-md`}
      />
      <span className={`${textSize} tracking-wider ${light ? "text-white" : "text-slate-900"}`}>
        DIGIDARA
      </span>
    </div>
  );
}

