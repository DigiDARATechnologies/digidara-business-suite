import { useState, useRef, useEffect, useCallback, useSyncExternalStore } from "react";
import { currentGeneration } from "@/lib/session-client";
import { chatPrivacyEpoch, purgeLegacyChatHistory, subscribeChatPrivacy, chatRequestIsCurrent } from "@/lib/chat-privacy";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Bot, Check, Copy, RefreshCw, RotateCcw, Square, User } from "lucide-react";

interface Message {
  id: string;
  role: "assistant" | "user";
  content: string;
  timestamp: Date;
}

const ADMIN_WELCOME_MSG: Message = {
  id: "welcome-admin",
  role: "assistant",
  content:
    "Hello! I’m your **DigiDARA Admin AI**.\n\nI can help you understand live workforce data, find employees, review attendance and leave activity, check payroll information, and guide you through admin workflows.\n\nWhat would you like to work on?",
  timestamp: new Date(),
};

const EMPLOYEE_WELCOME_MSG: Message = {
  id: "welcome-employee",
  role: "assistant",
  content:
    "👋 Hi! I'm your **DigiDARA People Assistant**.\n\nI can help you with:\n• 📅 Your attendance & leave information\n• 💼 Your assigned tasks\n• 💰 Your salary details\n• 📋 How to use any feature on this platform\n\nWhat do you need help with today? 😊",
  timestamp: new Date(),
};

const PUBLIC_WELCOME_MSG: Message = {
  id: "welcome-public",
  role: "assistant",
  content:
    "👋 Welcome to DigiDARA People!\n\nI'm your **Product Assistant**. How can I help you today? You can ask me about our features, pricing, security, or how to get started. 😊",
  timestamp: new Date(),
};

const ADMIN_QUICK = [
  "Executive morning briefing",
  "Show today's attendance summary",
  "Who is absent today?",
  "Show pending leave requests",
  "Show leave analytics this month",
  "Show approved leave requests this month",
  "Show permission requests",
  "Who has taken the most leave?",
  "Show this month's payroll",
];

const EMPLOYEE_QUICK = [
  "Explain my payslip",
  "Show my attendance this month",
  "What are my pending tasks?",
  "How do I apply for leave?",
  "How do I check my salary?",
  "How do I apply for resignation?",
  "How do I update my profile?",
];

const PUBLIC_QUICK = [
  "What is DigiDARA People?",
  "Tell me about the core features",
  "Is my data secure?",
  "How can I request a demo?",
  "Why choose DigiDARA People?",
];

