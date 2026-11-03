"use client";

import { useEffect, useRef, useState } from "react";
import type { Plan } from "../lib/billing";

const NAMES: Record<string, string> = {
  website: "Website chat", whatsapp: "WhatsApp", instagram: "Instagram", messenger: "Messenger",
};

export default function BillingPlatformDialog({ plan, initial, onClose, onContinue }: {
  plan: Plan;
  initial: string[];
  onClose: () => void;
  onContinue: (channels: string[]) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [selected, setSelected] = useState(() => initial.filter((c) => plan.allowed_channels.includes(c)).slice(0, plan.channel_limit));

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => { if (element?.open) element.close(); };
  }, []);

  return (
    <dialog ref={dialog} aria-labelledby="platform-dialog-title" aria-describedby="platform-dialog-description"
      onCancel={onClose}
      className="m-auto w-[calc(100%_-_2rem)] max-h-[85vh] overflow-y-auto max-w-lg rounded-2xl border border-line bg-surface p-6 text-fg shadow-2xl backdrop:bg-black/60">
      <form onSubmit={(event) => { event.preventDefault(); if (selected.length === plan.channel_limit) onContinue(selected); }}>
        <div className="flex items-center justify-between gap-4">
          <h2 id="platform-dialog-title" className="text-xl font-bold">Choose platforms for {plan.label}</h2>
          <button type="button" onClick={onClose} aria-label="Close platform selection" className="rounded-lg px-3 py-2 text-fg-2">Close</button>
        </div>
        <p id="platform-dialog-description" className="mt-3 text-sm text-fg-2">
          Select exactly {plan.channel_limit} platform{plan.channel_limit === 1 ? "" : "s"} to continue to payment.
        </p>
        <fieldset className="mt-5 grid gap-3">
          <legend className="sr-only">Included platforms</legend>
          {plan.allowed_channels.map((channel) => (
            <label key={channel} className="flex items-center gap-3 rounded-xl border border-line p-4">
              <input type="checkbox" checked={selected.includes(channel)}
                disabled={!selected.includes(channel) && selected.length >= plan.channel_limit}
                onChange={(event) => { const checked = event.target.checked; setSelected((current) => checked ? [...current, channel] : current.filter((c) => c !== channel)); }} />
              {NAMES[channel] || channel}
            </label>
          ))}
        </fieldset>
        <p className="mt-4 text-sm text-fg-2" aria-live="polite">{selected.length} of {plan.channel_limit} selected</p>
        <div className="mt-6 flex justify-end gap-3">
          <button type="button" onClick={onClose} className="rounded-xl border border-line px-4 py-3 font-semibold">Back</button>
          <button type="submit" disabled={selected.length !== plan.channel_limit}
            className="rounded-xl bg-indigo-600 px-5 py-3 font-bold text-white disabled:cursor-not-allowed disabled:opacity-40">Continue to payment</button>
        </div>
      </form>
    </dialog>
  );
}
