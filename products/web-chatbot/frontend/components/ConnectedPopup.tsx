"use client";

import { useEffect, useState } from "react";

const RATING_KEY = "digidara_automation_rating";
const LABELS = ["", "Poor", "Fair", "Good", "Very good", "Excellent"];

function readRating(): number {
  try {
    return Number(localStorage.getItem(RATING_KEY)) || 0;
  } catch {
    return 0;
  }
}

/** Shown right after a channel (WhatsApp / Instagram / Messenger) is connected:
 *  celebrates, nudges the owner to start using the automation, and asks for a 1-5 star rating. */
export default function ConnectedPopup({
  channel,
  onClose,
  onBackToAgents,
}: {
  channel: string;
  onClose: () => void;
  onBackToAgents?: () => void;
}) {
  const [rating, setRating] = useState(0);
  const [hover, setHover] = useState(0);
  const [submitted, setSubmitted] = useState(false);

  useEffect(() => {
    const previous = readRating();
    if (previous) {
      setRating(previous);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  function submit(value: number) {
    setRating(value);
    setSubmitted(true);
    try {
      localStorage.setItem(RATING_KEY, String(value));
    } catch {
      /* the thank-you still shows; the rating just isn't remembered */
    }
  }

  const shown = hover || rating;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="connected-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md animate-fade-in-up rounded-2xl border border-slate-200 bg-white p-7 text-center shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
          <svg className="h-7 w-7" viewBox="0 0 20 20" fill="currentColor">
            <path
              fillRule="evenodd"
              d="M16.704 5.29a1 1 0 010 1.42l-7.25 7.25a1 1 0 01-1.42 0L3.296 9.22a1 1 0 011.42-1.42l4.03 4.03 6.54-6.54a1 1 0 011.418 0z"
              clipRule="evenodd"
            />
          </svg>
        </div>

        <h3 id="connected-title" className="text-xl font-bold text-slate-900">
          {channel} is connected!
        </h3>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Your AI agent is now live on {channel}. Use your automation to answer customers instantly, capture leads and
          grow your business around the clock.
        </p>

        <div className="mt-6 border-t border-slate-100 pt-5">
          {submitted ? (
            <p className="text-sm font-semibold text-emerald-600">Thank you for rating us {rating}/5!</p>
          ) : (
            <>
              <p className="text-sm font-medium text-slate-700">How was your setup experience?</p>
              <div className="mt-3 flex justify-center gap-1.5" onMouseLeave={() => setHover(0)}>
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    aria-label={`${n} star${n > 1 ? "s" : ""}`}
                    onMouseEnter={() => setHover(n)}
                    onClick={() => submit(n)}
                    className="rounded p-0.5 transition hover:scale-110 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-400"
                  >
                    <svg
                      className={`h-9 w-9 ${n <= shown ? "text-amber-400" : "text-slate-300"}`}
                      viewBox="0 0 20 20"
                      fill="currentColor"
                    >
                      <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                    </svg>
                  </button>
                ))}
              </div>
              <p className="mt-2 h-4 text-xs text-slate-500">{LABELS[shown]}</p>
            </>
          )}
        </div>

        <div className="mt-5 flex flex-col gap-2 sm:flex-row">
          {onBackToAgents && (
            <button
              type="button"
              onClick={onBackToAgents}
              className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              ← Back to agents
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="flex-1 rounded-xl bg-gradient-to-r from-indigo-500 to-fuchsia-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-indigo-500/25 transition hover:-translate-y-px"
          >
            Start using my automation
          </button>
        </div>
      </div>
    </div>
  );
}
