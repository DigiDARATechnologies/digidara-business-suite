/**
 * Customers' attachments are stored in the chat as short bracketed notes written by the backend
 * (media_policy.py, channel_runtime.py), for example
 *   [The visitor sent a photo with the caption "No". What it shows: ...]
 *   [The visitor sent a reel, which you cannot read. Link: https://...]
 * This turns them back into something a person can read at a glance.
 */

export type Marker =
  | { type: "picture"; what: "photo" | "sticker"; caption: string; description: string | null }
  | { type: "attachment"; what: "reel" | "post" | "story" | "video" | "voice" | "file" | "other"; label: string; detail: string; link: string | null }
  | { type: "location"; place: string; lat: number; lon: number }
  | { type: "contact"; text: string }
  | { type: "reaction"; emoji: string };

const PICTURE_READ = /^\[The visitor sent (a photo|a sticker)(?: with the caption "([\s\S]*?)")?\. What it shows: ([\s\S]*)\]$/;
const PICTURE_UNREAD = /^\[The visitor sent (a photo|a sticker|an image)(?: with the caption "([\s\S]*?)")?, which (?:could not be opened|you cannot read)\.\]$/;
const ATTACHMENT = /^\[The visitor sent (an? [^,(\]]+?)(?: \(([^)]*)\))?, which you cannot read\.(?: Link: (https:\/\/[^\s\]]+))?\]$/;
const LOCATION = /^\[The visitor shared a location: ([\s\S]*) \((-?\d+(?:\.\d+)?), (-?\d+(?:\.\d+)?)\)\.\]$/;
const CONTACT = /^\[The visitor shared a contact card[^:\]]*: ([\s\S]*)\.\]$/;
const CONTACT_EMPTY = /^\[The visitor shared a contact card with no readable details\.\]$/;
const REACTION = /^\[The visitor reacted to your last message with (.+)\.\]$/;

// A customer can type text that looks like one of these notes, so only links on Meta's own domains are offered.
const META_HOSTS = ["fbcdn.net", "cdninstagram.com", "instagram.com", "facebook.com", "fbsbx.com"];
function safeLink(url: string | undefined): string | null {
  if (!url) return null;
  try {
    const { protocol, hostname } = new URL(url);
    const ok = protocol === "https:" && META_HOSTS.some((h) => hostname === h || hostname.endsWith(`.${h}`));
    return ok ? url : null;
  } catch {
    return null;
  }
}

function attachmentKind(noun: string): { what: Extract<Marker, { type: "attachment" }>["what"]; label: string } {
  const n = noun.toLowerCase();
  if (n.includes("reel")) return { what: "reel", label: "Reel" };
  if (n.includes("post") || n.includes("share")) return { what: "post", label: "Shared post" };
  if (n.includes("story")) return { what: "story", label: "Story" };
  if (n.includes("video")) return { what: "video", label: "Video" };
  if (n.includes("voice") || n.includes("audio")) return { what: "voice", label: "Voice message" };
  if (n.includes("file") || n.includes("document")) return { what: "file", label: "File" };
  if (n.includes("location")) return { what: "other", label: "Location" };
  if (n.includes("contact")) return { what: "other", label: "Contact card" };
  return { what: "other", label: "Attachment" };
}

/** null = an ordinary text message. */
export function parseMarker(text: string): Marker | null {
  if (!text.startsWith("[The visitor ")) return null;
  let m = PICTURE_READ.exec(text);
  if (m) return { type: "picture", what: m[1] === "a sticker" ? "sticker" : "photo", caption: m[2] ?? "", description: m[3].trim() };
  m = PICTURE_UNREAD.exec(text);
  if (m) return { type: "picture", what: m[1] === "a sticker" ? "sticker" : "photo", caption: m[2] ?? "", description: null };
  m = LOCATION.exec(text);
  if (m) return { type: "location", place: m[1], lat: Number(m[2]), lon: Number(m[3]) };
  m = REACTION.exec(text);
  if (m) return { type: "reaction", emoji: m[1] };
  if (CONTACT_EMPTY.test(text)) return { type: "contact", text: "No readable details" };
  m = CONTACT.exec(text);
  if (m) return { type: "contact", text: m[1] };
  m = ATTACHMENT.exec(text);
  if (m) {
    const { what, label } = attachmentKind(m[1]);
    return { type: "attachment", what, label, detail: m[2] ?? "", link: safeLink(m[3]) };
  }
  return null;
}

/** One short line for the conversation list. */
export function previewOf(text: string): string {
  const marker = parseMarker(text);
  if (!marker) return text;
  switch (marker.type) {
    case "picture": return marker.what === "sticker" ? "🙂 Sticker" : `📷 Photo${marker.caption ? ` · ${marker.caption}` : ""}`;
    case "attachment": return `${{ reel: "🎞", post: "🔗", story: "🔗", video: "🎬", voice: "🎤", file: "📄", other: "📎" }[marker.what]} ${marker.label}`;
    case "location": return "📍 Location";
    case "contact": return "👤 Contact card";
    case "reaction": return `${marker.emoji} Reaction`;
  }
}
