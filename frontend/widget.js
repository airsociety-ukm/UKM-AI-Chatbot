(function () {
  "use strict";

  // Prevent duplicate initializations if the script is included multiple times
  if (window.__INSTITUTIONAL_CHATBOT_INITIALIZED__) return;
  window.__INSTITUTIONAL_CHATBOT_INITIALIZED__ = true;

  // =========================================================================
  // 1. SCRIPT DISCOVERY & DYNAMIC ATTRIBUTE RESOLUTION
  //    Reads `data-api-url` and other configuration options dynamically.
  //    ZERO hardcoded localhost URLs.
  // =========================================================================
  function findCurrentScript() {
    if (document.currentScript) return document.currentScript;
    const scripts = Array.from(document.getElementsByTagName("script"));
    for (let i = scripts.length - 1; i >= 0; i--) {
      const s = scripts[i];
      const src = s.src || "";
      if (
        src.includes("chatbot-widget") ||
        src.includes("widget.js") ||
        s.hasAttribute("data-api-url") ||
        s.hasAttribute("data-bot-name")
      ) {
        return s;
      }
    }
    return scripts[scripts.length - 1] || null;
  }

  const currentScript = findCurrentScript();

  function resolveConfig(hostEl) {
    const getAttr = (name) => {
      if (hostEl) {
        const val = hostEl.getAttribute("data-" + name) || hostEl.getAttribute(name);
        if (val && val.trim()) return val.trim();
      }
      if (currentScript) {
        const val = currentScript.getAttribute("data-" + name) || currentScript.getAttribute(name);
        if (val && val.trim()) return val.trim();
      }
      if (window.UKM_CHATBOT_CONFIG && window.UKM_CHATBOT_CONFIG[name]) {
        return String(window.UKM_CHATBOT_CONFIG[name]).trim();
      }
      return null;
    };

    // Dynamic API URL Resolution (Priority Order):
    // 1. Host element data-api-url / api-url
    // 2. Script tag data-api-url / api-url
    // 3. window.UKM_CHATBOT_CONFIG.apiUrl or window.CHATBOT_API_URL
    // 4. Auto-detect origin from the script's own src URL
    // 5. Fallback to host window.location.origin
    let resolvedUrl = (function () {
      if (hostEl) {
        const v = hostEl.getAttribute("data-api-url") || hostEl.getAttribute("api-url");
        if (v && v.trim()) return v.trim();
      }
      if (currentScript) {
        const v = currentScript.getAttribute("data-api-url") || currentScript.getAttribute("api-url");
        if (v && v.trim()) return v.trim();
      }
      if (window.UKM_CHATBOT_CONFIG && window.UKM_CHATBOT_CONFIG.apiUrl) {
        return String(window.UKM_CHATBOT_CONFIG.apiUrl).trim();
      }
      if (window.CHATBOT_API_URL) {
        return String(window.CHATBOT_API_URL).trim();
      }
      if (currentScript && currentScript.src) {
        try {
          const parsed = new URL(currentScript.src, window.location.href);
          if (parsed.origin && parsed.origin !== "null") {
            return parsed.origin;
          }
        } catch (_e) { /* fall through */ }
      }
      return window.location.origin;
    })();

    // Sanitize trailing slashes
    resolvedUrl = resolvedUrl.replace(/\/+$/, "");

    // Normalization for /api/widget route prefix
    const widgetApiUrl = resolvedUrl.endsWith("/api/widget")
      ? resolvedUrl
      : resolvedUrl + "/api/widget";

    const siteKey = getAttr("site-key") || (window.UKM_CHATBOT_CONFIG && window.UKM_CHATBOT_CONFIG.siteKey) || "ukm_live_widget_key_2026";
    const rawColor = getAttr("primary-color") || "#0f223d";
    const safePrimaryColor = /^#[0-9a-fA-F]{3,8}$/.test(rawColor) ? rawColor : "#0f223d";

    return {
      apiUrl: widgetApiUrl,
      widgetApiUrl: widgetApiUrl,
      siteKey: siteKey,
      botName: getAttr("bot-name") || "UKM Assistant",
      universityName: getAttr("university-name") || "University of Kamalia",
      primaryColor: safePrimaryColor,
      position: getAttr("position") === "bottom-left" ? "bottom-left" : "bottom-right",
      placeholder: getAttr("placeholder") || "Ask a question...",
      greeting: getAttr("greeting") || "Hello! I am your official University AI Assistant. Ask me anything about tuition, admissions, deadlines, dorms, or campus policies."
    };
  }

  // =========================================================================
  // 2. VECTOR ICONS & EMBEDDED ASSETS (ZERO EXTERNAL HTTP ASSET DEPENDENCIES)
  // =========================================================================
  const icons = {
    chat: `<svg viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H5.17L4 17.17V4h16v12z"/></svg>`,
    close: `<svg viewBox="0 0 24 24"><path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/></svg>`,
    minimize: `<svg viewBox="0 0 24 24"><path d="M19 13H5v-2h14v2z"/></svg>`,
    refresh: `<svg viewBox="0 0 24 24"><path d="M17.65 6.35A7.958 7.958 0 0012 4c-4.42 0-7.99 3.58-7.99 8s3.57 8 7.99 8c3.73 0 6.84-2.55 7.73-6h-2.08A5.99 5.99 0 0112 18c-3.31 0-6-2.69-6-6s2.69-6 6-6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35z"/></svg>`,
    send: `<svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>`,
    arrowRight: `<svg viewBox="0 0 24 24"><path d="M8.59 16.59L13.17 12 8.59 7.41 10 6l6 6-6 6-1.41-1.41z"/></svg>`,
    warning: `<svg viewBox="0 0 24 24"><path d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/></svg>`,
    wifiOff: `<svg viewBox="0 0 24 24"><path d="M23.64 7c-.45-.34-4.93-4-11.64-4-1.5 0-2.8.2-3.97.51l2.54 2.54c.46-.03.94-.05 1.43-.05 5.5 0 9.36 2.91 9.71 3.18L23.64 7zM3.41 1.86L2 3.27l2.08 2.08C2.5 6.07 1.05 7.15.36 7.68L12 22l3.47-4.34 4.8 4.8 1.41-1.41L3.41 1.86zM12 18.5L5.75 10.7c.69-.53 2.65-1.89 6.25-1.9.44 0 .86.03 1.27.08l2.36 2.36c-1.04.53-2.34 1.26-3.63 2.26v5z"/></svg>`
  };

  const fallbackShieldDataUri = "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23d4af37'%3E%3Cpath d='M12 2L4 5v6.09c0 5.05 3.41 9.76 8 10.91 4.59-1.15 8-5.86 8-10.91V5l-8-3zm0 2.18l6 2.25v4.66c0 4.14-2.73 8.01-6 9.09-3.27-1.08-6-4.95-6-9.09V6.43l6-2.25zM11 7v5h2V7h-2zm0 6v2h2v-2h-2z'/%3E%3C/svg%3E";

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function getLogoHtml(baseUrl, uniName, width, height) {
    const rootOrigin = (baseUrl || "").replace(/\/api\/widget$/, "");
    const logoUrl = rootOrigin + "/static/logo.png?v=ukm_center_v7";
    return `<img class="ukm-logo-img" src="${escapeHtml(logoUrl)}" alt="${escapeHtml(uniName)} Crest" width="${width}" height="${height}">`;
  }

  // =========================================================================
  // 3. SOUND FEEDBACK (WEB AUDIO API - REUSED SINGLETON CONTEXT)
  // =========================================================================
  let sharedAudioCtx = null;
  function playAudioFeedback() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!sharedAudioCtx) sharedAudioCtx = new AudioCtx();
      if (sharedAudioCtx.state === "suspended") sharedAudioCtx.resume();
      const osc = sharedAudioCtx.createOscillator();
      const gain = sharedAudioCtx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(587.33, sharedAudioCtx.currentTime); // D5
      osc.frequency.exponentialRampToValueAtTime(880, sharedAudioCtx.currentTime + 0.12); // A5
      gain.gain.setValueAtTime(0.04, sharedAudioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, sharedAudioCtx.currentTime + 0.18);
      osc.connect(gain);
      gain.connect(sharedAudioCtx.destination);
      osc.start();
      osc.stop(sharedAudioCtx.currentTime + 0.19);
    } catch (_e) { /* audio policy safe */ }
  }

  // =========================================================================
  // 4. MARKDOWN PARSER (SAFE HTML SANITIZATION)
  // =========================================================================
  function renderMarkdown(text) {
    if (!text) return "";
    // 1. Strictly escape raw HTML (&, <, >, ", ') BEFORE applying any markdown formatting
    let html = escapeHtml(text);

    // 2. Markdown Links: restrict strictly to http://, https://, and mailto: protocols
    html = html.replace(/\[([^\]]+)\]\(((?:https?:\/\/|mailto:)[^\s\)]+)\)/gi, (match, title, url) => {
      const cleanUrl = url.trim();
      if (/^(?:https?:\/\/|mailto:)/i.test(cleanUrl)) {
        return `<a href="${cleanUrl}" target="_blank" rel="noopener noreferrer">${title} ↗</a>`;
      }
      return match;
    });

    // 3. Auto-link naked URLs (http:// or https:// only)
    html = html.replace(/(^|[^"'])(https?:\/\/[^\s<]+)/gi, '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2 ↗</a>');

    // 4. Bold **text**
    html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");

    // 5. Italic *text*
    html = html.replace(/\*(.*?)\*/g, "<em>$1</em>");

    // 6. Inline Code `code`
    html = html.replace(/`([^`]+)`/g, '<code class="msg-inline-code">$1</code>');

    // Lists & Paragraphs
    const lines = html.split("\n");
    let inList = false;
    let listTag = "ul";
    const formatted = [];

    for (let i = 0; i < lines.length; i++) {
      const trimmed = lines[i].trim();
      if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
        if (!inList) {
          formatted.push("<ul>");
          inList = true;
          listTag = "ul";
        }
        formatted.push(`<li>${trimmed.substring(2)}</li>`);
      } else if (/^\d+\.\s+/.test(trimmed)) {
        if (!inList) {
          formatted.push("<ol>");
          inList = true;
          listTag = "ol";
        }
        formatted.push(`<li>${trimmed.replace(/^\d+\.\s+/, "")}</li>`);
      } else {
        if (inList) {
          formatted.push(`</${listTag}>`);
          inList = false;
        }
        if (trimmed) {
          formatted.push(`<p>${trimmed}</p>`);
        }
      }
    }
    if (inList) formatted.push(`</${listTag}>`);

    return formatted.join("");
  }

  // Format Current Local Time
  function getCurrentTime() {
    try {
      return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch (_e) {
      return "";
    }
  }

  // =========================================================================
  // 5. CSS STYLES FOR THE SHADOW DOM ROOT
  //    Completely sealed from the host page. Host page styles cannot bleed in,
  //    and our styles cannot break or shift the host page layout.
  // =========================================================================
  function getWidgetStyles(config) {
    const isLeft = config.position === "bottom-left";
    return `
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

      :host {
        all: initial !important;
        display: block !important;
        position: fixed !important;
        top: 0 !important;
        left: 0 !important;
        width: 0 !important;
        height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        border: none !important;
        background: transparent !important;
        overflow: visible !important;
        pointer-events: none !important;
        z-index: 2147483647 !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif !important;
        font-size: 14px !important;
        line-height: 1.5 !important;
        letter-spacing: normal !important;
        text-align: left !important;
        direction: ltr !important;
        color: #0f172a !important;
        -webkit-font-smoothing: antialiased !important;
        -moz-osx-font-smoothing: grayscale !important;
        text-rendering: optimizeLegibility !important;

        --primary: ${config.primaryColor || "#0f223d"};
        --primary-hover: #172e4f;
        --primary-light: #f1f5f9;
        --primary-soft: #f8fafc;
        --gold: #b8902d;
        --gold-metallic: #d4af37;
        --gold-soft: #fcfaf4;
        --gold-border: rgba(184, 144, 45, 0.35);
        --gold-glow: rgba(212, 175, 55, 0.28);
        --bg-cream: #f8fafc;
        --surface: #ffffff;
        --text-dark: #0f172a;
        --text-muted: #475569;
        --text-light: #64748b;
        --border: #e2e8f0;
        --border-subtle: #edf2f7;
        --shadow-sm: 0 2px 8px rgba(15, 34, 61, 0.06);
        --shadow-lg: 0 20px 48px -10px rgba(15, 34, 61, 0.26), 0 4px 16px rgba(0,0,0,0.06);
        --radius-lg: 20px;
        --radius-md: 14px;
        --radius-sm: 10px;
      }

      *, *::before, *::after {
        box-sizing: border-box !important;
        margin: 0;
        padding: 0;
        font-family: inherit;
        -webkit-tap-highlight-color: transparent;
      }

      /* Floating Bubble Launcher */
      .chat-launcher {
        position: fixed !important;
        ${isLeft ? "left: 24px !important;" : "right: 24px !important;"}
        bottom: max(24px, env(safe-area-inset-bottom, 24px)) !important;
        width: 60px !important;
        height: 60px !important;
        border-radius: 50% !important;
        background: linear-gradient(135deg, #0f223d 0%, #172e4f 100%) !important;
        color: #ffffff !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        box-shadow: 0 8px 26px rgba(15, 34, 61, 0.35) !important;
        transition: transform 0.22s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.22s ease !important;
        z-index: 2147483647 !important;
        border: 2px solid #d4af37 !important;
        padding: 0 !important;
        pointer-events: auto !important;
        user-select: none !important;
        touch-action: manipulation !important;
      }

      .chat-launcher:hover {
        transform: translateY(-2px) scale(1.05) !important;
        box-shadow: 0 12px 34px rgba(15, 34, 61, 0.42) !important;
      }

      .chat-launcher:active {
        transform: scale(0.96) !important;
      }

      .launcher-icon {
        width: 40px;
        height: 40px;
        display: flex;
        align-items: center;
        justify-content: center;
        pointer-events: none;
        line-height: 0;
      }

      .launcher-icon img {
        width: 38px;
        height: 38px;
        max-width: 38px;
        max-height: 38px;
        object-fit: contain;
        display: block;
        margin: auto;
        border: none !important;
        background: transparent !important;
        filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.4));
      }

      .launcher-close-icon {
        width: 24px;
        height: 24px;
        fill: currentColor;
        display: none;
        align-items: center;
        justify-content: center;
      }

      .launcher-close-icon svg {
        width: 22px;
        height: 22px;
        fill: currentColor;
        display: block;
      }

      .chat-launcher.is-open .launcher-icon {
        display: none !important;
      }

      .chat-launcher.is-open .launcher-close-icon {
        display: flex !important;
      }

      .launcher-badge {
        position: absolute;
        top: 0px;
        right: 0px;
        width: 14px;
        height: 14px;
        background-color: #ef4444;
        border: 2px solid #ffffff;
        border-radius: 50%;
        pointer-events: none;
        box-shadow: 0 0 6px rgba(239, 68, 68, 0.6);
      }

      /* Chat Window Container */
      .chat-window {
        position: fixed !important;
        ${isLeft ? "left: 24px !important;" : "right: 24px !important;"}
        bottom: 96px !important;
        width: min(410px, calc(100vw - 32px)) !important;
        max-width: calc(100vw - 32px) !important;
        height: min(610px, calc(100vh - 116px)) !important;
        height: min(610px, calc(100dvh - 116px)) !important;
        max-height: calc(100dvh - 116px) !important;
        background-color: var(--bg-cream) !important;
        border-radius: var(--radius-lg) !important;
        box-shadow: var(--shadow-lg) !important;
        border: 1px solid var(--border) !important;
        display: flex !important;
        flex-direction: column !important;
        overflow: hidden !important;
        overscroll-behavior: contain !important;
        opacity: 0 !important;
        pointer-events: none !important;
        transform: translateY(18px) scale(0.96) !important;
        transform-origin: ${isLeft ? "bottom left" : "bottom right"} !important;
        will-change: transform, opacity !important;
        transition: opacity 0.16s cubic-bezier(0.16, 1, 0.3, 1), transform 0.16s cubic-bezier(0.16, 1, 0.3, 1) !important;
        z-index: 2147483647 !important;
      }

      .chat-window.is-open {
        opacity: 1 !important;
        pointer-events: auto !important;
        transform: translateY(0) scale(1) !important;
      }

      /* Header */
      .chat-header {
        background: linear-gradient(135deg, #0d1f36 0%, #162c4d 100%) !important;
        color: #ffffff !important;
        padding: 14px 18px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: space-between !important;
        border-bottom: 2px solid var(--gold-metallic) !important;
        flex-shrink: 0 !important;
      }

      .header-identity {
        display: flex;
        align-items: center;
        gap: 11px;
        min-width: 0;
        flex: 1;
        overflow: hidden;
      }

      .crest-avatar {
        width: 38px;
        height: 38px;
        flex-shrink: 0;
        display: flex;
        align-items: center;
        justify-content: center;
        filter: drop-shadow(0 2px 5px rgba(0, 0, 0, 0.35));
        line-height: 0;
      }

      .crest-avatar img {
        width: 100%;
        height: 100%;
        object-fit: contain;
        display: block;
      }

      .header-title-box {
        min-width: 0;
        flex: 1;
        overflow: hidden;
      }

      .header-title-box h3 {
        font-size: 15.5px !important;
        font-weight: 700 !important;
        letter-spacing: -0.2px !important;
        color: #ffffff !important;
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
      }

      .header-subtitle {
        font-size: 11px !important;
        color: rgba(255, 255, 255, 0.88) !important;
        display: flex !important;
        align-items: center !important;
        gap: 6px !important;
        margin-top: 2px !important;
        white-space: nowrap !important;
        overflow: hidden !important;
      }

      #headerStatusText {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }

      .online-dot {
        width: 7px;
        height: 7px;
        background-color: #10b981;
        border-radius: 50%;
        display: inline-block;
        box-shadow: 0 0 6px #10b981;
        transition: background-color 0.25s ease, box-shadow 0.25s ease;
        flex-shrink: 0;
      }

      .online-dot.offline {
        background-color: #f59e0b !important;
        box-shadow: 0 0 6px rgba(245, 158, 11, 0.6) !important;
      }

      .header-actions {
        display: flex;
        align-items: center;
        gap: 6px;
        flex-shrink: 0;
      }

      .header-btn {
        background: rgba(255, 255, 255, 0.12) !important;
        border: 1px solid rgba(255, 255, 255, 0.15) !important;
        color: #ffffff !important;
        min-width: 32px !important;
        height: 32px !important;
        border-radius: 8px !important;
        cursor: pointer !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        touch-action: manipulation !important;
        transition: background-color 0.15s ease, transform 0.15s ease !important;
      }

      .header-btn.rate-btn {
        width: auto !important;
        padding: 0 9px !important;
        font-size: 11px !important;
        font-weight: 600 !important;
        white-space: nowrap !important;
      }

      .header-btn:hover {
        background: rgba(255, 255, 255, 0.25) !important;
        transform: scale(1.04) !important;
      }

      .header-btn svg {
        width: 15px;
        height: 15px;
        fill: currentColor;
      }

      /* Clean Institutional System Notice / Offline Banner */
      .system-notice {
        display: none;
        background-color: #fffbeb;
        color: #92400e;
        border-bottom: 1px solid #fde68a;
        padding: 9px 14px;
        font-size: 11.5px;
        line-height: 1.4;
        align-items: center;
        gap: 8px;
        animation: msgFadeIn 0.2s ease-out;
      }

      .system-notice.show {
        display: flex;
      }

      .system-notice.offline {
        background-color: #fef2f2;
        color: #991b1b;
        border-bottom-color: #fecaca;
      }

      .system-notice svg {
        width: 15px;
        height: 15px;
        fill: currentColor;
        flex-shrink: 0;
      }

      /* Message Thread Area */
      .chat-messages {
        flex: 1;
        min-height: 0;
        padding: 16px 14px;
        overflow-y: auto;
        overflow-x: hidden;
        overscroll-behavior: contain;
        scroll-behavior: smooth;
        display: flex;
        flex-direction: column;
        gap: 13px;
        background-color: var(--bg-cream);
        -webkit-overflow-scrolling: touch;
      }

      /* Message Rows */
      .msg-row {
        display: flex;
        gap: 9px;
        max-width: 90%;
        animation: msgFadeIn 0.2s ease-out forwards;
      }

      @keyframes msgFadeIn {
        from { opacity: 0; transform: translateY(5px); }
        to { opacity: 1; transform: translateY(0); }
      }

      .msg-row.bot {
        align-self: flex-start;
      }

      .msg-row.user {
        align-self: flex-end;
        flex-direction: row-reverse;
      }

      .msg-avatar {
        width: 28px;
        height: 28px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        margin-top: 2px;
        overflow: hidden;
        background: #ffffff;
        border: 1px solid var(--border);
        line-height: 0;
      }

      .msg-avatar img {
        width: 22px;
        height: 22px;
        object-fit: contain;
        display: block;
      }

      .msg-avatar svg {
        width: 18px;
        height: 18px;
        fill: var(--primary);
      }

      .msg-content {
        display: flex;
        flex-direction: column;
        gap: 3px;
        min-width: 0;
        max-width: 100%;
      }

      /* Bubbles */
      .msg-bubble {
        padding: 11px 14px;
        font-size: 13px;
        line-height: 1.5;
        word-break: break-word;
        overflow-wrap: anywhere;
        border-radius: var(--radius-md);
      }

      .msg-row.bot .msg-bubble {
        background-color: var(--surface);
        color: var(--text-dark);
        border: 1px solid var(--border);
        border-top-left-radius: 3px;
        box-shadow: var(--shadow-sm);
      }

      .msg-row.user .msg-bubble {
        background: linear-gradient(135deg, var(--primary) 0%, #1a355b 100%);
        color: #ffffff;
        border-top-right-radius: 3px;
        box-shadow: 0 3px 12px rgba(15, 34, 61, 0.18);
      }

      .msg-time {
        font-size: 10px;
        color: var(--text-light);
        margin-top: 2px;
        padding: 0 2px;
      }

      .msg-row.user .msg-time {
        text-align: right;
      }

      .msg-bubble p {
        margin-bottom: 7px;
      }
      .msg-bubble p:last-child {
        margin-bottom: 0;
      }
      .msg-bubble strong {
        font-weight: 600;
        color: inherit;
      }
      .msg-bubble ul, .msg-bubble ol {
        margin: 6px 0 6px 18px;
      }
      .msg-bubble li {
        margin-bottom: 3px;
      }
      .msg-bubble a {
        color: #b8902d;
        font-weight: 600;
        text-decoration: underline;
      }
      .msg-row.user .msg-bubble a {
        color: #93c5fd;
      }
      .msg-inline-code {
        background: rgba(15, 34, 61, 0.06);
        padding: 2px 5px;
        border-radius: 4px;
        font-family: monospace;
        font-size: 11.5px;
      }

      /* Institutional Offline / Fallback Card */
      .offline-fallback-badge {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        background: #fef2f2;
        color: #991b1b;
        border: 1px solid #fecaca;
        font-size: 11px;
        font-weight: 600;
        padding: 3px 8px;
        border-radius: 6px;
        margin-bottom: 8px;
      }

      .offline-fallback-badge svg {
        width: 13px;
        height: 13px;
        fill: currentColor;
      }

      /* Department Routing Fallback Card */
      .department-card {
        margin-top: 10px;
        padding: 11px 13px;
        border-radius: var(--radius-sm);
        background-color: var(--primary-soft);
        border: 1px solid #cbd5e1;
        font-size: 12px;
      }

      .dept-title {
        font-weight: 700;
        color: var(--primary);
        margin-bottom: 5px;
        display: flex;
        align-items: center;
        gap: 5px;
      }

      .dept-detail {
        color: var(--text-muted);
        margin-bottom: 3px;
        display: flex;
        align-items: baseline;
        gap: 5px;
      }

      .dept-links {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        margin-top: 8px;
      }

      .dept-link-btn {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 4px 9px;
        border-radius: 6px;
        background-color: var(--surface);
        color: var(--primary);
        text-decoration: none;
        font-size: 11px;
        font-weight: 600;
        border: 1px solid #cbd5e1;
        transition: all 0.15s ease;
      }

      .dept-link-btn:hover {
        background-color: var(--primary);
        color: #ffffff;
        border-color: var(--primary);
      }

      /* Source Citation Accordion */
      .source-box {
        margin-top: 8px;
        font-size: 11px;
        border-top: 1px dashed var(--border);
        padding-top: 6px;
      }

      .source-toggle {
        background: none;
        border: none;
        color: var(--gold);
        cursor: pointer;
        font-size: 11px;
        font-weight: 600;
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 0;
      }

      .source-toggle:hover {
        text-decoration: underline;
      }

      .source-list {
        display: none;
        margin-top: 5px;
        padding-left: 9px;
        border-left: 2px solid var(--gold-metallic);
        color: var(--text-muted);
      }

      .source-list.open {
        display: block;
      }

      .source-item {
        margin-bottom: 3px;
      }

      /* Quick Suggestion Chips */
      .suggestions-container {
        margin-top: 8px;
        display: flex;
        flex-direction: column;
        gap: 6px;
      }

      .suggestion-chip {
        background-color: var(--surface);
        border: 1px solid var(--border);
        color: var(--text-dark);
        padding: 7px 11px;
        border-radius: var(--radius-sm);
        font-size: 12px;
        cursor: pointer;
        text-align: left;
        transition: all 0.15s ease;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
      }

      .suggestion-chip:hover {
        border-color: var(--primary);
        background-color: var(--primary-soft);
        color: var(--primary);
        transform: translateX(2px);
      }

      .suggestion-chip svg {
        width: 13px;
        height: 13px;
        fill: var(--text-light);
        flex-shrink: 0;
      }

      /* Inline Retry Button on error */
      .retry-query-btn {
        margin-top: 8px;
        display: inline-flex;
        align-items: center;
        gap: 5px;
        background: #f1f5f9;
        border: 1px solid #cbd5e1;
        padding: 4px 10px;
        border-radius: 6px;
        font-size: 11.5px;
        font-weight: 600;
        color: var(--primary);
        cursor: pointer;
        transition: all 0.15s ease;
      }

      .retry-query-btn:hover {
        background: var(--primary);
        color: #ffffff;
        border-color: var(--primary);
      }

      /* Typing Indicator */
      .typing-indicator {
        display: none;
        align-self: flex-start;
        align-items: center;
        gap: 8px;
        background: var(--surface);
        padding: 8px 12px;
        border-radius: var(--radius-md);
        border-top-left-radius: 3px;
        border: 1px solid var(--border);
        box-shadow: var(--shadow-sm);
        font-size: 11.5px;
        color: var(--text-muted);
        margin-left: 37px;
      }

      .typing-indicator.show {
        display: flex;
        animation: msgFadeIn 0.2s ease-out;
      }

      .typing-dots {
        display: flex;
        gap: 4px;
      }

      .typing-dots span {
        width: 5px;
        height: 5px;
        background-color: var(--gold-metallic);
        border-radius: 50%;
        animation: pulseDot 1.2s infinite ease-in-out both;
      }

      .typing-dots span:nth-child(1) { animation-delay: -0.32s; }
      .typing-dots span:nth-child(2) { animation-delay: -0.16s; }

      @keyframes pulseDot {
        0%, 80%, 100% { transform: scale(0); opacity: 0.35; }
        40% { transform: scale(1); opacity: 1; }
      }

      /* Footer / Input Box */
      .chat-footer {
        background-color: var(--surface);
        border-top: 1px solid var(--border);
        padding: 10px 12px 12px;
        flex-shrink: 0;
      }

      .input-wrapper {
        display: flex;
        align-items: flex-end;
        gap: 7px;
        background-color: var(--bg-cream);
        border: 1.5px solid var(--border);
        border-radius: var(--radius-md);
        padding: 6px 8px 6px 12px;
        transition: border-color 0.18s ease, box-shadow 0.18s ease;
      }

      .input-wrapper:focus-within {
        border-color: var(--gold-metallic);
        box-shadow: 0 0 0 3px var(--gold-glow);
        background-color: #ffffff;
      }

      .chat-input {
        flex: 1;
        border: none;
        background: transparent;
        outline: none;
        font-size: 13px;
        color: var(--text-dark);
        resize: none;
        max-height: 85px;
        line-height: 1.4;
        padding: 3px 0;
      }

      .chat-input::placeholder {
        color: var(--text-light);
      }

      .send-btn {
        width: 32px;
        height: 32px;
        border-radius: 7px;
        background-color: var(--primary);
        border: none;
        color: #ffffff;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        transition: all 0.15s ease;
        flex-shrink: 0;
      }

      .send-btn:hover:not(:disabled) {
        background-color: var(--primary-hover);
        transform: scale(1.05);
      }

      .send-btn:disabled {
        background-color: #cbd5e1;
        cursor: not-allowed;
        opacity: 0.6;
      }

      .send-btn svg {
        width: 15px;
        height: 15px;
        fill: currentColor;
      }

      .footer-disclaimer {
        font-size: 9.5px;
        color: var(--text-light);
        text-align: center;
        margin-top: 5px;
        letter-spacing: 0.1px;
      }

      /* Resolution & CSAT Survey Card */
      .survey-card {
        background-color: var(--surface);
        border: 1.5px solid var(--border);
        border-radius: var(--radius-md);
        padding: 12px;
        margin: 6px 0;
        box-shadow: var(--shadow-sm);
        animation: msgFadeIn 0.2s ease-out;
      }
      .survey-title {
        font-size: 12.5px;
        font-weight: 600;
        color: var(--text-dark);
        margin-bottom: 7px;
      }
      .survey-pills {
        display: flex;
        gap: 7px;
        margin-bottom: 9px;
      }
      .survey-pill-btn {
        flex: 1;
        padding: 6px 8px;
        border-radius: 7px;
        font-size: 11.5px;
        font-weight: 600;
        cursor: pointer;
        border: 1px solid var(--border);
        background-color: var(--bg-cream);
        color: var(--text-dark);
        transition: all 0.15s ease;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 4px;
      }
      .survey-pill-btn:hover {
        border-color: var(--primary);
      }
      .survey-pill-btn.active.yes {
        background-color: #dcfce7;
        border-color: #86efac;
        color: #166534;
      }
      .survey-pill-btn.active.no {
        background-color: #fee2e2;
        border-color: #fca5a5;
        color: #991b1b;
      }
      .star-row {
        display: flex;
        gap: 3px;
        margin-bottom: 9px;
        align-items: center;
      }
      .star-item {
        font-size: 19px;
        color: #cbd5e1;
        cursor: pointer;
        transition: color 0.15s ease;
        user-select: none;
      }
      .star-item.selected, .star-item:hover {
        color: #f59e0b;
      }
      .survey-input {
        width: 100%;
        border: 1px solid var(--border);
        border-radius: 6px;
        padding: 6px 9px;
        font-size: 11.5px;
        background: var(--bg-cream);
        color: var(--text-dark);
        outline: none;
        margin-bottom: 8px;
      }
      .survey-input:focus {
        border-color: var(--primary);
      }
      .survey-submit-btn {
        width: 100%;
        background-color: var(--primary);
        color: #ffffff;
        border: none;
        padding: 7px;
        border-radius: 6px;
        font-size: 11.5px;
        font-weight: 600;
        cursor: pointer;
        transition: background 0.15s ease;
      }
      .survey-submit-btn:hover {
        background-color: var(--primary-hover);
      }
      .rate-prompt-btn {
        background: none;
        border: none;
        color: var(--gold);
        font-size: 11px;
        font-weight: 500;
        cursor: pointer;
        margin-top: 6px;
        padding: 0;
        display: inline-flex;
        align-items: center;
        gap: 3px;
      }
      .rate-prompt-btn:hover {
        text-decoration: underline;
      }

      /* Tablet & Small Laptop Responsiveness */
      @media (max-width: 1024px) and (min-width: 641px) {
        .chat-window {
          ${isLeft ? "left: 18px !important;" : "right: 18px !important;"}
          bottom: 88px !important;
          width: min(400px, calc(100vw - 36px)) !important;
          height: min(580px, calc(100dvh - 108px)) !important;
          max-height: calc(100dvh - 108px) !important;
        }
        .chat-launcher {
          ${isLeft ? "left: 18px !important;" : "right: 18px !important;"}
          bottom: max(18px, env(safe-area-inset-bottom, 18px)) !important;
          width: 56px !important;
          height: 56px !important;
        }
      }

      /* Short Desktop / Mobile Landscape Height Handling */
      @media (max-height: 560px) and (min-width: 641px) {
        .chat-window {
          bottom: 14px !important;
          height: calc(100dvh - 28px) !important;
          max-height: calc(100dvh - 28px) !important;
        }
        .chat-header {
          padding: 10px 14px !important;
        }
        .chat-footer {
          padding: 8px 10px !important;
        }
        .footer-disclaimer {
          display: none !important;
        }
      }

      /* Full Mobile Responsiveness (Phones & Small Portrait Tablets) */
      @media (max-width: 640px) {
        .chat-window {
          right: 0 !important;
          left: 0 !important;
          bottom: 0 !important;
          top: 0 !important;
          width: 100vw !important;
          max-width: 100vw !important;
          height: 100vh !important;
          height: 100dvh !important;
          max-height: 100dvh !important;
          border-radius: 0 !important;
          border: none !important;
          box-shadow: none !important;
          transform: translateY(16px) !important;
        }
        .chat-window.is-open {
          transform: translateY(0) !important;
        }
        .chat-launcher {
          ${isLeft ? "left: 16px !important;" : "right: 16px !important;"}
          bottom: max(16px, env(safe-area-inset-bottom, 16px)) !important;
          width: 56px !important;
          height: 56px !important;
        }
        .chat-launcher.is-open {
          display: none !important;
        }
        .chat-header {
          padding: max(12px, env(safe-area-inset-top, 12px)) 14px 12px 14px !important;
          gap: 8px !important;
        }
        .header-btn {
          min-width: 36px !important;
          height: 36px !important;
        }
        .header-btn.rate-btn {
          padding: 0 10px !important;
          font-size: 12px !important;
        }
        .chat-messages {
          padding: 14px 12px !important;
          gap: 11px !important;
        }
        .msg-row {
          max-width: 94% !important;
        }
        .msg-bubble {
          font-size: 14px !important;
          padding: 11px 13px !important;
        }
        .suggestion-chip {
          padding: 10px 12px !important;
          font-size: 13px !important;
          min-height: 40px !important;
          touch-action: manipulation !important;
        }
        .survey-pill-btn {
          padding: 9px 10px !important;
          font-size: 12.5px !important;
          min-height: 38px !important;
        }
        .star-item {
          font-size: 24px !important;
          padding: 2px !important;
        }
        /* 16px input font prevents iOS Safari auto-zoom on focus */
        .chat-input,
        .survey-input {
          font-size: 16px !important;
        }
        .send-btn {
          width: 38px !important;
          height: 38px !important;
          border-radius: 9px !important;
          touch-action: manipulation !important;
        }
        .chat-footer {
          padding: 10px 12px max(12px, env(safe-area-inset-bottom, 12px)) 12px !important;
        }
      }

      /* Extra-Small Phones (<= 360px width) */
      @media (max-width: 360px) {
        .crest-avatar {
          width: 32px !important;
          height: 32px !important;
        }
        .header-title-box h3 {
          font-size: 14px !important;
        }
        .header-btn.rate-btn .rate-label {
          display: none !important;
        }
        .msg-avatar {
          display: none !important;
        }
        .typing-indicator {
          margin-left: 0 !important;
        }
      }
    `;
  }

  // =========================================================================
  // 6. MAIN COMPONENT INITIALIZER (MOUNTED INSIDE SHADOW ROOT)
  // =========================================================================
  function mountChatbotInsideShadow(hostEl, shadowRoot) {
    const config = resolveConfig(hostEl);

    // Apply zero-layout-footprint host styles
    hostEl.style.setProperty("all", "initial", "important");
    hostEl.style.setProperty("display", "block", "important");
    hostEl.style.setProperty("position", "fixed", "important");
    hostEl.style.setProperty("top", "0", "important");
    hostEl.style.setProperty("left", "0", "important");
    hostEl.style.setProperty("width", "0", "important");
    hostEl.style.setProperty("height", "0", "important");
    hostEl.style.setProperty("margin", "0", "important");
    hostEl.style.setProperty("padding", "0", "important");
    hostEl.style.setProperty("border", "none", "important");
    hostEl.style.setProperty("background", "transparent", "important");
    hostEl.style.setProperty("overflow", "visible", "important");
    hostEl.style.setProperty("pointer-events", "none", "important");
    hostEl.style.setProperty("z-index", "2147483647", "important");

    // Inject Scoped Stylesheet
    const styleEl = document.createElement("style");
    styleEl.textContent = getWidgetStyles(config);
    shadowRoot.appendChild(styleEl);

    const safeBotName = escapeHtml(config.botName);
    const safeUniName = escapeHtml(config.universityName);
    const safePlaceholder = escapeHtml(config.placeholder || "Ask a question...");

    // Build DOM inside Shadow Root
    const container = document.createElement("div");
    container.innerHTML = `
      <!-- Launcher Button -->
      <div class="chat-launcher" id="launcherBtn" role="button" tabindex="0" aria-label="Open ${safeBotName}" title="Chat with ${safeBotName}">
        <span class="launcher-badge" id="launcherBadge"></span>
        <span class="launcher-icon">${getLogoHtml(config.apiUrl, config.universityName, 38, 38)}</span>
        <span class="launcher-close-icon">${icons.close}</span>
      </div>

      <!-- Chat Window Container -->
      <div class="chat-window" id="chatWindow" role="dialog" aria-label="${safeBotName}">
        <!-- Header -->
        <div class="chat-header">
          <div class="header-identity">
            <div class="crest-avatar">
              ${getLogoHtml(config.apiUrl, config.universityName, 34, 34)}
            </div>
            <div class="header-title-box">
              <h3>${safeBotName}</h3>
              <div class="header-subtitle">
                <span class="online-dot" id="headerStatusDot"></span>
                <span id="headerStatusText">${safeUniName} AI Guide</span>
              </div>
            </div>
          </div>
          <div class="header-actions">
            <button type="button" class="header-btn rate-btn" id="rateChatBtn" title="Rate conversation resolution" aria-label="Rate conversation">
              ★<span class="rate-label">&nbsp;Rate</span>
            </button>
            <button type="button" class="header-btn" id="refreshBtn" title="Reset Conversation" aria-label="Reset conversation">
              ${icons.refresh}
            </button>
            <button type="button" class="header-btn" id="minimizeBtn" title="Close / Minimize" aria-label="Close chat">
              ${icons.close}
            </button>
          </div>
        </div>

        <!-- System Notice (Polite Offline / Connectivity Banner) -->
        <div class="system-notice" id="systemNotice">
          <span class="notice-icon">${icons.warning}</span>
          <span id="systemNoticeText">Assistant is currently offline</span>
        </div>

        <!-- Messages Thread Area -->
        <div class="chat-messages" id="messagesThread" role="log" aria-live="polite"></div>

        <!-- Typing Indicator -->
        <div class="typing-indicator" id="typingIndicator">
          <span>${safeBotName} is searching records</span>
          <div class="typing-dots">
            <span></span><span></span><span></span>
          </div>
        </div>

        <!-- Footer / Input Form -->
        <div class="chat-footer">
          <form id="chatForm">
            <div class="input-wrapper">
              <textarea
                class="chat-input"
                id="chatInput"
                rows="1"
                placeholder="${safePlaceholder}"
                aria-label="Ask a question"
              ></textarea>
              <button type="submit" class="send-btn" id="sendBtn" disabled title="Send question">
                ${icons.send}
              </button>
            </div>
          </form>
          <div class="footer-disclaimer">
            Official University Assistant • 24/7 AI Grounded
          </div>
        </div>
      </div>
    `;

    shadowRoot.appendChild(container);

    // CSP-safe delegated logo fallback (no inline onerror attributes)
    shadowRoot.addEventListener("error", (e) => {
      const img = e.target;
      if (img && img.tagName === "IMG" && img.classList.contains("ukm-logo-img") && !img.dataset.fallbackApplied) {
        img.dataset.fallbackApplied = "1";
        img.src = fallbackShieldDataUri;
      }
    }, true);

    // Cached Elements inside Shadow Root
    const launcherBtn = shadowRoot.getElementById("launcherBtn");
    const launcherBadge = shadowRoot.getElementById("launcherBadge");
    const chatWindow = shadowRoot.getElementById("chatWindow");
    const minimizeBtn = shadowRoot.getElementById("minimizeBtn");
    const refreshBtn = shadowRoot.getElementById("refreshBtn");
    const rateChatBtn = shadowRoot.getElementById("rateChatBtn");
    const messagesThread = shadowRoot.getElementById("messagesThread");
    const typingIndicator = shadowRoot.getElementById("typingIndicator");
    const chatForm = shadowRoot.getElementById("chatForm");
    const chatInput = shadowRoot.getElementById("chatInput");
    const sendBtn = shadowRoot.getElementById("sendBtn");
    const systemNotice = shadowRoot.getElementById("systemNotice");
    const systemNoticeText = shadowRoot.getElementById("systemNoticeText");
    const headerStatusDot = shadowRoot.getElementById("headerStatusDot");
    const headerStatusText = shadowRoot.getElementById("headerStatusText");

    // Component State
    let isOpen = false;
    let isSubmitting = false;
    let conversationHistory = [];
    let isBackendReachable = true;
    let connectivityTimer = null;

    const defaultSuggestions = [
      "What is the tuition fee for BS Computer Science?",
      "What is the minimum attendance requirement for final exams?",
      "When is the fee payment deadline and how to pay?",
      "How do I apply for admissions at UKM?"
    ];

    // =========================================================================
    // 7. ONLINE / OFFLINE STATUS & CONNECTIVITY MANAGEMENT
    // =========================================================================
    function updateOnlineUI(isOnline, customMessage) {
      isBackendReachable = isOnline;
      if (headerStatusDot) {
        if (isOnline) {
          headerStatusDot.classList.remove("offline");
          headerStatusDot.title = "Assistant online";
        } else {
          headerStatusDot.classList.add("offline");
          headerStatusDot.title = "Assistant is currently offline";
        }
      }

      if (headerStatusText) {
        headerStatusText.textContent = isOnline
          ? `${config.universityName} AI Guide`
          : "Assistant is currently offline";
      }

      if (isOnline) {
        systemNotice.classList.remove("show", "offline");
      } else {
        systemNoticeText.textContent = customMessage || "Assistant is currently offline. Reconnecting in background...";
        systemNotice.classList.add("show", "offline");
      }
    }

    let lastHealthCheckTime = 0;
    let lastHealthCheckResult = true;

    /** Silently checks if API endpoint is reachable with 60-second cache */
    async function checkBackendConnectivity(force = false) {
      if (!navigator.onLine) {
        updateOnlineUI(false, "You are currently offline. Check your internet connection.");
        return false;
      }
      const now = Date.now();
      if (!force && (now - lastHealthCheckTime < 60000)) {
        return lastHealthCheckResult;
      }
      try {
        const ctrl = new AbortController();
        const tid = setTimeout(() => ctrl.abort(), 8000);
        const res = await fetch(config.widgetApiUrl + "/health", {
          method: "GET",
          signal: ctrl.signal,
          cache: "no-store",
          headers: {
            "Accept": "application/json",
            "X-Site-Key": config.siteKey
          }
        });
        clearTimeout(tid);
        const ok = res.ok;
        lastHealthCheckTime = Date.now();
        lastHealthCheckResult = ok;
        updateOnlineUI(ok, ok ? null : "Assistant is currently offline. Campus server unreachable.");
        return ok;
      } catch (_e) {
        lastHealthCheckTime = Date.now();
        lastHealthCheckResult = false;
        updateOnlineUI(false, "Assistant is currently offline. Campus server unreachable.");
        return false;
      }
    }

    function startConnectivityMonitor() {
      if (connectivityTimer) return;
      connectivityTimer = setInterval(() => {
        if (isOpen) checkBackendConnectivity(true);
      }, 60000);
    }

    function stopConnectivityMonitor() {
      if (connectivityTimer) {
        clearInterval(connectivityTimer);
        connectivityTimer = null;
      }
    }

    window.addEventListener("online", () => checkBackendConnectivity());
    window.addEventListener("offline", () => {
      updateOnlineUI(false, "You are currently offline. Please check your connection.");
    });

    // =========================================================================
    // 8. SESSION STORAGE PERSISTENCE
    // =========================================================================
    const STORAGE_KEY = `__ukm_chat_history_${config.botName.toLowerCase().replace(/[^a-z0-9]/g, "_")}`;
    const SESSION_ID_KEY = "__ukm_chat_session_id";

    function getSessionId() {
      try {
        let sid = sessionStorage.getItem(SESSION_ID_KEY);
        if (!sid) {
          sid = `sess_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`;
          sessionStorage.setItem(SESSION_ID_KEY, sid);
        }
        return sid;
      } catch (_e) {
        return `sess_${Date.now()}`;
      }
    }

    function saveSessionHistory() {
      try {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(conversationHistory.slice(-10)));
      } catch (_e) { /* quota safe */ }
    }

    function loadSessionHistory() {
      try {
        const raw = sessionStorage.getItem(STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed) && parsed.length > 0) return parsed;
        }
      } catch (_e) { /* parse safe */ }
      return null;
    }

    // =========================================================================
    // 9. MESSAGE RENDERING & INTERACTIVE COMPONENTS
    // =========================================================================
    function scrollToBottom() {
      setTimeout(() => {
        messagesThread.scrollTop = messagesThread.scrollHeight;
      }, 20);
    }

    function appendUserMessage(text) {
      const row = document.createElement("div");
      row.className = "msg-row user";
      row.innerHTML = `
        <div class="msg-content">
          <div class="msg-bubble">${renderMarkdown(text)}</div>
          <div class="msg-time">${getCurrentTime()}</div>
        </div>
      `;
      messagesThread.appendChild(row);
      scrollToBottom();
    }

    function appendBotMessage(data) {
      const row = document.createElement("div");
      row.className = "msg-row bot";

      // Department routing card
      let deptCardHtml = "";
      if (data.routed_department) {
        const dept = data.routed_department;
        let linksHtml = "";
        if (dept.email) {
          linksHtml += `<a href="mailto:${escapeHtml(dept.email)}" class="dept-link-btn">✉️ Email Office</a>`;
        }
        if (dept.phone) {
          const safePhoneHref = escapeHtml(String(dept.phone).replace(/[^0-9+]/g, ""));
          linksHtml += `<a href="tel:${safePhoneHref}" class="dept-link-btn">📞 Call</a>`;
        }

        deptCardHtml = `
          <div class="department-card">
            <div class="dept-title">🏛️ ${escapeHtml(dept.name)}</div>
            <div class="dept-detail"><strong>Location:</strong> ${escapeHtml(dept.location)}</div>
            ${dept.hours ? `<div class="dept-detail"><strong>Hours:</strong> ${escapeHtml(dept.hours)}</div>` : ""}
            <div class="dept-links">${linksHtml}</div>
          </div>
        `;
      }

      // Offline fallback badge
      let offlineBadgeHtml = "";
      if (data.is_fallback && data.is_offline) {
        offlineBadgeHtml = `
          <div class="offline-fallback-badge">
            ${icons.wifiOff} Assistant is currently offline
          </div>
        `;
      }

      // Source citations accordion
      let sourcesHtml = "";
      if (data.sources && data.sources.length > 0) {
        const sourceItems = data.sources
          .map(s => `<div class="source-item">• <strong>${escapeHtml(s.document)}</strong> (Relevance: ${Math.round(s.similarity * 100)}%)</div>`)
          .join("");

        sourcesHtml = `
          <div class="source-box">
            <button type="button" class="source-toggle">
              📄 Verified Sources (${data.sources.length}) ▾
            </button>
            <div class="source-list">${sourceItems}</div>
          </div>
        `;
      }

      // Retry question button
      let retryHtml = "";
      if (data.retry_query) {
        retryHtml = `<div><button type="button" class="retry-query-btn" data-retry="${encodeURIComponent(data.retry_query)}">↺ Retry Question</button></div>`;
      }

      row.innerHTML = `
        <div class="msg-avatar">
          ${getLogoHtml(config.apiUrl, config.universityName, 22, 22)}
        </div>
        <div class="msg-content">
          <div class="msg-bubble">
            ${offlineBadgeHtml}
            ${renderMarkdown(data.answer)}
            ${deptCardHtml}
            ${sourcesHtml}
            ${retryHtml}
            <div>
              <button type="button" class="rate-prompt-btn">★ Rate if resolved</button>
            </div>
          </div>
          <div class="msg-time">${getCurrentTime()}</div>
        </div>
      `;

      // Rate button event
      const ratePrompt = row.querySelector(".rate-prompt-btn");
      if (ratePrompt) {
        ratePrompt.addEventListener("click", () => {
          appendResolutionSurvey();
          ratePrompt.style.display = "none";
        });
      }

      // Sources accordion event
      const sourceToggle = row.querySelector(".source-toggle");
      if (sourceToggle) {
        sourceToggle.addEventListener("click", function () {
          const list = row.querySelector(".source-list");
          list.classList.toggle("open");
          sourceToggle.textContent = list.classList.contains("open")
            ? `📄 Verified Sources (${data.sources.length}) ▴`
            : `📄 Verified Sources (${data.sources.length}) ▾`;
        });
      }

      // Retry button event
      const retryBtn = row.querySelector(".retry-query-btn");
      if (retryBtn) {
        retryBtn.addEventListener("click", () => {
          const q = decodeURIComponent(retryBtn.getAttribute("data-retry") || "");
          if (q) handleSendMessage(q);
        });
      }

      messagesThread.appendChild(row);
      scrollToBottom();
      playAudioFeedback();
    }

    // Resolution survey & CSAT card
    function appendResolutionSurvey(queryContext) {
      if (shadowRoot.querySelector(".survey-card:not(.submitted)")) {
        return; // prevent duplicate open surveys
      }

      const surveyRow = document.createElement("div");
      surveyRow.className = "msg-row bot";
      surveyRow.innerHTML = `
        <div class="msg-avatar">${getLogoHtml(config.apiUrl, config.universityName, 22, 22)}</div>
        <div class="msg-content" style="width: 100%;">
          <div class="survey-card">
            <div class="survey-title">Did ${escapeHtml(config.botName)} solve your problem today?</div>
            <div class="survey-pills">
              <button type="button" class="survey-pill-btn active yes" id="srvYes">👍 Yes, Solved</button>
              <button type="button" class="survey-pill-btn no" id="srvNo">👎 Still Need Help</button>
            </div>
            <div class="star-row">
              <span style="font-size:11px;color:var(--text-muted);margin-right:6px;">Satisfaction:</span>
              <span class="star-item selected" data-star="1">★</span>
              <span class="star-item selected" data-star="2">★</span>
              <span class="star-item selected" data-star="3">★</span>
              <span class="star-item selected" data-star="4">★</span>
              <span class="star-item selected" data-star="5">★</span>
            </div>
            <input type="text" class="survey-input" placeholder="Optional notes for university staff..." />
            <button type="button" class="survey-submit-btn">Submit Rating</button>
          </div>
          <div class="msg-time">${getCurrentTime()}</div>
        </div>
      `;

      messagesThread.appendChild(surveyRow);
      scrollToBottom();

      let isResolved = true;
      let selectedRating = 5;

      const srvYes = surveyRow.querySelector("#srvYes");
      const srvNo = surveyRow.querySelector("#srvNo");
      const stars = surveyRow.querySelectorAll(".star-item");
      const input = surveyRow.querySelector(".survey-input");
      const submitBtn = surveyRow.querySelector(".survey-submit-btn");

      srvYes.addEventListener("click", () => {
        isResolved = true;
        srvYes.classList.add("active");
        srvNo.classList.remove("active");
      });

      srvNo.addEventListener("click", () => {
        isResolved = false;
        srvNo.classList.add("active");
        srvYes.classList.remove("active");
        if (selectedRating > 3) {
          selectedRating = 2;
          updateStars(2);
        }
      });

      function updateStars(val) {
        selectedRating = val;
        stars.forEach(s => {
          const starVal = parseInt(s.getAttribute("data-star"), 10);
          s.classList.toggle("selected", starVal <= val);
        });
      }

      stars.forEach(s => {
        s.addEventListener("click", () => {
          updateStars(parseInt(s.getAttribute("data-star"), 10));
        });
      });

      submitBtn.addEventListener("click", async () => {
        submitBtn.disabled = true;
        submitBtn.textContent = "Logging...";

        const latestQuery = queryContext || (conversationHistory.length ? conversationHistory[conversationHistory.length - 1].content : "General Query");

        try {
          const res = await fetch(config.widgetApiUrl + "/feedback", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "Accept": "application/json",
              "X-Site-Key": config.siteKey
            },
            body: JSON.stringify({
              session_id: getSessionId(),
              query: latestQuery,
              rating: selectedRating,
              is_resolved: isResolved,
              feedback_text: input.value.trim() || (isResolved ? "Problem resolved successfully" : "Student reported unresolved issue")
            })
          });

          if (!res.ok) throw new Error("HTTP " + res.status);

          const card = surveyRow.querySelector(".survey-card");
          card.classList.add("submitted");
          card.innerHTML = `
            <div style="color:#166534;font-size:12px;font-weight:600;display:flex;align-items:center;gap:6px;">
              <span>✓ Thank you for your feedback!</span>
            </div>
            <p style="font-size:11px;color:var(--text-muted);margin-top:4px;">
              Your response has been logged to the administration dashboard.
            </p>
          `;
        } catch (_err) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Retry Submit";
        }
      });
    }

    // Welcome state with quick suggestion chips
    function showWelcomeState() {
      messagesThread.innerHTML = "";
      conversationHistory = [];
      try { sessionStorage.removeItem(STORAGE_KEY); } catch (_e) { }

      const welcomeRow = document.createElement("div");
      welcomeRow.className = "msg-row bot";
      welcomeRow.innerHTML = `
        <div class="msg-avatar">
          ${getLogoHtml(config.apiUrl, config.universityName, 22, 22)}
        </div>
        <div class="msg-content">
          <div class="msg-bubble">
            <p>${escapeHtml(config.greeting)}</p>
            <div class="suggestions-container" id="suggestionsBox"></div>
          </div>
          <div class="msg-time">${getCurrentTime()}</div>
        </div>
      `;

      messagesThread.appendChild(welcomeRow);

      const suggestionsBox = welcomeRow.querySelector("#suggestionsBox");
      defaultSuggestions.forEach(q => {
        const chip = document.createElement("button");
        chip.className = "suggestion-chip";
        chip.type = "button";
        chip.innerHTML = `<span>${escapeHtml(q)}</span> ${icons.arrowRight}`;
        chip.addEventListener("click", () => handleSendMessage(q));
        suggestionsBox.appendChild(chip);
      });

      scrollToBottom();
    }

    // =========================================================================
    // 10. HIGH-RESILIENCY MESSAGE SENDING & GRACEFUL OFFLINE HANDLING
    //     Catches all errors without crashing or throwing unhandled exceptions.
    // =========================================================================
    function buildOfflineFallbackMessage(answerMarkdown, queryText) {
      return {
        answer: answerMarkdown,
        is_fallback: true,
        is_offline: true,
        retry_query: queryText,
        routed_department: {
          id: "default_fallback",
          name: "UKM Information & Student Facilitation Desk",
          location: "Main Campus, Rajana Road, Kamalia",
          email: "info@ukm.edu.pk",
          phone: "0321-2274792 / (046) 3411191",
          hours: "Mon-Fri, 8:00 AM - 4:00 PM"
        },
        sources: []
      };
    }

    async function handleSendMessage(queryText) {
      const text = queryText || chatInput.value.trim();
      if (!text || isSubmitting) return;

      chatInput.value = "";
      chatInput.style.height = "auto";
      sendBtn.disabled = true;
      isSubmitting = true;

      appendUserMessage(text);
      conversationHistory.push({ role: "user", content: text });
      saveSessionHistory();

      typingIndicator.classList.add("show");
      scrollToBottom();

      // Check immediate browser offline state
      if (!navigator.onLine) {
        typingIndicator.classList.remove("show");
        updateOnlineUI(false, "You appear to be offline. Please check your internet connection.");
        appendBotMessage(
          buildOfflineFallbackMessage(
            "**Assistant is currently offline**\n\nYou appear to be disconnected from the internet. Please check your network connection and try again.",
            text
          )
        );
        isSubmitting = false;
        try { chatInput.focus(); } catch (_e) { }
        return;
      }

      // 30-second timeout so primary + backup failover always completes before aborting
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 30000);

      try {
        const response = await fetch(config.widgetApiUrl + "/chat", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Site-Key": config.siteKey
          },
          body: JSON.stringify({
            query: text,
            history: conversationHistory.slice(-6),
            session_id: getSessionId()
          }),
          signal: controller.signal
        });

        clearTimeout(timeoutId);
        typingIndicator.classList.remove("show");

        if (response.status === 429) {
          const retryAfter = response.headers.get("Retry-After") || "a few";
          updateOnlineUI(true);
          appendBotMessage({
            answer: `You are sending messages too quickly. Please wait **${escapeHtml(retryAfter)} seconds** and click **Retry Question** below.`,
            is_fallback: true,
            retry_query: text,
            sources: []
          });
          return;
        }

        if (!response.ok) {
          throw new Error("HTTP " + response.status + ": " + response.statusText);
        }

        const data = await response.json();

        // Mark online and clear any offline notices
        updateOnlineUI(true);

        appendBotMessage(data);
        conversationHistory.push({ role: "assistant", content: data.answer });
        saveSessionHistory();

      } catch (err) {
        clearTimeout(timeoutId);
        typingIndicator.classList.remove("show");

        // Mark backend as offline cleanly
        updateOnlineUI(false, "Assistant is currently offline. Campus server unreachable.");

        const isTimeout = err && err.name === "AbortError";
        const fallbackTitle = isTimeout ? "Connection timed out" : "Assistant is currently offline";
        const fallbackExplanation = isTimeout
          ? "The assistant took longer than expected to respond due to heavy campus network traffic."
          : "The university assistant service is temporarily unreachable.";

        appendBotMessage(
          buildOfflineFallbackMessage(
            `**${fallbackTitle}**\n\n${fallbackExplanation} Your question has been noted. If you have an urgent inquiry, please contact the **Student Facilitation Desk** below, or click **Retry Question** when connectivity is restored.`,
            text
          )
        );

      } finally {
        isSubmitting = false;
        if (!isMobileViewport()) {
          try { chatInput.focus(); } catch (_e) { }
        }
      }
    }

    let prevHtmlOverflow = null;
    let prevBodyOverflow = null;

    function isMobileViewport() {
      return window.innerWidth <= 640;
    }

    function setBackgroundScrollLock(locked) {
      try {
        if (locked && isMobileViewport()) {
          if (prevHtmlOverflow === null) {
            prevHtmlOverflow = document.documentElement.style.overflow;
            prevBodyOverflow = document.body ? document.body.style.overflow : "";
          }
          document.documentElement.style.overflow = "hidden";
          if (document.body) document.body.style.overflow = "hidden";
        } else if (prevHtmlOverflow !== null) {
          document.documentElement.style.overflow = prevHtmlOverflow;
          if (document.body) document.body.style.overflow = prevBodyOverflow || "";
          prevHtmlOverflow = null;
          prevBodyOverflow = null;
        }
      } catch (_e) { /* safe fallback */ }
    }

    function syncMobileViewport() {
      if (isOpen && isMobileViewport() && window.visualViewport) {
        const vv = window.visualViewport;
        chatWindow.style.setProperty("height", `${Math.round(vv.height)}px`, "important");
        chatWindow.style.setProperty("max-height", `${Math.round(vv.height)}px`, "important");
        chatWindow.style.setProperty("top", `${Math.round(vv.offsetTop)}px`, "important");
        chatWindow.style.setProperty("bottom", "auto", "important");
        scrollToBottom();
      } else {
        chatWindow.style.removeProperty("height");
        chatWindow.style.removeProperty("max-height");
        chatWindow.style.removeProperty("top");
        chatWindow.style.removeProperty("bottom");
      }
      setBackgroundScrollLock(isOpen && isMobileViewport());
    }

    // Toggle Chat Window (Ultra-Fast Non-Blocking Opening)
    function toggleChat(openState) {
      isOpen = typeof openState === "boolean" ? openState : !isOpen;
      if (isOpen) {
        chatWindow.classList.add("is-open");
        launcherBtn.classList.add("is-open");
        launcherBadge.style.display = "none";
        syncMobileViewport();
        // Auto-focus only on desktop so mobile users can view suggestions before opening keyboard
        if (!isMobileViewport()) {
          setTimeout(() => {
            try { chatInput.focus(); } catch (_e) { }
          }, 100);
        }
        scrollToBottom();

        // Run connectivity check asynchronously without blocking UI opening
        if (typeof window.requestIdleCallback === "function") {
          window.requestIdleCallback(() => checkBackendConnectivity());
        } else {
          setTimeout(() => checkBackendConnectivity(), 300);
        }
        startConnectivityMonitor();
      } else {
        chatWindow.classList.remove("is-open");
        launcherBtn.classList.remove("is-open");
        syncMobileViewport();
        stopConnectivityMonitor();
      }
    }

    // Event Bindings
    launcherBtn.addEventListener("click", () => toggleChat());
    launcherBtn.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        toggleChat();
      }
    });
    minimizeBtn.addEventListener("click", () => toggleChat(false));
    refreshBtn.addEventListener("click", () => showWelcomeState());
    if (rateChatBtn) {
      rateChatBtn.addEventListener("click", () => appendResolutionSurvey());
    }
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && isOpen) toggleChat(false);
    });

    // Responsive & Mobile Keyboard Visual Viewport Handling
    if (window.visualViewport) {
      window.visualViewport.addEventListener("resize", syncMobileViewport);
      window.visualViewport.addEventListener("scroll", syncMobileViewport);
    }
    window.addEventListener("resize", syncMobileViewport);

    // Textarea autosize & submit handling
    chatInput.addEventListener("input", function () {
      this.style.height = "auto";
      this.style.height = Math.min(this.scrollHeight, 85) + "px";
      sendBtn.disabled = this.value.trim().length === 0;
    });

    chatInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSendMessage();
      }
    });

    chatForm.addEventListener("submit", function (e) {
      e.preventDefault();
      handleSendMessage();
    });

    // Restore saved session or show initial welcome
    const saved = loadSessionHistory();
    if (saved && saved.length > 0) {
      messagesThread.innerHTML = "";
      conversationHistory = saved;
      saved.forEach(msg => {
        if (msg.role === "user") {
          appendUserMessage(msg.content);
        } else {
          appendBotMessage({ answer: msg.content });
        }
      });
    } else {
      showWelcomeState();
    }
  }

  // =========================================================================
  // 11. WEB COMPONENT REGISTRATION & AUTO-MOUNTING
  //     Custom Element `<institutional-chatbot>` (and alias `<chatbot-widget>`)
  //     using open Shadow DOM for complete CSS/DOM encapsulation.
  // =========================================================================
  class InstitutionalChatbotWidget extends HTMLElement {
    connectedCallback() {
      if (this.shadowRoot) return;
      const shadow = this.attachShadow({ mode: "open" });
      mountChatbotInsideShadow(this, shadow);
    }
  }

  if (typeof customElements !== "undefined") {
    if (!customElements.get("institutional-chatbot")) {
      customElements.define("institutional-chatbot", InstitutionalChatbotWidget);
    }
    if (!customElements.get("chatbot-widget")) {
      customElements.define("chatbot-widget", class extends InstitutionalChatbotWidget { });
    }
  }

  // Auto-mount function: if dropped in as a simple <script> tag without an explicit
  // custom element tag in the markup, auto-create and mount one to document.body.
  function autoMountWidget() {
    if (document.querySelector("institutional-chatbot, chatbot-widget, #university-chatbot-host")) {
      return;
    }

    const host = document.createElement("institutional-chatbot");
    host.id = "university-chatbot-host";

    // Transfer any data attributes from script tag
    if (currentScript) {
      for (let i = 0; i < currentScript.attributes.length; i++) {
        const attr = currentScript.attributes[i];
        if (attr.name.startsWith("data-") || attr.name.startsWith("api-") || attr.name === "bot-name" || attr.name === "position") {
          host.setAttribute(attr.name, attr.value);
        }
      }
    }

    if (document.body) {
      document.body.appendChild(host);
    } else {
      document.addEventListener("DOMContentLoaded", () => {
        if (!document.querySelector("institutional-chatbot, chatbot-widget, #university-chatbot-host") && document.body) {
          document.body.appendChild(host);
        }
      });
    }
  }

  autoMountWidget();

})();
