import React from "react";

export default function LoadingState({ text = "Loading data..." }) {
  return (
    <div className="grid min-h-[220px] place-items-center rounded-2xl border border-[#DDD7E8] bg-white shadow-[0_8px_24px_rgba(40,31,63,0.05)]">
      <div className="text-center">
        <div className="mx-auto mb-4 h-9 w-9 animate-spin rounded-full border-[3px] border-[#DDD7E8] border-t-[#674BD8]" />
        <p className="text-sm font-medium text-[#696474]">{text}</p>
      </div>
    </div>
  );
}
