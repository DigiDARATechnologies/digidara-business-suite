import Link from "next/link";
import { GRADIENT_TEXT, Icon, SECONDARY_BTN, SectionHeading } from "./parts";

// Home-page section for Instagram comment automation. It is labelled "Coming soon" because the feature is
// switched off for customers until Instagram approves comment access for the app.
const FLOW = [
  { n: "1", title: "Customer comments", text: "“Price?” under your Instagram reel or Facebook post.", tone: "bg-slate-100 text-slate-700" },
  { n: "2", title: "AI replies publicly", text: "“Thanks! Check your DM 📩”", tone: "bg-indigo-100 text-indigo-700" },
  { n: "3", title: "Private message", text: "The details you wrote for that reel.", tone: "bg-fuchsia-100 text-fuchsia-700" },
  { n: "4", title: "Follow first (Instagram)", text: "Details unlock once they follow you.", tone: "bg-emerald-100 text-emerald-700" },
];

const POINTS = [
  "Choose one reel or post, or all of them",
  "Trigger words like “price”, “info” or “link”",
  "A different message for every reel",
  "Every commenter becomes a lead in your inbox",
];

const CHANNELS = [
  {
    href: "/instagramai", name: "Instagram Comment-to-DM", tone: "bg-gradient-to-br from-pink-500 to-orange-500",
    text: "Reply to reel comments and DM the details. Optionally ask people to follow you first.",
    icon: <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}><rect x="3" y="3" width="18" height="18" rx="5" /><circle cx="12" cy="12" r="4" /><circle cx="17.5" cy="6.5" r="1" fill="currentColor" /></svg>,
  },
  {
    href: "/facebookai", name: "Facebook Comment-to-DM", tone: "bg-gradient-to-br from-blue-500 to-indigo-600",
    text: "Reply to comments on your Page posts and message the details privately.",
    icon: <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}><path strokeLinecap="round" strokeLinejoin="round" d="M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z" /></svg>,
  },
];

export function CommentAutomationSection() {
  return (
    <section id="comment-automation" className="zl-tint relative z-10 scroll-mt-32 py-24">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <SectionHeading
          eyebrow="Instagram & Facebook · Coming soon"
          title={<>Turn comments into <span className={GRADIENT_TEXT}>customers</span></>}
          subtitle="When someone comments on your reel or post, your AI replies under the comment and sends them the right details in a private message."
        />
        <div className="grid items-stretch gap-5 md:grid-cols-4">
          {FLOW.map((f, i) => (
            <div key={f.n} className="relative flex flex-col rounded-3xl border border-line bg-white p-7 shadow-sm">
              <span className={`flex h-10 w-10 items-center justify-center rounded-full text-base font-bold ${f.tone}`}>{f.n}</span>
              <h3 className="mt-5 text-xl text-fg">{f.title}</h3>
              <p className="mt-2 text-base leading-7 text-fg-2">{f.text}</p>
              {i < FLOW.length - 1 && <span aria-hidden className="absolute -right-3 top-1/2 hidden -translate-y-1/2 text-2xl text-fg-3 md:block">›</span>}
            </div>
          ))}
        </div>
        <div className="mx-auto mt-10 grid max-w-4xl gap-5 md:grid-cols-2">
          {CHANNELS.map((c) => (
            <Link key={c.href} href={c.href} className="group flex items-start gap-4 rounded-3xl border border-line bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-lg">
              <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-white shadow-md ${c.tone}`}>{c.icon}</span>
              <span className="min-w-0">
                <span className="flex flex-wrap items-center gap-2">
                  <span className="text-xl text-fg">{c.name}</span>
                  <span className="rounded-full bg-fuchsia-100 px-2.5 py-0.5 text-xs font-bold uppercase tracking-wide text-fuchsia-700">Coming soon</span>
                </span>
                <span className="mt-1.5 block text-base leading-7 text-fg-2">{c.text}</span>
              </span>
            </Link>
          ))}
        </div>
        <ul className="mx-auto mt-10 grid max-w-3xl gap-3 sm:grid-cols-2">
          {POINTS.map((p) => (
            <li key={p} className="flex items-center gap-3 text-base text-fg-2">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-600/10 text-blue-700"><Icon name="tick" className="h-4 w-4" /></span>
              {p}
            </li>
          ))}
        </ul>
        <p className="mt-10 text-center">
          <Link href="/instagramai" className={SECONDARY_BTN}>See Instagram AI Automation</Link>
        </p>
        <p className="mt-4 text-center text-sm text-fg-3">Included with Instagram and Facebook Messenger automation on every plan. No extra charge beyond your normal AI tokens.</p>
      </div>
    </section>
  );
}