function RenderInline({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return (
    <>
      {parts.map((part, index) => {
        if (part.startsWith("**") && part.endsWith("**")) {
          return <strong key={index}>{part.slice(2, -2)}</strong>;
        }
        if (part.startsWith("`") && part.endsWith("`")) {
          return <code key={index}>{part.slice(1, -1)}</code>;
        }
        return <span key={index}>{part}</span>;
      })}
    </>
  );
}

// Render structured assistant responses without injecting raw HTML.
function RenderMessage({ content }: { content: string }) {
  const sections = content.split("```");

  return (
    <div className="chatbot-msg-content">
      {sections.map((section, sectionIndex) => {
        if (sectionIndex % 2 === 1) {
          const code = section.replace(/^[a-zA-Z0-9_-]+\n/, "");
          return (
            <pre key={sectionIndex} className="chatbot-code-block">
              <code>{code.trim()}</code>
            </pre>
          );
        }

        return section.split("\n").map((line, lineIndex) => {
          const trimmed = line.trim();
          const key = `${sectionIndex}-${lineIndex}`;

          if (!trimmed) {
            return <div key={key} className="chatbot-paragraph-gap" aria-hidden="true" />;
          }

          const headingMatch = trimmed.match(/^#{1,3}\s+(.+)$/);
          if (headingMatch) {
            return (
              <div key={key} className="chatbot-markdown-heading">
                <RenderInline text={headingMatch[1]} />
              </div>
            );
          }

          const bulletMatch = trimmed.match(/^[-*•]\s+(.+)$/);
          if (bulletMatch) {
            return (
              <div key={key} className="chatbot-markdown-list-item">
                <span className="chatbot-list-marker">•</span>
                <span><RenderInline text={bulletMatch[1]} /></span>
              </div>
            );
          }

          const numberedMatch = trimmed.match(/^(\d+)\.\s+(.+)$/);
          if (numberedMatch) {
            return (
              <div key={key} className="chatbot-markdown-list-item">
                <span className="chatbot-number-marker">{numberedMatch[1]}.</span>
                <span><RenderInline text={numberedMatch[2]} /></span>
              </div>
            );
          }

          return (
            <p key={key}>
              <RenderInline text={line} />
            </p>
          );
        });
      })}
    </div>
  );
}

type ChatbotProps = {
  isPublic?: boolean;
  userRole?: string;
  userKey?: string | number;
  onOpenChange?: (isOpen: boolean) => void;
  compact?: boolean;
};

function chatIdentitySnapshot() {
  return JSON.stringify([chatPrivacyEpoch(), currentGeneration(), localStorage.getItem('user')]);
}

export function ChatbotWidget(props: ChatbotProps) {
  const identity = useSyncExternalStore(subscribeChatPrivacy, chatIdentitySnapshot);
  return <ChatbotSession key={JSON.stringify([identity, props.userKey, props.userRole, props.isPublic])} {...props} />;
}

function ChatbotSession({
  isPublic = false,
  userRole = "Admin",
  userKey,
  onOpenChange,
  compact = false,
}: ChatbotProps) {
  const [isOpen, setIsOpen] = useState(false);

  const isEmployee = !isPublic && userRole?.toLowerCase() === "employee";
  const initialMsg = isPublic ? PUBLIC_WELCOME_MSG : isEmployee ? EMPLOYEE_WELCOME_MSG : ADMIN_WELCOME_MSG;
  const quickQuestions = isPublic ? PUBLIC_QUICK : isEmployee ? EMPLOYEE_QUICK : ADMIN_QUICK;

  const [messages, setMessages] = useState<Message[]>(() => {
    purgeLegacyChatHistory();
    return [initialMsg];
  });
  const mountedEpoch = useRef(chatPrivacyEpoch()).current;
  const mountedGeneration = useRef(currentGeneration()).current;
  const [inputValue, setInputValue] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [showTooltip, setShowTooltip] = useState(true);
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const requestInFlightRef = useRef(false);
  const requestControllerRef = useRef<AbortController | null>(null);

  // Remount on identity changes. Abort and reject even a transport that ignores abort.
  useEffect(() => () => { requestControllerRef.current?.abort(); }, []);

  // Scroll only the message list so older questions move upward and remain available.
  useEffect(() => {
    if (!isOpen) return;

    const frame = window.requestAnimationFrame(() => {
      const container = messagesContainerRef.current;
      if (container) {
        container.scrollTo({ top: container.scrollHeight, behavior: "smooth" });
      } else {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });

    return () => window.cancelAnimationFrame(frame);
  }, [messages, isLoading, isOpen]);

  // Focus input when opened
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 200);
      setShowTooltip(false);
    }
  }, [isOpen]);

  useEffect(() => {
    onOpenChange?.(isOpen);
  }, [isOpen, onOpenChange]);

  // Hide tooltip after 6 seconds
  useEffect(() => {
    const timer = setTimeout(() => setShowTooltip(false), 6000);
    return () => clearTimeout(timer);
  }, []);

  const sendMessage = useCallback(
    async (text: string, retryLast = false) => {
      const trimmed = text.trim();
      if (!trimmed || isLoading || requestInFlightRef.current) return;

      const userMsg: Message = {
        id: `u-${Date.now()}`,
        role: "user",
        content: trimmed,
        timestamp: new Date(),
      };

      const lastUserIndex = retryLast
        ? messages.map((message) => message.role).lastIndexOf("user")
        : -1;
      const baseMessages = retryLast && lastUserIndex >= 0
        ? messages.slice(0, lastUserIndex + 1)
        : messages;
      const controller = new AbortController();
      const isCurrent = () => chatRequestIsCurrent(controller, mountedEpoch, mountedGeneration, currentGeneration());
      if (!isCurrent()) return;
      requestInFlightRef.current = true;
      requestControllerRef.current = controller;
      setMessages(retryLast ? baseMessages : [...messages, userMsg]);
      setInputValue("");
      setIsLoading(true);
      if (inputRef.current) {
        inputRef.current.style.height = "52px";
        inputRef.current.style.overflowY = "hidden";
      }

      try {
        let res: Response;
        const normalizedRole = (userRole || "").toLowerCase();
        const isAdmin = normalizedRole === "admin" || normalizedRole === "administrator" || normalizedRole === "company_admin" || normalizedRole === "hr_admin" || normalizedRole === "platform_super_admin" || normalizedRole.includes("admin");

        if (isPublic) {
          res = await fetch("/api/chatbot/public", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: trimmed }),
            signal: controller.signal,
          });
        } else if (isAdmin) {
          // Admin AI uses the dedicated Admin AI endpoint
          res = await fetchWithAuth("/api/admin-ai/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: trimmed }),
            signal: controller.signal,
          });
        } else {
          res = await fetchWithAuth("/api/chatbot/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: trimmed }),
            signal: controller.signal,
          });
        }

        const data = await res.json();
        if (!isCurrent()) return;
        
        // Handle response formats ({ answer } vs { response }) seamlessly
        const rawText = data.answer ?? data.response;
        let responseText: string;
        if (res.ok && data.success && typeof rawText === "string") {
          responseText = rawText.trim();
        } else {
          responseText = `⚠️ ${data.error || data.message || "Something went wrong. Please try again."}`;
        }

        setMessages((current) => [
          ...current,
          {
            id: `b-${Date.now()}`,
            role: "assistant",
            content: responseText || "I couldn't prepare a response. Please try asking that again.",
            timestamp: new Date(),
          },
        ]);
      } catch (error: any) {
        if (!isCurrent() || error?.name === "AbortError") return;

        setMessages((current) => [
          ...current,
          {
            id: `err-${Date.now()}`,
            role: "assistant",
            content: "I could not reach the assistant service. Please check the connection and try again.",
            timestamp: new Date(),
          },
        ]);
      } finally {
        if (requestControllerRef.current !== controller) return;
        requestControllerRef.current = null;
        requestInFlightRef.current = false;
        setIsLoading(false);
      }
    },
    [isLoading, isPublic, messages, mountedEpoch, mountedGeneration]
  );

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(inputValue);
  };

  const handleNewChat = () => {
    requestControllerRef.current?.abort();
    setMessages([initialMsg]);
    setInputValue("");
    requestInFlightRef.current = false;
    setIsLoading(false);
    if (inputRef.current) {
      inputRef.current.style.height = "52px";
      inputRef.current.style.overflowY = "hidden";
    }
    purgeLegacyChatHistory();
    window.requestAnimationFrame(() => inputRef.current?.focus());
  };

  const handleStop = () => {
    requestControllerRef.current?.abort();
    requestControllerRef.current = null;
    requestInFlightRef.current = false;
    setIsLoading(false);
    window.requestAnimationFrame(() => inputRef.current?.focus());
  };

  const handleCopy = async (message: Message) => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopiedMessageId(message.id);
      window.setTimeout(() => setCopiedMessageId(null), 1600);
    } catch {
      setCopiedMessageId(null);
    }
  };

  const handleRegenerate = () => {
    const lastUserMessage = [...messages].reverse().find((message) => message.role === "user");
    if (lastUserMessage) sendMessage(lastUserMessage.content, true);
  };

  const handleComposerKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!isLoading && inputValue.trim()) sendMessage(inputValue);
    }
  };

  const handleComposerChange = (event: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputValue(event.target.value);
    event.currentTarget.style.height = "52px";
    event.currentTarget.style.height = `${Math.min(event.currentTarget.scrollHeight, 132)}px`;
    event.currentTarget.style.overflowY = event.currentTarget.scrollHeight > 132 ? "auto" : "hidden";
  };

  const formatTime = (d: Date) =>
    d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });

  return (
    <>
      {/* ── Styles ─────────────────────────────────────────────────────── */}
      <style>{`
        /* Widget container */
        .chatbot-root {
          position: fixed;
          bottom: 24px;
          right: 24px;
          z-index: 60;
          font-family: 'Inter', 'Plus Jakarta Sans', sans-serif;
        }

        /* Floating button */
        .chatbot-fab {
          display: flex;
          align-items: center;
          gap: 10px;
          background: linear-gradient(135deg, #0F1E4D 0%, #3B4FD8 60%, #6C4BEF 100%);
          color: #fff;
          border: none;
          border-radius: 50px;
          padding: 14px 22px;
          cursor: pointer;
          box-shadow: 0 8px 32px rgba(59, 79, 216, 0.45), 0 2px 8px rgba(0,0,0,0.18);
          font-size: 15px;
          font-weight: 700;
          letter-spacing: 0.02em;
          transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
          outline: none;
          position: relative;
          overflow: hidden;
        }
        .chatbot-fab:hover {
          transform: translateY(-3px) scale(1.04);
          box-shadow: 0 16px 40px rgba(59, 79, 216, 0.55), 0 4px 12px rgba(0,0,0,0.2);
        }
        .chatbot-fab:active { transform: scale(0.97); }

        .chatbot-root.chatbot-compact .chatbot-fab {
          width: 52px;
          height: 52px;
          justify-content: center;
          gap: 0;
          border-radius: 50%;
          padding: 0;
          font-size: 0;
        }

        .chatbot-root.chatbot-compact .chatbot-fab-icon {
          width: 34px;
          height: 34px;
        }

        .chatbot-root.chatbot-compact .chatbot-fab-icon::after,
        .chatbot-root.chatbot-compact .chatbot-tooltip {
          display: none;
        }

        .chatbot-fab-icon {
          width: 38px;
          height: 38px;
          background: rgba(255,255,255,0.18);
          border-radius: 50%;
          display: flex;
          align-items: center;
          justify-content: center;
          flex-shrink: 0;
          border: 2px solid rgba(255,255,255,0.3);
        }

        /* Pulse ring on icon */
        .chatbot-fab-icon::after {
          content: '';
          position: absolute;
          width: 52px;
          height: 52px;
          border-radius: 50%;
          background: rgba(107, 75, 239, 0.25);
          animation: chatbot-pulse 2.5s ease-in-out infinite;
          pointer-events: none;
          bottom: 9px;
          right: 18px;
        }
        @keyframes chatbot-pulse {
          0% { transform: scale(1); opacity: 0.6; }
          70% { transform: scale(1.6); opacity: 0; }
          100% { transform: scale(1); opacity: 0; }
        }

        /* Tooltip bubble */
        .chatbot-tooltip {
          position: absolute;
          bottom: calc(100% + 14px);
          right: 0;
          background: white;
          border-radius: 18px 18px 4px 18px;
          padding: 10px 16px;
          font-size: 13px;
          font-weight: 600;
          color: #0F1E4D;
          white-space: nowrap;
          box-shadow: 0 8px 24px rgba(0,0,0,0.12);
          border: 1px solid #E0E7FF;
          animation: chatbot-fadeIn 0.4s ease;
          pointer-events: none;
        }
        .chatbot-tooltip::after {
          content: '';
          position: absolute;
          bottom: -8px;
          right: 22px;
          width: 0;
          height: 0;
          border-left: 8px solid transparent;
          border-right: 8px solid transparent;
          border-top: 8px solid white;
        }

        /* Chat window */
        .chatbot-window {
          position: absolute;
          bottom: calc(100% + 14px);
          right: 0;
          width: 410px;
          max-width: calc(100vw - 24px);
          background: #fff;
          border-radius: 24px;
          box-shadow: 0 30px 80px -18px rgba(15,23,42,0.38), 0 10px 30px rgba(15,23,42,0.12);
          display: flex;
          flex-direction: column;
          overflow: hidden;
          animation: chatbot-slideUp 0.35s cubic-bezier(0.34, 1.56, 0.64, 1);
          height: 680px;
          max-height: calc(100vh - 112px);
          max-height: calc(100dvh - 112px);
          border: 1px solid #DDE4F0;
        }
        @keyframes chatbot-slideUp {
          from { opacity: 0; transform: translateY(20px) scale(0.96); }
          to   { opacity: 1; transform: translateY(0) scale(1); }
        }
        @keyframes chatbot-fadeIn {
          from { opacity: 0; transform: translateY(6px); }
          to   { opacity: 1; transform: translateY(0); }
        }

        /* Header */
        .chatbot-header {
          background: linear-gradient(135deg, #0F2557 0%, #0F1E4D 55%, #17338F 100%);
          padding: 16px 18px;
          display: flex;
          align-items: center;
          gap: 14px;
          flex-shrink: 0;
        }
        .chatbot-header-avatar {
          width: 46px;
          height: 46px;
          background: rgba(255,255,255,0.18);
          border-radius: 15px;
          display: flex;
          align-items: center;
          justify-content: center;
          border: 2px solid rgba(255,255,255,0.3);
          flex-shrink: 0;
        }
        .chatbot-header-info { flex: 1; }
        .chatbot-header-name {
          color: white;
          font-size: 15px;
          font-weight: 800;
          letter-spacing: 0.01em;
          line-height: 1.2;
        }
        .chatbot-header-status {
          display: flex;
          align-items: center;
          gap: 5px;
          margin-top: 3px;
        }
        .chatbot-status-dot {
          width: 7px;
          height: 7px;
          background: #4ADE80;
          border-radius: 50%;
          animation: chatbot-blink 1.8s ease-in-out infinite;
        }
        @keyframes chatbot-blink {
          0%, 100% { opacity: 1; }
          50% { opacity: 0.4; }
        }
        .chatbot-status-text {
          color: rgba(255,255,255,0.75);
          font-size: 11px;
          font-weight: 600;
          text-transform: uppercase;
          letter-spacing: 0.06em;
        }
        .chatbot-header-actions {
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .chatbot-header-btn {
          background: rgba(255,255,255,0.15);
          border: 1px solid rgba(255,255,255,0.25);
          color: white;
          border-radius: 12px;
          padding: 6px 12px;
          font-size: 11px;
          font-weight: 700;
          cursor: pointer;
          display: flex;
          align-items: center;
          gap: 5px;
          transition: background 0.2s;
          letter-spacing: 0.04em;
        }
        .chatbot-header-btn:hover { background: rgba(255,255,255,0.25); }
        .chatbot-close-btn {
          background: rgba(255,255,255,0.16);
          border: 1px solid rgba(255,255,255,0.12);
          color: #FFFFFF;
          border-radius: 50%;
          width: 40px;
          height: 40px;
          padding: 0;
          display: flex;
          align-items: center;
          justify-content: center;
          cursor: pointer;
          flex-shrink: 0;
          line-height: 0;
          transition: background 0.2s, border-color 0.2s, transform 0.2s, box-shadow 0.2s;
          box-shadow: inset 0 1px 0 rgba(255,255,255,0.12);
        }
        .chatbot-close-btn:hover {
          background: rgba(255,255,255,0.26);
          border-color: rgba(255,255,255,0.2);
          transform: translateY(-1px);
        }
        .chatbot-close-btn:focus-visible {
          outline: 3px solid rgba(255,255,255,0.55);
          outline-offset: 2px;
        }
        .chatbot-close-btn svg {
          display: block;
          width: 21px;
          height: 21px;
          color: #FFFFFF !important;
          stroke: #FFFFFF !important;
          stroke-width: 2.75;
        }

        /* Quick questions */
        .chatbot-quick {
          padding: 10px 14px 8px;
          flex-shrink: 0;
          background: #F8FAFF;
          border-bottom: 1px solid #EBF1FF;
        }
        .chatbot-quick-label {
          font-size: 10px;
          font-weight: 800;
          color: #4A7BF0;
          text-transform: uppercase;
          letter-spacing: 0.12em;
          margin-bottom: 7px;
        }
        .chatbot-quick-list {
          display: flex;
          flex-direction: column;
          gap: 5px;
        }
        .chatbot-quick-btn {
          background: white;
          border: 1.5px solid #E0E7FF;
          border-radius: 50px;
          padding: 6px 13px;
          font-size: 12px;
          font-weight: 600;
          color: #17338F;
          cursor: pointer;
          text-align: left;
          transition: all 0.2s;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .chatbot-quick-btn:hover {
          background: #EBF1FF;
          border-color: #4A7BF0;
          color: #2456E5;
          transform: translateX(3px);
        }

        /* Messages area */
        .chatbot-messages {
          flex: 1;
          overflow-y: auto;
          padding: 20px 18px 10px;
          display: flex;
          flex-direction: column;
          gap: 16px;
          background: #F8FAFC;
          min-height: 0;
          scroll-behavior: smooth;
        }
        .chatbot-messages::-webkit-scrollbar { width: 4px; }
        .chatbot-messages::-webkit-scrollbar-track { background: transparent; }
        .chatbot-messages::-webkit-scrollbar-thumb { background: #D6E1FB; border-radius: 9px; }

        /* Bubble */
        .chatbot-bubble {
          display: flex;
          gap: 10px;
          align-items: flex-end;
          animation: chatbot-fadeIn 0.3s ease;
        }
        .chatbot-bubble.user { flex-direction: row-reverse; }

        .chatbot-bubble-avatar {
          width: 30px;
          height: 30px;
          border-radius: 10px;
          display: flex;
          align-items: center;
          justify-content: center;
          flex-shrink: 0;
        }
        .chatbot-bubble-avatar.bot {
          background: linear-gradient(135deg, #0F1E4D, #6C4BEF);
          color: white;
        }
        .chatbot-bubble-avatar.user {
          background: #E0E7FF;
          color: #1C44C2;
        }

        .chatbot-bubble-body { max-width: 88%; }
        .chatbot-bubble-text {
          padding: 12px 15px;
          border-radius: 16px;
          font-size: 14px;
          line-height: 1.6;
        }
        .chatbot-bubble.bot .chatbot-bubble-text {
          background: white;
          color: #1E293B;
          border-bottom-left-radius: 5px;
          box-shadow: 0 2px 12px rgba(15, 30, 77,0.07);
          border: 1px solid #EBF1FF;
        }
        .chatbot-bubble.user .chatbot-bubble-text {
          background: linear-gradient(135deg, #0F1E4D, #2456E5);
          color: white;
          border-bottom-right-radius: 5px;
        }
        .chatbot-bubble-time {
          font-size: 10px;
          color: #94A3B8;
          margin-top: 4px;
          font-weight: 500;
        }
        .chatbot-bubble.user .chatbot-bubble-time { text-align: right; }
        .chatbot-message-actions {
          min-height: 28px;
          margin-top: 4px;
          display: flex;
          align-items: center;
          gap: 4px;
          opacity: 0;
          transition: opacity 0.2s ease;
        }
        .chatbot-bubble:hover .chatbot-message-actions,
        .chatbot-message-actions:focus-within {
          opacity: 1;
        }
        .chatbot-message-action {
          width: 28px;
          height: 28px;
          padding: 0 !important;
          border: 0 !important;
          border-radius: 8px !important;
          background: transparent !important;
          color: #64748B !important;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          cursor: pointer;
          box-shadow: none !important;
        }
        .chatbot-message-action:hover {
          color: #17338F !important;
          background: #EDE9FE !important;
        }
        .chatbot-message-action:focus-visible {
          opacity: 1;
          outline: 2px solid #8FAAF5;
          outline-offset: 1px;
        }
        .chatbot-msg-content p {
          margin: 0;
          line-height: 1.65;
        }
        .chatbot-paragraph-gap {
          height: 9px;
        }
        .chatbot-markdown-heading {
          margin: 10px 0 5px;
          color: #0F172A;
          font-size: 14px;
          font-weight: 800;
        }
        .chatbot-markdown-list-item {
          display: grid;
          grid-template-columns: 18px minmax(0, 1fr);
          gap: 4px;
          margin: 5px 0;
          line-height: 1.55;
        }
        .chatbot-list-marker,
        .chatbot-number-marker {
          color: #2456E5;
          font-weight: 800;
        }
        .chatbot-msg-content code {
          border-radius: 6px;
          background: #E2E8F0;
          padding: 2px 5px;
          color: #312E81;
          font-family: Consolas, "SFMono-Regular", monospace;
          font-size: 0.92em;
        }
        .chatbot-code-block {
          max-width: 100%;
          margin: 9px 0;
          overflow-x: auto;
          border-radius: 12px;
          background: #0F172A;
          padding: 12px;
          color: #E2E8F0;
          white-space: pre-wrap;
          overflow-wrap: anywhere;
        }
        .chatbot-code-block code {
          padding: 0;
          background: transparent;
          color: inherit;
        }

        /* Typing indicator */
        .chatbot-typing {
          display: flex;
          gap: 10px;
          align-items: flex-end;
          animation: chatbot-fadeIn 0.3s ease;
        }
        .chatbot-typing-dots {
          background: white;
          border-radius: 18px;
          border-bottom-left-radius: 5px;
          padding: 14px 18px;
          display: flex;
          gap: 5px;
          align-items: center;
          box-shadow: 0 2px 12px rgba(15, 30, 77,0.07);
          border: 1px solid #EBF1FF;
        }
        .chatbot-typing-dot {
          width: 7px;
          height: 7px;
          background: #4A7BF0;
          border-radius: 50%;
          animation: chatbot-bounce 1.2s ease-in-out infinite;
        }
        .chatbot-typing-dot:nth-child(2) { animation-delay: 0.2s; }
        .chatbot-typing-dot:nth-child(3) { animation-delay: 0.4s; }
        @keyframes chatbot-bounce {
          0%, 100% { transform: translateY(0); opacity: 0.5; }
          50% { transform: translateY(-6px); opacity: 1; }
        }

        /* Input area */
        .chatbot-input-area {
          padding: 14px 16px 10px;
          background: white;
          border-top: 1px solid #EBF1FF;
          flex-shrink: 0;
        }
        .chatbot-input-form {
          display: flex;
          gap: 10px;
          align-items: flex-end;
        }
        .chatbot-composer-meta {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding: 7px 4px 0;
          color: #94A3B8;
          font-size: 10px;
          font-weight: 600;
        }
        .chatbot-stop-btn {
          background: #0F172A !important;
          border-color: #0F172A !important;
        }
        .chatbot-stop-btn svg {
          width: 18px;
          height: 18px;
          fill: #FFFFFF !important;
          transform: none;
        }
        .chatbot-root .chatbot-input {
          flex: 1;
          width: 100%;
          height: 52px;
          border: 1.5px solid #D6E1FB !important;
          border-radius: 18px !important;
          padding: 14px 16px !important;
          font-size: 14px !important;
          font-weight: 500 !important;
          color: #1E293B !important;
          outline: none;
          transition: border-color 0.2s, box-shadow 0.2s;
          background: #FFFFFF !important;
          font-family: inherit;
          resize: none;
          overflow-y: hidden;
          min-height: 52px;
          max-height: 132px;
          line-height: 22px !important;
          box-sizing: border-box;
        }
        .chatbot-root .chatbot-input:focus {
          border-color: #4A7BF0 !important;
          box-shadow: 0 0 0 3px rgba(74, 123, 240,0.12) !important;
          background: white !important;
        }
        .chatbot-root .chatbot-input::placeholder {
          color: #94A3B8 !important;
          font-size: 14px !important;
          font-weight: 500 !important;
          opacity: 1;
        }
        .chatbot-send-btn {
          width: 54px;
          height: 54px;
          min-width: 54px;
          background: linear-gradient(135deg, #8FAAF5 0%, #8B5CF6 100%);
          border: 2px solid rgba(255,255,255,0.92);
          border-radius: 50%;
          color: white;
          cursor: pointer;
          display: flex;
          align-items: center;
          justify-content: center;
          flex-shrink: 0;
          padding: 0;
          line-height: 0;
          transition: transform 0.2s, box-shadow 0.2s, filter 0.2s, opacity 0.2s;
          box-shadow: 0 9px 22px rgba(139,92,246,0.36), inset 0 1px 0 rgba(255,255,255,0.28);
        }
        .chatbot-send-btn:hover:not(:disabled) {
          transform: translateY(-1px);
          filter: brightness(1.05);
          box-shadow: 0 12px 26px rgba(139,92,246,0.48), inset 0 1px 0 rgba(255,255,255,0.34);
        }
        .chatbot-send-btn:focus-visible {
          outline: 3px solid rgba(74, 123, 240,0.22);
          outline-offset: 2px;
        }
        .chatbot-send-btn:disabled {
          opacity: 0.58;
          cursor: not-allowed;
          filter: grayscale(0.18);
          box-shadow: none;
        }
        .chatbot-send-btn svg {
          display: block;
          width: 25px;
          height: 25px;
          color: #FFFFFF !important;
          stroke: #FFFFFF !important;
          fill: none;
          stroke-width: 2.2;
          transform: translateX(1px);
        }

        /* Footer */
        .chatbot-footer {
          text-align: center;
          padding: 8px 16px 12px;
          font-size: 10.5px;
          color: #94A3B8;
          font-weight: 600;
          letter-spacing: 0.04em;
          background: white;
          flex-shrink: 0;
        }
        .chatbot-footer span { color: #4A7BF0; font-weight: 700; }

        @media (max-width: 640px) {
          .chatbot-root {
            right: 12px;
            bottom: 12px;
          }
          .chatbot-window {
            width: calc(100vw - 24px);
            height: calc(100dvh - 92px);
            max-height: calc(100dvh - 92px);
            border-radius: 20px;
          }
          .chatbot-fab {
            padding: 10px 14px;
            font-size: 13px;
          }
          .chatbot-fab-icon {
            width: 32px;
            height: 32px;
          }
          .chatbot-header-btn {
            padding: 7px 9px;
          }
          .chatbot-message-actions {
            opacity: 1;
          }
          .chatbot-composer-hint {
            display: none;
          }
        }

        /* ═════════════════════════════════════════════════════════════════
           DARK MODE SUPPORT — .midnight class & media query
        ═════════════════════════════════════════════════════════════════ */

        /* Dark mode styles for .midnight class */
        .midnight .chatbot-window,
        :is(.midnight) .chatbot-window {
          background: #0E1B31 !important;
          border-color: rgba(60, 130, 246, 0.2) !important;
        }

        .midnight .chatbot-input-area,
        :is(.midnight) .chatbot-input-area {
          background: #0E1B31 !important;
          border-top-color: #0F1E4D !important;
        }

        .midnight .chatbot-input,
        :is(.midnight) .chatbot-input {
          background: #132440 !important;
          color: #E2E8F0 !important;
          border-color: #0F1E4D !important;
          -webkit-text-fill-color: #E2E8F0 !important;
        }

        .midnight .chatbot-input:focus,
        :is(.midnight) .chatbot-input:focus {
          background: #1a2f4a !important;
          border-color: #8FAAF5 !important;
          box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.12) !important;
        }

        .midnight .chatbot-input::placeholder,
        :is(.midnight) .chatbot-input::placeholder {
          color: #64748B !important;
        }

        .midnight .chatbot-quick,
        :is(.midnight) .chatbot-quick {
          background: #132440 !important;
          border-bottom-color: #0F1E4D !important;
        }

        .midnight .chatbot-quick-label,
        :is(.midnight) .chatbot-quick-label {
          color: #B7C8F7 !important;
        }

        .midnight .chatbot-quick-btn,
        :is(.midnight) .chatbot-quick-btn {
          background: #0E1B31 !important;
          border-color: #0F1E4D !important;
          color: #B7C8F7 !important;
        }

        .midnight .chatbot-quick-btn:hover,
        :is(.midnight) .chatbot-quick-btn:hover {
          background: #1a2f4a !important;
          border-color: #4A7BF0 !important;
          color: #D6E1FB !important;
        }

        .midnight .chatbot-messages,
        :is(.midnight) .chatbot-messages {
          background: #132440 !important;
        }

        .midnight .chatbot-bubble.bot .chatbot-bubble-text,
        :is(.midnight) .chatbot-bubble.bot .chatbot-bubble-text {
          background: #0E1B31 !important;
          color: #E2E8F0 !important;
          border-color: #0F1E4D !important;
          box-shadow: 0 2px 12px rgba(0, 0, 0, 0.3) !important;
        }

        .midnight .chatbot-bubble.bot .chatbot-bubble-text table,
        :is(.midnight) .chatbot-bubble.bot .chatbot-bubble-text table {
          border-color: #0F1E4D !important;
        }

        .midnight .chatbot-bubble.bot .chatbot-bubble-text th,
        :is(.midnight) .chatbot-bubble.bot .chatbot-bubble-text th {
          background: #132440 !important;
          color: #94A3B8 !important;
        }

        .midnight .chatbot-bubble.bot .chatbot-bubble-text td,
        :is(.midnight) .chatbot-bubble.bot .chatbot-bubble-text td {
          border-color: #0F1E4D !important;
        }

        .midnight .chatbot-bubble-time,
        :is(.midnight) .chatbot-bubble-time {
          color: #64748B !important;
        }

        .midnight .chatbot-typing-dots,
        :is(.midnight) .chatbot-typing-dots {
          background: #0E1B31 !important;
          border-color: #0F1E4D !important;
          box-shadow: 0 2px 12px rgba(0, 0, 0, 0.3) !important;
        }

        .midnight .chatbot-footer,
        :is(.midnight) .chatbot-footer {
          background: #0E1B31 !important;
          color: #64748B !important;
        }

        .midnight .chatbot-footer span,
        :is(.midnight) .chatbot-footer span {
          color: #B7C8F7 !important;
        }

        /* Autofill styles */
        .chatbot-input:-webkit-autofill,
        .chatbot-input:-webkit-autofill:hover,
        .chatbot-input:-webkit-autofill:focus {
          -webkit-box-shadow: 0 0 0 1000px #F8FAFF inset !important;
          -webkit-text-fill-color: #1E293B !important;
          caret-color: #1E293B !important;
        }

        .midnight .chatbot-input:-webkit-autofill,
        .midnight .chatbot-input:-webkit-autofill:hover,
        .midnight .chatbot-input:-webkit-autofill:focus,
        :is(.midnight) .chatbot-input:-webkit-autofill,
        :is(.midnight) .chatbot-input:-webkit-autofill:hover,
        :is(.midnight) .chatbot-input:-webkit-autofill:focus {
          -webkit-box-shadow: 0 0 0 1000px #132440 inset !important;
          -webkit-text-fill-color: #E2E8F0 !important;
          caret-color: #E2E8F0 !important;
        }
      `}</style>

      {/* ── Widget Root ─────────────────────────────────────────────────── */}
      <div className={`chatbot-root${compact ? " chatbot-compact" : ""}`}>
        {/* Chat Window */}
        {isOpen && (
          <div className="chatbot-window">
            {/* Header */}
            <div className="chatbot-header">
              <div className="chatbot-header-avatar">
                <img
                  src="/DD logo.jpg"
                  alt="DigiDARA"
                  style={{ width: 28, height: 28, objectFit: "contain", borderRadius: 8 }}
                  onError={(e) => {
                    (e.target as HTMLImageElement).style.display = "none";
                    (e.target as HTMLImageElement).parentElement!.innerHTML =
                      '<svg width="22" height="22" fill="white" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>';
                  }}
                />
              </div>
              <div className="chatbot-header-info">
                <div className="chatbot-header-name">{isEmployee ? "DigiDARA People Assistant" : "DigiDARA Admin AI"}</div>
                <div className="chatbot-header-status">
                  <div className="chatbot-status-dot" />
                  <span className="chatbot-status-text">Online · {isEmployee ? "Employee workspace" : "Admin workspace"}</span>
                </div>
              </div>
              <div className="chatbot-header-actions">
                <button
                  className="chatbot-header-btn"
                  onClick={handleNewChat}
                  disabled={isLoading}
                  aria-label="Start a new chat"
                  title="New chat"
                >
                  <RotateCcw size={14} />
                  New
                </button>
                <button
                  className="chatbot-close-btn"
                  onClick={() => setIsOpen(false)}
                  aria-label="Close assistant"
                  title="Close"
                >
                  <span
                    aria-hidden="true"
                    style={{ display: "block", color: "#FFFFFF", fontSize: 22, fontWeight: 800, lineHeight: 1, fontFamily: "Arial, sans-serif" }}
                  >
                    X
                  </span>
                </button>
              </div>
            </div>

            {/* Messages */}
            <div className="chatbot-messages" ref={messagesContainerRef}>
              {/* Quick questions share the conversation scroller so they move upward after a message. */}
              {messages.length === 1 && (
                <div className="chatbot-quick">
                  <div className="chatbot-quick-label">Try asking</div>
                  <div className="chatbot-quick-list">
                    {quickQuestions.map((q) => (
                      <button
                        key={q}
                        className="chatbot-quick-btn"
                        onClick={() => sendMessage(q)}
                        disabled={isLoading}
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((msg, index) => {
                const isAssistant = msg.role === "assistant";
                const showActions = isAssistant && !msg.id.startsWith("welcome");
                const canRegenerate = showActions && index === messages.length - 1 && !isLoading;

                return (
                  <div
                    key={msg.id}
                    className={`chatbot-bubble ${msg.role === "user" ? "user" : "bot"}`}
                  >
                    <div className={`chatbot-bubble-avatar ${isAssistant ? "bot" : "user"}`}>
                      {isAssistant ? (
                        <img
                          src="/DD logo.jpg"
                          alt="DigiDARA AI"
                          style={{ width: 18, height: 18, objectFit: "contain" }}
                          onError={(e) => {
                            (e.target as HTMLImageElement).style.display = "none";
                          }}
                        />
                      ) : (
                        <User size={14} />
                      )}
                    </div>
                    <div className="chatbot-bubble-body">
                      <div className="chatbot-bubble-text">
                        <RenderMessage content={msg.content} />
                      </div>
                      <div className="chatbot-bubble-time">{formatTime(msg.timestamp)}</div>
                      {showActions && (
                        <div className="chatbot-message-actions" aria-label="Message actions">
                          <button
                            type="button"
                            className="chatbot-message-action"
                            onClick={() => handleCopy(msg)}
                            aria-label={copiedMessageId === msg.id ? "Copied response" : "Copy response"}
                            title={copiedMessageId === msg.id ? "Copied" : "Copy"}
                          >
                            {copiedMessageId === msg.id ? <Check size={14} /> : <Copy size={14} />}
                          </button>
                          {canRegenerate && (
                            <button
                              type="button"
                              className="chatbot-message-action"
                              onClick={handleRegenerate}
                              aria-label="Regenerate response"
                              title="Regenerate"
                            >
                              <RefreshCw size={14} />
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}

              {/* Typing indicator */}
              {isLoading && (
                <div className="chatbot-typing">
                  <div
                    className="chatbot-bubble-avatar bot"
                    style={{
                      width: 30,
                      height: 30,
                      borderRadius: 10,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      background: "linear-gradient(135deg, #0F1E4D, #6C4BEF)",
                      flexShrink: 0,
                    }}
                  >
                    <Bot size={14} color="white" />
                  </div>
                  <div className="chatbot-typing-dots">
                    <div className="chatbot-typing-dot" />
                    <div className="chatbot-typing-dot" />
                    <div className="chatbot-typing-dot" />
                    <span className="sr-only">DigiDARA AI is preparing a response</span>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <div className="chatbot-input-area">
              <form className="chatbot-input-form" onSubmit={handleSubmit}>
                <textarea
                  ref={inputRef}
                  className="chatbot-input"
                  placeholder={isEmployee ? "Ask your People Assistant..." : "Message Admin AI..."}
                  value={inputValue}
                  onChange={handleComposerChange}
                  onKeyDown={handleComposerKeyDown}
                  disabled={isLoading}
                  maxLength={1000}
                  rows={1}
                  autoComplete="off"
                />
                {isLoading ? (
                  <button
                    type="button"
                    className="chatbot-send-btn chatbot-stop-btn"
                    onClick={handleStop}
                    aria-label="Stop generating"
                    title="Stop generating"
                  >
                    <Square size={18} fill="currentColor" />
                  </button>
                ) : (
                  <button
                    type="submit"
                    className="chatbot-send-btn"
                    disabled={!inputValue.trim()}
                    aria-label="Send message"
                    title="Send"
                  >
                    <svg viewBox="0 0 24 24" width="25" height="25" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="m22 2-7 20-4-9-9-4Z" />
                      <path d="M22 2 11 13" />
                    </svg>
                  </button>
                )}
              </form>
              <div className="chatbot-composer-meta" aria-hidden="true">
                <span className="chatbot-composer-hint">Enter to send · Shift + Enter for a new line</span>
                <span>{inputValue.length}/1000</span>
              </div>
            </div>

            {/* Footer */}
            <div className="chatbot-footer">
              {isEmployee ? "DigiDARA People Assistant · Your HR context" : "DigiDARA Admin AI · Live workforce context"}
            </div>
          </div>
        )}

        {/* Tooltip */}
        {!compact && showTooltip && !isOpen && (
          <div className="chatbot-tooltip">{isEmployee ? "Ask your People assistant" : "Ask your admin AI assistant"}</div>
        )}

        {/* FAB Button */}
        <button
          className="chatbot-fab"
          onClick={() => setIsOpen((prev) => !prev)}
          aria-label={isEmployee ? "Open DigiDARA People Assistant" : "Open DigiDARA Admin AI"}
          id="digidara-chatbot-fab"
          style={compact ? {
            width: 52,
            height: 52,
            padding: 0,
            borderRadius: "50%",
            justifyContent: "center",
            gap: 0,
          } : undefined}
        >
          <div className="chatbot-fab-icon">
            <img
              src="/DD logo.jpg"
              alt="DigiDARA"
              style={{ width: 22, height: 22, objectFit: "contain" }}
              onError={(e) => {
                (e.target as HTMLImageElement).style.display = "none";
                (e.target as HTMLImageElement).parentElement!.innerHTML =
                  '<svg width="20" height="20" viewBox="0 0 24 24" fill="white"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm-1-13h2v6h-2zm0 8h2v2h-2z"/></svg>';
              }}
            />
          </div>
          {!compact && (isEmployee ? "People Assistant" : "Admin AI")}
        </button>
      </div>
    </>
  );
}
