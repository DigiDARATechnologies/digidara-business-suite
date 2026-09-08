import React from "react";

export default function DataTable({ children, className = "", scroll = true }) {
  return (
    <section className={`overflow-hidden rounded-2xl border border-[#D9DCE6] bg-white shadow-[0_8px_24px_rgba(23,23,37,0.07)] ${className}`}>
      <div className={scroll ? "overflow-x-auto" : "overflow-visible"}>{children}</div>
    </section>
  );
}
