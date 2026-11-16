import { useEffect, useMemo, useRef, useState } from "react";
import {
  IconAlertTriangle, IconArrowUp, IconCheck, IconDatabase, IconDots, IconEdit, IconGripVertical, IconHistory,
  IconMenu2, IconMessage, IconPinned, IconPinnedOff, IconPlus, IconRobot, IconShieldCheck,
  IconSparkles, IconTable, IconTrash, IconX,
} from "@tabler/icons-react";
import api from "../api/client";
import Button from "../components/UI/Button.jsx";
import Modal from "../components/UI/Modal.jsx";
import Toast from "../components/UI/Toast.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { can } from "../permissions.js";

const suggestions = [
  "How many leads were added today?",
  "Show today's leads in a table",
  "Compare academic and project demand",
  "Which tasks are overdue?",
];

const sourceNames = {
  leads: "Leads", customers: "Customers", tasks: "Tasks", notifications: "Notifications",
  communications: "Customer Communication", campaigns: "Lead Campaigns", employees: "Employees", workflows: "Workflows",
  ai_followups: "AI Follow-ups",
};

function AnswerTable({ table }) {
  if (!table?.rows?.length || !table?.columns?.length) return null;
  return <div className="ai-table-wrap"><table className="ai-result-table">
    <thead><tr>{table.columns.map((column) => <th key={column.key}>{column.label}</th>)}</tr></thead>
    <tbody>{table.rows.map((row, index) => <tr key={row.id ?? index}>{table.columns.map((column) => <td data-label={column.label} key={column.key}>{row[column.key] ?? "-"}</td>)}</tr>)}</tbody>
  </table></div>;
}

function ResponseBlock({ block, onAction, actionBusy }) {
  if (block.type === "metrics") return <div className="ai-block-metrics">{(block.items || []).map((metric) => <div key={metric.label}><span>{metric.label}</span><strong>{metric.value}</strong></div>)}</div>;
  if (["section", "insight"].includes(block.type)) return <section className="ai-block-section"><h4>{block.title}</h4><ul className="ai-answer-points">{(block.points || []).map((point, index) => <li key={`${point}-${index}`}>{point}</li>)}</ul></section>;
  if (block.type === "table") return <AnswerTable table={block} />;
  if (block.type === "record_preview") return <div className="ai-record-preview"><span>{block.entity}</span><h4>{block.title}</h4><dl>{(block.fields || []).map((field) => <div key={field.label}><dt>{field.label}</dt><dd>{String(field.value ?? "—")}</dd></div>)}</dl></div>;
  if (block.type === "clarification") return <div className="ai-block-warning"><IconMessage size={18} />{block.message}</div>;
  if (block.type === "warning") return <div className="ai-block-warning"><IconAlertTriangle size={18} /><span>{block.text}{block.temporary_password && <><br /><code>{block.temporary_password}</code></>}</span></div>;
  if (["confirmation", "action_confirmation"].includes(block.type)) {
    const action = block.action || {};
    const finished = action.status && action.status !== "proposed";
    if (finished) return null;
    const permission = action.required_permission || (action.target_page && action.target_action ? `${action.target_page}.${action.target_action}` : null);
    return <div className={`ai-confirm-card ${action.risk_level || "medium"}`}>
      <div><span><IconShieldCheck size={18} />{action.risk_level || "medium"} risk</span><strong>{action.summary || action.tool?.replaceAll("_", " ")}</strong><small>{action.target_type}{action.target_id ? ` #${action.target_id}` : ""}{permission ? ` · Permission: ${permission}` : ""}</small>{action.before && <small>Existing: {Object.entries(action.changes || {}).map(([key]) => `${key}=${String(action.before?.[key] ?? "—")}`).join(", ")}</small>}<small>Proposed: {Object.entries(action.changes || {}).map(([key, value]) => `${key}=${String(value)}`).join(", ") || "Run action"}</small><small>{action.side_effects || "No change occurs until you confirm."}</small></div>
      <div className="ai-confirm-actions"><button type="button" disabled={actionBusy === action.id} onClick={() => onAction(action.id, "cancel")}>Cancel</button><button type="button" disabled={actionBusy === action.id} onClick={() => onAction(action.id, "confirm")}><IconCheck size={16} />Confirm action</button></div>
    </div>;
  }
  if (["success", "error"].includes(block.type)) return <div className={`ai-action-result ${block.type}`}><IconCheck size={18} /><div><strong>{block.title}</strong><span>{block.message}</span>{block.href && <a href={block.href}>View record</a>}</div></div>;
  if (block.type === "navigation") return <a className="ai-navigation-block" href={block.href}>{block.label || "Open record"}</a>;
  if (block.type === "progress") return <div className="ai-progress-block"><span>{block.label}</span><progress value={block.value || 0} max={block.max || 100} /></div>;
  if (block.type === "form") return <div className="ai-inline-form"><strong>{block.title || "More information required"}</strong><span>{block.description}</span></div>;
  if (block.type === "action_result") return <div className={`ai-action-result ${block.status}`}><IconCheck size={18} /><div><strong>{block.title}</strong><span>{block.text}</span></div></div>;
  return null;
}

