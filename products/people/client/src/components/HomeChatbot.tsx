import { useState, useRef, useEffect } from "react";
import { X, Send, RotateCcw, User } from "lucide-react";

interface Message {
  id: string;
  role: "assistant" | "user";
  content: string;
  timestamp: Date;
}

/* ─── Quick Questions (DigiDARA People HRMS-specific) ──────────────────────── */
const QUICK_QUESTIONS = [
  "What is DigiDARA People?",
  "Tell me about the core features",
  "Is my data secure?",
  "How can I request a demo?",
  "Who is DigiDARA People designed for?",
  "Why choose DigiDARA People?",
];

/* ─── FAQ Knowledge Base (project-specific) ───────────────────────────────── */

/* ─── Markdown Renderer ───────────────────────────────────────────────────── */
function RenderMessage({ content }: { content: string }) {
  const lines = content.split("\n");
  return (
    <div>
      {lines.map((line, idx) => {
        const parts = line.split(/(\*\*[^*]+\*\*)/g);
        const rendered = parts.map((part, i) =>
          part.startsWith("**") && part.endsWith("**") ? (
            <strong key={i} style={{ fontWeight: 700 }}>{part.slice(2, -2)}</strong>
          ) : (
            <span key={i}>{part}</span>
          )
        );
        return (
          <p key={idx} style={{ margin: "2px 0", lineHeight: 1.6 }}>
            {rendered}
          </p>
        );
      })}
    </div>
  );
}

/* ─── Welcome Message ─────────────────────────────────────────────────────── */
const WELCOME_MSG: Message = {
  id: "welcome",
  role: "assistant",
  content:
    "👋 **Welcome to DigiDARA People!**\n\nI'm your **Product Assistant**. How can I help you today? You can ask me about our features, pricing, security, or anything about our HRMS platform. 😊",
  timestamp: new Date(),
};

