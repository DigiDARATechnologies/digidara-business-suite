import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/** Shared page header for every page in the sidebar's ADMINISTRATION group. */
export function AdminHero({
  icon: Icon,
  title,
  description,
  actions,
}: {
  icon: LucideIcon;
  title: string;
  description: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="admin-hero">
      <span className="admin-hero-icon" aria-hidden="true">
        <Icon size={24} />
      </span>
      <div className="admin-hero-text">
        <span className="admin-eyebrow">Administration</span>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {actions && <div className="admin-hero-actions">{actions}</div>}
    </header>
  );
}

export type StatTone = "blue" | "violet" | "teal" | "amber" | "rose" | "sky";

export function AdminStat({
  icon: Icon,
  label,
  value,
  hint,
  tone = "blue",
}: {
  icon: LucideIcon;
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: StatTone;
}) {
  return (
    <article className={`admin-stat tone-${tone}`}>
      <span className="admin-stat-icon" aria-hidden="true">
        <Icon size={20} />
      </span>
      <div>
        <small>{label}</small>
        <strong>{value}</strong>
        {hint && <em>{hint}</em>}
      </div>
    </article>
  );
}

export function AdminSection({
  title,
  description,
  actions,
  children,
  className = "",
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`admin-section ${className}`}>
      <div className="admin-section-head">
        <div>
          <h2>{title}</h2>
          {description && <p>{description}</p>}
        </div>
        {actions}
      </div>
      <div className="admin-section-body">{children}</div>
    </section>
  );
}