function ChatExchange({ item, onAction, actionBusy }) {
  const data = item.structured;
  const sources = (item.sources || "CRM database").split(",").filter(Boolean);
  const hasClarificationBlock = data?.blocks?.some((block) => block.type === "clarification");
  const points = data?.points?.length ? data.points : (data?.metrics || []).map((metric) => `${metric.label}: ${metric.value}`);
  const sections = data?.sections?.length ? data.sections : (points.length ? [{ title: "Key details", points }] : []);
  const actionFinished = data?.pending_action?.status && data.pending_action.status !== "proposed";
  const notes = actionFinished ? (data?.notes || []).filter((note) => !/confirm|cancel to discard/i.test(note)) : (data?.notes || []);
  const responseText = actionFinished ? (data.pending_action.result_summary || item.response) : item.response;
  const hasPrimaryResultBlock = actionFinished && data?.blocks?.some((block) => ["success", "error", "action_result"].includes(block.type));
  return <article className="ai-exchange">
    <div className="ai-user-message"><div className="ai-message-avatar">You</div><div className="ai-user-bubble">{item.prompt}</div></div>
    <div className="ai-assistant-message">
      <div className="ai-bot-avatar"><IconSparkles size={18} /></div>
      <div className="ai-assistant-content">
        <div className="ai-assistant-title"><strong>{data?.title || "CRM answer"}</strong><span><i />Live CRM data</span></div>
        {!hasClarificationBlock && !hasPrimaryResultBlock && <p>{responseText}</p>}
        {data?.blocks?.length ? <div className="ai-response-blocks">{data.blocks.filter((block) => block.type !== "text").map((block, index) => <ResponseBlock block={block} onAction={onAction} actionBusy={actionBusy} key={`${block.type}-${index}`} />)}</div> : <><div className="ai-answer-sections">{sections.map((section, sectionIndex) => <section key={`${section.title}-${sectionIndex}`}><h4>{section.title}</h4><ul className="ai-answer-points">{(section.points || []).map((point, index) => <li key={`${point}-${index}`}>{point}</li>)}</ul></section>)}</div><AnswerTable table={data?.table} /></>}
        {!!notes.length && <div className="ai-notes">{notes.map((note) => <span key={note}>{note}</span>)}</div>}
        <footer className="ai-message-meta"><span><IconDatabase size={14} />{sources.map((source) => sourceNames[source] || source).join(" · ")}</span><span><IconShieldCheck size={14} />{data?.scope || "Authorized records"}</span><time>{formatMessageTime(item.created_at)}</time></footer>
      </div>
    </div>
  </article>;
}

