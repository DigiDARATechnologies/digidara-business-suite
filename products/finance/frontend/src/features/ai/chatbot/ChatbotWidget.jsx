import React, { useEffect, useRef, useState } from "react";
import { FiMessageCircle, FiSend, FiX } from "react-icons/fi";
import { sendChatbotMessage } from "../services/chatbotService";
import Logo from "../../../components/common/Logo";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../../context/AuthContext";

const quickPrompts = [
  "Today's Finance Summary",
  "Pending Payments",
  "Total Expenses",
  "Top Clients by outstanding",
  "Net Profit",
  "How to Create Invoice",
];

const sourceLabels = {
  live_database: "Live finance data",
  erp_knowledge_base: "ERP help",
  navigation: "ERP help",
};

export default function ChatbotWidget({ compact = false }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState(() => [{ id: "welcome", role: "bot", text: studentsModuleEnabled ? "Ask about revenue, expenses, profit, invoices, students, clients, reports, or ERP workflows." : "Ask about revenue, expenses, profit, invoices, clients, reports, or ERP workflows." }]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    setMessages([{ id: "welcome", role: "bot", text: studentsModuleEnabled ? "Ask about revenue, expenses, profit, invoices, students, clients, reports, or ERP workflows." : "Ask about revenue, expenses, profit, invoices, clients, reports, or ERP workflows." }]);
  }, [studentsModuleEnabled]);

  useEffect(() => {
    const openFromDashboard = (event) => {
      const prompt = typeof event.detail?.prompt === "string" ? event.detail.prompt.slice(0, 500) : "";
      setOpen(true);
      setInput(prompt);
    };

    window.addEventListener("digidara:open-ai-assistant", openFromDashboard);
    return () => window.removeEventListener("digidara:open-ai-assistant", openFromDashboard);
  }, []);

  useEffect(() => {
    if (open) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
      inputRef.current?.focus();
    }
  }, [messages, loading, open]);

  const submitMessage = async (text) => {
    const message = text.trim();
    if (!message || loading) return;

    // Build history from existing messages (exclude welcome and errors)
    const history = messages
      .filter((msg) => msg.role === "user" || (msg.role === "bot" && msg.id !== "welcome"))
      .map((msg) => ({ role: msg.role, text: msg.text }));

    setMessages((current) => [...current, { id: `user-${Date.now()}`, role: "user", text: message }]);
    setInput("");
    setLoading(true);

    try {
      const data = await sendChatbotMessage(message, history);
      setMessages((current) => [...current, {
        id: `bot-${Date.now()}`,
        role: "bot",
        text: data.reply || "I couldn't prepare a response for that question. Please try again.",
        source: data.source,
        type: data.type,
        data: data.data,
        columns: data.columns,
        rows: data.rows,
        route: data.route,
      }]);
      if ((data.source === "navigation" || data.type === "navigation") && data.route) navigate(data.route);
    } catch (error) {
      const errorMessage = error.response?.status === 401
        ? "Please log in again to use the finance assistant."
        : error.code === "ECONNABORTED"
          ? "The assistant took too long to respond. Please try again."
          : "I couldn't reach the finance assistant. Please try again in a moment.";
      setMessages((current) => [...current, {
        id: `error-${Date.now()}`,
        role: "error",
        text: errorMessage,
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    submitMessage(input);
  };

  const renderMessageContent = (message) => {
    return (
      <div className="space-y-3">
        <p>{message.text}</p>
        
        {message.type === "metric" && message.data && (
          <div className="rounded-xl border border-[var(--purple-200)] bg-[var(--purple-50)] p-3">
            <p className="text-[10px] font-black uppercase text-slate-500">{message.data.label}</p>
            <p className="text-xl font-black text-slate-900">{message.data.value}</p>
          </div>
        )}

        {message.type === "table" && message.columns && message.rows && (
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50">
                <tr>
                  {message.columns.map((col, i) => <th key={i} className="p-2 font-bold text-slate-600">{col}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {message.rows.map((row, i) => (
                  <tr key={i}>
                    {row.map((cell, j) => <td key={j} className="p-2">{cell}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {message.route && (
          <button type="button" onClick={() => navigate(message.route)} className="rounded-lg bg-[var(--purple-100)] px-3 py-1.5 text-xs font-black text-[var(--purple-700)]">
            Open page
          </button>
        )}
      </div>
    );
  };

  return (
    <>
      {open && (
        <section
          className="chatbot-widget no-print fixed inset-x-3 bottom-4 top-16 z-[80] flex min-h-0 flex-col overflow-hidden rounded-[24px] border border-[var(--purple-100)] bg-white shadow-[0_28px_90px_-20px_rgba(18,10,42,0.55)] sm:inset-x-auto sm:bottom-6 sm:right-6 sm:top-20 sm:w-[390px]"
          aria-label="DigiDARA AI Assistant"
        >
          <header className="flex items-center justify-between bg-gradient-to-r from-[var(--purple-700)] via-[var(--purple-600)] to-[var(--purple-500)] px-5 py-4 text-white">
            <div className="flex items-center gap-3">
              <span className="grid h-10 w-10 place-items-center rounded-2xl bg-white/15 ring-1 ring-white/20">
                <FiMessageCircle size={20} />
              </span>
              <div>
                <h2 className="font-black leading-tight">DigiDARA AI Assistant</h2>
                <p className="mt-0.5 text-xs font-semibold text-purple-100">Finance insights and ERP guidance</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="grid h-9 w-9 place-items-center rounded-xl text-white/80 transition hover:bg-white/15 hover:text-white"
              aria-label="Close finance assistant"
            >
              <FiX size={20} />
            </button>
          </header>

          <div className="border-b border-slate-100 bg-slate-50/80 px-4 py-3">
            <p className="mb-2 text-[11px] font-black uppercase tracking-wider text-slate-500">Quick questions</p>
            <div className="grid grid-cols-2 gap-2">
              {quickPrompts.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => submitMessage(prompt)}
                  disabled={loading}
                  className="min-h-9 rounded-xl border border-[var(--purple-100)] bg-white px-2.5 py-2 text-left text-[11px] font-bold leading-tight text-[var(--purple-700)] transition hover:border-[var(--purple-400)] hover:bg-[var(--purple-50)] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto bg-gradient-to-b from-white to-slate-50 px-4 py-4" aria-live="polite">
            {messages.map((message) => (
              <div key={message.id} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                <div className={`max-w-[86%] rounded-2xl px-3.5 py-2.5 text-sm font-medium leading-relaxed shadow-sm ${
                  message.role === "user"
                    ? "rounded-br-md bg-gradient-to-br from-[var(--purple-600)] to-[var(--purple-700)] text-white"
                    : message.role === "error"
                      ? "rounded-bl-md border border-rose-200 bg-rose-50 text-rose-700"
                      : "rounded-bl-md border border-slate-100 bg-white text-slate-700"
                }`}
                >
                  {message.source && sourceLabels[message.source] && (
                    <span className="mb-1 block text-[10px] font-black uppercase tracking-wide text-[var(--purple-500)]">
                      {sourceLabels[message.source]}
                    </span>
                  )}
                  {renderMessageContent(message)}
                </div>
              </div>
            ))}
            {loading && (
              <div className="flex justify-start">
                <div className="flex items-center gap-1.5 rounded-2xl rounded-bl-md border border-slate-100 bg-white px-4 py-3 shadow-sm" aria-label="Assistant is typing">
                  {[0, 1, 2].map((dot) => (
                    <span key={dot} className="h-2 w-2 animate-pulse rounded-full bg-[var(--purple-500)]" style={{ animationDelay: `${dot * 150}ms` }} />
                  ))}
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <form onSubmit={handleSubmit} className="flex items-end gap-2 border-t border-slate-100 bg-white p-3">
            <label htmlFor="chatbot-message" className="sr-only">Ask a finance question</label>
            <textarea
              ref={inputRef}
              id="chatbot-message"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  handleSubmit(event);
                }
              }}
              rows="1"
              maxLength="500"
              placeholder="Ask a finance question..."
              aria-busy={loading}
              className="max-h-24 min-h-11 flex-1 resize-none rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-semibold text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-[var(--purple-500)] focus:ring-2 focus:ring-[var(--purple-500)]/20"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-[var(--purple-600)] to-[var(--purple-700)] text-white shadow-[var(--shadow-button)] transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0"
              aria-label="Send message"
            >
              <FiSend size={18} />
            </button>
          </form>
        </section>
      )}

      {!open && <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        className={`chatbot-widget no-print fixed bottom-[max(1.5rem,env(safe-area-inset-bottom))] right-4 z-[80] flex items-center rounded-2xl bg-violet-700 text-white shadow-[0_14px_32px_-12px_rgba(76,29,149,0.7)] ring-1 ring-white/40 transition hover:-translate-y-0.5 hover:bg-violet-800 sm:bottom-6 sm:right-6 ${compact ? "h-11 w-11 justify-center p-1" : "h-11 w-11 justify-center p-1 sm:h-12 sm:w-auto sm:justify-start sm:gap-2 sm:px-2"}`}
        aria-label={open ? "Close DigiDARA AI Assistant" : "Open DigiDARA AI Assistant"}
        aria-expanded={open}
      >
        <span className="relative grid h-9 w-9 shrink-0 place-items-center overflow-hidden rounded-xl bg-white p-1 shadow-sm ring-1 ring-white/70">
          <Logo size="h-full w-full" className="rounded-xl" />
          {!open && <span className="absolute bottom-0.5 right-0.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-emerald-500" />}
        </span>
        <span className={`${compact ? "sr-only" : "hidden sm:block min-w-0 pr-0.5 text-left"}`}>
          <span className="block whitespace-nowrap text-[10px] font-bold uppercase tracking-[0.12em] text-purple-100">DigiDARA</span>
          <span className="block whitespace-nowrap text-sm font-black leading-tight">AI Assistant</span>
        </span>
      </button>}
    </>
  );
}
