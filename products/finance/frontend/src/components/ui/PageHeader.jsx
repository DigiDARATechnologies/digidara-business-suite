import React from "react";
import { motion } from "framer-motion";

export default function PageHeader({ eyebrow, title, description, actions }) {
  return (
    <motion.header
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
      className="relative overflow-hidden rounded-[22px] border border-slate-200 bg-[#101828] px-4 py-5 text-white shadow-[0_22px_55px_-35px_rgba(16,24,40,0.75)] sm:px-6 sm:py-6"
    >
      <div className="pointer-events-none absolute inset-y-0 right-0 w-2/5 bg-[linear-gradient(135deg,rgba(91,63,230,0.16),rgba(22,128,95,0.16))]" />
      <div className="relative flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
        <div className="min-w-0 max-w-4xl">
          {eyebrow && <p className="inline-flex rounded-full border border-white/15 bg-white/10 px-2.5 py-1 text-[11px] font-semibold text-white">{eyebrow}</p>}
          <h1 className="mt-3 text-2xl font-bold leading-tight tracking-tight text-white sm:text-3xl">{title}</h1>
          {description && <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-300 sm:text-base">{description}</p>}
        </div>
        {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </motion.header>
  );
}
