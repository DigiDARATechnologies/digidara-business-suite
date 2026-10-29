import type { Metadata } from "next";
import { InfoPage, GRADIENT_TEXT } from "../../../components/marketing/InfoPage";
import { Tick } from "../../../components/marketing/parts";

export const metadata: Metadata = { title: "Dashboard | BizDARA Automation", description: "One dashboard for every conversation, lead and agent across your website, WhatsApp, Instagram and Messenger." };

const SHOTS = [
  { shot: "overview", tab: "Overview", title: "Your whole business at a glance", text: "See how many people wrote in, how many became leads and how much of your allowance you have used, with every number compared to the previous period.", points: ["Conversations, leads, hot leads and tokens used", "Activity charts by day, plus your lead pipeline", "How much allowance is left and how long it should last", "A banner that tells you exactly what still needs setup"] },
  { shot: "conversations", tab: "Conversations", title: "Read every chat. Jump in any time.", text: "Every conversation from every channel in one inbox. When a customer needs a person, reply right there and the AI steps aside until you hand it back.", points: ["Your replies are marked “You”, the AI's are marked “AI assistant”", "Take over and Resume AI with one click", "Contact details, lead score and AI summary beside the chat", "On the website, your reply reaches the visitor live"] },
  { shot: "leads", tab: "Leads", title: "Leads you can actually call", text: "Contacts are collected and checked as customers chat, scored by buying intent and summarised, so your team knows who to call first.", points: ["Hot, Warm and Cold scoring with the reason", "Phone, email and name validated before they are saved", "A short AI summary of every conversation", "Stages from New to Won, synced to your CRM"] },
  { shot: "agents", tab: "Agents", title: "Launch an agent in minutes", text: "Create one agent per channel, teach it your business and connect it. Every agent card shows whether it is running and what is left to do.", points: ["Live status: running, paused or not connected", "Pause and resume with a switch, with your own away message", "A one-click checklist for anything unfinished", "Connect WhatsApp, Instagram and Messenger from the dashboard"] },
];

export default function DashboardPage() {
  return (
    <InfoPage eyebrow="Dashboard" title={<>Everything in <span className={GRADIENT_TEXT}>one calm place</span></>} subtitle="Conversations, leads and agents from every channel, so you always know what is happening and who needs you.">
      <div className="relative z-10 mx-auto max-w-6xl space-y-24 px-5 py-12 sm:px-8">
        {SHOTS.map((s, i) => (
          <section key={s.shot} className={`grid items-center gap-10 lg:grid-cols-2 ${i % 2 ? "lg:[&>div:first-child]:order-2" : ""}`}>
            <div>
              <span className="mb-4 inline-flex rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-1 text-xs font-bold uppercase tracking-wider text-indigo-700">{s.tab}</span>
              <h2 className="text-3xl font-extrabold tracking-tight text-fg sm:text-4xl">{s.title}</h2>
              <p className="mt-4 text-lg leading-8 text-fg-2">{s.text}</p>
              <ul className="mt-6 space-y-3 text-[15px] text-fg">{s.points.map((p) => <Tick key={p}>{p}</Tick>)}</ul>
            </div>
            <div className="overflow-hidden rounded-2xl border border-line bg-white shadow-2xl shadow-indigo-900/10">
              <img src={`/landing/${s.shot}-light.webp`} alt={`${s.tab} view of the BizDARA Automation dashboard`} width={1440} height={900} loading="lazy" decoding="async" className="h-auto w-full" />
            </div>
          </section>
        ))}
      </div>
    </InfoPage>
  );
}
