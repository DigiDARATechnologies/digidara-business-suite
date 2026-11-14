"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import {
  Agent,
  DEFAULT_LEAD_CAPTURE_FIELDS,
  LeadCaptureField,
  LeadFieldMode,
  LeadFieldType,
  PHONE_REGIONS,
  QuickQuestion,
  fieldRule,
  TONES,
  updateAgent,
  uploadAgentAvatar,
} from "../../lib/agents";
import {
  KnowledgeSource,
  deleteKnowledgeSource,
  listKnowledgeSources,
  reindexKnowledge,
  setKnowledgeShared,
  uploadKnowledgeFile,
  uploadKnowledgeText,
} from "../../lib/knowledge";
import {
  connectWhatsApp,
  disconnectWhatsApp,
  getWhatsAppConnection,
  launchWhatsAppEmbeddedSignup,
  WhatsAppConnection as WhatsAppConnectionType,
} from "../../lib/whatsapp";
import {
  connectMessenger,
  disconnectMessenger,
  getMessengerConnection,
  launchMessengerRedirectLogin,
  MESSENGER_STATE_PREFIX,
  listMessengerPages,
  MessengerConnection as MessengerConnectionType,
  MessengerPages,
} from "../../lib/messenger";
import {
  connectInstagram,
  disconnectInstagram,
  getInstagramConnection,
  getOAuthRedirectUri,
  launchInstagramLogin,
  InstagramConnection as InstagramConnectionType,
} from "../../lib/instagram";
import { getCommentAutomationStatus } from "../../lib/instagramComments";
import { Button, Card, FieldError, IconInstagram, IconMessenger, Input, Label, Select, Spinner, SystemPromptExamples, Textarea } from "../../components/ui";
import { buildEmbedSnippet } from "../../lib/embed";
import ConnectedPopup from "../../components/ConnectedPopup";
import { ConnectButton, ConnectCard } from "../../components/ConnectCard";

export type StepId = "settings" | "knowledge" | "branding" | "leads" | "embed" | "whatsapp" | "messenger" | "instagram" | "finish";

const WEBSITE_STEPS: { id: StepId; label: string }[] = [
  { id: "settings", label: "Settings" },
  { id: "knowledge", label: "Knowledge" },
  { id: "branding", label: "Branding" },
  { id: "leads", label: "Lead capture" },
  { id: "embed", label: "Go live" },
];

const WHATSAPP_STEPS: { id: StepId; label: string }[] = [
  { id: "settings", label: "Settings" },
  { id: "knowledge", label: "Knowledge" },
  { id: "leads", label: "Lead capture" },
  { id: "whatsapp", label: "Connect WhatsApp" },
];

const MESSENGER_STEPS: { id: StepId; label: string }[] = [
  { id: "settings", label: "Settings" },
  { id: "knowledge", label: "Knowledge" },
  { id: "leads", label: "Lead capture" },
  { id: "messenger", label: "Connect Messenger" },
];

const INSTAGRAM_STEPS: { id: StepId; label: string }[] = [
  { id: "settings", label: "Settings" },
  { id: "knowledge", label: "Knowledge" },
  { id: "leads", label: "Lead capture" },
  { id: "instagram", label: "Connect Instagram" },
];

const OTHER_CHANNEL_STEPS: { id: StepId; label: string }[] = [
  { id: "settings", label: "Settings" },
  { id: "knowledge", label: "Knowledge" },
  { id: "leads", label: "Lead capture" },
  { id: "finish", label: "Finish" },
];

/** A panel with a Save button reports whether it holds edits that were not saved yet, so the
 *  wizard can hold the user on the step until they save. Clears itself when the panel unmounts. */
