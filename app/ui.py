"""Browser UI for the support assistant."""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>StreamRental Support Assistant</title>
  <style>
    :root {
      --bg: #f7f7f8;
      --sidebar: #202123;
      --sidebar-hover: #2a2b32;
      --sidebar-active: #343541;
      --surface: #ffffff;
      --surface-muted: #f1f1f3;
      --border: #d9d9e3;
      --text: #202123;
      --muted: #6e6e80;
      --accent: #10a37f;
      --accent-dark: #0d8f6f;
      --shadow: 0 12px 30px rgba(0, 0, 0, 0.08);
    }

    * {
      box-sizing: border-box;
    }

    html,
    body {
      height: 100%;
      overflow: hidden;
    }

    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
    }

    button,
    input,
    textarea {
      font: inherit;
    }

    button {
      cursor: pointer;
    }

    .app {
      display: grid;
      grid-template-columns: 280px minmax(0, 1fr);
      height: 100vh;
      overflow: hidden;
    }

    .sidebar {
      background: var(--sidebar);
      color: white;
      display: grid;
      grid-template-rows: auto minmax(0, 1fr);
      height: 100vh;
      overflow: hidden;
      padding: 12px;
    }

    .new-chat-btn {
      width: 100%;
      min-height: 44px;
      border: 1px solid rgba(255, 255, 255, 0.22);
      border-radius: 8px;
      background: transparent;
      color: white;
      padding: 10px 12px;
      text-align: left;
      font-weight: 600;
      transition: background 0.15s, border-color 0.15s;
    }

    .new-chat-btn:hover {
      background: var(--sidebar-hover);
      border-color: rgba(255, 255, 255, 0.34);
    }

    .history-wrap {
      min-height: 0;
      overflow-y: auto;
      overscroll-behavior: contain;
      padding-top: 16px;
    }

    .history-label {
      margin: 0 0 8px;
      padding: 0 8px;
      color: rgba(255, 255, 255, 0.56);
      font-size: 12px;
      font-weight: 600;
      text-transform: uppercase;
    }

    .history-list {
      display: flex;
      flex-direction: column;
      gap: 4px;
    }

    .history-empty {
      color: rgba(255, 255, 255, 0.56);
      font-size: 13px;
      padding: 10px 8px;
    }

    .history-item {
      width: 100%;
      border: 0;
      border-radius: 8px;
      background: transparent;
      color: rgba(255, 255, 255, 0.86);
      padding: 10px 9px;
      text-align: left;
      display: grid;
      gap: 3px;
      transition: background 0.15s;
    }

    .history-item:hover {
      background: var(--sidebar-hover);
    }

    .history-item.active {
      background: var(--sidebar-active);
      color: white;
    }

    .history-title {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-size: 14px;
      line-height: 1.25;
    }

    .history-meta {
      color: rgba(255, 255, 255, 0.48);
      font-size: 12px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .workspace {
      display: grid;
      grid-template-rows: auto minmax(0, 1fr) auto;
      min-width: 0;
      height: 100vh;
      overflow: hidden;
    }

    header {
      height: 56px;
      background: rgba(255, 255, 255, 0.92);
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 0 18px;
      position: sticky;
      top: 0;
      z-index: 5;
      backdrop-filter: blur(12px);
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }

    .brand-mark {
      width: 30px;
      height: 30px;
      border-radius: 8px;
      background: var(--text);
      color: white;
      display: grid;
      place-items: center;
      font-weight: 700;
      font-size: 14px;
      flex: 0 0 auto;
    }

    .brand h1 {
      margin: 0;
      font-size: 15px;
      font-weight: 650;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .customer-card {
      display: flex;
      align-items: center;
      gap: 9px;
      min-width: 0;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: var(--surface);
      padding: 5px 9px 5px 5px;
    }

    .customer-avatar {
      width: 30px;
      height: 30px;
      border-radius: 50%;
      background: var(--accent);
      color: white;
      display: grid;
      place-items: center;
      font-size: 12px;
      font-weight: 800;
      flex: 0 0 auto;
    }

    .customer-text {
      display: grid;
      gap: 1px;
      min-width: 0;
    }

    .customer-text span {
      color: var(--muted);
      font-size: 11px;
      line-height: 1;
    }

    .customer-row {
      display: flex;
      align-items: center;
      gap: 4px;
    }

    .customer-row strong {
      font-size: 13px;
      white-space: nowrap;
    }

    #conversation_id {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
    }

    .composer textarea:focus {
      box-shadow: 0 0 0 3px rgba(16, 163, 127, 0.14);
    }

    main {
      min-height: 0;
      overflow-y: auto;
      overscroll-behavior: contain;
      padding: 32px 18px 24px;
    }

    .chat-shell {
      max-width: 820px;
      margin: 0 auto;
    }

    .chat-messages {
      display: flex;
      flex-direction: column;
      gap: 4px;
    }

    .message-empty {
      min-height: 100%;
      display: grid;
      align-content: center;
      justify-items: center;
      text-align: center;
      padding: 24px;
    }

    .message-empty h2 {
      margin: 0;
      font-size: 28px;
      line-height: 1.2;
      font-weight: 650;
    }

    .message-empty p {
      margin: 10px 0 0;
      color: var(--muted);
      font-size: 15px;
    }

    .quick-prompts {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      width: min(520px, 100%);
      margin-top: 24px;
    }

    .prompt-btn {
      min-height: 46px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--surface);
      color: var(--text);
      padding: 10px 12px;
      text-align: left;
      transition: border-color 0.15s, box-shadow 0.15s;
    }

    .prompt-btn:hover {
      border-color: #b7b7c5;
      box-shadow: var(--shadow);
    }

    .message {
      display: grid;
      grid-template-columns: 36px minmax(0, 1fr);
      gap: 12px;
      padding: 18px 0;
      animation: slide-in 0.18s ease-out;
    }

    @keyframes slide-in {
      from {
        opacity: 0;
        transform: translateY(6px);
      }
      to {
        opacity: 1;
        transform: translateY(0);
      }
    }

    .message::before {
      width: 32px;
      height: 32px;
      border-radius: 8px;
      display: grid;
      place-items: center;
      font-size: 13px;
      font-weight: 700;
      align-self: start;
    }

    .message.user::before {
      content: "You";
      background: var(--surface-muted);
      color: var(--text);
    }

    .message.assistant::before {
      content: "AI";
      background: var(--accent);
      color: white;
    }

    .message-bubble {
      max-width: 100%;
      padding-top: 4px;
      font-size: 15px;
      line-height: 1.65;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }

    .message.user .message-bubble {
      color: var(--text);
      font-weight: 500;
    }

    .message.assistant .message-bubble {
      color: #303034;
    }

    .composer-wrap {
      background: linear-gradient(180deg, rgba(247, 247, 248, 0), var(--bg) 22%);
      padding: 18px;
      position: sticky;
      bottom: 0;
    }

    .composer {
      max-width: 820px;
      margin: 0 auto;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      box-shadow: var(--shadow);
      padding: 10px;
    }

    .composer-row {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 10px;
      align-items: end;
    }

    .composer label {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
    }

    .composer textarea {
      width: 100%;
      min-height: 48px;
      max-height: 160px;
      resize: vertical;
      border: 1px solid transparent;
      border-radius: 12px;
      color: var(--text);
      background: transparent;
      padding: 12px;
      outline: none;
      line-height: 1.45;
    }

    .btn-primary {
      width: 44px;
      height: 44px;
      border: 0;
      border-radius: 12px;
      background: var(--accent);
      color: white;
      font-size: 0;
      font-weight: 700;
      display: grid;
      place-items: center;
      transition: background 0.15s, opacity 0.15s;
    }

    .btn-primary::before {
      content: ">";
      font-size: 20px;
      line-height: 1;
      transform: rotate(-90deg);
    }

    .btn-primary:hover {
      background: var(--accent-dark);
    }

    .btn-primary:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }

    .composer-footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 6px 4px 0;
      color: var(--muted);
      font-size: 12px;
    }

    .action-buttons {
      display: flex;
      gap: 6px;
    }

    .action-btn,
    .details-toggle {
      border: 0;
      background: transparent;
      color: var(--muted);
      border-radius: 8px;
      padding: 6px 8px;
      font-size: 12px;
    }

    .action-btn:hover,
    .details-toggle:hover {
      background: var(--surface-muted);
      color: var(--text);
    }

    .metadata {
      max-width: 820px;
      margin: 12px auto 0;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--surface);
      padding: 14px;
      color: var(--muted);
      font-size: 13px;
    }

    .metadata h3 {
      margin: 0 0 10px;
      color: var(--text);
      font-size: 14px;
    }

    .meta-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 8px;
    }

    .meta-item {
      border-radius: 10px;
      background: var(--surface-muted);
      padding: 10px;
      min-width: 0;
    }

    .meta-label {
      margin-bottom: 4px;
      color: var(--muted);
      font-size: 11px;
      text-transform: uppercase;
    }

    .meta-value {
      color: var(--text);
      font-weight: 600;
      overflow-wrap: anywhere;
    }

    .tools-section,
    .citations-section {
      margin-top: 12px;
    }

    .tools-section h4,
    .citations-section h4 {
      margin: 0 0 8px;
      color: var(--text);
      font-size: 12px;
    }

    .tools-list,
    .citations-list {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }

    .badge {
      border-radius: 999px;
      background: var(--surface-muted);
      color: var(--text);
      padding: 5px 8px;
      font-size: 12px;
    }

    @media (max-width: 820px) {
      .app {
        grid-template-columns: 1fr;
        grid-template-rows: auto minmax(0, 1fr);
      }

      .sidebar {
        height: auto;
        max-height: 220px;
        grid-template-rows: auto minmax(0, 1fr);
      }

      .history-wrap {
        max-height: 160px;
      }

      .workspace {
        height: auto;
        min-height: 0;
      }
    }

    @media (max-width: 720px) {
      header {
        padding: 0 12px;
      }

      .brand h1 {
        max-width: 170px;
      }

      main {
        padding: 18px 14px 16px;
      }

      .message-empty h2 {
        font-size: 23px;
      }

      .quick-prompts {
        grid-template-columns: 1fr;
      }

      .message {
        grid-template-columns: 30px minmax(0, 1fr);
        gap: 10px;
      }

      .message::before {
        width: 28px;
        height: 28px;
        font-size: 11px;
      }

      .meta-grid {
        grid-template-columns: 1fr 1fr;
      }

      .composer-wrap {
        padding: 12px;
      }
    }
  </style>