export default function AIChat() {
  const { user } = useAuth();
  const [prompt, setPrompt] = useState("");
  const [pendingPrompt, setPendingPrompt] = useState("");
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [capabilities, setCapabilities] = useState({ sources: ["leads", "customers", "tasks"], scope: "assigned" });
  const [asking, setAsking] = useState(false);
  const [loadingChat, setLoadingChat] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const [welcome, setWelcome] = useState(null);
  const [actionBusy, setActionBusy] = useState(null);
  const [thinkingStep, setThinkingStep] = useState(0);
  const [conversationMenu, setConversationMenu] = useState(null);
  const [renaming, setRenaming] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [conversationBusy, setConversationBusy] = useState(false);
  const [historyWidth, setHistoryWidth] = useState(readHistoryWidth);
  const [resizingHistory, setResizingHistory] = useState(false);
  const shellRef = useRef(null);
  const historyWidthRef = useRef(historyWidth);
  const scrollRef = useRef(null);
  const endRef = useRef(null);
  const composerRef = useRef(null);
  const navigationVersionRef = useRef(0);
  const askControllerRef = useRef(null);
  const visibleSources = useMemo(() => capabilities.sources.map((source) => sourceNames[source] || source), [capabilities.sources]);
  const activeConversation = conversations.find((item) => item.id === activeId);
  const greeting = welcome?.greeting || `${timeGreeting()}, ${user?.name?.trim()?.split(/\s+/)[0] || "there"}`;

  const loadConversations = (selectFirst = false, navigationVersion = navigationVersionRef.current) => api.get("/ai-chat/conversations").then(({ data }) => {
    setConversations(data);
    if (selectFirst && data.length && navigationVersionRef.current === navigationVersion) setActiveId(data[0].id);
    return data;
  });

  useEffect(() => {
    Promise.allSettled([loadConversations(true), api.get("/ai-chat/capabilities"), api.get("/ai-chat/welcome")]).then(([, capabilityResult, welcomeResult]) => {
      if (capabilityResult.status === "fulfilled") setCapabilities(capabilityResult.value.data);
      if (welcomeResult.status === "fulfilled") setWelcome(welcomeResult.value.data);
    });
  }, []);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      setLoadingChat(false);
      return;
    }
    const navigationVersion = navigationVersionRef.current;
    let cancelled = false;
    setLoadingChat(true);
    api.get("/ai-chat/history", { params: { conversation_id: activeId } })
      .then(({ data }) => {
        if (!cancelled && navigationVersionRef.current === navigationVersion) setMessages(data);
      })
      .catch(() => {
        if (!cancelled && navigationVersionRef.current === navigationVersion) setToast({ type: "error", message: "Could not load this conversation" });
      })
      .finally(() => {
        if (!cancelled && navigationVersionRef.current === navigationVersion) setLoadingChat(false);
      });
    return () => { cancelled = true; };
  }, [activeId]);

  useEffect(() => {
    const scrollArea = scrollRef.current;
    if (!scrollArea) return;
    const frame = window.requestAnimationFrame(() => {
      scrollArea.scrollTo({ top: scrollArea.scrollHeight, behavior: asking ? "smooth" : "auto" });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [messages, asking]);

  useEffect(() => {
    if (!asking) { setThinkingStep(0); return undefined; }
    const timer = setInterval(() => setThinkingStep((step) => Math.min(step + 1, 3)), 900);
    return () => clearInterval(timer);
  }, [asking]);

  useEffect(() => {
    if (!conversationMenu) return undefined;
    const closeMenu = (event) => {
      if (event.type === "keydown" && event.key !== "Escape") return;
      setConversationMenu(null);
    };
    document.addEventListener("click", closeMenu);
    document.addEventListener("keydown", closeMenu);
    return () => {
      document.removeEventListener("click", closeMenu);
      document.removeEventListener("keydown", closeMenu);
    };
  }, [conversationMenu]);

  useEffect(() => {
    if (!resizingHistory) return undefined;
    const previousCursor = document.body.style.cursor;
    const previousSelection = document.body.style.userSelect;
    const resize = (event) => {
      const shell = shellRef.current;
      if (!shell) return;
      const bounds = shell.getBoundingClientRect();
      const maximum = Math.max(220, Math.min(420, bounds.width - 480));
      const nextWidth = Math.min(maximum, Math.max(220, event.clientX - bounds.left));
      historyWidthRef.current = nextWidth;
      setHistoryWidth(nextWidth);
    };
    const stop = () => {
      saveHistoryWidth(historyWidthRef.current);
      setResizingHistory(false);
    };
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
    window.addEventListener("pointermove", resize);
    window.addEventListener("pointerup", stop, { once: true });
    window.addEventListener("pointercancel", stop, { once: true });
    return () => {
      window.removeEventListener("pointermove", resize);
      window.removeEventListener("pointerup", stop);
      window.removeEventListener("pointercancel", stop);
      document.body.style.cursor = previousCursor;
      document.body.style.userSelect = previousSelection;
    };
  }, [resizingHistory]);

  const resizeHistoryWithKeyboard = (event) => {
    const widths = { Home: 220, End: 420 };
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const nextWidth = widths[event.key] ?? historyWidth + (event.key === "ArrowLeft" ? -16 : 16);
    const constrainedWidth = Math.min(420, Math.max(220, nextWidth));
    historyWidthRef.current = constrainedWidth;
    setHistoryWidth(constrainedWidth);
    saveHistoryWidth(constrainedWidth);
  };

  const newChat = () => {
    navigationVersionRef.current += 1;
    askControllerRef.current?.abort();
    askControllerRef.current = null;
    setActiveId(null);
    setMessages([]);
    setPrompt("");
    setPendingPrompt("");
    setAsking(false);
    setLoadingChat(false);
    setHistoryOpen(false);
    requestAnimationFrame(() => composerRef.current?.focus());
  };

  const openConversation = (id) => {
    if (id === activeId) {
      setConversationMenu(null);
      setHistoryOpen(false);
      return;
    }
    navigationVersionRef.current += 1;
    askControllerRef.current?.abort();
    askControllerRef.current = null;
    setAsking(false);
    setPendingPrompt("");
    setConversationMenu(null);
    setActiveId(id);
    setHistoryOpen(false);
  };

  const renameConversation = (event) => {
    event.preventDefault();
    const title = renaming?.title?.trim();
    if (!title || conversationBusy) return;
    setConversationBusy(true);
    api.patch(`/ai-chat/conversations/${encodeURIComponent(renaming.id)}`, { title }).then(({ data }) => {
      setConversations((items) => items.map((item) => item.id === data.id ? { ...item, title: data.title } : item));
      setRenaming(null);
      setToast({ type: "success", message: "Conversation renamed." });
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Conversation could not be renamed." }))
      .finally(() => setConversationBusy(false));
  };

  const deleteConversation = () => {
    if (!deleting || conversationBusy) return;
    setConversationBusy(true);
    api.delete(`/ai-chat/conversations/${encodeURIComponent(deleting.id)}`).then(({ data }) => {
      setConversations((items) => items.filter((item) => item.id !== deleting.id));
      if (activeId === deleting.id) {
        navigationVersionRef.current += 1;
        setActiveId(null);
        setMessages([]);
        setPrompt("");
        setPendingPrompt("");
      }
      setDeleting(null);
      setToast({ type: "success", message: data.message || "Conversation deleted." });
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Conversation could not be deleted." }))
      .finally(() => setConversationBusy(false));
  };

  const pinConversation = (item) => {
    const isPinned = !item.is_pinned;
    setConversationMenu(null);
    api.patch(`/ai-chat/conversations/${encodeURIComponent(item.id)}/pin`, { is_pinned: isPinned }).then(({ data }) => {
      setConversations((items) => items.map((conversation) => conversation.id === data.id ? { ...conversation, is_pinned: data.is_pinned } : conversation).sort((left, right) => Number(right.is_pinned) - Number(left.is_pinned) || new Date(right.updated_at) - new Date(left.updated_at)));
      setToast({ type: "success", message: isPinned ? "Conversation pinned." : "Conversation unpinned." });
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Pin could not be updated." }));
  };

  const ask = (event, text = prompt) => {
    event?.preventDefault();
    const question = text.trim();
    if (!question || asking) return;
    const navigationVersion = navigationVersionRef.current;
    const controller = new AbortController();
    askControllerRef.current = controller;
    setAsking(true);
    setPendingPrompt(question);
    setPrompt("");
    api.post("/ai-chat/ask", { prompt: question, conversation_id: activeId }, { signal: controller.signal, timeout: 60_000 }).then(({ data }) => {
      if (askControllerRef.current !== controller || navigationVersionRef.current !== navigationVersion) return;
      setMessages((items) => [...items, data]);
      setActiveId(data.conversation_id);
      setPendingPrompt("");
      loadConversations();
    }).catch((error) => {
      if (error.code !== "ERR_CANCELED" && askControllerRef.current === controller && navigationVersionRef.current === navigationVersion) {
        setPendingPrompt("");
        setPrompt((current) => current || question);
        setToast({ type: "error", message: error.response?.data?.message || (error.code === "ECONNABORTED" ? "The CRM request took too long. No change was confirmed." : "The CRM service could not be reached.") });
      }
    }).finally(() => {
      if (askControllerRef.current === controller) {
        askControllerRef.current = null;
        setAsking(false);
      }
    });
  };

  const onComposerKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask(event);
    }
  };

  const handleAction = (actionId, operation) => {
    setActionBusy(actionId);
    api.post(`/ai-chat/actions/${actionId}/${operation}`).then(({ data }) => {
      setMessages((items) => items.map((item) => {
        const structured = item.structured || {};
        const pending = structured.pending_action;
        if (pending?.id !== actionId) return item;
        const updatedAction = data.action || { ...pending, status: operation === "confirm" ? "executed" : "cancelled" };
        const resultBlock = { type: "action_result", status: updatedAction.status, title: updatedAction.status === "executed" ? "Action completed" : "Action cancelled", text: data.message };
        const responseBlocks = data.blocks?.length ? data.blocks : [resultBlock];
        const remainingBlocks = (structured.blocks || []).filter((block) => !(["confirmation", "action_confirmation"].includes(block.type) && block.action?.id === actionId));
        return { ...item, response: data.message || item.response, status: updatedAction.status, structured: { ...structured, title: updatedAction.status === "executed" ? "Action completed" : "Action cancelled", notes: [], pending_action: updatedAction, blocks: remainingBlocks.concat(responseBlocks) } };
      }));
      if (operation === "confirm") window.dispatchEvent(new CustomEvent("crm:data-changed", { detail: data.refresh || ["dashboard"] }));
      setToast({ type: "success", message: data.message });
    }).catch((error) => {
      const data = error.response?.data || {};
      if (data.action) setMessages((items) => items.map((item) => {
        const structured = item.structured || {};
        if (structured.pending_action?.id !== actionId) return item;
        return { ...item, structured: { ...structured, pending_action: data.action, blocks: (structured.blocks || []).map((block) => ["confirmation", "action_confirmation"].includes(block.type) && block.action?.id === actionId ? { ...block, action: data.action } : block).concat(data.blocks || [{ type: "error", title: "Action failed", message: data.message }]) } };
      }));
      setToast({ type: "error", message: data.message || "The action could not be completed" });
    })
      .finally(() => setActionBusy(null));
  };

  return <div ref={shellRef} className={`page ai-page ai-chat-shell ${historyOpen ? "history-open" : ""} ${resizingHistory ? "is-resizing" : ""}`} style={{ "--ai-history-width": `${historyWidth}px` }}>
    <button className="ai-history-backdrop" type="button" aria-label="Close chat history" onClick={() => setHistoryOpen(false)} />
    <aside className="ai-conversation-sidebar">
      <div className="ai-sidebar-head">
        <div><IconHistory size={18} /><strong>Recent chats</strong></div>
        <button className="ai-sidebar-close" type="button" onClick={() => setHistoryOpen(false)} aria-label="Close history"><IconX size={19} /></button>
      </div>
      <button className="ai-new-chat" type="button" onClick={newChat}><IconPlus size={18} /><span>New chat</span></button>
      <nav className="ai-conversation-list" aria-label="AI chat history">
        {conversations.map((item) => <div className={`ai-conversation-row ${activeId === item.id ? "active" : ""}`} key={item.id}>
          <button type="button" className="ai-conversation-open" onClick={() => openConversation(item.id)}>
            {item.is_pinned ? <IconPinned className="ai-pinned-icon" size={16} /> : <IconMessage size={16} />}<span><strong>{item.title}</strong><small>{item.is_pinned ? `Pinned · ${formatConversationDate(item.updated_at)}` : formatConversationDate(item.updated_at)}</small></span>
          </button>
          <button type="button" className="ai-conversation-more" aria-label={`More options for ${item.title}`} aria-expanded={conversationMenu === item.id} onClick={(event) => { event.stopPropagation(); setConversationMenu((current) => current === item.id ? null : item.id); }}><IconDots size={18} /></button>
          {conversationMenu === item.id && <div className="ai-conversation-menu" role="menu" onClick={(event) => event.stopPropagation()}>
            <button type="button" role="menuitem" onClick={() => pinConversation(item)}>{item.is_pinned ? <IconPinnedOff size={16} /> : <IconPinned size={16} />}{item.is_pinned ? "Unpin" : "Pin"}</button>
            <button type="button" role="menuitem" onClick={() => { setRenaming({ id: item.id, title: item.title }); setConversationMenu(null); }}><IconEdit size={16} />Rename</button>
            <button type="button" className="danger" role="menuitem" onClick={() => { setDeleting(item); setConversationMenu(null); }}><IconTrash size={16} />Delete</button>
          </div>}
        </div>)}
        {!conversations.length && <div className="ai-no-conversations"><IconMessage size={22} /><span>Your conversations will appear here.</span></div>}
      </nav>
      <div className="ai-sidebar-scope"><IconDatabase size={16} /><span>{visibleSources.length} connected CRM areas</span></div>
    </aside>

    <div className="ai-history-resizer" role="separator" aria-label="Resize chat history" aria-orientation="vertical" aria-valuemin="220" aria-valuemax="420" aria-valuenow={Math.round(historyWidth)} tabIndex="0" onPointerDown={(event) => { if (event.button === 0) setResizingHistory(true); }} onKeyDown={resizeHistoryWithKeyboard}>
      <IconGripVertical size={15} />
    </div>

    <main className="ai-chat-main">
      <header className="ai-chat-header">
        <button className="ai-history-toggle" type="button" onClick={() => setHistoryOpen(true)} aria-label="Open chat history"><IconMenu2 size={20} /></button>
        <div><strong>{activeConversation?.title || "New CRM chat"}</strong><span><i />{greeting} · Live company data</span></div>
        <button className="ai-header-new" type="button" onClick={newChat}><IconPlus size={17} /><span>New chat</span></button>
      </header>

      <section className="ai-chat-scroll" ref={scrollRef}>
        {!activeId && !messages.length && !pendingPrompt && <div className="ai-chat-welcome">
          <div className="ai-welcome-orb"><IconSparkles size={28} /></div>
          <span>Secure CRM business assistant</span>
          <h1>{welcome?.greeting || `Hello, ${user?.name?.split(" ")[0] || "there"}`}</h1>
          <div className="ai-identity-badges"><b>{welcome?.role || user?.role}</b><b>{welcome?.tenant?.name || "DigiDARA AI Powered CRM"}</b></div>
          <p>I can search authorized records and prepare CRM actions for confirmation. Your scope: {welcome?.permission_scope || "authorized records"}.</p>
          {welcome?.business_summary && <div className="ai-welcome-summary"><span><b>{welcome.business_summary.open_leads ?? "—"}</b> open leads</span><span><b>{welcome.business_summary.overdue_tasks ?? "—"}</b> overdue tasks</span></div>}
          <div className="ai-starter-grid">{(welcome?.suggestions || suggestions).map((text) => <button type="button" key={text} disabled={asking} onClick={() => ask(null, text)}>{text}<IconArrowUp size={16} /></button>)}</div>
        </div>}
        {loadingChat && <div className="ai-chat-loading"><IconRobot size={24} /><span>Loading conversation…</span></div>}
        {!loadingChat && messages.map((item) => <ChatExchange item={item} onAction={handleAction} actionBusy={actionBusy} key={item.id} />)}
        {pendingPrompt && <article className="ai-exchange ai-pending-exchange" aria-label="Sending message"><div className="ai-user-message"><div className="ai-message-avatar">You</div><div className="ai-user-bubble">{pendingPrompt}</div></div></article>}
        {asking && <div className="ai-thinking"><div className="ai-bot-avatar"><IconSparkles size={18} /></div><span /><span /><span /><small>{["Understanding your request…", "Checking permissions…", "Preparing your CRM response…", "Updating the conversation…"][thinkingStep]}</small></div>}
        <div ref={endRef} />
      </section>

      {can(user, "ai_chat", "ask") && <div className="ai-composer-dock">
        <form className="ai-chat-composer" onSubmit={ask}>
          <textarea ref={composerRef} rows="1" maxLength="1000" value={prompt} onChange={(event) => setPrompt(event.target.value)} onKeyDown={onComposerKeyDown} placeholder={user?.role === "admin" ? "Add a lead, create a task or ask about performance…" : "Ask about your CRM or request an action…"} aria-label="Message your CRM assistant" required />
          <Button disabled={asking || !prompt.trim()} aria-label="Send message">{asking ? <IconRobot size={19} /> : <IconArrowUp size={19} />}</Button>
        </form>
        <small><IconShieldCheck size={13} />AI actions follow your CRM permissions and may require confirmation. · Enter to send, Shift+Enter for a new line</small>
      </div>}
    </main>
    <Modal open={Boolean(renaming)} title="Rename conversation" onClose={() => !conversationBusy && setRenaming(null)}>
      {renaming && <form className="ai-conversation-dialog" onSubmit={renameConversation}>
        <label className="field"><span>Conversation name</span><input autoFocus maxLength="80" value={renaming.title} onChange={(event) => setRenaming({ ...renaming, title: event.target.value })} required /></label>
        <div><Button variant="ghost" type="button" disabled={conversationBusy} onClick={() => setRenaming(null)}>Cancel</Button><Button disabled={conversationBusy || !renaming.title.trim()}>{conversationBusy ? "Saving..." : "Save name"}</Button></div>
      </form>}
    </Modal>
    <Modal open={Boolean(deleting)} title="Delete conversation?" onClose={() => !conversationBusy && setDeleting(null)}>
      {deleting && <div className="ai-conversation-dialog"><p>“{deleting.title}” will be removed from your chat history. CRM records and completed actions will not be changed.</p><div><Button variant="ghost" type="button" disabled={conversationBusy} onClick={() => setDeleting(null)}>Cancel</Button><button className="danger-btn" type="button" disabled={conversationBusy} onClick={deleteConversation}>{conversationBusy ? "Deleting..." : "Delete conversation"}</button></div></div>}
    </Modal>
    <Toast toast={toast} />
  </div>;
}

function formatConversationDate(value) {
  if (!value) return "";
  const date = new Date(value);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return date.toLocaleDateString([], { month: "short", day: "numeric" });
}

function formatMessageTime(value) {
  return value ? new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "";
}

function timeGreeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function readHistoryWidth() {
  if (typeof window === "undefined") return 270;
  try {
    const savedWidth = Number(window.localStorage.getItem("crm-ai-chat-history-width"));
    return Number.isFinite(savedWidth) && savedWidth >= 220 && savedWidth <= 420 ? savedWidth : 270;
  } catch {
    return 270;
  }
}

function saveHistoryWidth(value) {
  try {
    window.localStorage.setItem("crm-ai-chat-history-width", String(Math.round(value)));
  } catch {
    // Resizing still works for this session when browser storage is unavailable.
  }
}
