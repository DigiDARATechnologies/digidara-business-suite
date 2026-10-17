import React from "react";

export default function ActionButton({ children, icon: Icon, variant = "primary", className = "", ...props }) {
  const variants = {
    primary: "bg-[var(--product-primary)] text-white shadow-[0_5px_14px_rgba(91,63,230,0.24)] hover:bg-[var(--product-primary-strong)]",
    secondary: "border border-[var(--product-border)] bg-[var(--product-surface-light)] text-[var(--product-text-on-light)] shadow-sm hover:border-[#AEB3C0] hover:bg-[#F8F9FC]",
    danger: "border border-[#E9BBC2] bg-[#FFF1F3] text-[#B52F42] hover:bg-[#FBE4E7]",
    warning: "border border-[#E8CB93] bg-[#FFF7E8] text-[#94600F] hover:bg-[#FDEED1]",
    success: "border border-[#A9D7C8] bg-[#EAF7F2] text-[#126B50] hover:bg-[#DDF1E9]",
    ghost: "bg-transparent text-[var(--product-text-muted)] hover:bg-[#ECEEF3] hover:text-[var(--product-text)]",
  };
  return (
    <button className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--product-primary)]/40 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-55 ${variants[variant] || variants.primary} ${className}`} {...props}>
      {Icon && <Icon size={16} />}
      {children}
    </button>
  );
}
