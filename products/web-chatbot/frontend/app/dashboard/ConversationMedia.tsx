"use client";

import { useEffect, useState } from "react";
import { fetchMediaBlob, TranscriptMessage } from "../../lib/conversations";
import { Marker, parseMarker } from "../../lib/messageMarkers";

/** Does this message need more than plain text (a picture, or a note about a reel, location, file...)? */
export function hasRichContent(m: TranscriptMessage): boolean {
  return Boolean(m.media?.length) || (m.sender === "visitor" && parseMarker(m.text) !== null);
}

/** A picture the customer sent. The file sits behind the login, so it is fetched with the token. */
function AuthImage({ token, id, alt, onOpen }: { token: string | null; id: string; alt: string; onOpen: (url: string) => void }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    let objectUrl = "";
    fetchMediaBlob(token, id)
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch(() => { if (!cancelled) setFailed(true); });
    return () => { cancelled = true; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [token, id]);

  if (failed) return <p className="text-xs text-slate-400">The picture could not be loaded.</p>;
  if (!url) return <div className="h-40 w-56 animate-pulse rounded-xl bg-slate-100" aria-label="Loading picture" />;
  return (
    <button type="button" onClick={() => onOpen(url)} className="block overflow-hidden rounded-xl border border-slate-200 transition hover:opacity-90" aria-label="Open picture">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={url} alt={alt} className="max-h-72 max-w-full object-contain" style={{ maxWidth: "16rem" }} />
    </button>
  );
}

function Lightbox({ url, onClose }: { url: string; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4" role="dialog" aria-modal="true" aria-label="Picture" onClick={onClose}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={url} alt="" className="max-h-[90vh] max-w-[92vw] rounded-lg object-contain shadow-2xl" />
      <button type="button" onClick={onClose} className="absolute right-4 top-4 rounded-full bg-white/90 px-3 py-1 text-sm font-semibold text-slate-700">Close</button>
    </div>
  );
}

const ICONS: Record<string, string> = { reel: "🎞", post: "🔗", story: "🔗", video: "🎬", voice: "🎤", file: "📄", other: "📎" };

function Note({ children }: { children: React.ReactNode }) {
  return <p className="text-xs text-slate-400">{children}</p>;
}

function MarkerCard({ marker }: { marker: Exclude<Marker, { type: "picture" }> }) {
  if (marker.type === "reaction") {
    return <p className="text-sm text-slate-600"><span className="mr-1 text-2xl align-middle">{marker.emoji}</span>reacted to the last message</p>;
  }
  if (marker.type === "location") {
    return (
      <div className="flex flex-col gap-1">
        <p className="font-medium">📍 {marker.place}</p>
        <a href={`https://www.google.com/maps?q=${marker.lat},${marker.lon}`} target="_blank" rel="noopener noreferrer" className="text-xs font-semibold text-indigo-600 hover:text-indigo-800">Open in Maps ↗</a>
      </div>
    );
  }
  if (marker.type === "contact") {
    return (
      <div className="flex flex-col gap-1">
        <p className="font-medium">👤 Contact card</p>
        {marker.text.split("; ").map((card) => <p key={card} className="text-sm text-slate-600">{card.split(" / ").join(" · ")}</p>)}
      </div>
    );
  }
  const playable = marker.what === "voice" || marker.what === "video";
  return (
    <div className="flex flex-col gap-1">
      <p className="font-medium">{ICONS[marker.what]} {marker.label}{marker.detail ? ` · ${marker.detail}` : ""}</p>
      {marker.link && <a href={marker.link} target="_blank" rel="noopener noreferrer" className="text-xs font-semibold text-indigo-600 hover:text-indigo-800">Open {marker.label.toLowerCase()} ↗</a>}
      {playable && <Note>Can&apos;t be played here yet.</Note>}
    </div>
  );
}

/** What a customer's message looks like in the chat when it is more than plain text. */
export function MessageContent({ message, token }: { message: TranscriptMessage; token: string | null }) {
  const [open, setOpen] = useState<string | null>(null);
  const marker = message.sender === "visitor" ? parseMarker(message.text) : null;
  const pictures = message.media ?? [];

  if (pictures.length > 0 || marker?.type === "picture") {
    const what = marker?.type === "picture" ? marker : null;
    const noun = what?.what === "sticker" || pictures[0]?.kind === "sticker" ? "Sticker" : "Photo";
    return (
      <div className="flex flex-col gap-2">
        {pictures.map((p) => <AuthImage key={p.id} token={token} id={p.id} alt={noun} onOpen={setOpen} />)}
        {pictures.length === 0 && <p className="font-medium">{noun === "Sticker" ? "🙂" : "📷"} {noun}</p>}
        {what?.caption && <p>{what.caption}</p>}
        {pictures.length === 0 && <Note>The picture itself wasn&apos;t kept (it was sent before pictures were saved).</Note>}
        {what?.description ? (
          <details className="text-xs text-slate-500">
            <summary className="cursor-pointer select-none font-semibold text-slate-500">What the AI understood</summary>
            <p className="mt-1 whitespace-pre-wrap leading-5">{what.description}</p>
          </details>
        ) : !what ? (
          <details className="text-xs text-slate-500">
            <summary className="cursor-pointer select-none font-semibold text-slate-500">Details</summary>
            <p className="mt-1 whitespace-pre-wrap leading-5">{message.text}</p>
          </details>
        ) : null}
        {open && <Lightbox url={open} onClose={() => setOpen(null)} />}
      </div>
    );
  }
  return marker ? <MarkerCard marker={marker} /> : null; // a picture marker was handled above
}
