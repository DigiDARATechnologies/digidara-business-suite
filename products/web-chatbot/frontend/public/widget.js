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
 *     data-quick-questions="What can you help with?|What are your hours?"
 *     data-width="360"
 *     data-height="520"
 *     async
 *   ></script>
 *
 * All data-* attributes except agent-id and widget-key are optional.
 * The widget also fetches the latest branding set in your dashboard. Starter questions come from the
 * dashboard (your own, or ones generated from your knowledge); none are shown if there are none.
 *
 * The assistant replies as a real AI: the first message goes straight to the chat API (no scripted
 * form). Replies stream in as they are written; if streaming is unavailable the widget falls back to
 * the normal one-shot endpoint.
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
  // activity, at which point the visitor starts a fresh conversation. "New chat"
  // simply issues a new id.
  var STORAGE_KEY      = "dg_visitor_" + agentId;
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
    var id = newVisitorId();
    saveSession(id);
    return id;
  })();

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
      "#dg-header-actions{margin-left:auto;display:flex;align-items:center;gap:2px}",
      ".dg-icon-btn{background:none;border:none;cursor:pointer;padding:5px;line-height:0;border-radius:6px;transition:background .15s}",
      ".dg-icon-btn:hover{background:rgba(255,255,255,.2)}",
      ".dg-icon-btn svg{width:16px;height:16px;fill:#fff}",
      /* Chat messages area */
      "#dg-messages{flex:1;overflow-y:auto;padding:14px 12px;display:flex;flex-direction:column;gap:8px;min-height:0;scroll-behavior:smooth}",
      ".dg-msg{max-width:82%;line-height:1.5;padding:9px 13px;font-size:13.5px;word-break:break-word}",
      ".dg-msg.bot{background:#f1f5f9;color:#1e293b;border-radius:16px 16px 16px 4px;align-self:flex-start}",
      ".dg-msg.bot strong{font-weight:700}",
      ".dg-msg.bot em{font-style:italic}",
      ".dg-msg.bot ul,.dg-msg.bot ol{margin:4px 0;padding-left:20px}",
      ".dg-msg.bot li{margin:2px 0}",
      ".dg-msg.bot a{color:" + themeColor + ";text-decoration:underline;word-break:break-all}",
      ".dg-msg.user{background:" + themeColor + ";color:#fff;border-radius:16px 16px 4px 16px;align-self:flex-end;white-space:pre-wrap}",
      ".dg-msg.err{background:#fef2f2;color:#dc2626;border-radius:12px;align-self:center;font-size:12.5px;padding:8px 12px;text-align:center}",
      ".dg-empty{font-size:13px;color:#94a3b8;text-align:center;margin:auto;padding:20px}",
      "#dg-typing{display:none;align-self:flex-start;align-items:center;gap:4px;background:#f1f5f9;border-radius:16px 16px 16px 4px;padding:10px 14px}",
      "#dg-typing.visible{display:flex}",
      ".dg-dot{width:7px;height:7px;border-radius:50%;background:#94a3b8;animation:dg-bounce 1.2s infinite}",
      ".dg-dot:nth-child(2){animation-delay:.2s}.dg-dot:nth-child(3){animation-delay:.4s}",
      "@keyframes dg-bounce{0%,80%,100%{transform:translateY(0)}40%{transform:translateY(-6px)}}",
      /* Details form shown before the chat (only when the business turned lead capture on) */
      "#dg-gate{display:none;flex:1;flex-direction:column;gap:12px;overflow-y:auto;padding:18px 16px;background:#fff;min-height:0}",
      "#dg-gate h3{margin:0;font-size:16px;font-weight:700;color:#0f172a}",
      ".dg-gate-sub{margin:0;font-size:12.5px;line-height:1.5;color:#64748b}",
      "#dg-gate-form{display:flex;flex-direction:column;gap:11px;margin:0}",
      ".dg-fld label{display:block;font-size:12px;font-weight:600;color:#334155;margin-bottom:4px}",
      ".dg-fld label i{color:#ef4444;font-style:normal;margin-left:2px}",
      ".dg-fld input{width:100%;border:1px solid #e2e8f0;border-radius:10px;padding:9px 11px;font-size:13.5px;outline:none;color:#1e293b;background:#fff;font-family:inherit}",
      ".dg-fld input:focus{border-color:" + themeColor + ";box-shadow:0 0 0 3px rgba(" + colorRgb + ",.12)}",
      ".dg-fld input::placeholder{color:#94a3b8}",
      ".dg-fld.err input{border-color:#ef4444}",
      ".dg-ferr{display:none;margin-top:3px;font-size:11.5px;color:#dc2626}",
      ".dg-fld.err .dg-ferr{display:block}",
      "#dg-gate-err{display:none;font-size:12.5px;color:#b91c1c;background:#fef2f2;border-radius:8px;padding:8px 10px;line-height:1.4}",
      "#dg-gate-submit{border:none;border-radius:10px;padding:11px;background:" + themeColor + ";color:#fff;font-weight:600;font-size:13.5px;cursor:pointer;transition:filter .15s}",
      "#dg-gate-submit:hover{filter:brightness(1.08)}",
      "#dg-gate-submit:disabled{opacity:.6;cursor:not-allowed}",
      "#dg-gate-skip{border:none;background:none;color:#64748b;font-size:12.5px;cursor:pointer;padding:4px;text-decoration:underline}",
      /* A person at the business has joined the chat */
      "#dg-human-note{display:none;flex-shrink:0;padding:6px 14px;font-size:11.5px;color:#475569;background:#f1f5f9;border-top:1px solid #e2e8f0;text-align:center}",
      ".dg-msg.human{border-left:3px solid " + themeColor + "}",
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

  /* Inline markdown on ALREADY-ESCAPED text: [label](http://..), bare http(s) links,
     **bold**, *italic* / _italic_. Only http/https URLs ever become links. */
  function inlineMd(escaped) {
    var holes = [];
    function hold(html) { holes.push(html); return "\u0000" + (holes.length - 1) + "\u0000"; }
    function link(url, label) {
      return hold('<a href="' + url + '" target="_blank" rel="noopener noreferrer nofollow">' + label + "</a>");
    }
    var out = escaped.replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, function (m, label, url) { return link(url, label); });
    out = out.replace(/(^|[\s(])(https?:\/\/[^\s<)]+[^\s<).,;:!?])/g, function (m, pre, url) { return pre + link(url, url); });
    out = out.replace(/\*\*([^*\n]+?)\*\*/g, "<strong>$1</strong>");
    out = out.replace(/(^|[^*\w])\*([^*\s][^*\n]*?)\*(?![*\w])/g, "$1<em>$2</em>");
    out = out.replace(/(^|[^\w_])_([^_\s][^_\n]*?)_(?![\w_])/g, "$1<em>$2</em>");
    return out.replace(/\u0000(\d+)\u0000/g, function (m, i) { return holes[Number(i)]; });
  }

  /** Markdown -> HTML for bot replies: paragraphs, - / * bullets, 1. numbered lists,
   *  **bold**, *italic*, headings (as bold lines) and safe http(s) links. */
  function renderBotHtml(text) {
    var lines = _esc(text).split(/\r?\n/);
    var html = "";
    var list = null; // "ul" | "ol"
    function closeList() { if (list) { html += "</" + list + ">"; list = null; } }
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i];
      var bullet = /^\s*[-*•]\s+(.*)$/.exec(line);
      var numbered = /^\s*\d+[.)]\s+(.*)$/.exec(line);
      if (bullet || numbered) {
        var kind = numbered ? "ol" : "ul";
        if (list !== kind) { closeList(); html += "<" + kind + ">"; list = kind; }
        html += "<li>" + inlineMd((numbered || bullet)[1]) + "</li>";
        continue;
      }
      closeList();
      if (line.trim() === "") continue;
      var heading = /^\s*#{1,6}\s+(.*)$/.exec(line);
      var body = heading ? "<strong>" + inlineMd(heading[1]) + "</strong>" : inlineMd(line);
      html += (html && !/<\/(ul|ol)>$/.test(html) ? "<br/>" : "") + body;
    }
    closeList();
    return html;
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
        '<div id="dg-header-actions">' +
          '<button id="dg-new" class="dg-icon-btn" aria-label="Start a new chat" title="New chat"><svg viewBox="0 0 20 20"><path fill-rule="evenodd" d="M15.312 11.424a5.5 5.5 0 01-9.201 2.466l-.312-.311h2.433a.75.75 0 000-1.5H3.989a.75.75 0 00-.75.75v4.242a.75.75 0 001.5 0v-2.43l.31.31a7 7 0 0011.712-3.138.75.75 0 00-1.449-.39zm1.23-3.723a.75.75 0 00.219-.53V2.929a.75.75 0 00-1.5 0V5.36l-.31-.31A7 7 0 003.239 8.188a.75.75 0 101.448.389A5.5 5.5 0 0113.89 6.11l.311.31h-2.432a.75.75 0 000 1.5h4.243a.75.75 0 00.53-.219z" clip-rule="evenodd"/></svg></button>' +
          '<button id="dg-close" class="dg-icon-btn" aria-label="Close chat"><svg viewBox="0 0 20 20"><path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z"/></svg></button>' +
        '</div>' +
      '</div>' +
      '<div id="dg-messages">' +
        welcomeHtml +
        '<div id="dg-typing"><span class="dg-dot"></span><span class="dg-dot"></span><span class="dg-dot"></span></div>' +
      '</div>' +
      '<div id="dg-gate" role="region" aria-label="Your details"></div>' +
      '<div id="dg-quick-questions" style="display:none">' +
        '<p id="dg-qq-label">Quick questions</p>' +
        '<div id="dg-qq-list"></div>' +
      '</div>' +
      '<div id="dg-human-note">A team member is chatting with you.</div>' +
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
  var newChatBtn     = document.getElementById("dg-new");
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
  var gate           = document.getElementById("dg-gate");
  var humanNote      = document.getElementById("dg-human-note");
  var isOpen         = false;
  var userHasSent    = false;
  var quickQuestionsList = null;
  var activeRequest  = null; // AbortController of the in-flight reply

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
          input.value = question;
          form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
        });
        qqListEl.appendChild(btn);
      })(quickQuestionsList[i]);
    }
    if (isOpen) showQuickQuestions(true);
  }

  function showQuickQuestions(show) {
    if (show && !userHasSent && quickQuestionsList && quickQuestionsList.length) {
      quickQuestionsEl.style.display = "";
      scrollToBottom();
    } else {
      quickQuestionsEl.style.display = "none";
    }
  }

  // Starter questions: only the owner's data-quick-questions attribute here; the dashboard
  // (owner-written or generated from the knowledge) is applied after /config loads.
  renderQuickQuestions(
    quickQuestionsAttr
      ? quickQuestionsAttr.split("|").map(function (s) { return s.trim(); }).filter(Boolean)
      : []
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

  function showError(text) {
    var errDiv = document.createElement("div");
    errDiv.className = "dg-msg err";
    errDiv.textContent = text || "Could not reach the assistant. Please try again.";
    messages.insertBefore(errDiv, typing);
    scrollToBottom();
  }

  function setTyping(visible) {
    typing.className = visible ? "visible" : "";
    if (visible) scrollToBottom();
  }

  // Set from the dashboard's Pause switch (see applyBranding): no input while the agent is paused.
  var pausedFlag = false;

  function setLoading(loading) {
    setTyping(loading);
    sendBtn.disabled = loading || pausedFlag;
    input.disabled   = loading || pausedFlag;
  }

  /* --- Details form before the chat -------------------------------------- */
  // Lead capture is opt-in: with no fields saved in the dashboard there is no form and nothing is
  // collected. With required fields the visitor fills the form first; the server refuses chat
  // messages until it was submitted, so this is not just cosmetic.
  var LEAD_KEY = "dg_lead_" + agentId;
  var leadCfg = { enabled: false, required: false, fields: [], region: "IN" };
  var gated = false;
  var lastCfg = null;

  function leadDone() { try { return localStorage.getItem(LEAD_KEY) === visitorId; } catch (e) { return false; } }
  function markLeadDone() { try { localStorage.setItem(LEAD_KEY, visitorId); } catch (e) { /* ignore */ } }

  function setGated(on) {
    gated = on;
    gate.style.display = on ? "flex" : "none";
    messages.style.display = on ? "none" : "";
    form.style.display = on ? "none" : "";
    if (on) quickQuestionsEl.style.display = "none"; else showQuickQuestions(isOpen);
  }

  var unicodeOk = (function () { try { return new RegExp("\\p{L}", "u").test("a"); } catch (e) { return false; } })();

  // Same rules as the server (lead_validation.py); the server stays the judge.
  function checkField(type, raw) {
    var v = String(raw || "").trim();
    if (type === "email") {
      return /^[^@\s]+@(?=[^.\s@]*[A-Za-z])[^@\s]+\.[A-Za-z]{2,}$/.test(v) && v.indexOf("..") < 0 && v.length <= 254
        ? "" : "Enter a valid email, like name@example.com";
    }
    if (type === "number") {
      return /^\d+(\.\d+)?$/.test(v.replace(/[, ]/g, "")) ? "" : "Numbers only, no letters or symbols";
    }
    if (type === "phone") {
      var d = v.replace(/[\s\-().]/g, "");
      if (!/^\+?\d{6,15}$/.test(d)) return "Enter a valid phone number (digits only)";
      if (leadCfg.region === "IN") {
        var n = d.replace(/^\+91/, "").replace(/^0+/, "");
        if (d.charAt(0) === "+" && d.indexOf("+91") !== 0) return "Only Indian mobile numbers are accepted";
        if (n.length === 12 && n.indexOf("91") === 0) n = n.slice(2);
        if (!/^[6-9]\d{9}$/.test(n) || /^(\d)\1{9}$/.test(n)) return "Enter a 10-digit Indian mobile number (starting 6-9)";
      } else if (leadCfg.region === "ANY" && d.charAt(0) !== "+") {
        return "Include your country code, like +44";
      }
      return "";
    }
    // text: letters only, no digits
    if (!v || v.length > 200 || /\d/.test(v)) return "Letters only, no numbers";
    if (unicodeOk) {
      return /^[\p{L}\p{M} .,'’`\-&()\/]+$/u.test(v) && /\p{L}/u.test(v) ? "" : "Letters only, no numbers or symbols";
    }
    return /^[^\d<>@#$%^*_=+{}\[\]|\\~]+$/.test(v) ? "" : "Letters only, no numbers or symbols";
  }

  function renderGate() {
    var fields = leadCfg.fields;
    var html = '<h3>Before we start</h3><p class="dg-gate-sub">' +
      (leadCfg.required ? "Please share a few details so we can help you better." : "Share your details so we can follow up. This is optional.") +
      '</p><form id="dg-gate-form" novalidate>';
    for (var i = 0; i < fields.length; i++) {
      var f = fields[i];
      var type = f.type || "text";
      var inputType = type === "email" ? "email" : type === "phone" ? "tel" : "text";
      var mode = type === "number" ? ' inputmode="decimal"' : type === "phone" ? ' inputmode="tel" autocomplete="tel"' : type === "email" ? ' autocomplete="email"' : /name/i.test(f.label || "") ? ' autocomplete="name"' : "";
      var hint = type === "email" ? "name@example.com" : type === "phone" ? (leadCfg.region === "IN" ? "98765 43210" : "+44 7911 123456") : type === "number" ? "0" : "";
      html += '<div class="dg-fld" data-key="' + _esc(f.key) + '" data-type="' + _esc(type) + '" data-mode="' + _esc(f.mode || "required") + '">' +
        '<label for="dg-f-' + _esc(f.key) + '">' + _esc(f.label || f.key) + (f.mode === "required" ? "<i>*</i>" : "") + "</label>" +
        '<input id="dg-f-' + _esc(f.key) + '" name="' + _esc(f.key) + '" type="' + inputType + '"' + mode + ' placeholder="' + _esc(hint) + '" maxlength="200">' +
        '<div class="dg-ferr"></div></div>';
    }
    html += '<div id="dg-gate-err"></div><button type="submit" id="dg-gate-submit">Start chat</button>' +
      (leadCfg.required ? "" : '<button type="button" id="dg-gate-skip">Skip</button>') + "</form>";
    gate.innerHTML = html;

    var gform = document.getElementById("dg-gate-form");
    var gerr = document.getElementById("dg-gate-err");
    var gbtn = document.getElementById("dg-gate-submit");
    var skip = document.getElementById("dg-gate-skip");
    var rows = gform.querySelectorAll(".dg-fld");

    function showRowError(row, msg) {
      row.className = "dg-fld" + (msg ? " err" : "");
      row.querySelector(".dg-ferr").textContent = msg || "";
    }
    // Check a field when the visitor leaves it, so mistakes show up straight away.
    for (var r = 0; r < rows.length; r++) {
      (function (row) {
        row.querySelector("input").addEventListener("blur", function () {
          var val = row.querySelector("input").value.trim();
          if (!val && row.getAttribute("data-mode") !== "required") { showRowError(row, ""); return; }
          showRowError(row, val ? checkField(row.getAttribute("data-type"), val) : "This field is required");
        });
      })(rows[r]);
    }
    if (skip) skip.addEventListener("click", function () { markLeadDone(); setGated(false); setTimeout(function () { input.focus(); }, 50); });

    gform.addEventListener("submit", function (e) {
      e.preventDefault();
      gerr.style.display = "none";
      var answers = {};
      var firstBad = null;
      for (var j = 0; j < rows.length; j++) {
        var row = rows[j];
        var val = row.querySelector("input").value.trim();
        var required = row.getAttribute("data-mode") === "required";
        var msg = "";
        if (!val) { if (required) msg = "This field is required"; }
        else { msg = checkField(row.getAttribute("data-type"), val); }
        showRowError(row, msg);
        if (msg && !firstBad) firstBad = row;
        if (val && !msg) answers[row.getAttribute("data-key")] = val;
      }
      if (firstBad) { firstBad.querySelector("input").focus(); return; }
      if (!Object.keys(answers).length) { markLeadDone(); setGated(false); return; }

      gbtn.disabled = true;
      gbtn.textContent = "Please wait...";
      fetch(apiBase + "/api/leads/capture", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agent_id: agentId, widget_key: widgetKey, visitor_id: visitorId, answers: answers })
      })
        .then(function (res) {
          if (res.ok) { markLeadDone(); setGated(false); setTimeout(function () { input.focus(); }, 50); return null; }
          if (res.status === 400) { setGated(false); return null; } // the business turned lead capture off meanwhile
          return res.json().catch(function () { return {}; }).then(function (body) {
            gerr.textContent = typeof body.detail === "string" ? body.detail : "We could not save your details. Please try again.";
            gerr.style.display = "block";
          });
        })
        .catch(function () {
          gerr.textContent = "Could not reach the server. Please check your connection and try again.";
          gerr.style.display = "block";
        })
        .then(function () { gbtn.disabled = false; gbtn.textContent = "Start chat"; });
    });
  }

  function applyLeadGate(cfg) {
    if (!cfg) return;
    lastCfg = cfg;
    leadCfg = {
      enabled: !!cfg.lead_capture_enabled,
      required: !!cfg.lead_capture_required,
      fields: cfg.lead_capture_fields || [],
      region: cfg.phone_region || "IN"
    };
    if (leadCfg.enabled && leadCfg.fields.length && !pausedFlag && !leadDone() && !userHasSent) {
      renderGate();
      setGated(true);
    } else if (gated) {
      setGated(false);
    }
  }

  /* --- Replies typed by a person at the business (live) ------------------ */
  // The business can answer from its dashboard. The AI's own replies arrive in the response to the visitor's
  // message; a person's reply has no request to ride on, so while the window is open we ask every few seconds.
  var seenHuman = {};
  var lastHumanAt = "";
  var enc = encodeURIComponent;

  function noteHuman(id, createdAt) {
    seenHuman[id] = 1;
    if (createdAt && createdAt > lastHumanAt) lastHumanAt = createdAt;
  }

  function pollHuman() {
    if (!isOpen || gated || document.hidden) return;
    var forVisitor = visitorId;
    fetch(
      apiBase + "/api/chat/poll?agent_id=" + enc(agentId) + "&widget_key=" + enc(widgetKey) +
      "&visitor_id=" + enc(forVisitor) + (lastHumanAt ? "&since=" + enc(lastHumanAt) : "")
    )
      .then(function (res) { return res.ok ? res.json() : null; })
      .then(function (data) {
        if (!data || forVisitor !== visitorId) return; // the visitor started a new chat meanwhile
        humanNote.style.display = data.human_mode ? "block" : "none";
        if (data.human_mode && pausedFlag) {
          // The business paused its assistant, but a person has joined this chat: the visitor can answer them.
          pausedFlag = false;
          var away = document.getElementById("dg-paused");
          if (away) away.remove();
          input.disabled = false;
          sendBtn.disabled = false;
          input.placeholder = "Type a message...";
        }
        var added = false;
        (data.messages || []).forEach(function (m) {
          if (seenHuman[m.id]) return;
          noteHuman(m.id, m.created_at);
          var el = appendMessage(m.text, "bot");
          el.className += " human";
          added = true;
        });
        if (added) { userHasSent = true; showQuickQuestions(false); }
      })
      .catch(function () { /* try again on the next tick */ });
  }
  setInterval(pollHuman, 5000);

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
    // Paused by the owner: show their away message and take no input.
    pausedFlag = !!cfg.paused;
    if (pausedFlag) {
      var pausedEl = document.getElementById("dg-paused");
      if (!pausedEl) {
        removeEmpty();
        pausedEl = document.createElement("div");
        pausedEl.className = "dg-msg bot";
        pausedEl.id = "dg-paused";
        messages.appendChild(pausedEl);
      }
      pausedEl.textContent = cfg.paused_message || "";
      input.disabled = true;
      sendBtn.disabled = true;
      input.placeholder = "Chat is currently unavailable";
    }
    applyLeadGate(cfg);
    // Starter questions from the dashboard (owner-written, or generated from the knowledge).
    if (!pausedFlag && cfg.quick_questions && cfg.quick_questions.length) {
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
  function loadHistory(forVisitorId) {
    fetch(
      apiBase + "/api/chat/history?agent_id=" + encodeURIComponent(agentId) +
      "&widget_key=" + encodeURIComponent(widgetKey) +
      "&visitor_id=" + encodeURIComponent(forVisitorId)
    )
      .then(function (res) { return res.ok ? res.json() : null; })
      .then(function (data) {
        // If the visitor already sent something before this arrived, their
        // new exchange is on screen -- don't splice older messages around it.
        if (forVisitorId !== visitorId || !data || !data.messages || !data.messages.length || userHasSent) return;
        for (var i = 0; i < data.messages.length; i++) {
          var hm = data.messages[i];
          var hel = appendMessage(hm.text, hm.sender === "visitor" ? "user" : "bot");
          if (hm.human) { hel.className += " human"; noteHuman(hm.id, hm.created_at); }
        }
        userHasSent = true;
        showQuickQuestions(false);
      })
      .catch(function () { /* no history is fine -- start fresh */ });
  }
  loadHistory(visitorId);

  /* --- Open / close ---------------------------------------------------- */
  function openWidget() {
    isOpen = true;
    win.classList.add("open");
    bubble.setAttribute("aria-expanded", "true");
    bubbleContent.style.display = "none";
    iconClose.style.display = "";
    showQuickQuestions(true);
    pollHuman();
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

  /* --- New chat ---------------------------------------------------------- */
  function startNewChat() {
    if (activeRequest) { try { activeRequest.abort(); } catch (e) { /* ignore */ } activeRequest = null; }
    visitorId = newVisitorId();
    saveSession(visitorId);
    userHasSent = false;
    seenHuman = {};
    lastHumanAt = "";
    humanNote.style.display = "none";
    var nodes = messages.querySelectorAll(".dg-msg, .dg-empty");
    for (var i = 0; i < nodes.length; i++) nodes[i].remove();
    if (welcome) {
      var w = document.createElement("div");
      w.className = "dg-msg bot";
      w.id = "dg-welcome";
      w.textContent = welcome;
      messages.insertBefore(w, typing);
    } else {
      var empty = document.createElement("p");
      empty.className = "dg-empty";
      empty.textContent = "Say hello to start the conversation.";
      messages.insertBefore(empty, typing);
    }
    setLoading(false);
    showQuickQuestions(true);
    if (lastCfg) applyLeadGate(lastCfg);
    if (!gated) input.focus();
  }
  newChatBtn.addEventListener("click", startNewChat);

  /* --- Send ------------------------------------------------------------ */
  function requestBody(text) {
    return JSON.stringify({ agent_id: agentId, widget_key: widgetKey, visitor_id: visitorId, message: text });
  }

  function errorFrom(res) {
    return res.json().catch(function () { return {}; }).then(function (body) {
      var err = new Error(body.detail || "Something went wrong (HTTP " + res.status + ")");
      err.status = res.status;
      err.leadRequired = body.detail === "lead_required";
      err.userMessage = typeof body.detail === "string" && res.status !== 404 && res.status !== 500 && !err.leadRequired ? body.detail : null;
      throw err;
    });
  }

  /** One-shot reply (also the fallback when streaming is unavailable). */
  function plainReply(text, controller) {
    return fetch(apiBase + "/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: requestBody(text),
      signal: controller.signal
    })
      .then(function (res) { return res.ok ? res.json() : errorFrom(res); })
      .then(function (data) {
        setTyping(false);
        if (data.reply) appendMessage(data.reply, "bot");
        saveSession(visitorId);
      });
  }

  /** Streamed reply over Server-Sent Events: text appears as it is written. */
  function streamReply(text, controller) {
    if (!window.ReadableStream || !window.TextDecoder) {
      var unsupported = new Error("streaming unsupported");
      unsupported.fallback = true;
      return Promise.reject(unsupported);
    }
    return fetch(apiBase + "/api/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "text/event-stream" },
      body: requestBody(text),
      signal: controller.signal
    }).then(function (res) {
      if (!res.ok || !res.body) {
        // Stream route missing/blocked (old backend, proxy): use the normal endpoint instead.
        if (!res.ok && res.status >= 400 && res.status < 500 && res.status !== 404 && res.status !== 405) return errorFrom(res);
        var e = new Error("stream unavailable");
        e.fallback = true;
        throw e;
      }
      var reader = res.body.getReader();
      var decoder = new TextDecoder("utf-8");
      var buffer = "";
      var raw = "";
      var botEl = null;
      var finished = false;

      function paint() {
        if (!botEl) {
          setTyping(false);
          botEl = appendMessage("", "bot");
        }
        botEl.innerHTML = renderBotHtml(raw);
        scrollToBottom();
      }

      function handle(evt) {
        if (evt.type === "delta") {
          raw += evt.text || "";
          paint();
        } else if (evt.type === "reset") {
          raw = "";
          if (botEl) { botEl.remove(); botEl = null; setTyping(true); }
        } else if (evt.type === "done") {
          finished = true;
          raw = evt.reply || raw;
          if (raw) paint();
          saveSession(visitorId);
        } else if (evt.type === "error") {
          finished = true;
          var err = new Error(evt.detail || "The assistant had a problem replying.");
          err.userMessage = evt.detail || null;
          throw err;
        }
      }

      function pump() {
        return reader.read().then(function (chunk) {
          if (chunk.done) {
            if (!finished && !raw) {
              var broke = new Error("stream ended early");
              broke.fallback = true;
              throw broke;
            }
            return;
          }
          buffer += decoder.decode(chunk.value, { stream: true });
          var parts = buffer.split("\n\n");
          buffer = parts.pop();
          for (var i = 0; i < parts.length; i++) {
            var line = parts[i].replace(/^data: ?/, "");
            if (!line) continue;
            var evt;
            try { evt = JSON.parse(line); } catch (parseError) { continue; }
            handle(evt);
          }
          return pump();
        });
      }
      return pump();
    });
  }

  function performChatRequest(text) {
    setLoading(true);
    var controller = typeof AbortController === "function" ? new AbortController() : { signal: undefined, abort: function () {} };
    activeRequest = controller;
    var staleChat = function () { return activeRequest !== controller; };

    streamReply(text, controller)
      .catch(function (err) {
        if (err && err.fallback && !staleChat()) return plainReply(text, controller);
        throw err;
      })
      .catch(function (err) {
        if (staleChat() || (err && err.name === "AbortError")) return; // the visitor started a new chat
        setTyping(false);
        if (err && err.leadRequired) {
          // The business needs the visitor's details first: give the message back and show the form.
          var sent = messages.querySelectorAll(".dg-msg.user");
          if (sent.length) { input.value = sent[sent.length - 1].textContent; sent[sent.length - 1].remove(); }
          userHasSent = false;
          try { localStorage.removeItem(LEAD_KEY); } catch (e2) { /* ignore */ }
          if (lastCfg) {
            applyLeadGate(lastCfg);
          } else {
            // The settings had not arrived yet: fetch them, then show the form.
            fetch(apiBase + "/api/widget/" + encodeURIComponent(agentId) + "/config?key=" + encodeURIComponent(widgetKey))
              .then(function (r) { return r.ok ? r.json() : null; })
              .then(function (cfg) { applyBranding(cfg); })
              .catch(function () { /* the next send will try again */ });
          }
          return;
        }
        console.error("[Digidara Widget]", err && err.message ? err.message : err);
        showError(err && err.userMessage ? err.userMessage : "Could not reach the assistant. Please try again.");
      })
      .then(function () {
        if (staleChat()) return;
        activeRequest = null;
        setLoading(false);
        input.focus();
      });
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text || sendBtn.disabled || pausedFlag) return;
    input.value = "";
    input.style.height = "auto";

    userHasSent = true;
    showQuickQuestions(false);
    appendMessage(text, "user");
    // The message goes straight to the AI -- no scripted form. The assistant itself asks for
    // contact details when it is natural to, and the business receives them as a lead.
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