export function HomeChatbot() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([WELCOME_MSG]);
  const [inputValue, setInputValue] = useState("");
  const [showTooltip, setShowTooltip] = useState(true);
  const [isTyping, setIsTyping] = useState(false);
  const [isDarkMode, setIsDarkMode] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Generate & persist sessionId for lead tracking
  const [sessionId, setSessionId] = useState<string>(() => {
    const KEY = "digidara_public_session_v1";
    const existing = localStorage.getItem(KEY);
    if (existing) return existing;
    const newId = `pub-${Date.now()}-${Math.random().toString(36).substring(2, 10)}`;
    localStorage.setItem(KEY, newId);
    return newId;
  });

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isTyping]);

  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 200);
      setShowTooltip(false);
    }
  }, [isOpen]);

  useEffect(() => {
    const timer = setTimeout(() => setShowTooltip(false), 7000);
    return () => clearTimeout(timer);
  }, []);

  // Detect dark mode - only based on .midnight class, not OS preference
  useEffect(() => {
    const checkDarkMode = () => {
      const htmlEl = document.documentElement;
      const bodyEl = document.body;
      // Only use .midnight class to determine dark mode, ignore system preference
      const hasMidnightClass = htmlEl.classList.contains("midnight") || bodyEl.classList.contains("midnight");
      setIsDarkMode(hasMidnightClass);
    };

    checkDarkMode();

    // Listen for class changes on html and body
    const observer = new MutationObserver(checkDarkMode);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    observer.observe(document.body, { attributes: true, attributeFilter: ["class"] });

    return () => {
      observer.disconnect();
    };
  }, []);

  const handleReset = () => {
    // Clear session and generate fresh one for new lead capture
    const KEY = "digidara_public_session_v1";
    localStorage.removeItem(KEY);
    const newId = `pub-${Date.now()}-${Math.random().toString(36).substring(2, 10)}`;
    localStorage.setItem(KEY, newId);
    setSessionId(newId);
    setMessages([WELCOME_MSG]);
    setInputValue("");
    setIsTyping(false);
  };

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || isTyping) return;

    const userMsg: Message = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInputValue("");
    setIsTyping(true);

    try {
      const res = await fetch("/api/chatbot/public", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: trimmed, sessionId }),
      });

      const data = await res.json();
      
      setMessages((prev) => [
        ...prev,
        {
          id: `b-${Date.now()}`,
          role: "assistant",
          content: data.success 
            ? data.response 
            : "⚠️ I'm having a little trouble connecting to my brain. Please try again or reach out to support @ +91 95004 06945.",
          timestamp: new Date(),
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          content: "⚠️ Network error. Please check your connection and retry.",
          timestamp: new Date(),
        },
      ]);
    } finally {
      setIsTyping(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(inputValue);
  };

  const formatTime = (d: Date) =>
    d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });

  return (
    <>
      <style>{`
        .hcb-root {
          position: fixed; bottom: 28px; right: 28px;
          z-index: 99999;
          font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
        }

        /* ─ FAB ─ */
        .hcb-fab {
          display: flex; align-items: center; gap: 10px;
          background: linear-gradient(135deg, #1E3A8A 0%, #3B4FD8 55%, #6C4BEF 100%);
          color: #fff; border: none; border-radius: 50px;
          padding: 14px 22px; cursor: pointer;
          box-shadow: 0 8px 32px rgba(59,79,216,.45), 0 2px 8px rgba(0,0,0,.18);
          font-size: 15px; font-weight: 800; letter-spacing: .02em;
          transition: all .3s cubic-bezier(.34,1.56,.64,1);
          outline: none; position: relative;
        }
        .hcb-fab:hover { transform: translateY(-3px) scale(1.04); box-shadow: 0 16px 40px rgba(59,79,216,.55),0 4px 12px rgba(0,0,0,.2); }
        .hcb-fab:active { transform: scale(.97); }
        .hcb-fab-icon {
          width: 38px; height: 38px;
          background: rgba(255,255,255,.18); border-radius: 50%;
          display: flex; align-items: center; justify-content: center;
          flex-shrink: 0; border: 2px solid rgba(255,255,255,.3); position: relative;
        }
        .hcb-fab-icon::after {
          content: ''; position: absolute;
          width: 52px; height: 52px; border-radius: 50%;
          background: rgba(107,75,239,.25);
          animation: hcb-pulse 2.5s ease-in-out infinite; pointer-events: none;
        }
        @keyframes hcb-pulse { 0%{transform:scale(1);opacity:.6} 70%{transform:scale(1.6);opacity:0} 100%{transform:scale(1);opacity:0} }

        /* ─ Tooltip ─ */
        .hcb-tooltip {
          position: absolute; bottom: calc(100% + 14px); right: 0;
          background: white; border-radius: 18px 18px 4px 18px;
          padding: 10px 16px; font-size: 13px; font-weight: 600;
          color: #1E3A8A; white-space: nowrap;
          box-shadow: 0 8px 24px rgba(0,0,0,.12); border: 1px solid #E0E7FF;
          animation: hcb-fadein .4s ease; pointer-events: none;
        }
        .hcb-tooltip::after {
          content: ''; position: absolute; bottom: -8px; right: 22px;
          border-left: 8px solid transparent; border-right: 8px solid transparent;
          border-top: 8px solid white;
        }

        /* ─ Window ─ */
        .hcb-window {
          position: absolute; bottom: calc(100% + 16px); right: 0;
          width: 400px; max-width: calc(100vw - 32px);
          background: #fff; border-radius: 28px;
          box-shadow: 0 32px 80px -10px rgba(30,58,138,.22), 0 8px 24px rgba(0,0,0,.1);
          display: flex; flex-direction: column; overflow: hidden;
          animation: hcb-slideup .35s cubic-bezier(.34,1.56,.64,1);
          height: 620px; border: 1px solid rgba(59,79,216,.12);
          transition: background 0.3s, border-color 0.3s;
        }
        @keyframes hcb-slideup { from{opacity:0;transform:translateY(20px) scale(.96)} to{opacity:1;transform:translateY(0) scale(1)} }
        @keyframes hcb-fadein  { from{opacity:0;transform:translateY(6px)} to{opacity:1;transform:translateY(0)} }

        /* ─ Header ─ */
        .hcb-header {
          background: linear-gradient(135deg, #1E3A8A 0%, #3B4FD8 55%, #6C4BEF 100%);
          padding: 18px 20px; display: flex; align-items: center; gap: 14px; flex-shrink: 0;
        }
        .hcb-header-avatar {
          width: 46px; height: 46px; background: rgba(255,255,255,.18);
          border-radius: 15px; display: flex; align-items: center; justify-content: center;
          border: 2px solid rgba(255,255,255,.3); flex-shrink: 0;
        }
        .hcb-header-name { color: white; font-size: 15px; font-weight: 800; }
        .hcb-header-sub  { display: flex; align-items: center; gap: 5px; margin-top: 3px; }
        .hcb-dot { width: 7px; height: 7px; background: #4ADE80; border-radius: 50%; animation: hcb-blink 1.8s ease-in-out infinite; }
        @keyframes hcb-blink { 0%,100%{opacity:1} 50%{opacity:.4} }
        .hcb-sub-text { color: rgba(255,255,255,.75); font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; }
        .hcb-reset-btn {
          background: rgba(255,255,255,.15); border: 1px solid rgba(255,255,255,.25);
          color: white; border-radius: 12px; padding: 6px 12px; font-size: 11px;
          font-weight: 700; cursor: pointer; display: flex; align-items: center; gap: 5px;
          transition: background .2s; letter-spacing: .04em; font-family: inherit;
        }
        .hcb-reset-btn:hover { background: rgba(255,255,255,.28); }
        .hcb-close-btn {
          background: rgba(255,255,255,.15); border: 1px solid rgba(255,255,255,.25);
          color: white; border-radius: 12px; width: 34px; height: 34px;
          display: flex; align-items: center; justify-content: center;
          cursor: pointer; transition: background .2s;
        }
        .hcb-close-btn:hover { background: rgba(255,255,255,.3); }

        /* ─ Quick Questions ─ */
        .hcb-quick {
          padding: 10px 14px 8px; flex-shrink: 0;
          background: #F8FAFF; border-bottom: 1px solid #EEF2FF;
          max-height: 190px; overflow-y: auto;
        }
        .hcb-quick::-webkit-scrollbar { width: 3px; }
        .hcb-quick::-webkit-scrollbar-thumb { background: #C7D2FE; border-radius: 9px; }
        .hcb-quick-label { font-size: 10px; font-weight: 800; color: #6366F1; text-transform: uppercase; letter-spacing: .12em; margin-bottom: 7px; }
        .hcb-quick-grid { display: flex; flex-direction: column; gap: 5px; }
        .hcb-quick-btn {
          background: white; border: 1.5px solid #E0E7FF; border-radius: 50px;
          padding: 6px 13px; font-size: 12px; font-weight: 600; color: #3730A3;
          cursor: pointer; text-align: left; transition: all .2s; font-family: inherit;
          white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
        }
        .hcb-quick-btn:hover { background: #EEF2FF; border-color: #6366F1; color: #4F46E5; transform: translateX(3px); }
        .hcb-quick-btn:disabled { opacity: .55; cursor: not-allowed; transform: none; }

        /* ─ Messages ─ */
        .hcb-messages {
          flex: 1; overflow-y: auto; padding: 14px 14px 6px;
          display: flex; flex-direction: column; gap: 12px;
          background: #F8FAFF; min-height: 0; scroll-behavior: smooth;
        }
        .hcb-messages::-webkit-scrollbar { width: 4px; }
        .hcb-messages::-webkit-scrollbar-thumb { background: #C7D2FE; border-radius: 9px; }

        .hcb-bubble { display: flex; gap: 10px; align-items: flex-end; animation: hcb-fadein .3s ease; }
        .hcb-bubble.user { flex-direction: row-reverse; }
        .hcb-avatar {
          width: 30px; height: 30px; border-radius: 10px;
          display: flex; align-items: center; justify-content: center; flex-shrink: 0;
        }
        .hcb-avatar.bot  { background: linear-gradient(135deg,#1E3A8A,#6C4BEF); color: white; }
        .hcb-avatar.user { background: #E0E7FF; color: #4338CA; }
        .hcb-body { max-width: 88%; }
        .hcb-text { padding: 11px 15px; border-radius: 18px; font-size: 13.5px; line-height: 1.55; }
        .hcb-bubble.bot  .hcb-text { 
           background: white; color: #1E293B; border-bottom-left-radius: 5px; 
           box-shadow: 0 2px 12px rgba(30,58,138,.07); border: 1px solid #EEF2FF;
           overflow-x: auto; 
        }
        .hcb-bubble.bot  .hcb-text table { 
           width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 11.5px;
        }
        .hcb-bubble.bot  .hcb-text th, .hcb-bubble.bot  .hcb-text td { 
           border: 1px solid #E2E8F0; padding: 6px 8px; text-align: center;
        }
        .hcb-bubble.bot  .hcb-text th { background: #F8FAFF; color: #475569; font-weight: 700; }
        .hcb-bubble.user .hcb-text { background: linear-gradient(135deg,#1E3A8A,#4F46E5); color: white; border-bottom-right-radius: 5px; }
        .hcb-time { font-size: 10px; color: #94A3B8; margin-top: 4px; font-weight: 500; }
        .hcb-bubble.user .hcb-time { text-align: right; }

        /* ─ Typing ─ */
        .hcb-typing { display: flex; gap: 10px; align-items: flex-end; animation: hcb-fadein .3s ease; }
        .hcb-typing-dots { background: white; border-radius: 18px; border-bottom-left-radius: 5px; padding: 14px 18px; display: flex; gap: 5px; align-items: center; box-shadow: 0 2px 12px rgba(30,58,138,.07); border: 1px solid #EEF2FF; }
        .hcb-typing-dot { width: 7px; height: 7px; background: #6366F1; border-radius: 50%; animation: hcb-bounce 1.2s ease-in-out infinite; }
        .hcb-typing-dot:nth-child(2) { animation-delay: .2s; }
        .hcb-typing-dot:nth-child(3) { animation-delay: .4s; }
        @keyframes hcb-bounce { 0%,100%{transform:translateY(0);opacity:.5} 50%{transform:translateY(-6px);opacity:1} }

        /* ─ Input ─ */
        .hcb-input-area { padding: 14px 16px; background: white; border-top: 1px solid #EEF2FF; flex-shrink: 0; }
        .hcb-input-form { display: flex; gap: 10px; align-items: center; }
        .hcb-input {
          flex: 1; border: 2px solid #E0E7FF; border-radius: 50px;
          padding: 10px 18px; font-size: 13.5px; font-weight: 500;
          color: #1E293B; outline: none;
          transition: border-color .2s, box-shadow .2s;
          background: #F8FAFF; font-family: inherit;
        }
        .hcb-input:focus { border-color: #6366F1; box-shadow: 0 0 0 3px rgba(99,102,241,.12); background: white; }
        .hcb-input::placeholder { color: #94A3B8; }
        
        /* Autofill styles */
        .hcb-input:-webkit-autofill,
        .hcb-input:-webkit-autofill:hover,
        .hcb-input:-webkit-autofill:focus {
          -webkit-box-shadow: 0 0 0 1000px #F8FAFF inset !important;
          -webkit-text-fill-color: #1E293B !important;
          caret-color: #1E293B !important;
        }

        /* Dark mode autofill */
        :is(.midnight) .hcb-input:-webkit-autofill,
        :is(.midnight) .hcb-input:-webkit-autofill:hover,
        :is(.midnight) .hcb-input:-webkit-autofill:focus,
        :is(.dark) .hcb-input:-webkit-autofill,
        :is(.dark) .hcb-input:-webkit-autofill:hover,
        :is(.dark) .hcb-input:-webkit-autofill:focus {
          -webkit-box-shadow: 0 0 0 1000px #132440 inset !important;
          -webkit-text-fill-color: #E2E8F0 !important;
          caret-color: #E2E8F0 !important;
        }
        .hcb-send {
          width: 42px; height: 42px;
          background: linear-gradient(135deg,#4F46E5,#6C4BEF);
          border: none; border-radius: 50%; color: white; cursor: pointer;
          display: flex; align-items: center; justify-content: center; flex-shrink: 0;
          transition: all .2s; box-shadow: 0 4px 12px rgba(79,70,229,.35);
        }
        .hcb-send:hover:not(:disabled) { transform: scale(1.08); box-shadow: 0 6px 20px rgba(79,70,229,.5); }
        .hcb-send:disabled { opacity: .5; cursor: not-allowed; }

        /* ─ Footer ─ */
        .hcb-footer { text-align: center; padding: 8px 16px 12px; font-size: 10.5px; color: #94A3B8; font-weight: 600; letter-spacing: .04em; background: white; flex-shrink: 0; }
        .hcb-footer span { color: #6366F1; font-weight: 700; }

        /* ═══════════════════════════════════════════════════════════════
           DARK MODE SUPPORT — .midnight class (with strong specificity)
        ═══════════════════════════════════════════════════════════════ */
        :is(.midnight) .hcb-root .hcb-window,
        :is(.midnight) .hcb-window {
          background: #0E1B31 !important; border-color: rgba(60, 130, 246, 0.2) !important;
        }
        :is(.midnight) .hcb-root .hcb-input-area,
        :is(.midnight) .hcb-input-area {
          background: #0E1B31 !important; border-top-color: #1E3A8A !important;
        }
        :is(.midnight) .hcb-root .hcb-input,
        :is(.midnight) .hcb-input {
          background: #132440 !important; color: #E2E8F0 !important; border-color: #1E3A8A !important;
        }
        :is(.midnight) .hcb-root .hcb-input:focus,
        :is(.midnight) .hcb-input:focus {
          background: #1a2f4a !important; border-color: #60A5FA !important; box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.12) !important;
        }
        :is(.midnight) .hcb-root .hcb-input::placeholder,
        :is(.midnight) .hcb-input::placeholder {
          color: #64748B !important;
        }
        :is(.midnight) .hcb-root .hcb-quick,
        :is(.midnight) .hcb-quick {
          background: #132440 !important; border-bottom-color: #1E3A8A !important;
        }
        :is(.midnight) .hcb-root .hcb-quick-label,
        :is(.midnight) .hcb-quick-label {
          color: #93C5FD !important;
        }
        :is(.midnight) .hcb-root .hcb-quick-btn,
        :is(.midnight) .hcb-quick-btn {
          background: #0E1B31 !important; border-color: #1E3A8A !important; color: #93C5FD !important;
        }
        :is(.midnight) .hcb-root .hcb-quick-btn:hover,
        :is(.midnight) .hcb-quick-btn:hover {
          background: #1a2f4a !important; border-color: #3B82F6 !important; color: #BFDBFE !important;
        }
        :is(.midnight) .hcb-root .hcb-messages,
        :is(.midnight) .hcb-messages {
          background: #132440 !important;
        }
        :is(.midnight) .hcb-root .hcb-bubble.bot .hcb-text,
        :is(.midnight) .hcb-bubble.bot .hcb-text {
          background: #0E1B31 !important; color: #E2E8F0 !important; border-color: #1E3A8A !important; box-shadow: 0 2px 12px rgba(0, 0, 0, 0.3) !important;
        }
        :is(.midnight) .hcb-root .hcb-bubble.bot .hcb-text table,
        :is(.midnight) .hcb-bubble.bot .hcb-text table {
          border-color: #1E3A8A !important;
        }
        :is(.midnight) .hcb-root .hcb-bubble.bot .hcb-text th,
        :is(.midnight) .hcb-bubble.bot .hcb-text th {
          background: #132440 !important; color: #94A3B8 !important;
        }
        :is(.midnight) .hcb-root .hcb-bubble.bot .hcb-text td,
        :is(.midnight) .hcb-bubble.bot .hcb-text td {
          border-color: #1E3A8A !important;
        }
        :is(.midnight) .hcb-root .hcb-time,
        :is(.midnight) .hcb-time {
          color: #64748B !important;
        }
        :is(.midnight) .hcb-root .hcb-typing-dots,
        :is(.midnight) .hcb-typing-dots {
          background: #0E1B31 !important; border-color: #1E3A8A !important; box-shadow: 0 2px 12px rgba(0, 0, 0, 0.3) !important;
        }
        :is(.midnight) .hcb-root .hcb-footer,
        :is(.midnight) .hcb-footer {
          background: #0E1B31 !important; color: #64748B !important;
        }
        :is(.midnight) .hcb-root .hcb-footer span,
        :is(.midnight) .hcb-footer span {
          color: #93C5FD !important;
        }

        /* OS Dark Mode Preference + Support for dark/dark-mode classes */
        @media (prefers-color-scheme: dark) {
          :is(body, html) .hcb-input {
            background: #132440 !important; color: #E2E8F0 !important; border-color: #1E3A8A !important;
          }
          :is(body, html) .hcb-input:focus {
            background: #1a2f4a !important; border-color: #60A5FA !important; box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.12) !important;
          }
          :is(body, html) .hcb-input::placeholder {
            color: #64748B !important;
          }
          :is(body, html) .hcb-window {
            background: #0E1B31 !important; border-color: rgba(60, 130, 246, 0.2) !important;
          }
          :is(body, html) .hcb-input-area {
            background: #0E1B31 !important; border-top-color: #1E3A8A !important;
          }
        }

        /* Support for .dark class as alternative */
        :is(.dark) .hcb-input {
          background: #132440 !important; color: #E2E8F0 !important; border-color: #1E3A8A !important;
        }
        :is(.dark) .hcb-input:focus {
          background: #1a2f4a !important; border-color: #60A5FA !important; box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.12) !important;
        }
        :is(.dark) .hcb-input::placeholder {
          color: #64748B !important;
        }
        :is(.dark) .hcb-window {
          background: #0E1B31 !important; border-color: rgba(60, 130, 246, 0.2) !important;
        }
        :is(.dark) .hcb-input-area {
          background: #0E1B31 !important; border-top-color: #1E3A8A !important;
        }
      `}</style>

      <div className="hcb-root">
        {/* ── Chat Window ───────────────────────────────────────────────── */}
        {isOpen && (
          <div className="hcb-window">
            {/* Header */}
            <div className="hcb-header">
              <div className="hcb-header-avatar">
                <img
                  src="/DD logo.jpg" alt="DigiDARA"
                  style={{ width: 28, height: 28, objectFit: "contain", borderRadius: 8 }}
                  onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
                />
              </div>
              <div style={{ flex: 1 }}>
                <div className="hcb-header-name">DigiDARA Assistant</div>
                <div className="hcb-header-sub">
                  <div className="hcb-dot" />
                  <span className="hcb-sub-text">Online · AI-Powered</span>
                </div>
              </div>
              <button className="hcb-reset-btn" onClick={handleReset}>
                <RotateCcw size={11} /> Reset
              </button>
              <button className="hcb-close-btn" onClick={() => setIsOpen(false)}>
                <X size={16} />
              </button>
            </div>

            {/* Quick Questions */}
            <div className="hcb-quick">
              <div className="hcb-quick-label">Quick Questions</div>
              <div className="hcb-quick-grid">
                {QUICK_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    className="hcb-quick-btn"
                    onClick={() => sendMessage(q)}
                    disabled={isTyping}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>

            {/* Messages */}
            <div className="hcb-messages">
              {messages.map((msg) => (
                <div key={msg.id} className={`hcb-bubble ${msg.role === "user" ? "user" : "bot"}`}>
                  <div className={`hcb-avatar ${msg.role === "assistant" ? "bot" : "user"}`}>
                    {msg.role === "assistant" ? (
                      <img
                        src="/DD logo.jpg" alt="Bot"
                        style={{ width: 18, height: 18, objectFit: "contain" }}
                        onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
                      />
                    ) : (
                      <User size={14} />
                    )}
                  </div>
                  <div className="hcb-body">
                    <div className="hcb-text"><RenderMessage content={msg.content} /></div>
                    <div className="hcb-time">{formatTime(msg.timestamp)}</div>
                  </div>
                </div>
              ))}

              {/* Typing indicator */}
              {isTyping && (
                <div className="hcb-typing">
                  <div className="hcb-avatar bot" style={{ width: 30, height: 30, borderRadius: 10, display: "flex", alignItems: "center", justifyContent: "center", background: "linear-gradient(135deg,#1E3A8A,#6C4BEF)", flexShrink: 0 }}>
                    <img src="/DD logo.jpg" alt="..." style={{ width: 16, height: 16, objectFit: "contain" }}
                      onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }} />
                  </div>
                  <div className="hcb-typing-dots">
                    <div className="hcb-typing-dot" /><div className="hcb-typing-dot" /><div className="hcb-typing-dot" />
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <div className="hcb-input-area">
              <form className="hcb-input-form" onSubmit={handleSubmit}>
                <input
                  ref={inputRef}
                  className="hcb-input"
                  placeholder="Ask about DigiDARA People HRMS..."
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  disabled={isTyping}
                  maxLength={300}
                  autoComplete="off"
                  style={isDarkMode ? {
                    color: "#E2E8F0",
                    backgroundColor: "#132440",
                    borderColor: "#1E3A8A",
                    WebkitTextFillColor: "#E2E8F0",
                  } : {
                    color: "#1E293B",
                    backgroundColor: "#FFFFFF",
                    borderColor: "#E0E7FF",
                    WebkitTextFillColor: "#1E293B",
                  }}
                />
                <button type="submit" className="hcb-send" disabled={!inputValue.trim() || isTyping}>
                  <Send size={16} />
                </button>
              </form>
            </div>

            <div className="hcb-footer">
              Powered by <span>DigiDARA AI</span> · Live Assistant
            </div>
          </div>
        )}

        {/* ── Tooltip ───────────────────────────────────────────────────── */}
        {showTooltip && !isOpen && (
          <div className="hcb-tooltip">💬 Hi! Ask me anything about DigiDARA</div>
        )}

        {/* ── FAB Button ────────────────────────────────────────────────── */}
        <button
          className="hcb-fab"
          onClick={() => setIsOpen((p) => !p)}
          aria-label="Chat with DigiDARA"
          id="home-chatbot-btn"
        >
          <div className="hcb-fab-icon">
            <img
              src="/DD logo.jpg" alt="DigiDARA"
              style={{ width: 22, height: 22, objectFit: "contain" }}
              onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
            />
          </div>
          Ask DigiDARA
        </button>
      </div>
    </>
  );
}