function useReportDirty(dirty: boolean, report?: (dirty: boolean) => void) {
  useEffect(() => {
    report?.(dirty);
    return () => report?.(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dirty]);
}

const normFields = (fields: LeadCaptureField[]) => fields.map((f) => [f.key, f.label.trim(), f.type, f.mode]);
const normQuestions = (qs: QuickQuestion[] | null | undefined) =>
  (qs || []).map((q) => [q.question.trim(), (q.purpose || "").trim()]).filter((q) => q[0]);

/** How many setup steps an agent on this channel has (shown on its card). */
export function setupStepCount(channel: string): number {
  return channel === "website" ? WEBSITE_STEPS.length : 4;
}

export default function AgentWorkspace({
  token,
  agent,
  widgetKey,
  onAgentUpdated,
  onFinish,
  editing = false,
  initialStep,
}: {
  token: string;
  agent: Agent;
  widgetKey: string | null;
  onAgentUpdated?: (updated: Agent) => void;
  onFinish?: () => void;
  /** True once the agent has been fully set up: every step is then freely
   *  clickable (edit mode) instead of unlocking one at a time. */
  editing?: boolean;
  /** Open on this step (e.g. back from Instagram's login redirect). */
  initialStep?: StepId;
}) {
  const steps =
    agent.channel === "website" ? WEBSITE_STEPS
    : agent.channel === "whatsapp" ? WHATSAPP_STEPS
    : agent.channel === "messenger" ? MESSENGER_STEPS
    : agent.channel === "instagram" ? INSTAGRAM_STEPS
    : OTHER_CHANNEL_STEPS;
  const startIndex = Math.max(0, steps.findIndex((st) => st.id === initialStep));
  const [stepIndex, setStepIndex] = useState(startIndex);
  const [maxStep, setMaxStep] = useState(editing || initialStep ? steps.length - 1 : startIndex);
  const [celebrate, setCelebrate] = useState<string | null>(null);
  // True while the open step has edits the user has not saved: Back / Next / the stepper stay locked.
  const [dirty, setDirty] = useState(false);
  // The card's "steps left" list comes from the server-computed checklist, so flip its channel item
  // too -- otherwise the card keeps saying "Connect your account" until the page is reloaded.
  const setLinked = (linked: boolean) =>
    onAgentUpdated?.({
      ...agent,
      channel_connected: linked,
      setup_checklist: (agent.setup_checklist ?? []).map((item) => (item.id === agent.channel ? { ...item, done: linked } : item)),
    });
  const [direction, setDirection] = useState<"forward" | "backward">("forward");

  // Start a fresh run of the wizard whenever a different agent is opened.
  useEffect(() => {
    setStepIndex(startIndex);
    setMaxStep(editing || initialStep ? steps.length - 1 : startIndex);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agent.id, editing]);

  function goTo(index: number) {
    if (dirty) return;
    if (index < 0 || index > steps.length - 1 || index > maxStep) return;
    setDirection(index > stepIndex ? "forward" : "backward");
    setStepIndex(index);
  }

  function goNext() {
    if (dirty) return;
    const next = Math.min(stepIndex + 1, steps.length - 1);
    setDirection("forward");
    setStepIndex(next);
    setMaxStep((m) => Math.max(m, next));
  }

  const currentId = steps[stepIndex].id;
  const isLast = stepIndex === steps.length - 1;

  return (
    <div className="flex flex-col gap-6 animate-fade-in-up">
      <Card className="p-5">
        <Stepper steps={steps} currentStep={stepIndex} maxStep={maxStep} onStepClick={goTo} />
      </Card>

      <div key={currentId} className={direction === "forward" ? "animate-slide-in-right" : "animate-slide-in-left"}>
        {currentId === "settings" && <SettingsPanel token={token} agent={agent} onUpdated={onAgentUpdated} onDirtyChange={setDirty} />}
        {currentId === "knowledge" && <KnowledgePanel token={token} agent={agent} onDirtyChange={setDirty} />}
        {currentId === "branding" && <BrandingPanel token={token} agent={agent} onUpdated={onAgentUpdated} onDirtyChange={setDirty} />}
        {currentId === "leads" && <LeadCapturePanel token={token} agent={agent} onUpdated={onAgentUpdated} onDirtyChange={setDirty} />}
        {currentId === "embed" && <EmbedPanel token={token} agent={agent} widgetKey={widgetKey} onUpdated={onAgentUpdated} onDirtyChange={setDirty} />}
        {currentId === "whatsapp" && <WhatsAppPanel token={token} agent={agent} onConnected={() => { setLinked(true); setCelebrate("WhatsApp"); }} onDisconnected={() => setLinked(false)} onBack={() => onFinish?.()} />}
        {currentId === "messenger" && <MessengerPanel token={token} agent={agent} onConnected={() => { setLinked(true); setCelebrate("Messenger"); }} onDisconnected={() => setLinked(false)} onBack={() => onFinish?.()} />}
        {currentId === "instagram" && <InstagramPanel token={token} agent={agent} onConnected={() => { setLinked(true); setCelebrate("Instagram"); }} onDisconnected={() => setLinked(false)} onBack={() => onFinish?.()} />}
        {currentId === "finish" && <FinishPanel channel={agent.channel} />}
      </div>

      {dirty && (
        <div role="status" className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-800">
          <svg className="h-4 w-4 shrink-0" viewBox="0 0 20 20" fill="currentColor">
            <path fillRule="evenodd" d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495zM10 6a.75.75 0 01.75.75v3.5a.75.75 0 01-1.5 0v-3.5A.75.75 0 0110 6zm0 8a1 1 0 100-2 1 1 0 000 2z" clipRule="evenodd" />
          </svg>
          You have unsaved changes. Click the Save button above to continue.
        </div>
      )}

      <div className="flex items-center justify-between">
        <Button variant="secondary" onClick={() => goTo(stepIndex - 1)} disabled={stepIndex === 0 || dirty}>
          ← Back
        </Button>
        {isLast ? (
          <Button onClick={() => onFinish?.()} disabled={dirty}>
            {editing ? "Done" : "Finish setup"}
          </Button>
        ) : (
          <Button onClick={goNext} disabled={dirty}>Next →</Button>
        )}
      </div>

      {celebrate && <ConnectedPopup channel={celebrate} onClose={() => setCelebrate(null)} onBackToAgents={() => { setCelebrate(null); onFinish?.(); }} />}
    </div>
  );
}

function Stepper({
  steps,
  currentStep,
  maxStep,
  onStepClick,
}: {
  steps: { id: StepId; label: string }[];
  currentStep: number;
  maxStep: number;
  onStepClick: (index: number) => void;
}) {
  return (
    <div className="flex items-center">
      {steps.map((step, i) => {
        const isDone = i < currentStep;
        const isActive = i === currentStep;
        const isClickable = i <= maxStep && i !== currentStep;
        return (
          <div key={step.id} className="flex flex-1 items-center last:flex-none">
            <button
              type="button"
              onClick={() => isClickable && onStepClick(i)}
              disabled={!isClickable}
              aria-label={`${step.label} step${isActive ? ", current" : isDone ? ", completed" : ""}`}
              aria-current={isActive ? "step" : undefined}
              className={`flex flex-col items-center gap-1.5 ${isClickable ? "cursor-pointer" : "cursor-default"}`}
            >
              <span
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold transition ${
                  isActive
                    ? "bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-white shadow-md shadow-indigo-600/30"
                    : isDone
                      ? "bg-indigo-600 text-white"
                      : "bg-slate-200 text-slate-500"
                }`}
              >
                {isDone ? (
                  <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                    <path
                      fillRule="evenodd"
                      d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z"
                      clipRule="evenodd"
                    />
                  </svg>
                ) : (
                  i + 1
                )}
              </span>
              <span
                className={`hidden whitespace-nowrap text-xs font-medium sm:block ${
                  isActive ? "text-indigo-700" : isDone ? "text-slate-600" : "text-slate-400"
                }`}
              >
                {step.label}
              </span>
            </button>
            {i < steps.length - 1 && (
              <div className={`mx-2 h-0.5 flex-1 rounded transition-colors ${i < currentStep ? "bg-indigo-500" : "bg-slate-200"}`} />
            )}
          </div>
        );
      })}
    </div>
  );
}

function FinishPanel({ channel }: { channel: string }) {
  const channelLabel = channel.charAt(0).toUpperCase() + channel.slice(1);
  return (
    <Card className="flex flex-col items-center gap-3 p-10 text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-50 to-fuchsia-50 text-indigo-500 ring-1 ring-inset ring-indigo-600/10">
        <svg className="h-7 w-7" viewBox="0 0 20 20" fill="currentColor">
          <path
            fillRule="evenodd"
            d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z"
            clipRule="evenodd"
          />
        </svg>
      </span>
      <p className="font-semibold text-slate-900">Your agent is ready</p>
      <p className="max-w-sm text-sm text-slate-500">
        Use the test chat step to try it out. {channelLabel} integration is coming soon — we&apos;ll let you know
        as soon as you can connect this agent to {channelLabel} directly.
      </p>
    </Card>
  );
}

function WhatsAppPanel({ token, agent, onConnected, onDisconnected, onBack }: { token: string; agent: Agent; onConnected?: () => void; onDisconnected?: () => void; onBack?: () => void }) {
  const [connection, setConnection] = useState<WhatsAppConnectionType | null>(null);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showTestMode, setShowTestMode] = useState(false);
  const manualFormRef = useRef<HTMLFormElement>(null);

  // The manual form renders below the fold; bring it into view when opened.
  useEffect(() => {
    if (showTestMode) manualFormRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [showTestMode]);

  const [testPhoneNumberId, setTestPhoneNumberId] = useState("");
  const [testWabaId, setTestWabaId] = useState("");
  const [testAccessToken, setTestAccessToken] = useState("");
  const [testDisplayNumber, setTestDisplayNumber] = useState("");
  const [testAppSecret, setTestAppSecret] = useState("");

  function refresh() {
    setLoading(true);
    setError(null);
    getWhatsAppConnection(token, agent.id)
      .then(setConnection)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load connection status"))
      .finally(() => setLoading(false));
  }

  useEffect(refresh, [token, agent.id]);

  async function handleEmbeddedSignup() {
    setError(null);
    setConnecting(true);
    try {
      const result = await launchWhatsAppEmbeddedSignup();
      const updated = await connectWhatsApp(token, agent.id, {
        code: result.code,
        phone_number_id: result.phoneNumberId,
        waba_id: result.wabaId,
      });
      setConnection(updated);
      onConnected?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Connection failed. Please try again.");
    } finally {
      setConnecting(false);
    }
  }

  async function handleTestConnect(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setConnecting(true);
    try {
      const updated = await connectWhatsApp(token, agent.id, {
        access_token: testAccessToken.trim(),
        phone_number_id: testPhoneNumberId.trim(),
        waba_id: testWabaId.trim(),
        display_phone_number: testDisplayNumber.trim() || undefined,
        app_secret: testAppSecret.trim() || undefined,
      });
      setConnection(updated);
      // Don't leave a pasted secret sitting in component state longer than needed.
      setTestAccessToken("");
      setTestAppSecret("");
      setTestPhoneNumberId("");
      setTestWabaId("");
      setTestDisplayNumber("");
      setShowTestMode(false);
      onConnected?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Connection failed. Check the values and try again.");
    } finally {
      setConnecting(false);
    }
  }

  async function handleDisconnect() {
    setError(null);
    try {
      await disconnectWhatsApp(token, agent.id);
      setConnection({ connected: false, display_phone_number: null, phone_number_id: null, waba_id: null, connected_at: null });
      onDisconnected?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to disconnect");
    }
  }

  const STEPS = [
    { title: "Click “Connect WhatsApp”", body: "A secure Meta (Facebook) window opens on top of this page." },
    { title: "Log in and choose your business", body: "Sign in with Facebook, then pick or create your business portfolio and WhatsApp Business account." },
    { title: "Add and verify your number", body: "Enter the phone number customers will message. Meta sends a 6-digit code by SMS or call — type it in." },
    { title: "Finish in the window", body: "Approve the permissions. The window closes by itself and your AI agent starts replying on WhatsApp." },
  ];

  return (
    <Card className="overflow-hidden">
      {/* Brand banner */}
      <div className="relative overflow-hidden bg-gradient-to-br from-emerald-500 via-emerald-600 to-teal-700 px-6 py-7 text-white">
        <div aria-hidden className="pointer-events-none absolute -right-10 -top-10 h-44 w-44 rounded-full bg-white/10 blur-2xl" />
        <div className="relative flex items-center gap-4">
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/15 ring-1 ring-white/30 backdrop-blur">
            <svg className="h-8 w-8" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2 22l5.29-1.39a9.87 9.87 0 004.75 1.21h.01c5.46 0 9.9-4.45 9.9-9.9C21.96 6.45 17.5 2 12.04 2zm5.8 14.03c-.24.68-1.4 1.3-1.93 1.36-.51.06-1.05.29-3.51-.73-2.96-1.23-4.85-4.23-5-4.43-.14-.19-1.2-1.6-1.2-3.05 0-1.46.76-2.17 1.03-2.47.27-.29.6-.36.8-.36.2 0 .4 0 .58.01.19.01.44-.07.68.53.24.6.83 2.06.9 2.21.07.15.11.32.02.51-.09.19-.14.3-.28.46-.14.16-.29.36-.42.48-.14.13-.28.28-.12.55.16.27.71 1.16 1.51 1.88 1.04.93 1.91 1.22 2.19 1.36.28.14.44.12.6-.07.16-.19.68-.79.86-1.06.18-.27.36-.22.6-.13.24.09 1.53.72 1.79.85.26.13.44.19.5.3.06.11.06.6-.18 1.28z" />
            </svg>
          </span>
          <div>
            <h3 className="text-xl font-bold">Connect WhatsApp</h3>
            <p className="mt-0.5 text-sm text-emerald-50/90">Let your AI agent answer customers on your WhatsApp Business number, 24/7.</p>
          </div>
        </div>
      </div>

      <div className="p-6">
        {loading ? (
          <div className="flex items-center gap-2 py-6 text-sm text-slate-400">
            <Spinner className="h-4 w-4" /> Checking connection status...
          </div>
        ) : connection?.connected ? (
          <div className="flex flex-col items-center gap-4 py-4 text-center">
            <span className="flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
              <svg className="h-8 w-8" viewBox="0 0 20 20" fill="currentColor">
                <path fillRule="evenodd" d="M16.704 5.29a1 1 0 010 1.42l-7.25 7.25a1 1 0 01-1.42 0L3.296 9.22a1 1 0 011.42-1.42l4.03 4.03 6.54-6.54a1 1 0 011.418 0z" clipRule="evenodd" />
              </svg>
            </span>
            <div>
              <p className="text-lg font-bold text-slate-900">WhatsApp is connected</p>
              <p className="mt-1 text-sm text-slate-500">
                Customers who message{" "}
                <strong className="text-slate-800">{connection.display_phone_number || connection.phone_number_id}</strong>{" "}
                now get replies from your AI agent.
              </p>
            </div>
            <div className="flex flex-wrap items-center justify-center gap-3">
              {onBack && <Button onClick={onBack}>← Back to agents</Button>}
              <Button variant="secondary" onClick={handleDisconnect}>Disconnect</Button>
            </div>
          </div>
        ) : (
          <div className="grid gap-8 lg:grid-cols-5">
            {/* How it works */}
            <div className="lg:col-span-3">
              <p className="mb-4 text-xs font-bold uppercase tracking-wider text-slate-400">How the connection works</p>
              <ol className="relative flex flex-col gap-5">
                <span aria-hidden className="absolute bottom-3 left-[15px] top-3 w-px bg-gradient-to-b from-emerald-300 to-emerald-100" />
                {STEPS.map((step, i) => (
                  <li key={step.title} className="relative flex gap-4">
                    <span className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-500 text-sm font-bold text-white shadow-md shadow-emerald-500/30">
                      {i + 1}
                    </span>
                    <div className="pt-0.5">
                      <p className="text-sm font-semibold text-slate-900">{step.title}</p>
                      <p className="mt-0.5 text-sm leading-6 text-slate-500">{step.body}</p>
                    </div>
                  </li>
                ))}
              </ol>

              <div className="mt-7 rounded-2xl border border-slate-200 bg-slate-50/70 p-5">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Set up your business profile in the same window</p>
                <p className="mt-1.5 text-sm leading-6 text-slate-500">
                  While Meta&apos;s window is open you can also present your business professionally to customers. You can review and change:
                </p>
                <ul className="mt-3 grid gap-2 sm:grid-cols-2">
                  {[
                    "Your business portfolio and WhatsApp Business account",
                    "Your business display name",
                    "Your business category, such as Travel, Retail or Restaurant",
                    "A short business description and your website",
                  ].map((item) => (
                    <li key={item} className="flex gap-2 rounded-lg bg-white px-3 py-2 text-xs font-medium leading-5 text-slate-600 ring-1 ring-slate-200">
                      <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                      {item}
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-xs text-slate-400">You can edit your profile and category again at any time in Meta&apos;s WhatsApp Manager.</p>
              </div>
            </div>

            {/* Action */}
            <div className="flex flex-col gap-4 lg:col-span-2">
              <div className="rounded-2xl border border-emerald-100 bg-emerald-50/50 p-5">
                <p className="text-xs font-bold uppercase tracking-wider text-emerald-700">Before you start</p>
                <ul className="mt-3 flex flex-col gap-2.5 text-sm text-slate-600">
                  {[
                    "A Facebook account that manages your business",
                    "A phone number that can receive an SMS or call. If it is already on the WhatsApp app, Meta will guide you to move it",
                    "Pop-ups allowed for this site",
                  ].map((item) => (
                    <li key={item} className="flex gap-2.5">
                      <svg className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" viewBox="0 0 20 20" fill="currentColor">
                        <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
                      </svg>
                      {item}
                    </li>
                  ))}
                </ul>
              </div>

              <button
                type="button"
                onClick={handleEmbeddedSignup}
                disabled={connecting}
                className="flex w-full items-center justify-center gap-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 px-5 py-3.5 text-sm font-bold text-white shadow-lg shadow-emerald-500/30 transition hover:-translate-y-px hover:shadow-emerald-500/50 disabled:cursor-not-allowed disabled:opacity-70"
              >
                {connecting ? <Spinner className="h-4 w-4" /> : (
                  <svg className="h-5 w-5" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2 22l5.29-1.39a9.87 9.87 0 004.75 1.21h.01c5.46 0 9.9-4.45 9.9-9.9C21.96 6.45 17.5 2 12.04 2z" />
                  </svg>
                )}
                {connecting ? "Waiting for Meta window..." : "Connect WhatsApp"}
              </button>
              <p className="-mt-2 text-center text-xs text-slate-400">Secure sign-in handled by Meta. We never see your Facebook password.</p>

              <button
                type="button"
                onClick={() => setShowTestMode((v) => !v)}
                className="self-center text-sm font-medium text-slate-500 underline-offset-2 transition hover:text-slate-700 hover:underline"
              >
                {showTestMode ? "Hide manual setup" : "Already have a Phone number ID and access token? Connect manually"}
              </button>
            </div>

            {showTestMode && (
              <form ref={manualFormRef} onSubmit={handleTestConnect} className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50/60 p-4 lg:col-span-5">
                <p className="text-xs text-slate-500">
                  Already use the WhatsApp Cloud API? Paste your existing <strong>Phone number ID</strong>,{" "}
                  <strong>WhatsApp Business Account ID</strong> and access token (Meta Business Settings → WhatsApp accounts, or
                  WhatsApp → API Setup in your Meta app).
                </p>
                <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-800 ring-1 ring-amber-200">
                  Use a <strong>permanent System User token</strong> with <code>whatsapp_business_messaging</code> and{" "}
                  <code>whatsapp_business_management</code>. Temporary tokens from API Setup expire in about 24 hours and the
                  agent will stop replying.
                </p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="wa-test-phone-id">Phone number ID</Label>
                    <Input id="wa-test-phone-id" type="text" required value={testPhoneNumberId} onChange={(e) => setTestPhoneNumberId(e.target.value)} placeholder="e.g. 109876543210987" />
                  </div>
                  <div>
                    <Label htmlFor="wa-test-waba-id">WhatsApp Business Account ID</Label>
                    <Input id="wa-test-waba-id" type="text" required value={testWabaId} onChange={(e) => setTestWabaId(e.target.value)} placeholder="e.g. 123456789012345" />
                  </div>
                  <div>
                    <Label htmlFor="wa-test-token">Access token (permanent)</Label>
                    <Input id="wa-test-token" type="password" required value={testAccessToken} onChange={(e) => setTestAccessToken(e.target.value)} placeholder="EAAG..." />
                  </div>
                  <div>
                    <Label htmlFor="wa-test-display">Display number (optional)</Label>
                    <Input id="wa-test-display" type="text" value={testDisplayNumber} onChange={(e) => setTestDisplayNumber(e.target.value)} placeholder="+1 555 000 0000" />
                  </div>
                  <div className="sm:col-span-2">
                    <Label htmlFor="wa-test-app-secret">App secret (only if the token is from your own Meta app)</Label>
                    <Input id="wa-test-app-secret" type="password" value={testAppSecret} onChange={(e) => setTestAppSecret(e.target.value)} placeholder="Meta App Dashboard → App settings → Basic → App secret" />
                    <p className="mt-1 text-xs text-slate-400">
                      Leave empty if the token came from our app. If you use your own Meta app, paste its App secret: we then route this number&apos;s
                      messages to us and verify them with it. Without it, your own app&apos;s webhook receives the messages and nothing shows up here.
                    </p>
                  </div>
                </div>
                <Button type="submit" variant="secondary" loading={connecting} className="self-start">
                  {connecting ? "Connecting..." : "Connect with my credentials"}
                </Button>
              </form>
            )}
          </div>
        )}

        {error && (
          <div className="mt-5 rounded-xl border border-red-100 bg-red-50 px-4 py-3">
            <FieldError>{error}</FieldError>
            <p className="mt-1 text-xs text-red-500/80">If the Meta window did not open, allow pop-ups for this site and try again.</p>
          </div>
        )}
      </div>
    </Card>
  );
}

function MessengerPanel({ token, agent, onConnected, onDisconnected, onBack }: { token: string; agent: Agent; onConnected?: () => void; onDisconnected?: () => void; onBack?: () => void }) {
  const [connection, setConnection] = useState<MessengerConnectionType | null>(null);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showTestMode, setShowTestMode] = useState(false);
  const [pageId, setPageId] = useState("");
  const [pageName, setPageName] = useState("");
  const [accessToken, setAccessToken] = useState("");
  const [pageChoices, setPageChoices] = useState<MessengerPages | null>(null);
  // True while we complete the connection after Facebook sent the user back to us.
  const [finishing, setFinishing] = useState(() => {
    if (typeof window === "undefined") return false;
    const q = new URLSearchParams(window.location.search);
    return q.get("state") === `${MESSENGER_STATE_PREFIX}${agent.id}` && Boolean(q.get("code") || q.get("error"));
  });

  // The status lookup must never overwrite the result of the code exchange if it finishes later.
  const exchangeStarted = useRef(false);

  useEffect(() => {
    setLoading(true);
    getMessengerConnection(token, agent.id).then((c) => { if (!exchangeStarted.current) setConnection(c); })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load connection status"))
      .finally(() => setLoading(false));
  }, [token, agent.id]);

  // Facebook sends the browser back here as /dashboard?code=...&state=fbm_<agentId> after login.
  async function finishLogin(code: string) {
    exchangeStarted.current = true;
    setError(null); setConnecting(true);
    try {
      const choices = await listMessengerPages(token, agent.id, code, getOAuthRedirectUri());
      // One Page is the common case -- connect it without an extra click.
      if (choices.pages.length === 1) await connectPage(choices, choices.pages[0].id);
      else setPageChoices(choices);
    } catch (err) { setError(err instanceof Error ? err.message : "Connection failed."); }
    finally { setConnecting(false); setFinishing(false); }
  }

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    if (params.get("state") !== `${MESSENGER_STATE_PREFIX}${agent.id}` || (!code && !params.get("error"))) return;
    window.history.replaceState({}, "", window.location.pathname);
    if (!code) {
      setError(params.get("error_description") || "Facebook login was cancelled. You can try connecting again.");
      setFinishing(false);
      return;
    }
    finishLogin(code);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleLogin() {
    setError(null);
    launchMessengerRedirectLogin(agent.id);
  }

  async function connectPage(choices: MessengerPages, pageId: string) {
    setConnection(await connectMessenger(token, agent.id, { selection_token: choices.selection_token, page_id: pageId }));
    setPageChoices(null);
    onConnected?.();
  }

  async function handlePickPage(pageId: string) {
    if (!pageChoices) return;
    setError(null); setConnecting(true);
    try { await connectPage(pageChoices, pageId); }
    catch (err) { setError(err instanceof Error ? err.message : "Connection failed."); }
    finally { setConnecting(false); }
  }

  async function handleTestConnect(e: FormEvent) {
    e.preventDefault(); setError(null); setConnecting(true);
    try {
      setConnection(await connectMessenger(token, agent.id, { access_token: accessToken.trim(), page_id: pageId.trim(), page_name: pageName.trim() || undefined }));
      setAccessToken(""); setPageId(""); setPageName(""); setShowTestMode(false); onConnected?.();
    } catch (err) { setError(err instanceof Error ? err.message : "Connection failed."); }
    finally { setConnecting(false); }
  }

  async function handleDisconnect() {
    setError(null);
    try { await disconnectMessenger(token, agent.id); setConnection({ connected: false, page_id: null, page_name: null, connected_at: null }); onDisconnected?.(); }
    catch (err) { setError(err instanceof Error ? err.message : "Failed to disconnect"); }
  }

  const picker = pageChoices && (
    <div className="mx-auto flex max-w-xl flex-col gap-3">
      <div className="text-center">
        <p className="text-base font-bold text-slate-900">Which Facebook Page should this agent reply on?</p>
        <p className="mt-1 text-sm text-slate-500">Pick the Page your customers message.</p>
      </div>
      {pageChoices.pages.map((page) => (
        <button
          key={page.id}
          type="button"
          disabled={connecting}
          onClick={() => handlePickPage(page.id)}
          className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3.5 text-left transition hover:border-blue-400 hover:bg-blue-50/50 disabled:opacity-60"
        >
          <span className="text-sm font-semibold text-slate-800">{page.name || page.id}</span>
          <span className="text-xs font-bold text-blue-600">{connecting ? "Connecting..." : "Connect →"}</span>
        </button>
      ))}
      <button type="button" onClick={() => setPageChoices(null)} className="self-center text-xs font-semibold text-slate-500 underline">Cancel</button>
    </div>
  );

  return (
    <ConnectCard
      tone="messenger"
      icon={<IconMessenger className="h-9 w-9" />}
      title="Connect Facebook Messenger"
      subtitle="Let your AI agent answer messages sent to your Facebook Page, 24/7."
      status={finishing ? "finishing" : loading ? "loading" : connection?.connected ? "connected" : "idle"}
      finishingText="Finishing your Messenger connection..."
      connectedTitle="Messenger is connected"
      connectedBody={<>Messages sent to <strong className="text-slate-800">{connection?.page_name || connection?.page_id}</strong> now get replies from your AI agent.</>}
      onBack={onBack}
      onDisconnect={handleDisconnect}
      steps={[
        { title: "Click “Connect Messenger”", body: "You are taken to Facebook's secure login page." },
        { title: "Log in with Facebook", body: "Sign in with the account that manages your business Page and allow Digidara to read and reply to its messages." },
        { title: "Choose your Page", body: "Select the Facebook Page your customers message. If you manage only one, it is picked for you." },
        { title: "Done", body: "Facebook sends you back here and your AI agent starts answering on Messenger." },
      ]}
      requirements={[
        "A Facebook account that is an admin of your business Page",
        "Messaging turned on for that Page",
      ]}
      focus={picker || undefined}
      action={
        <>
          <ConnectButton tone="messenger" loading={connecting} onClick={handleLogin}>
            {connecting ? "Connecting..." : "Connect Messenger"}
          </ConnectButton>
          <p className="-mt-2 text-center text-xs text-slate-400">Secure sign-in handled by Facebook. We never see your password.</p>
          <button
            type="button"
            onClick={() => setShowTestMode((v) => !v)}
            className="self-center text-sm font-medium text-slate-500 underline-offset-2 transition hover:text-slate-700 hover:underline"
          >
            {showTestMode ? "Hide advanced options" : "Advanced: connect with a Page token"}
          </button>
        </>
      }
      extra={showTestMode && (
        <form onSubmit={handleTestConnect} className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
          <p className="text-xs text-slate-500">For developers: paste a Page ID and a Page access token from the Meta App Dashboard.</p>
          <div className="grid gap-3 sm:grid-cols-3">
            <div><Label htmlFor="messenger-page-id">Page ID</Label><Input id="messenger-page-id" required value={pageId} onChange={(e) => setPageId(e.target.value)} /></div>
            <div><Label htmlFor="messenger-page-name">Page name (optional)</Label><Input id="messenger-page-name" value={pageName} onChange={(e) => setPageName(e.target.value)} /></div>
            <div><Label htmlFor="messenger-token">Page access token</Label><Input id="messenger-token" type="password" required value={accessToken} onChange={(e) => setAccessToken(e.target.value)} /></div>
          </div>
          <Button type="submit" variant="secondary" loading={connecting} className="self-start">Connect Page</Button>
        </form>
      )}
      error={error}
      errorHint="If the connection fails, try again from the Connect Messenger button."
    />
  );
}

function InstagramPanel({ token, agent, onConnected, onDisconnected, onBack }: { token: string; agent: Agent; onConnected?: () => void; onDisconnected?: () => void; onBack?: () => void }) {
  const [connection, setConnection] = useState<InstagramConnectionType | null>(null);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showTestMode, setShowTestMode] = useState(false);
  const [igAccountId, setIgAccountId] = useState("");
  const [accessToken, setAccessToken] = useState("");
  // True while we are completing the connection after Instagram sent the user back to us.
  const [finishing, setFinishing] = useState(
    () => {
      if (typeof window === "undefined") return false;
      const q = new URLSearchParams(window.location.search);
      return q.get("state") === agent.id && Boolean(q.get("code") || q.get("error"));
    },
  );
  // The status lookup and the code exchange run side by side; the lookup (which still says "not
  // connected") must never overwrite the result of the exchange if it happens to finish later.
  const exchangeStarted = useRef(false);

  useEffect(() => {
    setLoading(true);
    getInstagramConnection(token, agent.id)
      .then((c) => { if (!exchangeStarted.current) setConnection(c); })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load connection status"))
      .finally(() => setLoading(false));
  }, [token, agent.id]);

  // Instagram's direct login is a full-page redirect (no popup/JS SDK), so
  // the code lands back here as a query param after Instagram sends the
  // browser to redirect_uri. `state` ties it back to this agent.
  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    const state = params.get("state");
    if (state !== agent.id || (!code && !params.get("error"))) return;
    window.history.replaceState({}, "", window.location.pathname);
    if (!code) {
      // The user cancelled, or Instagram refused the login.
      setError(params.get("error_description") || "Instagram login was cancelled. You can try connecting again.");
      setFinishing(false);
      return;
    }
    exchangeStarted.current = true;
    setError(null); setConnecting(true);
    connectInstagram(token, agent.id, { code, redirect_uri: getOAuthRedirectUri() })
      .then((c) => { setConnection(c); onConnected?.(); })
      .catch((err) => setError(err instanceof Error ? err.message : "Connection failed."))
      .finally(() => { setConnecting(false); setFinishing(false); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleLogin() {
    setError(null);
    // Ask for the comments permission only when comment automation is switched on for this account.
    const withComments = await getCommentAutomationStatus(token).then((s) => s.enabled).catch(() => false);
    launchInstagramLogin(agent.id, withComments);
  }

  async function handleTestConnect(e: FormEvent) {
    e.preventDefault(); setError(null); setConnecting(true);
    try {
      setConnection(await connectInstagram(token, agent.id, { access_token: accessToken.trim(), ig_account_id: igAccountId.trim() }));
      setAccessToken(""); setIgAccountId(""); setShowTestMode(false); onConnected?.();
    } catch (err) { setError(err instanceof Error ? err.message : "Connection failed."); }
    finally { setConnecting(false); }
  }

  async function handleDisconnect() {
    setError(null);
    try { await disconnectInstagram(token, agent.id); setConnection({ connected: false, ig_account_id: null, ig_username: null, connected_at: null }); onDisconnected?.(); }
    catch (err) { setError(err instanceof Error ? err.message : "Failed to disconnect"); }
  }

  return (
    <ConnectCard
      tone="instagram"
      icon={<IconInstagram className="h-9 w-9" />}
      title="Connect Instagram"
      subtitle="Let your AI agent answer Instagram direct messages, 24/7."
      status={finishing ? "finishing" : loading ? "loading" : connection?.connected ? "connected" : "idle"}
      finishingText="Finishing your Instagram connection..."
      connectedTitle="Instagram is connected"
      connectedBody={<>Direct messages sent to <strong className="text-slate-800">@{connection?.ig_username || connection?.ig_account_id}</strong> now get replies from your AI agent.</>}
      onBack={onBack}
      onDisconnect={handleDisconnect}
      steps={[
        { title: "Click “Connect Instagram”", body: "You are taken to Instagram's secure login page. This page closes for a moment." },
        { title: "Log in and allow access", body: "Sign in with your Professional (Business or Creator) account and allow Digidara to read and reply to your messages." },
        { title: "You come straight back here", body: "Instagram sends you back to this page and the connection finishes automatically. No Facebook Page is needed." },
      ]}
      requirements={[
        "An Instagram Professional account (Business or Creator). In Instagram: Settings → Account type and tools → Switch to professional account",
        "Message access allowed: Settings → Messages and story replies → Connected tools → Allow access to messages",
      ]}
      action={
        <>
          <ConnectButton tone="instagram" loading={connecting} onClick={handleLogin}>
            {connecting ? "Connecting..." : "Connect Instagram"}
          </ConnectButton>
          <p className="-mt-2 text-center text-xs text-slate-400">Secure sign-in handled by Instagram. We never see your password.</p>
          <p className="text-center text-xs text-slate-400">Used “Log in with Facebook” and landed on Instagram’s home page? Come back here and click Connect Instagram again. You will go straight to the permission screen.</p>
          <button
            type="button"
            onClick={() => setShowTestMode((v) => !v)}
            className="self-center text-sm font-medium text-slate-500 underline-offset-2 transition hover:text-slate-700 hover:underline"
          >
            {showTestMode ? "Hide advanced options" : "Advanced: connect with an access token"}
          </button>
        </>
      }
      extra={showTestMode && (
        <form onSubmit={handleTestConnect} className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
          <p className="text-xs text-slate-500">For developers: paste an Instagram account ID and its access token from the Meta App Dashboard.</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <div><Label htmlFor="instagram-account-id">Instagram account ID</Label><Input id="instagram-account-id" required value={igAccountId} onChange={(e) => setIgAccountId(e.target.value)} /></div>
            <div><Label htmlFor="instagram-token">Access token</Label><Input id="instagram-token" type="password" required value={accessToken} onChange={(e) => setAccessToken(e.target.value)} /></div>
          </div>
          <Button type="submit" variant="secondary" loading={connecting} className="self-start">Connect account</Button>
        </form>
      )}
      error={error}
    />
  );
}

function PanelHeader({ icon, title, subtitle }: { icon: React.ReactNode; title: string; subtitle: string }) {
  return (
    <div className="flex items-start gap-3 border-b border-slate-100 bg-slate-50/40 px-5 py-4">
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-50 to-fuchsia-50 text-indigo-600 ring-1 ring-inset ring-indigo-600/10">
        {icon}
      </span>
      <div>
        <h3 className="font-semibold text-slate-900">{title}</h3>
        <p className="text-xs text-slate-500">{subtitle}</p>
      </div>
    </div>
  );
}

function KnowledgePanel({ token, agent, onDirtyChange }: { token: string; agent: Agent; onDirtyChange?: (dirty: boolean) => void }) {
  const [sources, setSources] = useState<KnowledgeSource[]>([]);
  const [loading, setLoading] = useState(true);
  const [pastedText, setPastedText] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [shareAll, setShareAll] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  // Text pasted but not yet added counts as an unsaved edit.
  useReportDirty(pastedText.trim() !== "" || sourceName.trim() !== "", onDirtyChange);

  function refresh() {
    setLoading(true);
    listKnowledgeSources(token, agent.id)
      .then(setSources)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load knowledge"))
      .finally(() => setLoading(false));
  }

  useEffect(refresh, [token, agent.id]);

  function announce(result: { source_name: string; chunks_created: number; replaced: boolean }) {
    setNotice(
      result.replaced
        ? `"${result.source_name}" was replaced with the new version (${result.chunks_created} sections).`
        : `"${result.source_name}" added (${result.chunks_created} sections).`,
    );
  }

  async function handlePasteSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      announce(await uploadKnowledgeText(token, agent.id, pastedText, sourceName, shareAll));
      setPastedText("");
      setSourceName("");
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      announce(await uploadKnowledgeFile(token, agent.id, file, shareAll));
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleDelete(name: string) {
    setError(null);
    setNotice(null);
    try {
      await deleteKnowledgeSource(token, agent.id, name);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  async function handleToggleShared(s: KnowledgeSource) {
    setError(null);
    setNotice(null);
    try {
      await setKnowledgeShared(token, agent.id, s.source_name, !s.is_shared);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update sharing");
    }
  }

  async function handleReindex() {
    setError(null);
    setNotice(null);
    setReindexing(true);
    try {
      const done = await reindexKnowledge(token, agent.id);
      setNotice(`Reindexed ${Object.keys(done).length} source${Object.keys(done).length === 1 ? "" : "s"} with the latest settings.`);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reindex failed");
    } finally {
      setReindexing(false);
    }
  }

  const ownedCount = sources.filter((s) => s.owned).length;

  return (
    <Card className="flex flex-col overflow-hidden">
      <PanelHeader
        icon={
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path d="M2 4.5A2.5 2.5 0 014.5 2h6.879a2.5 2.5 0 011.767.732l1.122 1.121A2.5 2.5 0 0115.121 4.5H15.5A2.5 2.5 0 0118 7v6.5A2.5 2.5 0 0115.5 16h-11A2.5 2.5 0 012 13.5v-9z" />
          </svg>
        }
        title="Knowledge base"
        subtitle="Give this agent context to answer from."
      />

      <div className="flex flex-col gap-4 p-5">
        <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3">
          <input
            type="checkbox"
            checked={shareAll}
            onChange={(e) => setShareAll(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          <span className="text-sm">
            <span className="font-semibold text-slate-800">Use for all channels</span>
            <span className="block text-xs text-slate-500">
              Share what you add next with your Website, WhatsApp, Instagram and Messenger agents, so you upload it once.
            </span>
          </span>
        </label>

        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          className="flex flex-col items-center gap-1 rounded-xl border-2 border-dashed border-slate-200 px-4 py-6 text-center transition hover:border-indigo-300 hover:bg-indigo-50/40 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <svg className="h-6 w-6 text-slate-400" viewBox="0 0 20 20" fill="currentColor">
            <path
              fillRule="evenodd"
              d="M10 3a.75.75 0 01.75.75v6.69l2.22-2.22a.75.75 0 111.06 1.06l-3.5 3.5a.75.75 0 01-1.06 0l-3.5-3.5a.75.75 0 111.06-1.06l2.22 2.22V3.75A.75.75 0 0110 3zM3.5 13.5a.75.75 0 01.75.75v1a.75.75 0 00.75.75h10a.75.75 0 00.75-.75v-1a.75.75 0 011.5 0v1a2.25 2.25 0 01-2.25 2.25h-10A2.25 2.25 0 012.75 15.25v-1a.75.75 0 01.75-.75z"
              clipRule="evenodd"
            />
          </svg>
          <span className="text-sm font-medium text-slate-600">Upload a PDF or .txt file</span>
          <span className="text-xs text-slate-400">Click to browse. Uploading a file with the same name replaces the old version.</span>
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.txt,application/pdf,text/plain"
          onChange={handleFileChange}
          disabled={uploading}
          className="hidden"
        />

        <div className="flex items-center gap-3 text-xs text-slate-400">
          <div className="h-px flex-1 bg-slate-200" />
          or paste text
          <div className="h-px flex-1 bg-slate-200" />
        </div>

        <form onSubmit={handlePasteSubmit} className="flex flex-col gap-2">
          <Input
            type="text"
            placeholder="Source name (optional)"
            value={sourceName}
            onChange={(e) => setSourceName(e.target.value)}
          />
          <Textarea
            rows={4}
            placeholder="Paste an FAQ or reference text here..."
            value={pastedText}
            onChange={(e) => setPastedText(e.target.value)}
          />
          <Button type="submit" variant="secondary" loading={uploading} disabled={!pastedText.trim()} className="self-start">
            {uploading ? "Uploading..." : "Add to knowledge base"}
          </Button>
        </form>

        <FieldError>{error}</FieldError>
        {notice && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{notice}</p>}

        <div>
          <div className="mb-2 flex items-center justify-between gap-3">
            <Label className="!mb-0">Sources this agent uses</Label>
            {ownedCount > 0 && (
              <button
                type="button"
                onClick={handleReindex}
                disabled={reindexing}
                title="Re-split and re-index everything with the latest settings"
                className="text-xs font-medium text-indigo-600 transition hover:text-indigo-700 disabled:opacity-50"
              >
                {reindexing ? "Reindexing..." : "Reindex"}
              </button>
            )}
          </div>
          {loading ? (
            <div className="flex items-center gap-2 text-sm text-slate-400">
              <Spinner className="h-3.5 w-3.5" /> Loading...
            </div>
          ) : sources.length === 0 ? (
            <p className="text-sm text-slate-400">Nothing uploaded yet.</p>
          ) : (
            <ul className="flex flex-col divide-y divide-slate-100 overflow-hidden rounded-lg border border-slate-100">
              {sources.map((s) => (
                <li key={`${s.origin_channel ?? "own"}-${s.source_name}`} className="flex flex-wrap items-center justify-between gap-3 bg-slate-50/50 px-3 py-2 text-sm">
                  <span className="min-w-0 flex-1 truncate text-slate-700">
                    {s.source_name}{" "}
                    <span className="text-slate-400">
                      ({s.chunk_count} section{s.chunk_count === 1 ? "" : "s"})
                    </span>
                    {!s.owned && (
                      <span className="ml-2 rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-indigo-600">
                        Shared from {s.origin_channel}
                      </span>
                    )}
                  </span>
                  {s.owned && (
                    <>
                      <label className="flex shrink-0 cursor-pointer items-center gap-1.5 text-xs text-slate-500">
                        <input
                          type="checkbox"
                          checked={s.is_shared}
                          onChange={() => handleToggleShared(s)}
                          className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                        />
                        Use for all channels
                      </label>
                      <button
                        onClick={() => handleDelete(s.source_name)}
                        className="shrink-0 rounded p-1 text-slate-400 transition hover:bg-red-50 hover:text-red-600"
                        aria-label={`Remove ${s.source_name}`}
                      >
                        <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                          <path
                            fillRule="evenodd"
                            d="M8.75 1A2.75 2.75 0 006 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 10.23 1.482l.149-.022.841 10.518A2.75 2.75 0 007.596 19h4.808a2.75 2.75 0 002.742-2.53l.841-10.52.149.023a.75.75 0 00.23-1.482A41.03 41.03 0 0014 4.193V3.75A2.75 2.75 0 0011.25 1h-2.5zM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4zM8.58 7.72a.75.75 0 00-1.5.06l.3 7.5a.75.75 0 101.5-.06l-.3-7.5zm4.34.06a.75.75 0 10-1.5-.06l-.3 7.5a.75.75 0 101.5.06l.3-7.5z"
                            clipRule="evenodd"
                          />
                        </svg>
                      </button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Card>
  );
}

function EmbedPanel({
  token,
  agent,
  widgetKey,
  onUpdated,
  onDirtyChange,
}: {
  token: string;
  agent: Agent;
  widgetKey: string | null;
  onUpdated?: (updated: Agent) => void;
  onDirtyChange?: (dirty: boolean) => void;
}) {
  const [copied, setCopied] = useState(false);

  const snippet = buildEmbedSnippet(agent, widgetKey);

  function handleCopy() {
    if (!widgetKey) return;
    navigator.clipboard.writeText(snippet).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  }

  return (
    <Card className="overflow-hidden">
      <PanelHeader
        icon={
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path
              fillRule="evenodd"
              d="M6.28 5.22a.75.75 0 010 1.06L2.56 10l3.72 3.72a.75.75 0 01-1.06 1.06L.97 10.53a.75.75 0 010-1.06l4.25-4.25a.75.75 0 011.06 0zm7.44 0a.75.75 0 011.06 0l4.25 4.25a.75.75 0 010 1.06l-4.25 4.25a.75.75 0 01-1.06-1.06L17.44 10l-3.72-3.72a.75.75 0 010-1.06zM11.377 2.011a.75.75 0 01.612.867l-2.5 14.5a.75.75 0 01-1.478-.255l2.5-14.5a.75.75 0 01.866-.612z"
              clipRule="evenodd"
            />
          </svg>
        }
        title="Embed on your website"
        subtitle="Paste this snippet into your site's HTML, just before the closing </body> tag."
      />

      <div className="flex flex-col gap-4 p-5">
        <AllowedDomainsEditor token={token} agent={agent} onUpdated={onUpdated} onDirtyChange={onDirtyChange} />

        <div className="relative">
          <pre className="overflow-x-auto rounded-xl border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-700 select-all">
            {snippet}
          </pre>
          <button
            onClick={handleCopy}
            disabled={!widgetKey}
            className="absolute right-3 top-3 flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 shadow-sm transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {copied ? (
              <>
                <svg className="h-3.5 w-3.5 text-emerald-500" viewBox="0 0 20 20" fill="currentColor">
                  <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
                </svg>
                Copied!
              </>
            ) : (
              <>
                <svg className="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor">
                  <path d="M7 3.5A1.5 1.5 0 018.5 2h3.879a1.5 1.5 0 011.06.44l3.122 3.12A1.5 1.5 0 0117 6.622V12.5a1.5 1.5 0 01-1.5 1.5h-1v-3.379a3 3 0 00-.879-2.121L10.5 5.379A3 3 0 008.379 4.5H7v-1z" />
                  <path d="M4.5 6A1.5 1.5 0 003 7.5v9A1.5 1.5 0 004.5 18h7a1.5 1.5 0 001.5-1.5v-5.879a1.5 1.5 0 00-.44-1.06L9.44 6.439A1.5 1.5 0 008.378 6H4.5z" />
                </svg>
                Copy
              </>
            )}
          </button>
        </div>

        <div className="flex flex-col gap-2 rounded-xl border border-slate-100 bg-slate-50/60 p-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Optional attributes</p>
          <ul className="flex flex-col gap-1 text-xs text-slate-600">
            <li><code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-indigo-700">data-color</code> — primary colour (hex, e.g. <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">#4f46e5</code>)</li>
            <li><code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-indigo-700">data-position</code> — <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">right</code> (default) or <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">left</code></li>
            <li><code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-indigo-700">data-welcome</code> — opening message shown before the visitor types</li>
          </ul>
        </div>
      </div>
    </Card>
  );
}

// Mirrors the backend's WIDGET_MAX_ALLOWED_DOMAINS default; the backend is
// the source of truth and returns a clear error if this ever drifts.
const MAX_ALLOWED_DOMAINS = 3;

function AllowedDomainsEditor({
  token,
  agent,
  onUpdated,
  onDirtyChange,
}: {
  token: string;
  agent: Agent;
  onUpdated?: (updated: Agent) => void;
  onDirtyChange?: (dirty: boolean) => void;
}) {
  const [domains, setDomains] = useState<string[]>(agent.allowed_domains || []);
  const [draft, setDraft] = useState("");
  useReportDirty(draft.trim() !== "", onDirtyChange);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDomains(agent.allowed_domains || []);
    setError(null);
  }, [agent.id, agent.allowed_domains]);

  async function save(next: string[]) {
    setSaving(true);
    setError(null);
    try {
      const updated = await updateAgent(token, agent.id, { allowed_domains: next });
      setDomains(updated.allowed_domains || []);
      onUpdated?.(updated);
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save websites");
      return false;
    } finally {
      setSaving(false);
    }
  }

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    const value = draft.trim();
    if (!value) return;
    if (await save([...domains, value])) setDraft("");
  }

  const atLimit = domains.length >= MAX_ALLOWED_DOMAINS;

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 p-4">
      <div>
        <p className="text-sm font-semibold text-slate-800">Allowed websites</p>
        <p className="mt-0.5 text-xs text-slate-500">
          The chatbot only appears on these websites (subdomains included). Up to {MAX_ALLOWED_DOMAINS}. It also
          always works on localhost for testing.
        </p>
      </div>

      {domains.length === 0 ? (
        <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          No website added yet — the chatbot won&apos;t show on your live site until you add its domain.
        </p>
      ) : (
        <ul className="flex flex-wrap gap-2" aria-label="Allowed websites">
          {domains.map((domain) => (
            <li
              key={domain}
              className="flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 py-1 pl-3 pr-1.5 text-xs font-medium text-indigo-700"
            >
              {domain}
              <button
                type="button"
                onClick={() => save(domains.filter((d) => d !== domain))}
                disabled={saving}
                aria-label={`Remove ${domain}`}
                className="flex h-5 w-5 items-center justify-center rounded-full text-indigo-400 transition hover:bg-indigo-100 hover:text-indigo-700 disabled:opacity-50"
              >
                <svg className="h-3 w-3" viewBox="0 0 20 20" fill="currentColor">
                  <path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z" />
                </svg>
              </button>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={handleAdd} className="flex gap-2">
        <Input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={atLimit ? "Website limit reached" : "e.g. myshop.com"}
          aria-label="Website domain"
          disabled={saving || atLimit}
        />
        <Button type="submit" loading={saving} disabled={atLimit || !draft.trim()}>
          Add
        </Button>
      </form>
      {error && <FieldError>{error}</FieldError>}
    </div>
  );
}

const PRESET_ICONS: { id: string; label: string; render: (cls?: string) => React.ReactNode }[] = [
  {
    id: "chat",
    label: "Chat",
    render: (cls = "h-4 w-4") => (
      <svg className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M10 2c-4.418 0-8 2.91-8 6.5 0 1.75.87 3.34 2.28 4.5-.09.72-.32 1.68-.98 2.6a.5.5 0 00.54.77c1.35-.34 2.4-.94 3.1-1.42.65.15 1.34.23 2.06.23 4.418 0 8-2.91 8-6.5S14.418 2 10 2z" clipRule="evenodd" />
      </svg>
    ),
  },
  {
    id: "star",
    label: "Star",
    render: (cls = "h-4 w-4") => (
      <svg className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
      </svg>
    ),
  },
  {
    id: "heart",
    label: "Heart",
    render: (cls = "h-4 w-4") => (
      <svg className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M3.172 5.172a4 4 0 015.656 0L10 6.343l1.172-1.171a4 4 0 115.656 5.656L10 17.657l-6.828-6.829a4 4 0 010-5.656z" clipRule="evenodd" />
      </svg>
    ),
  },
  {
    id: "zap",
    label: "Zap",
    render: (cls = "h-4 w-4") => (
      <svg className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M11.3 1.046A1 1 0 0112 2v5h4a1 1 0 01.82 1.573l-7 10A1 1 0 018 18v-5H4a1 1 0 01-.82-1.573l7-10a1 1 0 011.12-.381z" clipRule="evenodd" />
      </svg>
    ),
  },
  {
    id: "bell",
    label: "Bell",
    render: (cls = "h-4 w-4") => (
      <svg className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path d="M10 2a6 6 0 00-6 6v3.586l-.707.707A1 1 0 004 14h12a1 1 0 00.707-1.707L16 11.586V8a6 6 0 00-6-6zM10 18a3 3 0 01-3-3h6a3 3 0 01-3 3z" />
      </svg>
    ),
  },
  {
    id: "globe",
    label: "Globe",
    render: (cls = "h-4 w-4") => (
      <svg className={cls} viewBox="0 0 20 20" fill="currentColor">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM4.332 7.027A7.01 7.01 0 003.06 10c0 .828.143 1.623.407 2.361.64-.176 1.458-.361 2.373-.361.378 0 .762.032 1.146.096-.062-.82-.096-1.67-.096-2.548 0-.54.013-1.07.039-1.586-.884.053-1.764.2-2.597.465zm1.536 6.368A5.512 5.512 0 0010 15.5c1.47 0 2.795-.576 3.774-1.517-.66-.35-1.562-.647-2.67-.803a19.78 19.78 0 01-2.208 0c-1.108.156-2.01.453-2.67.803zm8.304-4.887a18.33 18.33 0 00-.039-1.586c-.833-.265-1.713-.412-2.597-.465.026.516.039 1.046.039 1.586 0 .878-.034 1.728-.096 2.548.384-.064.768-.096 1.146-.096.915 0 1.733.185 2.373.361.264-.738.407-1.533.407-2.361 0-1.07-.265-2.077-.733-2.987z" clipRule="evenodd" />
      </svg>
    ),
  },
];

function BrandingPanel({
  token,
  agent,
  onUpdated,
  onDirtyChange,
}: {
  token: string;
  agent: Agent;
  onUpdated?: (updated: Agent) => void;
  onDirtyChange?: (dirty: boolean) => void;
}) {
  const [name, setName] = useState(agent.name);
  const [welcomeMessage, setWelcomeMessage] = useState(agent.welcome_message || "");
  const [quickQuestions, setQuickQuestions] = useState<QuickQuestion[]>(agent.quick_questions || []);
  const [brandColor, setBrandColor] = useState(agent.brand_color || "#4f46e5");
  const [avatarPreset, setAvatarPreset] = useState<string | null>(agent.avatar_preset || null);
  const [avatarUrl, setAvatarUrl] = useState<string | null>(agent.avatar_url || null);
  const [avatarFile, setAvatarFile] = useState<File | null>(null);
  const [avatarFilePreview, setAvatarFilePreview] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useReportDirty(
    name !== agent.name ||
      welcomeMessage.trim() !== (agent.welcome_message || "").trim() ||
      brandColor !== (agent.brand_color || "#4f46e5") ||
      avatarPreset !== (agent.avatar_preset || null) ||
      avatarUrl !== (agent.avatar_url || null) ||
      avatarFile !== null ||
      JSON.stringify(normQuestions(quickQuestions)) !== JSON.stringify(normQuestions(agent.quick_questions)),
    onDirtyChange,
  );

  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setName(agent.name);
    setWelcomeMessage(agent.welcome_message || "");
    setQuickQuestions(agent.quick_questions || []);
    setBrandColor(agent.brand_color || "#4f46e5");
    setAvatarPreset(agent.avatar_preset || null);
    setAvatarUrl(agent.avatar_url || null);
    setAvatarFile(null);
    setAvatarFilePreview(null);
    setError(null);
  }, [agent.id, agent.name, agent.welcome_message, agent.quick_questions, agent.brand_color, agent.avatar_preset, agent.avatar_url]);

  function handleFileSelected(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setAvatarFile(file);
    const reader = new FileReader();
    reader.onload = (evt) => {
      setAvatarFilePreview(evt.target?.result as string);
    };
    reader.readAsDataURL(file);
  }

  function handleRemoveCustomAvatar() {
    setAvatarFile(null);
    setAvatarFilePreview(null);
    setAvatarUrl(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  function handleSelectPreset(presetId: string) {
    if (avatarPreset === presetId) {
      setAvatarPreset(null);
    } else {
      setAvatarPreset(presetId);
    }
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedSuccess(false);

    try {
      let currentAgent = agent;
      if (avatarFile) {
        currentAgent = await uploadAgentAvatar(token, agent.id, avatarFile);
        setAvatarUrl(currentAgent.avatar_url);
        setAvatarFile(null);
        setAvatarFilePreview(null);
      }

      const questionsList = quickQuestions
        .map((q) => ({ question: q.question.trim(), purpose: q.purpose?.trim() || null }))
        .filter((q) => q.question)
        .slice(0, 5);

      const patch: Partial<Agent> = {
        name: name.trim() || agent.name,
        welcome_message: welcomeMessage.trim() || null,
        quick_questions: questionsList.length ? questionsList : null,
        brand_color: brandColor || "#4f46e5",
        avatar_preset: avatarPreset || null,
      };

      if (!avatarFile && avatarUrl === null && agent.avatar_url !== null) {
        patch.avatar_url = null;
      }

      const updated = await updateAgent(token, agent.id, patch);
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
      onUpdated?.(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save branding");
    } finally {
      setSaving(false);
    }
  }

  // Active avatar resolution for preview
  const activeCustomSrc = avatarFilePreview || avatarUrl;
  const activePreset = PRESET_ICONS.find((p) => p.id === avatarPreset);
  const initialLetter = (name.trim() || "A")[0].toUpperCase();

  return (
    <Card className="overflow-hidden">
      <PanelHeader
        icon={
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path d="M10 2a6 6 0 00-6 6v3.586l-.707.707A1 1 0 004 14h12a1 1 0 00.707-1.707L16 11.586V8a6 6 0 00-6-6zM10 18a3 3 0 01-3-3h6a3 3 0 01-3 3z" />
          </svg>
        }
        title="Bot branding & configuration"
        subtitle="Customize your bot's name, greeting, avatar, and color. Updates reflect live in the widget."
      />

      <div className="grid grid-cols-1 gap-8 p-6 lg:grid-cols-2">
        {/* Left column: Configuration Form */}
        <form onSubmit={handleSave} className="flex flex-col gap-5">
          <div>
            <Label htmlFor="bot-name">Bot display name</Label>
            <Input
              id="bot-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Support Assistant"
              required
            />
            <p className="mt-1 text-xs text-slate-400">Shown in the widget header and tab title.</p>
          </div>

          <div>
            <Label htmlFor="welcome-msg">Welcome greeting message</Label>
            <Textarea
              id="welcome-msg"
              rows={3}
              value={welcomeMessage}
              onChange={(e) => setWelcomeMessage(e.target.value)}
              placeholder="Hi! How can I help you today?"
            />
            <p className="mt-1 text-xs text-slate-400">Sent automatically when a visitor first opens the widget.</p>
          </div>

          <div>
            <Label>Quick questions (up to 5)</Label>
            <p className="mb-2 text-xs text-slate-400">
              Shown as clickable suggestion chips before the visitor sends their first message. Leave this empty and
              suggestions are generated automatically from your knowledge. &quot;Purpose&quot; is an internal note only —
              visitors never see it and it&apos;s never sent to the AI.
            </p>
            <div className="flex flex-col gap-2">
              {quickQuestions.map((q, i) => (
                <div key={i} className="flex items-start gap-2">
                  <div className="grid flex-1 grid-cols-1 gap-2 sm:grid-cols-2">
                    <Input
                      type="text"
                      value={q.question}
                      onChange={(e) =>
                        setQuickQuestions((prev) =>
                          prev.map((item, idx) => (idx === i ? { ...item, question: e.target.value } : item))
                        )
                      }
                      placeholder="Question text, e.g. What are your hours?"
                    />
                    <Input
                      type="text"
                      value={q.purpose ?? ""}
                      onChange={(e) =>
                        setQuickQuestions((prev) =>
                          prev.map((item, idx) => (idx === i ? { ...item, purpose: e.target.value } : item))
                        )
                      }
                      placeholder="Purpose / internal note (optional)"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => setQuickQuestions((prev) => prev.filter((_, idx) => idx !== i))}
                    className="mt-1 shrink-0 rounded-lg p-2 text-slate-400 transition hover:bg-red-50 hover:text-red-600"
                    aria-label="Remove question"
                  >
                    <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                      <path
                        fillRule="evenodd"
                        d="M8.75 1A2.75 2.75 0 006 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 10.23 1.482l.149-.022.841 10.518A2.75 2.75 0 007.596 19h4.808a2.75 2.75 0 002.742-2.53l.841-10.52.149.023a.75.75 0 00.23-1.482A41.03 41.03 0 0014 4.193V3.75A2.75 2.75 0 0011.25 1h-2.5zM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4zM8.58 7.72a.75.75 0 00-1.5.06l.3 7.5a.75.75 0 101.5-.06l-.3-7.5zm4.34.06a.75.75 0 10-1.5-.06l-.3 7.5a.75.75 0 101.5.06l.3-7.5z"
                        clipRule="evenodd"
                      />
                    </svg>
                  </button>
                </div>
              ))}
              {quickQuestions.length === 0 && (
                <p className="rounded-xl border border-dashed border-slate-200 px-4 py-4 text-center text-xs text-slate-400">
                  No quick questions yet — the widget will fall back to a generic default list.
                </p>
              )}
            </div>
            <Button
              type="button"
              variant="secondary"
              onClick={() =>
                setQuickQuestions((prev) =>
                  prev.length >= 5 ? prev : [...prev, { question: "", purpose: "" }]
                )
              }
              disabled={quickQuestions.length >= 5}
              className="mt-2"
            >
              + Add question
            </Button>
          </div>

          <div>
            <Label>Primary brand color</Label>
            <div className="flex items-center gap-3">
              <input
                type="color"
                value={brandColor}
                onChange={(e) => setBrandColor(e.target.value)}
                className="h-10 w-12 cursor-pointer rounded-lg border border-slate-200 bg-white p-1"
                aria-label="Pick color"
              />
              <Input
                type="text"
                value={brandColor}
                onChange={(e) => {
                  const val = e.target.value;
                  if (val.startsWith("#") || val === "") setBrandColor(val);
                  else setBrandColor("#" + val);
                }}
                maxLength={7}
                placeholder="#4f46e5"
                className="w-32 font-mono uppercase"
              />
              <span className="text-xs text-slate-400">Accent for header, bubble & user messages</span>
            </div>
          </div>

          <div>
            <Label>Bot avatar</Label>
            <p className="mb-2 text-xs text-slate-500">Pick a preset icon or upload a custom image (custom image takes precedence).</p>

            {/* Custom Avatar Upload */}
            <div className="mb-4 rounded-xl border border-slate-200 bg-slate-50/50 p-4">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Custom Image</span>
              <div className="mt-2.5 flex items-center gap-3">
                {activeCustomSrc ? (
                  <div className="relative flex h-14 w-14 shrink-0 items-center justify-center overflow-hidden rounded-full border border-slate-200 bg-white shadow-sm">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={activeCustomSrc} alt="Custom avatar preview" className="h-full w-full object-cover" />
                  </div>
                ) : (
                  <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border border-dashed border-slate-300 bg-slate-100 text-xs text-slate-400">
                    None
                  </div>
                )}
                <div className="flex flex-col gap-1.5">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50"
                    >
                      {activeCustomSrc ? "Replace image" : "Upload image"}
                    </button>
                    {activeCustomSrc && (
                      <button
                        type="button"
                        onClick={handleRemoveCustomAvatar}
                        className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-600 transition hover:bg-red-100"
                      >
                        Remove
                      </button>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-400">PNG, JPG, WebP, GIF under 5 MB</span>
                </div>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp,image/gif"
                  onChange={handleFileSelected}
                  className="hidden"
                />
              </div>
            </div>

            {/* Preset Icons */}
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Preset Icons</span>
              <div className="mt-2 grid grid-cols-3 gap-2 sm:grid-cols-6">
                {PRESET_ICONS.map((p) => {
                  const isSelected = avatarPreset === p.id && !activeCustomSrc;
                  return (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => handleSelectPreset(p.id)}
                      className={`flex flex-col items-center gap-1.5 rounded-xl border p-2.5 text-xs transition ${
                        isSelected
                          ? "border-indigo-600 bg-indigo-50/70 text-indigo-700 shadow-sm"
                          : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50"
                      }`}
                    >
                      <div
                        className={`flex h-8 w-8 items-center justify-center rounded-lg ${isSelected ? "text-white" : "bg-slate-100 text-slate-500"}`}
                        style={isSelected ? { backgroundColor: brandColor } : undefined}
                      >
                        {p.render("h-4 w-4")}
                      </div>
                      <span className="text-[11px] font-medium">{p.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <FieldError>{error}</FieldError>

          <div className="flex items-center gap-3 pt-2">
            <Button type="submit" loading={saving}>
              {saving ? "Saving..." : "Save branding"}
            </Button>
            {savedSuccess && (
              <span className="flex items-center gap-1.5 text-xs font-medium text-emerald-600">
                <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                  <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
                </svg>
                Changes saved!
              </span>
            )}
          </div>
        </form>

        {/* Right column: Live Widget Preview */}
        <div className="flex flex-col items-center justify-center rounded-2xl border border-slate-100 bg-slate-50/70 p-6">
          <div className="mb-3 flex w-full max-w-[320px] items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Live Preview</span>
            <span className="flex items-center gap-1 text-[11px] text-emerald-600">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Real-time
            </span>
          </div>

          {/* Mini Mock Widget Window */}
          <div className="relative w-full max-w-[320px] overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-xl transition-all">
            {/* Header */}
            <div
              className="flex items-center gap-2.5 px-4 py-3 text-white transition-colors duration-200"
              style={{ backgroundColor: brandColor }}
            >
              {/* Avatar */}
              <div className="flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-full bg-white/25 text-xs font-bold text-white shadow-inner">
                {activeCustomSrc ? (
                  /* eslint-disable-next-line @next/next/no-img-element */
                  <img src={activeCustomSrc} alt="Avatar" className="h-full w-full object-cover" />
                ) : activePreset ? (
                  activePreset.render("h-4 w-4 text-white")
                ) : (
                  initialLetter
                )}
              </div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs font-semibold leading-tight">{name || "Assistant"}</div>
                <div className="text-[10px] text-white/80">Typically replies instantly</div>
              </div>
              <div className="rounded p-1 text-white/80">
                <svg className="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor">
                  <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
                </svg>
              </div>
            </div>

            {/* Chat Messages */}
            <div className="flex h-56 flex-col gap-2.5 overflow-y-auto bg-slate-50/50 p-3.5 text-xs">
              {/* Welcome message */}
              <div className="flex justify-start">
                <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-white px-3 py-2 text-slate-800 shadow-sm border border-slate-100">
                  {welcomeMessage || "Hi! How can I help you today?"}
                </div>
              </div>

              {/* Sample visitor message */}
              <div className="flex justify-end">
                <div
                  className="max-w-[85%] rounded-2xl rounded-br-sm px-3 py-2 text-white shadow-sm transition-colors duration-200"
                  style={{ backgroundColor: brandColor }}
                >
                  What are your business hours?
                </div>
              </div>

              {/* Sample bot response */}
              <div className="flex justify-start">
                <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-white px-3 py-2 text-slate-800 shadow-sm border border-slate-100">
                  We are available Monday to Friday, 9am to 6pm!
                </div>
              </div>
            </div>

            {/* Input Bar */}
            <div className="flex items-center gap-2 border-t border-slate-100 bg-white p-2.5">
              <div className="flex-1 rounded-lg border border-slate-200 bg-slate-50/50 px-2.5 py-1.5 text-[11px] text-slate-400">
                Type a message...
              </div>
              <div
                className="flex h-7 w-7 items-center justify-center rounded-lg text-white shadow-sm transition-colors duration-200"
                style={{ backgroundColor: brandColor }}
              >
                <svg className="h-3 w-3" viewBox="0 0 20 20" fill="currentColor">
                  <path d="M3.105 2.289a.75.75 0 00-.826.95l1.414 4.925A1.5 1.5 0 005.135 9.25h6.115a.75.75 0 010 1.5H5.135a1.5 1.5 0 00-1.442 1.086l-1.414 4.926a.75.75 0 00.826.95 28.897 28.897 0 0015.293-7.155.75.75 0 000-1.114A28.897 28.897 0 003.105 2.289z" />
                </svg>
              </div>
            </div>

            {/* Footer */}
            <div className="flex items-center justify-center gap-1 bg-slate-50 py-1 text-center text-[9px] text-slate-400">
              <img src="/dilogo.png" alt="Digidara" className="h-2.5 w-2.5 rounded-full object-contain" />
              Powered by Digidara
            </div>
          </div>

          {/* Launcher Bubble Preview */}
          <div className="mt-4 flex items-center gap-2 text-xs text-slate-400">
            <span>Launcher Bubble:</span>
            <div
              className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full text-white shadow-md transition-transform hover:scale-105"
              style={{ backgroundColor: brandColor }}
            >
              {activeCustomSrc ? (
                /* eslint-disable-next-line @next/next/no-img-element */
                <img src={activeCustomSrc} alt="Avatar bubble" className="h-full w-full object-cover" />
              ) : activePreset ? (
                activePreset.render("h-4 w-4 text-white")
              ) : (
                <svg className="h-4 w-4 fill-white" viewBox="0 0 24 24">
                  <path d="M20 2H4a2 2 0 00-2 2v13a2 2 0 002 2h3l3 3 3-3h5a2 2 0 002-2V4a2 2 0 00-2-2z" />
                </svg>
              )}
            </div>
          </div>
        </div>
      </div>
    </Card>
  );
}

/* ------------------------------------------------------------------ */
/* LeadCapturePanel                                                     */
/* ------------------------------------------------------------------ */

const FIELD_MODES: { value: LeadFieldMode; label: string; desc: string }[] = [
  { value: "required", label: "Required", desc: "Visitor must fill this in" },
  { value: "optional", label: "Optional", desc: "Shown but skippable" },
  { value: "hidden",   label: "Hidden",   desc: "Not shown at all" },
];

function ModeSelector({
  value,
  onChange,
}: {
  value: LeadFieldMode;
  onChange: (v: LeadFieldMode) => void;
}) {
  return (
    <div className="flex gap-1.5">
      {FIELD_MODES.map((m) => (
        <button
          key={m.value}
          type="button"
          title={m.desc}
          onClick={() => onChange(m.value)}
          className={`rounded-lg border px-3 py-1 text-xs font-medium transition ${
            value === m.value
              ? "border-indigo-600 bg-indigo-600 text-white shadow-sm"
              : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50"
          }`}
        >
          {m.label}
        </button>
      ))}
    </div>
  );
}

const FIELD_TYPES: { value: LeadFieldType; label: string; placeholder: string }[] = [
  { value: "text", label: "Text", placeholder: "Short answer" },
  { value: "email", label: "Email", placeholder: "you@example.com" },
  { value: "phone", label: "Phone", placeholder: "+1 555 000 0000" },
  { value: "number", label: "Number", placeholder: "0" },
];

function makeFieldKey(): string {
  try {
    return crypto.randomUUID();
  } catch {
    return `field_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  }
}

function SettingsPanel({
  token,
  agent,
  onUpdated,
  onDirtyChange,
}: {
  token: string;
  agent: Agent;
  onUpdated?: (updated: Agent) => void;
  onDirtyChange?: (dirty: boolean) => void;
}) {
  const [name, setName] = useState(agent.name);
  const [tone, setTone] = useState(agent.tone);
  const [rules, setRules] = useState(agent.rules || "");
  useReportDirty(name !== agent.name || tone !== agent.tone || rules !== (agent.rules || ""), onDirtyChange);
  const [saving, setSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setName(agent.name);
    setTone(agent.tone);
    setRules(agent.rules || "");
    setError(null);
  }, [agent.id, agent.name, agent.tone, agent.rules]);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedSuccess(false);
    try {
      const updated = await updateAgent(token, agent.id, { name, tone, rules });
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
      onUpdated?.(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="overflow-hidden">
      <PanelHeader
        icon={
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path fillRule="evenodd" d="M11.49 3.17c-.38-1.56-2.6-1.56-2.98 0a1.532 1.532 0 01-2.286.948c-1.372-.836-2.942.734-2.106 2.106.54.886.061 2.042-.947 2.287-1.561.379-1.561 2.6 0 2.978a1.532 1.532 0 01.947 2.287c-.836 1.372.734 2.942 2.106 2.106a1.532 1.532 0 012.287.947c.379 1.561 2.6 1.561 2.978 0a1.533 1.533 0 012.287-.947c1.372.836 2.942-.734 2.106-2.106a1.533 1.533 0 01.947-2.287c1.561-.379 1.561-2.6 0-2.978a1.532 1.532 0 01-.947-2.287c.836-1.372-.734-2.942-2.106-2.106a1.532 1.532 0 01-2.287-.947zM10 13a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
          </svg>
        }
        title="Agent settings"
        subtitle="Name, tone, and the system prompt that shapes how this agent thinks and responds — on every connected channel."
      />
      <form onSubmit={handleSave} className="flex flex-col gap-5 p-6">
        <div>
          <Label>Agent name</Label>
          <Input type="text" required value={name} onChange={(e) => setName(e.target.value)} />
          <p className="mt-1 text-xs text-slate-400">Shown to visitors as who they&apos;re chatting with.</p>
        </div>
        <div>
          <Label>Tone of voice</Label>
          <Select value={tone} onChange={(e) => setTone(e.target.value)}>
            {TONES.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </Select>
          <p className="mt-1 text-xs text-slate-400">How the agent should sound when it replies.</p>
        </div>
        <div>
          <Label>System prompt <span className="normal-case text-slate-400">(optional)</span></Label>
          <Textarea
            rows={6}
            placeholder={"e.g. You're a warm, patient travel consultant. Always confirm destination and dates before quoting prices. Never discuss competitors."}
            value={rules}
            onChange={(e) => setRules(e.target.value)}
          />
          <p className="mt-1 text-xs text-slate-400">
            Describe exactly how this agent should think and behave. Injected into every reply this agent generates, on every connected channel.
          </p>
          <SystemPromptExamples onPick={(text) => setRules(text)} />
        </div>
        <FieldError>{error}</FieldError>
        <div className="flex items-center gap-3 pt-1">
          <Button type="submit" loading={saving}>{saving ? "Saving..." : "Save settings"}</Button>
          {savedSuccess && (
            <span className="flex items-center gap-1.5 text-xs font-medium text-emerald-600">
              <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
              </svg>
              Changes saved!
            </span>
          )}
        </div>
      </form>
    </Card>
  );
}

function LeadCapturePanel({
  token,
  agent,
  onUpdated,
  onDirtyChange,
}: {
  token: string;
  agent: Agent;
  onUpdated?: (updated: Agent) => void;
  onDirtyChange?: (dirty: boolean) => void;
}) {
  const savedFields: LeadCaptureField[] = agent.lead_capture_fields ?? [];
  const [fields, setFields] = useState<LeadCaptureField[]>(savedFields);
  const [phoneRegion, setPhoneRegion] = useState(agent.phone_region || "IN");
  const [saving, setSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useReportDirty(
    phoneRegion !== (agent.phone_region || "IN") ||
    JSON.stringify(normFields(fields)) !== JSON.stringify(normFields(savedFields)),
    onDirtyChange,
  );

  // Keep local state in sync when a different agent is selected
  useEffect(() => {
    setFields(agent.lead_capture_fields ?? []);
    setPhoneRegion(agent.phone_region || "IN");
    setError(null);
  }, [agent.id, agent.lead_capture_fields, agent.phone_region]);


  // What visitors actually experience is decided by what is SAVED, not by the draft being edited.
  const visibleSaved = savedFields.filter((f) => f.mode !== "hidden");
  const captureOn = visibleSaved.length > 0;
  const formRequired = agent.channel === "website" && visibleSaved.some((f) => f.mode === "required");

  function updateField(key: string, patch: Partial<LeadCaptureField>) {
    setFields((prev) => prev.map((f) => (f.key === key ? { ...f, ...patch } : f)));
  }

  function addField() {
    if (fields.length >= 8) return;
    setFields((prev) => [...prev, { key: makeFieldKey(), label: "", type: "text", mode: "required" }]);
  }

  function removeField(key: string) {
    setFields((prev) => prev.filter((f) => f.key !== key));
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedSuccess(false);

    const cleaned = fields.filter((f) => f.label.trim());

    try {
      const updated = await updateAgent(token, agent.id, { lead_capture_fields: cleaned, phone_region: phoneRegion });
      setFields(cleaned);
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
      onUpdated?.(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save lead capture settings");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="overflow-hidden">
      <PanelHeader
        icon={
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path d="M10 9a3 3 0 100-6 3 3 0 000 6zM6 8a2 2 0 11-4 0 2 2 0 014 0zM1.49 15.326a.78.78 0 01-.358-.442 3 3 0 014.308-3.516 6.484 6.484 0 00-1.905 3.959c-.023.222-.014.442.025.654a4.97 4.97 0 01-2.07-.655zM16.44 15.98a4.97 4.97 0 002.07-.654.78.78 0 00.357-.442 3 3 0 00-4.308-3.517 6.484 6.484 0 011.907 3.96 2.32 2.32 0 01-.026.654zM18 8a2 2 0 11-4 0 2 2 0 014 0zM5.304 16.19a.844.844 0 01-.277-.71 5 5 0 019.947 0 .843.843 0 01-.277.71A6.975 6.975 0 0110 18a6.974 6.974 0 01-4.696-1.81z" />
          </svg>
        }
        title="Lead capture settings"
        subtitle="Choose what to collect from visitors. If you add nothing, your assistant simply answers questions and no leads are created."
      />

      <div className="grid grid-cols-1 gap-8 p-6">
        {/* Left: field configuration */}
        <form onSubmit={handleSave} className="flex flex-col gap-4">
          <div
            className={`flex items-start gap-3 rounded-xl border px-4 py-3 ${
              captureOn ? "border-emerald-200 bg-emerald-50/60" : "border-slate-200 bg-slate-50"
            }`}
          >
            <span className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${captureOn ? "bg-emerald-500" : "bg-slate-400"}`} />
            <div className="text-sm leading-6">
              <p className={`font-semibold ${captureOn ? "text-emerald-800" : "text-slate-700"}`}>
                Lead capture is {captureOn ? "ON" : "OFF"}
              </p>
              <p className="text-slate-600">
                {!captureOn
                  ? "Your assistant answers questions normally. It never asks for contact details and no leads are created."
                  : agent.channel === "website"
                    ? formRequired
                      ? "Visitors fill in this form before the chat opens. They can't skip the required fields."
                      : "Visitors see this form before chatting and can skip it. Everything is optional."
                    : "Your assistant asks for these details during the conversation, once the customer shows interest."}
              </p>
            </div>
          </div>

          <div className="flex flex-col gap-3">
            {fields.map((f) => (
              <div key={f.key} className="flex flex-col gap-2 rounded-xl border border-slate-100 bg-slate-50/60 p-3">
                <div className="flex items-center gap-2">
                  <Input
                    type="text"
                    value={f.label}
                    onChange={(e) => updateField(f.key, { label: e.target.value })}
                    placeholder="Field label, e.g. Company name"
                    className="flex-1"
                  />
                  <Select
                    value={f.type}
                    onChange={(e) => updateField(f.key, { type: e.target.value as LeadFieldType })}
                    className="w-32"
                  >
                    {FIELD_TYPES.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.label}
                      </option>
                    ))}
                  </Select>
                  <button
                    type="button"
                    onClick={() => removeField(f.key)}
                    className="shrink-0 rounded-lg p-2 text-slate-400 transition hover:bg-red-50 hover:text-red-600"
                    aria-label={`Remove ${f.label || "field"}`}
                  >
                    <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                      <path
                        fillRule="evenodd"
                        d="M8.75 1A2.75 2.75 0 006 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 10.23 1.482l.149-.022.841 10.518A2.75 2.75 0 007.596 19h4.808a2.75 2.75 0 002.742-2.53l.841-10.52.149.023a.75.75 0 00.23-1.482A41.03 41.03 0 0014 4.193V3.75A2.75 2.75 0 0011.25 1h-2.5zM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4zM8.58 7.72a.75.75 0 00-1.5.06l.3 7.5a.75.75 0 101.5-.06l-.3-7.5zm4.34.06a.75.75 0 10-1.5-.06l-.3 7.5a.75.75 0 101.5.06l.3-7.5z"
                        clipRule="evenodd"
                      />
                    </svg>
                  </button>
                </div>
                <ModeSelector value={f.mode} onChange={(mode) => updateField(f.key, { mode })} />
                <p className="flex items-center gap-1.5 text-[11px] text-slate-500">
                  <svg className="h-3.5 w-3.5 shrink-0 text-emerald-500" viewBox="0 0 20 20" fill="currentColor">
                    <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
                  </svg>
                  Accepts: {fieldRule(f.type, phoneRegion)}
                </p>
              </div>
            ))}

            {fields.length === 0 && (
              <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-slate-200 px-4 py-7 text-center">
                <p className="text-sm text-slate-500">No fields yet. Add the details you want, or leave this empty to keep lead capture off.</p>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setFields(DEFAULT_LEAD_CAPTURE_FIELDS.map((f) => ({ ...f })))}
                >
                  Start with Name, Email and Phone
                </Button>
              </div>
            )}
          </div>

          <Button
            type="button"
            variant="secondary"
            onClick={addField}
            disabled={fields.length >= 8}
            className="self-start"
          >
            + Add field
          </Button>

          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <Label htmlFor="phone-region">Accept phone numbers from</Label>
            <Select id="phone-region" value={phoneRegion} onChange={(e) => setPhoneRegion(e.target.value)}>
              {PHONE_REGIONS.map((r) => (
                <option key={r.value} value={r.value}>{r.label}</option>
              ))}
            </Select>
            <p className="mt-1.5 text-xs leading-5 text-slate-500">
              {phoneRegion === "IN"
                ? "Only Indian mobile numbers are accepted. Numbers from other countries are rejected and the customer is asked to re-enter."
                : phoneRegion === "ANY"
                  ? "Numbers from every country are accepted, but customers must include their country code, like +44 or +971."
                  : `Only ${PHONE_REGIONS.find((r) => r.value === phoneRegion)?.label ?? "local"} numbers are accepted. Numbers from other countries are rejected.`}
            </p>
          </div>

          <div className="rounded-xl border border-amber-100 bg-amber-50/60 px-4 py-3 text-xs text-amber-700">
            <strong>How it works:</strong> on your website, visitors fill in these fields before the chat starts. On WhatsApp, Instagram and Messenger the assistant asks for them in the conversation once the customer shows interest (on WhatsApp it already knows the phone number). Remove every field and save to turn lead capture off.
          </div>

          <FieldError>{error}</FieldError>

          <div className="flex items-center gap-3 pt-1">
            <Button type="submit" loading={saving}>
              {saving ? "Saving..." : "Save settings"}
            </Button>
            {savedSuccess && (
              <span className="flex items-center gap-1.5 text-xs font-medium text-emerald-600">
                <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                  <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
                </svg>
                Changes saved!
              </span>
            )}
          </div>
        </form>

      </div>
    </Card>
  );
}