</head>
<body>
  <div class="app">
    <aside class="sidebar">
      <button class="new-chat-btn" id="new-chat-btn" type="button">+ New chat</button>
      <div class="history-wrap">
        <p class="history-label">Conversation history</p>
        <div class="history-list" id="history-list">
          <div class="history-empty">No conversations yet</div>
        </div>
      </div>
    </aside>

    <div class="workspace">
      <header>
        <div class="brand">
          <div class="brand-mark">SR</div>
          <h1>StreamRental Support Assistant</h1>
        </div>
        <div class="customer-card" aria-label="Current customer">
          <div class="customer-avatar" id="customer-avatar">DK</div>
          <div class="customer-text">
            <span>Customer</span>
            <div class="customer-row">
              <strong id="customer-name">Deepak Kumar</strong>
            </div>
          </div>
        </div>
        <input id="customer_id" type="hidden" value="1">
        <input id="conversation_id" type="text" value="" autocomplete="off" title="Conversation ID">
      </header>

      <main id="chat-scroll">
        <div class="chat-shell">
          <div class="chat-messages" id="chat-messages"></div>
        </div>
      </main>

      <div class="composer-wrap">
        <form id="support-form" class="composer">
          <div class="composer-row">
            <label for="message">Message</label>
            <textarea id="message" placeholder="Message StreamRental Support" rows="1"></textarea>
            <button id="submit-button" class="btn-primary" type="submit">Send</button>
          </div>
          <div class="composer-footer">
            <span id="meta-status">Ready</span>
            <div class="action-buttons">
              <button class="details-toggle" id="details-btn" type="button">Details</button>
              <button class="action-btn" id="clear-btn" type="button">Clear</button>
            </div>
          </div>
        </form>

        <div class="metadata" id="metadata-panel" style="display: none;">
          <h3>Response Details</h3>
          <div class="meta-grid">
            <div class="meta-item">
              <div class="meta-label">Intent</div>
              <div class="meta-value" id="meta-intent">-</div>
            </div>
            <div class="meta-item">
              <div class="meta-label">Agent</div>
              <div class="meta-value" id="meta-agent">-</div>
            </div>
            <div class="meta-item">
              <div class="meta-label">Confidence</div>
              <div class="meta-value" id="meta-confidence">-</div>
            </div>
            <div class="meta-item">
              <div class="meta-label">State</div>
              <div class="meta-value" id="meta-state">-</div>
            </div>
          </div>
          <div class="tools-section" id="tools-section" style="display: none;">
            <h4>Tools Used</h4>
            <div class="tools-list" id="tools-list"></div>
          </div>
          <div class="citations-section" id="citations-section" style="display: none;">
            <h4>Citations</h4>
            <div class="citations-list" id="citations-list"></div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <script>
    const CUSTOMER_ID = 1;
    const CUSTOMER_NAME = "Deepak Kumar";
    const STORAGE_KEY = "streamrental.chat.conversations";
    let conversations = [];
    let activeConversationId = "";

    function createConversation(customerId = CUSTOMER_ID) {
      const now = Date.now();
      return {
        id: `conv_${now}`,
        title: "New chat",
        customerId,
        messages: [],
        meta: {},
        createdAt: now,
        updatedAt: now
      };
    }

    function loadConversations() {
      try {
        const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
        conversations = Array.isArray(stored) ? stored : [];
      } catch {
        conversations = [];
      }

      conversations = conversations.filter(
        (conversation) => Array.isArray(conversation.messages) && conversation.messages.length > 0
      );
      activeConversationId = conversations.length > 0 ? conversations[0].id : "";
    }

    function saveConversations() {
      const persisted = conversations.filter(
        (conversation) => Array.isArray(conversation.messages) && conversation.messages.length > 0
      );
      localStorage.setItem(STORAGE_KEY, JSON.stringify(persisted));
    }

    function activeConversation() {
      return conversations.find((conversation) => conversation.id === activeConversationId);
    }

    function titleFromMessage(message) {
      const clean = message.replace(/\\s+/g, " ").trim();
      if (!clean) return "New chat";
      return clean.length > 44 ? `${clean.slice(0, 44)}...` : clean;
    }

    function formatHistoryTime(timestamp) {
      if (!timestamp) return "";
      return new Date(timestamp).toLocaleString([], {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit"
      });
    }

    function emptyStateHTML() {
      return `
        <div class="message-empty">
          <div>
            <h2>How can I help?</h2>
            <p>Ask about movies, subscriptions, rentals, or account help.</p>
            <div class="quick-prompts">
              <button class="prompt-btn" type="button" data-prompt="Is The Matrix available?">Is The Matrix available?</button>
              <button class="prompt-btn" type="button" data-prompt="I want to cancel my subscription">Cancel my subscription</button>
              <button class="prompt-btn" type="button" data-prompt="What is my rental history?">Show my rental history</button>
              <button class="prompt-btn" type="button" data-prompt="How do I reset my password?">Help me reset my password</button>
            </div>
          </div>
        </div>
      `;
    }

    function bindPromptButtons() {
      const input = document.getElementById("message");
      document.querySelectorAll("[data-prompt]").forEach((btn) => {
        btn.addEventListener("click", () => {
          input.value = btn.dataset.prompt;
          input.focus();
        });
      });
    }

    function renderHistory() {
      const list = document.getElementById("history-list");
      const visible = conversations.filter(
        (conversation) => Array.isArray(conversation.messages) && conversation.messages.length > 0
      );
      if (visible.length === 0) {
        list.innerHTML = '<div class="history-empty">No conversations yet</div>';
        return;
      }

      list.innerHTML = visible
        .map((conversation) => `
          <button class="history-item ${conversation.id === activeConversationId ? "active" : ""}" type="button" data-conversation-id="${conversation.id}">
            <span class="history-title">${escapeHTML(conversation.title || "New chat")}</span>
            <span class="history-meta">${escapeHTML(CUSTOMER_NAME)} - ${formatHistoryTime(conversation.updatedAt)}</span>
          </button>
        `)
        .join("");

      list.querySelectorAll("[data-conversation-id]").forEach((btn) => {
        btn.addEventListener("click", () => {
          activeConversationId = btn.dataset.conversationId;
          renderActiveConversation();
        });
      });
    }

    function escapeHTML(value) {
      return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
    }

    function scrollToBottom() {
      const chatScroll = document.getElementById("chat-scroll");
      chatScroll.scrollTop = chatScroll.scrollHeight;
    }

    function setStatus(text) {
      document.getElementById("meta-status").textContent = text;
      document.getElementById("meta-state").textContent = text;
    }

    function updateCustomerDisplay() {
      document.getElementById("customer_id").value = CUSTOMER_ID;
      document.getElementById("customer-name").textContent = CUSTOMER_NAME;
      document.getElementById("customer-avatar").textContent = "DK";
    }

    function ensureActiveConversation() {
      let conversation = activeConversation();
      if (!conversation) {
        conversation = createConversation(CUSTOMER_ID);
        conversations.unshift(conversation);
        activeConversationId = conversation.id;
        document.getElementById("conversation_id").value = conversation.id;
      }
      return conversation;
    }

    function createMessage(kind, text = "") {
      const chatEl = document.getElementById("chat-messages");
      if (chatEl.querySelector(".message-empty")) chatEl.innerHTML = "";

      const row = document.createElement("div");
      row.className = `message ${kind}`;

      const bubble = document.createElement("div");
      bubble.className = "message-bubble";
      bubble.textContent = text;

      row.appendChild(bubble);
      chatEl.appendChild(row);
      scrollToBottom();
      return bubble;
    }

    function renderMessages(messages) {
      const chatEl = document.getElementById("chat-messages");
      if (!messages || messages.length === 0) {
        chatEl.innerHTML = emptyStateHTML();
        bindPromptButtons();
        return;
      }

      chatEl.innerHTML = "";
      messages.forEach((message) => createMessage(message.kind, message.text));
    }

    function resetMetadata() {
      document.getElementById("meta-intent").textContent = "-";
      document.getElementById("meta-agent").textContent = "-";
      document.getElementById("meta-confidence").textContent = "-";
      document.getElementById("tools-section").style.display = "none";
      document.getElementById("tools-list").innerHTML = "";
      document.getElementById("citations-section").style.display = "none";
      document.getElementById("citations-list").innerHTML = "";
    }

    function applyMetadata(meta = {}) {
      resetMetadata();
      document.getElementById("meta-intent").textContent = meta.intent || "-";
      document.getElementById("meta-agent").textContent = meta.agent || "-";
      document.getElementById("meta-confidence").textContent = meta.confidence || "-";
      setStatus(meta.status || "Ready");

      if (meta.tools?.length > 0) {
        document.getElementById("tools-section").style.display = "block";
        document.getElementById("tools-list").innerHTML = meta.tools
          .map((tool) => `<span class="badge">${escapeHTML(tool)}</span>`)
          .join("");
      }

      if (meta.citations?.length > 0) {
        document.getElementById("citations-section").style.display = "block";
        document.getElementById("citations-list").innerHTML = meta.citations
          .map((citation) => `<span class="badge">${escapeHTML(citation)}</span>`)
          .join("");
      }
    }

    function renderActiveConversation() {
      updateCustomerDisplay();
      const conversation = activeConversation();
      if (!conversation) {
        document.getElementById("conversation_id").value = "";
        renderMessages([]);
        resetMetadata();
        setStatus("Ready");
        renderHistory();
        return;
      }

      document.getElementById("conversation_id").value = conversation.id;
      renderMessages(conversation.messages);
      applyMetadata(conversation.meta || {});
      renderHistory();
      saveConversations();
      setTimeout(scrollToBottom, 0);
    }

    function startNewConversation() {
      activeConversationId = "";
      document.getElementById("conversation_id").value = "";
      renderActiveConversation();
      document.getElementById("message").focus();
    }

    function updateActiveConversation(updater) {
      const conversation = activeConversation();
      if (!conversation) return;
      updater(conversation);
      conversation.updatedAt = Date.now();
      conversations = [
        conversation,
        ...conversations.filter((item) => item.id !== conversation.id)
      ];
      activeConversationId = conversation.id;
      saveConversations();
      renderHistory();
    }

    function buildChatHistory(messages) {
      return (messages || [])
        .slice(-20)
        .map((entry) => ({
          role: entry.kind === "user" ? "user" : "assistant",
          content: entry.text,
        }));
    }

    function handleSubmit() {
      const input = document.getElementById("message");
      const message = input.value.trim();
      if (!message) return;

      ensureActiveConversation();
      const conversationId = document.getElementById("conversation_id").value.trim() || activeConversationId;
      const conversation = activeConversation();
      const history = buildChatHistory(conversation?.messages || []);
      const button = document.getElementById("submit-button");

      updateActiveConversation((conversation) => {
        conversation.id = conversationId;
        conversation.customerId = CUSTOMER_ID;
        if (!conversation.title || conversation.title === "New chat") {
          conversation.title = titleFromMessage(message);
        }
        conversation.messages.push({ kind: "user", text: message });
        conversation.meta = { status: "Thinking" };
      });

      createMessage("user", message);
      resetMetadata();
      setStatus("Thinking");
      button.disabled = true;
      input.value = "";

      let assistantBubble = null;
      let assistantText = "";
      const url = `/api/chat/stream?conversation_id=${encodeURIComponent(conversationId)}&customer_id=${CUSTOMER_ID}&message=${encodeURIComponent(message)}&history=${encodeURIComponent(JSON.stringify(history))}`;
      const eventSource = new EventSource(url);

      eventSource.addEventListener("metadata", (e) => {
        const data = JSON.parse(e.data);
        document.getElementById("meta-intent").textContent = data.intent || "-";
        document.getElementById("meta-agent").textContent = data.agent || "-";
        updateActiveConversation((conversation) => {
          conversation.meta = {
            ...(conversation.meta || {}),
            intent: data.intent || "-",
            agent: data.agent || "-",
            status: "Thinking"
          };
        });
      });

      eventSource.addEventListener("token", (e) => {
        const data = JSON.parse(e.data);
        if (!assistantBubble) assistantBubble = createMessage("assistant");
        assistantText += data.content;
        assistantBubble.textContent = assistantText;
        scrollToBottom();
      });

      eventSource.addEventListener("done", (e) => {
        const data = JSON.parse(e.data);
        const confidence = data.confidence ? `${(data.confidence * 100).toFixed(0)}%` : "-";
        document.getElementById("meta-confidence").textContent = confidence;

        if (data.tools_used?.length > 0) {
          document.getElementById("tools-section").style.display = "block";
          document.getElementById("tools-list").innerHTML = data.tools_used
            .map((tool) => `<span class="badge">${escapeHTML(tool)}</span>`)
            .join("");
        }

        if (data.citations?.length > 0) {
          document.getElementById("citations-section").style.display = "block";
          document.getElementById("citations-list").innerHTML = data.citations
            .map((citation) => `<span class="badge">${escapeHTML(citation)}</span>`)
            .join("");
        }

        setStatus("Complete");
        updateActiveConversation((conversation) => {
          conversation.messages.push({ kind: "assistant", text: assistantText });
          conversation.meta = {
            ...(conversation.meta || {}),
            confidence,
            status: "Complete",
            tools: data.tools_used || [],
            citations: data.citations || []
          };
        });
        eventSource.close();
        button.disabled = false;
        input.focus();
      });

      eventSource.addEventListener("error", () => {
        const errorText = "Connection error. Please try again.";
        if (!assistantBubble) {
          createMessage("assistant", errorText);
          assistantText = errorText;
        }
        setStatus("Error");
        updateActiveConversation((conversation) => {
          conversation.messages.push({ kind: "assistant", text: assistantText || errorText });
          conversation.meta = {
            ...(conversation.meta || {}),
            status: "Error"
          };
        });
        eventSource.close();
        button.disabled = false;
        input.focus();
      });

      setTimeout(() => {
        if (button.disabled) {
          button.disabled = false;
          setStatus("Ready");
        }
      }, 30000);
    }

    document.addEventListener("DOMContentLoaded", () => {
      const form = document.getElementById("support-form");
      const input = document.getElementById("message");

      loadConversations();
      renderActiveConversation();

      document.getElementById("new-chat-btn").addEventListener("click", startNewConversation);

      form.addEventListener("submit", (e) => {
        e.preventDefault();
        handleSubmit();
      });

      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          handleSubmit();
        }
      });

      document.getElementById("details-btn").addEventListener("click", () => {
        const panel = document.getElementById("metadata-panel");
        panel.style.display = panel.style.display === "none" ? "block" : "none";
      });

      document.getElementById("clear-btn").addEventListener("click", () => {
        const conversation = activeConversation();
        if (!conversation) return;

        conversations = conversations.filter((item) => item.id !== conversation.id);
        activeConversationId = "";
        renderActiveConversation();
      });
    });
  </script>
</body>
</html>
"""
