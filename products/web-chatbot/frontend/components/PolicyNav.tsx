"use client";

import Link from "next/link";
import { createContext, ReactNode, useContext } from "react";

/** Set by the dashboard's Help & policies view so links between policy pages switch its tabs instead of leaving the app. */
export const PolicyNavContext = createContext<((id: string) => void) | null>(null);

/** `id` is the policy page slug (help, terms, privacy, refund, cookies, data-deletion, contact). */
export function PolicyLink({ id, className, children }: { id: string; className?: string; children: ReactNode }) {
  const open = useContext(PolicyNavContext);
  if (open) {
    return (
      <button type="button" onClick={() => { open(id); window.scrollTo?.({ top: 0 }); }} className={`${className ?? ""} cursor-pointer text-left`}>
        {children}
      </button>
    );
  }
  return <Link href={`/${id}`} className={className}>{children}</Link>;
}
