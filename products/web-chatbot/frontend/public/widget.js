/**
 * Digidara Chat Widget  -  widget.js
 *
 * Drop this script anywhere in your HTML:
 *
 *   <script
 *     src="https://your-frontend.vercel.app/widget.js"
 *     data-agent-id="<agent-uuid>"
 *     data-widget-key="<tenant-widget-key>"
 *     data-api-url="https://your-backend.railway.app"
 *     data-bot-name="Assistant"
 *     data-color="#4f46e5"
 *     data-position="right"
 *     data-welcome="Hi! How can I help you today?"
 *     data-quick-questions="What can you help with?|What are your hours?|How do I get started?"
 *     data-width="360"
 *     data-height="520"
 *     async
 *   ></script>
 *
 * All data-* attributes except agent-id and widget-key are optional.
 * The widget will also automatically fetch the latest branding set in your dashboard.
 */
(function () {
  "use strict";

  /* --- Read config from the <script> tag -------------------------------- */
  var scriptEl = document.currentScript || (function () {
    var scripts = document.getElementsByTagName("script");
    return scripts[scripts.length - 1];
  })();

  var agentId      = scriptEl.getAttribute("data-agent-id")    || "";
  var widgetKey    = scriptEl.getAttribute("data-widget-key")  || "";
  var apiBase      = (scriptEl.getAttribute("data-api-url")    || "http://localhost:8000").replace(/\/$/, "");
  var botName      = scriptEl.getAttribute("data-bot-name")    || "Assistant";
  var color        = scriptEl.getAttribute("data-color")       || "#4f46e5";
  var position     = scriptEl.getAttribute("data-position")    || "right";
  var welcome      = scriptEl.getAttribute("data-welcome")     || "";
  var avatarUrl    = scriptEl.getAttribute("data-avatar-url")  || "";
  var avatarPreset = scriptEl.getAttribute("data-avatar-preset") || "";
  var windowWidth  = parseInt(scriptEl.getAttribute("data-width"), 10)  || 360;
  var windowHeight = parseInt(scriptEl.getAttribute("data-height"), 10) || 520;
  var quickQuestionsAttr = scriptEl.getAttribute("data-quick-questions") || "";

  if (!agentId || !widgetKey) {
    console.warn("[Digidara Widget] data-agent-id and data-widget-key are required.");
    return;
  }

  var DEFAULT_QUICK_QUESTIONS = [
    "What can you help me with?",
    "What are your business hours?",
    "How do I get started?"
  ];

  /* --- Lead-capture field configuration (overridden by /config fetch) --- */
  // Each field: { key, label, type: "text"|"email"|"phone"|"number", mode: "required"|"optional"|"hidden" }
  var leadCaptureFields = [
    { key: "name",  label: "Name",  type: "text",  mode: "required" },
    { key: "email", label: "Email", type: "email", mode: "required" },
    { key: "phone", label: "Phone", type: "phone", mode: "required" }
  ];

  /* --- Preset Icons ---------------------------------------------------- */
  var PRESET_SVGS = {
    chat:  '<svg viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M10 2c-4.418 0-8 2.91-8 6.5 0 1.75.87 3.34 2.28 4.5-.09.72-.32 1.68-.98 2.6a.5.5 0 00.54.77c1.35-.34 2.4-.94 3.1-1.42.65.15 1.34.23 2.06.23 4.418 0 8-2.91 8-6.5S14.418 2 10 2z" clip-rule="evenodd"/></svg>',
    star:  '<svg viewBox="0 0 20 20" fill="currentColor"><path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z"/></svg>',
    heart: '<svg viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M3.172 5.172a4 4 0 015.656 0L10 6.343l1.172-1.171a4 4 0 115.656 5.656L10 17.657l-6.828-6.829a4 4 0 010-5.656z" clip-rule="evenodd"/></svg>',
    zap:   '<svg viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M11.3 1.046A1 1 0 0112 2v5h4a1 1 0 01.82 1.573l-7 10A1 1 0 018 18v-5H4a1 1 0 01-.82-1.573l7-10a1 1 0 011.12-.381z" clip-rule="evenodd"/></svg>',
    bell:  '<svg viewBox="0 0 20 20" fill="currentColor"><path d="M10 2a6 6 0 00-6 6v3.586l-.707.707A1 1 0 004 14h12a1 1 0 00.707-1.707L16 11.586V8a6 6 0 00-6-6zM10 18a3 3 0 01-3-3h6a3 3 0 01-3 3z"/></svg>',
    globe: '<svg viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM4.332 7.027A7.01 7.01 0 003.06 10c0 .828.143 1.623.407 2.361.64-.176 1.458-.361 2.373-.361.378 0 .762.032 1.146.096-.062-.82-.096-1.67-.096-2.548 0-.54.013-1.07.039-1.586-.884.053-1.764.2-2.597.465zm1.536 6.368A5.512 5.512 0 0010 15.5c1.47 0 2.795-.576 3.774-1.517-.66-.35-1.562-.647-2.67-.803a19.78 19.78 0 01-2.208 0c-1.108.156-2.01.453-2.67.803zm8.304-4.887a18.33 18.33 0 00-.039-1.586c-.833-.265-1.713-.412-2.597-.465.026.516.039 1.046.039 1.586 0 .878-.034 1.728-.096 2.548.384-.064.768-.096 1.146-.096.915 0 1.733.185 2.373.361.264-.738.407-1.533.407-2.361 0-1.07-.265-2.077-.733-2.987z" clip-rule="evenodd"/></svg>'
  };

  /* --- Visitor session ------------------------------------------------- */
  // Kept in localStorage (not sessionStorage) so the conversation survives
  // page reloads and closed tabs; it expires after SESSION_TTL_MS without
  // activity, at which point the visitor starts a fresh conversation.
  var STORAGE_KEY      = "dg_visitor_" + agentId;
  var LEAD_DONE_KEY    = "dg_lead_done_" + agentId;
  var SESSION_TTL_MS   = 24 * 60 * 60 * 1000;

  function newVisitorId() {
    return "v-" + Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2) + "-" + Date.now().toString(36);
  }

  function saveSession(id) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: id, ts: Date.now() })); } catch (e) { /* ignore */ }
  }

  var visitorId = (function () {
    var saved = null;
    try { saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null"); } catch (e) { saved = null; }
    if (saved && saved.id && Date.now() - saved.ts < SESSION_TTL_MS) {
      saveSession(saved.id);
      return saved.id;
    }
    // Expired or first visit: the lead-done flag belongs to the old
    // conversation, so the new one must ask again.
    try { localStorage.removeItem(LEAD_DONE_KEY); } catch (e) { /* ignore */ }
    var id = newVisitorId();
    saveSession(id);
    return id;
  })();

  function leadAlreadyDone() {
    try { return !!localStorage.getItem(LEAD_DONE_KEY); } catch (e) { return false; }
  }
  function markLeadDone() {
    try { localStorage.setItem(LEAD_DONE_KEY, "1"); } catch (e) { /* ignore */ }
  }

  /* --- Colour helpers -------------------------------------------------- */
  function hexToRgb(hex) {
    var result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result
      ? { r: parseInt(result[1], 16), g: parseInt(result[2], 16), b: parseInt(result[3], 16) }
      : { r: 79, g: 70, b: 229 };
  }

  /* --- Styles ---------------------------------------------------------- */
  var side = position === "left" ? "left" : "right";
  var styleEl = document.createElement("style");

  function buildCss(themeColor) {
    var rgb = hexToRgb(themeColor);
    var colorRgb = rgb.r + "," + rgb.g + "," + rgb.b;
    return [
      "#dg-widget-root *{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif}",
      "#dg-widget-root{position:fixed;bottom:24px;" + side + ":24px;z-index:2147483647}",
      "#dg-bubble{width:56px;height:56px;border-radius:50%;background:" + themeColor + ";border:none;cursor:pointer;display:flex;align-items:center;justify-content:center;box-shadow:0 4px 20px rgba(" + colorRgb + ",0.45);transition:transform .2s,box-shadow .2s;outline:none;padding:0;overflow:hidden}",
      "#dg-bubble:hover{transform:scale(1.08);box-shadow:0 6px 28px rgba(" + colorRgb + ",0.55)}",
      "#dg-bubble svg{width:26px;height:26px;fill:#fff;transition:opacity .2s}",
      "#dg-bubble img{width:100%;height:100%;object-fit:cover;border-radius:50%}",
      "#dg-window{position:absolute;bottom:68px;" + side + ":0;width:" + windowWidth + "px;height:" + windowHeight + "px;max-width:calc(100vw - 32px);max-height:calc(100vh - 104px);border-radius:20px;background:#fff;box-shadow:0 8px 40px rgba(0,0,0,.18);display:flex;flex-direction:column;overflow:hidden;transform:scale(.92) translateY(10px);transform-origin:bottom " + side + ";opacity:0;pointer-events:none;transition:transform .22s cubic-bezier(.4,0,.2,1),opacity .22s}",
      "#dg-window.open{transform:scale(1) translateY(0);opacity:1;pointer-events:auto}",
      "#dg-header{padding:14px 16px;background:" + themeColor + ";display:flex;align-items:center;gap:10px;flex-shrink:0}",
      "#dg-avatar{width:34px;height:34px;border-radius:50%;background:rgba(255,255,255,.25);display:flex;align-items:center;justify-content:center;font-size:15px;font-weight:700;color:#fff;flex-shrink:0;overflow:hidden}",
      "#dg-avatar img{width:100%;height:100%;object-fit:cover}",
      "#dg-avatar svg{width:18px;height:18px;fill:#fff}",
      "#dg-title{font-size:14px;font-weight:600;color:#fff;line-height:1.3}",
      "#dg-subtitle{display:flex;align-items:center;font-size:11px;color:rgba(255,255,255,.85)}",
      ".dg-status-dot{display:inline-block;width:6px;height:6px;border-radius:50%;background:#4ade80;margin-right:5px;box-shadow:0 0 0 2px rgba(74,222,128,.3)}",
      "#dg-close{margin-left:auto;background:none;border:none;cursor:pointer;padding:4px;line-height:0;border-radius:6px;transition:background .15s}",
      "#dg-close:hover{background:rgba(255,255,255,.2)}",
      "#dg-close svg{width:16px;height:16px;fill:#fff}",
      /* Chat messages area */
      "#dg-messages{flex:1;overflow-y:auto;padding:14px 12px;display:flex;flex-direction:column;gap:8px;min-height:0;scroll-behavior:smooth}",
      ".dg-msg{max-width:82%;line-height:1.5;padding:9px 13px;font-size:13.5px;word-break:break-word}",
      ".dg-msg.bot{background:#f1f5f9;color:#1e293b;border-radius:16px 16px 16px 4px;align-self:flex-start}",
      ".dg-msg.bot strong{font-weight:700}",
      ".dg-msg.bot ul{margin:4px 0;padding-left:18px}",
      ".dg-msg.bot li{margin:2px 0}",
      ".dg-msg.user{background:" + themeColor + ";color:#fff;border-radius:16px 16px 4px 16px;align-self:flex-end}",
      ".dg-msg.err{background:#fef2f2;color:#dc2626;border-radius:12px;align-self:center;font-size:12.5px;padding:8px 12px;text-align:center}",
      ".dg-empty{font-size:13px;color:#94a3b8;text-align:center;margin:auto;padding:20px}",
      "#dg-typing{display:none;align-self:flex-start;align-items:center;gap:4px;background:#f1f5f9;border-radius:16px 16px 16px 4px;padding:10px 14px}",
      "#dg-typing.visible{display:flex}",
      ".dg-dot{width:7px;height:7px;border-radius:50%;background:#94a3b8;animation:dg-bounce 1.2s infinite}",
      ".dg-dot:nth-child(2){animation-delay:.2s}.dg-dot:nth-child(3){animation-delay:.4s}",
      "@keyframes dg-bounce{0%,80%,100%{transform:translateY(0)}40%{transform:translateY(-6px)}}",
      /* Quick questions */
      "#dg-quick-questions{flex-shrink:0;padding:10px 14px;border-top:1px solid #e2e8f0;background:#fff}",
      "#dg-qq-label{font-size:10px;font-weight:700;letter-spacing:.06em;color:#94a3b8;margin:0 0 8px;text-transform:uppercase}",
      "#dg-qq-list{display:flex;flex-direction:column;gap:6px}",
      ".dg-qq-btn{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;text-align:left;border:1px solid #e2e8f0;background:#f8fafc;border-radius:10px;padding:8px 12px;font-size:12.5px;color:#334155;cursor:pointer;transition:background .15s,border-color .15s}",
      ".dg-qq-btn:hover{background:#f1f5f9;border-color:#cbd5e1}",
      ".dg-qq-btn svg{width:12px;height:12px;flex-shrink:0;color:#94a3b8}",
      /* Chat input bar */
      "#dg-form{display:flex;gap:8px;padding:10px 12px;border-top:1px solid #e2e8f0;background:#fff;flex-shrink:0}",
      "#dg-input{flex:1;border:1px solid #e2e8f0;border-radius:12px;padding:8px 12px;font-size:13.5px;outline:none;resize:none;color:#1e293b;transition:border-color .15s;line-height:1.4;font-family:inherit;max-height:96px;overflow-y:auto}",
      "#dg-input:focus{border-color:" + themeColor + ";box-shadow:0 0 0 3px rgba(" + colorRgb + ",.12)}",
      "#dg-input::placeholder{color:#94a3b8}",
      "#dg-send{width:38px;height:38px;border-radius:10px;background:" + themeColor + ";border:none;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;transition:background .15s,transform .1s;align-self:flex-end}",
      "#dg-send:hover{filter:brightness(1.1)}",
      "#dg-send:active{transform:scale(.93)}",
      "#dg-send:disabled{opacity:.5;cursor:not-allowed}",
      "#dg-send svg{width:17px;height:17px;fill:#fff}",
      /* Footer */
      "#dg-brand{flex-shrink:0;text-align:center;font-size:10.5px;color:#cbd5e1;padding:5px 0 8px}",
      "#dg-brand a{color:#94a3b8;text-decoration:none}",
      "#dg-brand a:hover{color:#64748b}"
    ].join("");
  }

  styleEl.textContent = buildCss(color);
  document.head.appendChild(styleEl);

  /* --- DOM ------------------------------------------------------------- */
  function _esc(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /** Minimal markdown -> HTML for bot replies: **bold** and "- " bullet lists. */
  function renderBotHtml(text) {
    var escaped = _esc(text);
    var lines = escaped.split(/\r?\n/);
    var html = "";
    var inList = false;
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i];
      var isBullet = /^\s*[-*]\s+/.test(line);
      if (isBullet) {
        if (!inList) { html += "<ul>"; inList = true; }
        html += "<li>" + line.replace(/^\s*[-*]\s+/, "") + "</li>";
      } else {
        if (inList) { html += "</ul>"; inList = false; }
        if (line.trim() === "") continue;
        html += (html ? "<br/>" : "") + line;
      }
    }
    if (inList) html += "</ul>";
    return html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  }

  function renderAvatarHtml(customImg, presetName, nameStr) {
    if (customImg) {
      return '<img src="' + _esc(customImg) + '" alt="' + _esc(nameStr) + ' avatar"/>';
    }
    if (presetName && PRESET_SVGS[presetName]) {
      return PRESET_SVGS[presetName];
    }
    var letter = (nameStr || "A").charAt(0).toUpperCase();
    return _esc(letter);
  }

  var welcomeHtml = welcome
    ? '<div class="dg-msg bot" id="dg-welcome">' + _esc(welcome) + '</div>'
    : '<p class="dg-empty">Say hello to start the conversation.</p>';

  var root = document.createElement("div");
  root.id = "dg-widget-root";
  root.innerHTML =
    '<button id="dg-bubble" aria-label="Open chat" aria-expanded="false">' +
      '<span id="dg-bubble-content">' +
        (avatarUrl
          ? '<img src="' + _esc(avatarUrl) + '" alt="' + _esc(botName) + '"/>'
          : (avatarPreset && PRESET_SVGS[avatarPreset]
              ? PRESET_SVGS[avatarPreset]
              : '<svg id="dg-icon-open" viewBox="0 0 24 24"><path d="M20 2H4a2 2 0 00-2 2v13a2 2 0 002 2h3l3 3 3-3h5a2 2 0 002-2V4a2 2 0 00-2-2z"/></svg>'
            )
        ) +
      '</span>' +
      '<svg id="dg-icon-close" viewBox="0 0 24 24" style="display:none"><path d="M18 6L6 18M6 6l12 12" stroke="#fff" stroke-width="2.5" stroke-linecap="round" fill="none"/></svg>' +
    '</button>' +
    '<div id="dg-window" role="dialog" aria-label="Chat with ' + _esc(botName) + '">' +
      '<div id="dg-header">' +
        '<div id="dg-avatar">' + renderAvatarHtml(avatarUrl, avatarPreset, botName) + '</div>' +
        '<div><div id="dg-title">' + _esc(botName) + '</div><div id="dg-subtitle"><span class="dg-status-dot"></span>Online &middot; AI-Powered</div></div>' +
        '<button id="dg-close" aria-label="Close chat"><svg viewBox="0 0 20 20"><path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z"/></svg></button>' +
      '</div>' +
      '<div id="dg-messages">' +
        welcomeHtml +
        '<div id="dg-typing"><span class="dg-dot"></span><span class="dg-dot"></span><span class="dg-dot"></span></div>' +
      '</div>' +
      '<div id="dg-quick-questions" style="display:none">' +
        '<p id="dg-qq-label">Quick questions</p>' +
        '<div id="dg-qq-list"></div>' +
      '</div>' +
      '<form id="dg-form" autocomplete="off" novalidate>' +
        '<textarea id="dg-input" rows="1" placeholder="Type a message..." maxlength="2000"></textarea>' +
        '<button type="submit" id="dg-send" aria-label="Send"><svg viewBox="0 0 20 20"><path d="M3.105 2.289a.75.75 0 00-.826.95l1.414 4.925A1.5 1.5 0 005.135 9.25h6.115a.75.75 0 010 1.5H5.135a1.5 1.5 0 00-1.442 1.086l-1.414 4.926a.75.75 0 00.826.95 28.897 28.897 0 0015.293-7.155.75.75 0 000-1.114A28.897 28.897 0 003.105 2.289z" /></svg></button>' +
      '</form>' +
      '<div id="dg-brand">Powered by <a href="https://digidara.com" target="_blank" rel="noopener">Digidara</a></div>' +
    '</div>';

  document.body.appendChild(root);

  /* --- Element refs ---------------------------------------------------- */
  var bubble        = document.getElementById("dg-bubble");
  var bubbleContent  = document.getElementById("dg-bubble-content");
  var win            = document.getElementById("dg-window");
  var closeBtn       = document.getElementById("dg-close");
  var messages       = document.getElementById("dg-messages");
  var typing         = document.getElementById("dg-typing");
  var form           = document.getElementById("dg-form");
  var input          = document.getElementById("dg-input");
  var sendBtn        = document.getElementById("dg-send");
  var headerAvatar   = document.getElementById("dg-avatar");
  var headerTitle    = document.getElementById("dg-title");
  var iconClose      = document.getElementById("dg-icon-close");
  var quickQuestionsEl = document.getElementById("dg-quick-questions");
  var qqListEl       = document.getElementById("dg-qq-list");
  var isOpen         = false;
  var userHasSent    = false;

  /* --- Conversational lead-capture state -------------------------------- */
  var leadPhase           = false;
  var pendingFields        = [];   // filtered leadCaptureFields, mode != "hidden"
  var pendingIndex         = 0;
  var collectedLead        = {};   // { [field.key]: value }
  var pendingOriginalMessage = null; // the visitor's message that triggered lead capture
  var quickQuestionsList   = null;

  function leadFormRequired() {
    if (leadAlreadyDone()) return false;
    return leadCaptureFields.some(function (f) { return f.mode !== "hidden"; });
  }

  function buildPendingFields() {
    return leadCaptureFields.filter(function (f) { return f.mode !== "hidden"; });
  }

  function fieldInputMode(field) {
    // "inputmode" only hints the mobile keyboard layout -- unlike an
    // <input type="number">, it never blocks any character, so it can't
    // swallow the "skip" keyword on optional fields.
    if (field.type === "email") return "email";
    if (field.type === "phone") return "tel";
    return "text";
  }

  function fieldPromptText(field, index, total) {
    var label = field.label.toLowerCase();
    if (total === 1) return "Could you share your " + label + "?";
    if (index === 0) return "First, what's your " + label + "?";
    if (index === total - 1) return "And lastly, what's your " + label + "?";
    return "Thanks! What's your " + label + "?";
  }

  function startLeadCapture() {
    pendingFields = buildPendingFields();
    pendingIndex = 0;
    collectedLead = {};
    if (pendingFields.length === 0) {
      finishLeadCapture();
      return;
    }
    leadPhase = true;
    showQuickQuestions(false);
    askNextField();
  }

  function askNextField() {
    var field = pendingFields[pendingIndex];
    var mode = field.mode;
    var promptText = fieldPromptText(field, pendingIndex, pendingFields.length) +
      (mode === "optional" ? " (optional — you can type \"skip\")" : "");
    setTimeout(function () {
      appendMessage(promptText, "bot");
      input.placeholder = "Enter your " + field.label.toLowerCase() + "...";
      input.setAttribute("inputmode", fieldInputMode(field));
      input.focus();
    }, 260);
  }

  // Mirrors backend/lead_validation.py -- kept in sync rather than shared,
  // since this runs in the browser and that runs server-side. The server
  // re-validates independently; this is the fast, friendly first line so a
  // visitor gets an immediate re-prompt instead of a silently dropped lead.
  //
  // The lookahead requires the domain label right after "@" (up to the
  // first dot) to contain a letter, not just the TLD -- otherwise
  // "987654321@23.com" passes as "valid" despite an all-digit domain no
  // real business would have.
  function isValidEmail(value) {
    return /^[^@\s]+@(?=[^.\s@]*[A-Za-z])[^@\s]+\.[A-Za-z]{2,}$/.test(value);
  }

  function normalizePhone(value) {
    var cleaned = value.replace(/[\s\-().]/g, "");
    return /^\+?\d{7,15}$/.test(cleaned) ? cleaned : null;
  }

  // A person's name should contain at least one letter -- catches a phone
  // number or other digits mistakenly typed into a "name" field.
  function isValidName(value) {
    return /[A-Za-z]/.test(value);
  }

  var QUESTION_WORDS = ["what", "why", "how", "when", "where", "who", "which", "can", "could", "do", "does", "is", "are", "will", "would"];
  // Whether an answer looks like the visitor asking something instead of
  // answering -- e.g. a question sent while the bot is waiting for an
  // address should be re-prompted, not silently stored as the address.
  function looksLikeQuestion(value) {
    var trimmed = value.trim();
    if (/\?$/.test(trimmed)) return true;
    var firstWord = (trimmed.split(" ")[0] || "").toLowerCase().replace(/[?.,!]+$/, "");
    return QUESTION_WORDS.indexOf(firstWord) !== -1;
  }

  function handleLeadAnswer(rawText) {
    var field = pendingFields[pendingIndex];
    var trimmed = rawText.trim();
    var lower = trimmed.toLowerCase();
    var skipped = field.mode === "optional" && (lower === "skip" || lower === "no" || lower === "none" || lower === "n/a");
    appendMessage(rawText, "user");

    function reprompt(message) {
      setTimeout(function () {
        appendMessage(message, "bot");
        input.focus();
      }, 260);
    }

    if (!skipped) {
      if (field.type === "email" && !isValidEmail(trimmed)) {
        reprompt("That doesn't look like a valid email address. Could you try again?");
        return;
      }
      if (field.type === "phone") {
        var normalizedPhone = normalizePhone(trimmed);
        if (normalizedPhone === null) {
          reprompt("That doesn't look like a valid phone number. Could you try again?");
          return;
        }
        collectedLead[field.key] = normalizedPhone;
      } else {
        if (looksLikeQuestion(trimmed)) {
          reprompt("Happy to help with that in just a moment! First, could you share your " + field.label.toLowerCase() + "?");
          return;
        }
        if (field.key === "name" || field.label.toLowerCase().indexOf("name") !== -1) {
          if (!isValidName(trimmed)) {
            reprompt("That doesn't look like a valid " + field.label.toLowerCase() + ". Could you try again?");
            return;
          }
        }
        collectedLead[field.key] = trimmed;
      }
    }
    pendingIndex++;
    if (pendingIndex < pendingFields.length) {
      askNextField();
    } else {
      submitLeadAndFinish();
    }
  }

  function submitLeadAndFinish() {
    setLoading(true);
    var payload = { agent_id: agentId, widget_key: widgetKey, visitor_id: visitorId, answers: collectedLead };

    fetch(apiBase + "/api/leads/capture", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(function (res) { if (!res.ok) throw new Error("lead capture failed"); return res.json(); })
      .then(function () { markLeadDone(); })
      .catch(function () { /* don't block chat on a lead-save failure */ })
      .finally(function () {
        setLoading(false);
        finishLeadCapture();
      });
  }

  function finishLeadCapture() {
    leadPhase = false;
    input.placeholder = "Type a message...";
    input.setAttribute("inputmode", "text");

    if (pendingOriginalMessage) {
      var msg = pendingOriginalMessage;
      pendingOriginalMessage = null;
      setTimeout(function () { performChatRequest(msg); }, 260);
    } else {
      setTimeout(function () {
        appendMessage("Thanks! How can I help you today?", "bot");
        showQuickQuestions(true);
        input.focus();
      }, 260);
    }
  }

  /* --- Quick questions --------------------------------------------------- */
  function renderQuickQuestions(list) {
    quickQuestionsList = (list || []).slice(0, 5);
    qqListEl.innerHTML = "";
    if (!quickQuestionsList.length) { quickQuestionsEl.style.display = "none"; return; }
    for (var i = 0; i < quickQuestionsList.length; i++) {
      (function (question) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "dg-qq-btn";
        btn.innerHTML = "<span>" + _esc(question) + "</span><svg viewBox=\"0 0 20 20\" fill=\"currentColor\"><path fill-rule=\"evenodd\" d=\"M7.21 14.77a.75.75 0 01.02-1.06L11.168 10 7.23 6.29a.75.75 0 111.04-1.08l4.5 4.25a.75.75 0 010 1.08l-4.5 4.25a.75.75 0 01-1.06-.02z\" clip-rule=\"evenodd\"/></svg>";
        btn.addEventListener("click", function () {
          if (leadPhase) return;
          input.value = question;
          form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
        });
        qqListEl.appendChild(btn);
      })(quickQuestionsList[i]);
    }
  }

  function showQuickQuestions(show) {
    if (show && !leadPhase && !userHasSent && quickQuestionsList && quickQuestionsList.length) {
      quickQuestionsEl.style.display = "";
      scrollToBottom();
    } else {
      quickQuestionsEl.style.display = "none";
    }
  }

  renderQuickQuestions(
    quickQuestionsAttr
      ? quickQuestionsAttr.split("|").map(function (s) { return s.trim(); }).filter(Boolean)
      : DEFAULT_QUICK_QUESTIONS
  );

  /* --- Helpers --------------------------------------------------------- */
  function scrollToBottom() { messages.scrollTop = messages.scrollHeight; }

  function removeEmpty() {
    var empty = messages.querySelector(".dg-empty");
    if (empty) empty.remove();
  }

  function appendMessage(text, role) {
    removeEmpty();
    var div = document.createElement("div");
    div.className = "dg-msg " + role;
    if (role === "bot") {
      div.innerHTML = renderBotHtml(text);
    } else {
      div.textContent = text;
    }
    messages.insertBefore(div, typing);
    scrollToBottom();
    return div;
  }

  function setTyping(visible) {
    typing.className = visible ? "visible" : "";
    if (visible) scrollToBottom();
  }

  function setLoading(loading) {
    setTyping(loading);
    sendBtn.disabled = loading;
    input.disabled   = loading;
  }

  /* --- Apply Dynamic Branding ------------------------------------------ */
  function applyBranding(cfg) {
    if (!cfg) return;
    if (cfg.brand_color) {
      color = cfg.brand_color;
      styleEl.textContent = buildCss(color);
    }
    if (cfg.bot_name) {
      botName = cfg.bot_name;
      headerTitle.textContent = botName;
      win.setAttribute("aria-label", "Chat with " + botName);
    }
    var activeCustom = cfg.avatar_url || avatarUrl;
    var activePreset = cfg.avatar_preset || avatarPreset;
    if (cfg.avatar_url !== undefined || cfg.avatar_preset !== undefined) {
      headerAvatar.innerHTML = renderAvatarHtml(activeCustom, activePreset, botName);
      if (bubbleContent) {
        if (activeCustom) {
          bubbleContent.innerHTML = '<img src="' + _esc(activeCustom) + '" alt="' + _esc(botName) + '"/>';
        } else if (activePreset && PRESET_SVGS[activePreset]) {
          bubbleContent.innerHTML = PRESET_SVGS[activePreset];
        }
      }
    }
    if (cfg.welcome_message) {
      welcome = cfg.welcome_message;
      // Always the first message, even when restored history arrived first.
      var welcomeEl = document.getElementById("dg-welcome");
      if (!welcomeEl) {
        removeEmpty();
        welcomeEl = document.createElement("div");
        welcomeEl.className = "dg-msg bot";
        welcomeEl.id = "dg-welcome";
        messages.insertBefore(welcomeEl, messages.firstChild);
      }
      welcomeEl.textContent = welcome;
    }
    // Update lead-capture field configuration from live dashboard settings.
    if (cfg.lead_capture_fields && cfg.lead_capture_fields.length) {
      leadCaptureFields = cfg.lead_capture_fields;
    }
    // Quick questions from the dashboard override the data-attribute/default list.
    if (cfg.quick_questions && cfg.quick_questions.length) {
      renderQuickQuestions(cfg.quick_questions.map(function (q) {
        return typeof q === "string" ? q : q.question;
      }));
    }
  }

  /* Fetch live configuration from backend */
  fetch(apiBase + "/api/widget/" + encodeURIComponent(agentId) + "/config?key=" + encodeURIComponent(widgetKey))
    .then(function (res) {
      // 403 = this website isn't in the chatbot's allowed websites (see the
      // dashboard's Go live step) -- every other call would be refused too,
      // so don't show a chat bubble that can never work.
      if (res.status === 403) {
        root.remove();
        styleEl.remove();
        console.warn("[Digidara Widget] This website is not allowed to use this chatbot. Add it under Allowed websites in the dashboard.");
        return null;
      }
      return res.ok ? res.json() : null;
    })
    .then(function (cfg) { applyBranding(cfg); })
    .catch(function () { /* fallback to data-* values */ });

  /* Redraw a returning visitor's conversation (see SESSION_TTL_MS) */
  fetch(
    apiBase + "/api/chat/history?agent_id=" + encodeURIComponent(agentId) +
    "&widget_key=" + encodeURIComponent(widgetKey) +
    "&visitor_id=" + encodeURIComponent(visitorId)
  )
    .then(function (res) { return res.ok ? res.json() : null; })
    .then(function (data) {
      // If the visitor already sent something before this arrived, their
      // new exchange is on screen -- don't splice older messages around it.
      if (!data || !data.messages || !data.messages.length || userHasSent) return;
      for (var i = 0; i < data.messages.length; i++) {
        appendMessage(data.messages[i].text, data.messages[i].sender === "visitor" ? "user" : "bot");
      }
      userHasSent = true;
      showQuickQuestions(false);
    })
    .catch(function () { /* no history is fine -- start fresh */ });

  /* --- Open / close ---------------------------------------------------- */
  function openWidget() {
    isOpen = true;
    win.classList.add("open");
    bubble.setAttribute("aria-expanded", "true");
    bubbleContent.style.display = "none";
    iconClose.style.display = "";

    // The widget always opens straight into the greeting + quick questions —
    // lead capture only kicks in once the visitor actually engages (see the
    // form submit handler below), never as a gate before they've done anything.
    showQuickQuestions(true);
    setTimeout(function () { input.focus(); }, 220);
    scrollToBottom();
  }

  function closeWidget() {
    isOpen = false;
    win.classList.remove("open");
    bubble.setAttribute("aria-expanded", "false");
    bubbleContent.style.display = "";
    iconClose.style.display = "none";
  }

  bubble.addEventListener("click", function () { isOpen ? closeWidget() : openWidget(); });
  closeBtn.addEventListener("click", closeWidget);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && isOpen) closeWidget(); });

  /* --- Send ------------------------------------------------------------ */
  function performChatRequest(text) {
    setLoading(true);
    fetch(apiBase + "/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        agent_id:   agentId,
        widget_key: widgetKey,
        visitor_id: visitorId,
        message:    text
      })
    })
      .then(function (res) {
        if (!res.ok) {
          return res.json().catch(function () { return {}; }).then(function (body) {
            throw new Error(body.detail || "Something went wrong (HTTP " + res.status + ")");
          });
        }
        return res.json();
      })
      .then(function (data) {
        appendMessage(data.reply || "...", "bot");
        saveSession(visitorId);
      })
      .catch(function (err) {
        var errDiv = document.createElement("div");
        errDiv.className = "dg-msg err";
        errDiv.textContent = "Could not reach the assistant. Please try again.";
        messages.insertBefore(errDiv, typing);
        scrollToBottom();
        console.error("[Digidara Widget]", err.message || err);
      })
      .finally(function () {
        setLoading(false);
        input.focus();
      });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text || sendBtn.disabled) return;
    input.value = "";
    input.style.height = "auto";

    if (leadPhase) {
      handleLeadAnswer(text);
      return;
    }

    userHasSent = true;
    showQuickQuestions(false);
    appendMessage(text, "user");

    // First real interaction of the session: if lead capture is configured
    // and not done yet, gather it now — then automatically answer this
    // original message once it's complete (see finishLeadCapture above).
    if (leadFormRequired()) {
      pendingOriginalMessage = text;
      startLeadCapture();
      return;
    }

    performChatRequest(text);
  });

  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    }
  });

  // Auto-grow the textarea as the visitor types a multi-line message
  // (Shift+Enter), capped by #dg-input's CSS max-height (scrolls beyond that).
  input.addEventListener("input", function () {
    input.style.height = "auto";
    input.style.height = input.scrollHeight + "px";
  });
})();
