"use strict";

const $ = (id) => document.getElementById(id);
const STAFF_PREFS_KEY = "harness_staff_ui_prefs_v1";
const STAFF_NAME_KEY = "harness_staff_name_v1";

const DEFAULT_PREFS = {
  accent: "#5b5ce6",
  font_family: "system",
  font_size: "md",
  chat_bg: "pure_black",
  custom_bg: "#000000",
};

const FONT_MAP = {
  system: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
  clean: '"Segoe UI", "Helvetica Neue", Arial, sans-serif',
  serif: 'Georgia, "Times New Roman", serif',
  mono: 'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace',
};

const SIZE_MAP = {
  sm: "13px",
  md: "14.5px",
  lg: "16px",
  xl: "18px",
};

const BG_MAP = {
  pure_black: { bg: "#000000", theme: "dark" },
  charcoal: { bg: "#121318", theme: "dark" },
  midnight: { bg: "#081020", theme: "dark" },
  light: { bg: "#f5f6f8", theme: "light" },
};

const FACT_LABELS = {
  customer_name: "Tên khách hàng",
  honorific: "Xưng hô",
  room_area_m2: "Diện tích phòng (m²)",
  has_children: "Có trẻ nhỏ",
  budget_vnd: "Ngân sách",
  product_advised: "Sản phẩm tư vấn",
  product_name: "Tên sản phẩm",
  price_quoted_vnd: "Giá đã báo",
  promo_code: "Mã khuyến mãi",
  competitor_price_vnd: "Giá đối thủ khách nêu",
  objection: "Phản đối của khách",
  blocker: "Rào cản",
  order_id: "Mã đơn hàng",
  variant_sku: "Mã biến thể",
  size: "Kích cỡ",
  color: "Màu sắc",
  shipping_address: "Địa chỉ giao hàng",
};

const IDENTITY_LABELS = { web_account: "Tài khoản web", zalo: "Zalo", facebook: "Facebook" };

const CHANNEL_LABELS = {
  web_chat: "Web Chat",
  hotline: "Hotline",
  zalo: "Zalo",
  fanpage: "Fanpage",
};

const state = {
  authenticated: false,
  staff: null,
  view: "chat",          // chat | orders | promos | settings
  settingsTab: "profile",
  promosSubtab: "promotions",
  queueFilter: "all",    // all | active | ai | ended
  channelFilter: "",     // "" | web_chat | zalo | fanpage | hotline
  rightMode: "both",     // both | brief | suggest
  rightSidebarOpen: true,
  staffName: "Nhân viên tư vấn",
  referenceDate: "2026-10-15",
  conversations: [],
  counts: { all: 0, active: 0, ended: 0 },
  selectedId: null,
  detail: null,          // { conversation, messages, call_brief, recent_episodes, orders_summary, last_suggestion }
  promosData: null,
  prefs: { ...DEFAULT_PREFS },
  busyReply: false,
  busySuggest: false,
  callMuted: false,
  callOnHold: false,
  callTranscriptOpen: false,
  callTimerStartMs: null,
  callTimerHandle: null,
  pollTimer: null,
};

// Safe DOM builder using text nodes only
function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "dataset") Object.assign(node.dataset, v);
    else if (k.startsWith("aria-")) node.setAttribute(k, String(v));
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
    else node[k] = v;
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return node;
}

const formatMoney = (v) => (typeof v === "number" && !Number.isNaN(v) ? v.toLocaleString("vi-VN") + "đ" : "—");

function formatTimeShort(iso) {
  if (!iso) return "";
  const m = String(iso).match(/(\d{2}:\d{2})/);
  return m ? m[1] : String(iso).slice(0, 10);
}

let toastTimer = null;
function showToast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    t.hidden = true;
  }, 3000);
}

async function copyText(txt, label = "Nội dung") {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(txt);
      showToast(`Đã sao chép ${label}.`);
      return;
    }
  } catch (_) {}
  showToast("Không sao chép tự động được — hãy bôi đen sao chép.");
}

async function api(path, options) {
  const res = await fetch(path, { credentials: "same-origin", ...(options || {}) });
  let data = null;
  try {
    data = await res.json();
  } catch (_) {}
  if (!res.ok) {
    const detail = data && (data.detail || data.message);
    const err = new Error(detail ? (typeof detail === "string" ? detail : JSON.stringify(detail)) : `Lỗi HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

function sendJson(method, path, body) {
  return api(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
}

// ---------------- Theme / Appearance Engine ----------------
function isLightHex(hex) {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex || "")) return false;
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  return 0.299 * r + 0.587 * g + 0.114 * b > 165;
}

function applyAppearance(prefs, persistLocal = true) {
  const p = { ...DEFAULT_PREFS, ...(prefs || {}) };
  state.prefs = p;
  const root = document.documentElement;
  root.style.setProperty("--accent", p.accent || DEFAULT_PREFS.accent);
  root.style.setProperty("--font-family", FONT_MAP[p.font_family] || FONT_MAP.system);
  root.style.setProperty("--font-size", SIZE_MAP[p.font_size] || SIZE_MAP.md);

  let bgHex = "#000000";
  let theme = "dark";
  if (p.chat_bg === "custom") {
    bgHex = p.custom_bg || "#000000";
    theme = isLightHex(bgHex) ? "light" : "dark";
  } else {
    const preset = BG_MAP[p.chat_bg] || BG_MAP.pure_black;
    bgHex = preset.bg;
    theme = preset.theme;
  }
  root.style.setProperty("--bg-main", bgHex);
  root.setAttribute("data-theme", theme);

  if (persistLocal) {
    try {
      localStorage.setItem(STAFF_PREFS_KEY, JSON.stringify(p));
    } catch (_) {}
  }
  syncAppearanceControls();
}

function syncAppearanceControls() {
  const p = state.prefs;
  document.querySelectorAll("#accent-swatches .color-swatch").forEach((b) => {
    b.classList.toggle("active", b.dataset.accent.toLowerCase() === (p.accent || "").toLowerCase());
  });
  $("custom-accent-picker").value = /^#[0-9a-fA-F]{6}$/.test(p.accent || "") ? p.accent : "#5b5ce6";
  document.querySelectorAll("#font-family-options .option-card").forEach((b) => {
    b.classList.toggle("active", b.dataset.font === p.font_family);
  });
  document.querySelectorAll("#font-size-options .option-card").forEach((b) => {
    b.classList.toggle("active", b.dataset.size === p.font_size);
  });
  document.querySelectorAll("#chat-bg-options .bg-card[data-bg]").forEach((b) => {
    b.classList.toggle("active", b.dataset.bg === p.chat_bg);
  });
  const customCard = document.querySelector("#chat-bg-options .custom-bg-card");
  if (customCard) customCard.classList.toggle("active", p.chat_bg === "custom");
  $("custom-bg-picker").value = /^#[0-9a-fA-F]{6}$/.test(p.custom_bg || "") ? p.custom_bg : "#000000";
}

function loadLocalPrefs() {
  try {
    const savedName = localStorage.getItem(STAFF_NAME_KEY);
    if (savedName && savedName.trim()) {
      state.staffName = savedName.trim();
    }
    const raw = localStorage.getItem(STAFF_PREFS_KEY);
    applyAppearance(raw ? JSON.parse(raw) : DEFAULT_PREFS, false);
  } catch (_) {
    applyAppearance(DEFAULT_PREFS, false);
  }
  syncStaffIdentityUI();
}

function syncStaffIdentityUI() {
  const s = state.staff;
  const displayName = (s && s.display_name) || state.staffName || "Nhân viên tư vấn";
  state.staffName = displayName;
  $("staff-display-name").textContent = displayName;
  $("staff-avatar").textContent = displayName.slice(0, 1).toUpperCase();
  $("staff-role-sub").textContent = s ? `${s.role_title || "Trực tuyến"} · ${s.username}` : "Chưa đăng nhập";
  $("set-staff-name").value = displayName;
}

function showStaffLoginError(msg) {
  const box = $("staff-login-error");
  if (!msg) {
    box.hidden = true;
    box.textContent = "";
    return;
  }
  box.textContent = msg;
  box.hidden = false;
}

function syncStaffAuthUI() {
  const ok = state.authenticated && !!state.staff;
  $("staff-login-overlay").hidden = ok;
  if (!ok) {
    stopStaffPolling();
    $("staff-login-username").focus();
  }
  syncStaffIdentityUI();
}

function stopStaffPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

function startStaffPolling() {
  if (!state.pollTimer) {
    state.pollTimer = setInterval(pollTick, 2500);
  }
}

// ---------------- Safe Inline Markdown & Table Renderer ----------------
function renderInlineMd(text) {
  const nodes = [];
  const rx = /(\*\*([^*]+)\*\*|`([^`]+)`)/g;
  let last = 0;
  let m;
  const s = String(text || "");
  while ((m = rx.exec(s)) !== null) {
    if (m.index > last) nodes.push(s.slice(last, m.index));
    if (m[2] != null) nodes.push(el("b", {}, m[2]));
    else if (m[3] != null) nodes.push(el("code", {}, m[3]));
    last = rx.lastIndex;
  }
  if (last < s.length) nodes.push(s.slice(last));
  return nodes;
}

function renderPolicyBody(text) {
  const wrap = el("div", { class: "policy-item-body" });
  const lines = String(text || "").split("\n");
  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trim();
    if (!line) {
      i += 1;
      continue;
    }
    if (line.startsWith("|") && line.endsWith("|")) {
      const tblLines = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        tblLines.push(lines[i].trim());
        i += 1;
      }
      const rows = tblLines
        .filter((l) => !/^\|[\s:|-]+\|$/.test(l))
        .map((l) => l.slice(1, -1).split("|").map((c) => c.trim()));
      if (rows.length) {
        const table = el("table", { class: "policy-table" });
        const thead = el("thead", {}, el("tr", {}, rows[0].map((h) => el("th", {}, renderInlineMd(h)))));
        const tbody = el("tbody", {}, rows.slice(1).map((r) => el("tr", {}, r.map((c) => el("td", {}, renderInlineMd(c))))));
        table.append(thead, tbody);
        wrap.append(table);
      }
      continue;
    }
    wrap.append(el("p", {}, renderInlineMd(line)));
    i += 1;
  }
  return wrap;
}

// ---------------- Navigation ----------------
function closeMobileSidebar() {
  $("sidebar").classList.remove("open");
  $("sidebar-backdrop").hidden = true;
}

function syncRightSidebarVisibility() {
  const showRight = state.view === "chat" && !!state.selectedId && state.rightSidebarOpen;
  $("right-sidebar").hidden = !showRight;
  $("toggle-right-sidebar-btn").hidden = !(state.view === "chat" && !!state.selectedId);
  $("call-brief-pane").hidden = state.rightMode === "suggest";
  $("agent-suggest-pane").hidden = state.rightMode === "brief";
}

function switchView(viewName) {
  state.view = viewName;
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewName);
  });
  $("staff-account-btn").classList.toggle("active", viewName === "settings");

  $("view-chat").hidden = viewName !== "chat";
  $("view-orders").hidden = viewName !== "orders";
  $("view-promos").hidden = viewName !== "promos";
  $("view-dashboard").hidden = viewName !== "dashboard";
  $("view-settings").hidden = viewName !== "settings";
  $("topbar").hidden = viewName === "settings";

  syncTopbar();
  syncRightSidebarVisibility();
  closeMobileSidebar();

  if (viewName === "orders") {
    loadStaffOrders();
  } else if (viewName === "promos") {
    loadStaffPromotionsAndPolicies();
  } else if (viewName === "dashboard") {
    loadStaffDashboardC4();
  } else if (viewName === "settings") {
    openSettingsTab(state.settingsTab);
  }
}

function syncTopbar() {
  const inChat = state.view === "chat" && !!state.detail;
  $("topbar-customer-info").hidden = !inChat;
  $("topbar-view-title").hidden = inChat;
  const dc = inChat ? state.detail.conversation : null;
  $("end-handoff-btn").hidden = !(dc && dc.handoff_status === "active");
  if (dc) $("end-handoff-btn").textContent = (dc.channel === "hotline" && !dc.handoff_via_web) ? "Kết thúc cuộc gọi" : "↩ Trả lại AI";
  $("takeover-btn").hidden = !(dc && dc.handoff_status !== "active" && !dc.ended);

  if (!inChat) {
    const titles = {
      chat: "Kênh tiếp nhận Hand-Off",
      orders: "Tra cứu đơn hàng khách hàng",
      promos: "Chính sách, Giảm giá & Tài liệu nội bộ",
      dashboard: "Dashboard đánh giá & Phụ lục A",
      settings: "Cài đặt nhân viên",
    };
    $("topbar-view-title").textContent = titles[state.view] || "Kênh nhân viên";
    return;
  }

  const c = state.detail.conversation;
  const active = c.handoff_status === "active";
  $("topbar-customer-name").textContent = c.display_name || "Khách hàng";
  $("topbar-customer-phone").textContent = c.contact_id || "";
  $("topbar-ticket-id").textContent = c.handoff_ticket_id || "HANDOFF";
  const badge = $("topbar-status-badge");
  const aiOnly = !active && !c.ended;
  badge.textContent = active ? "Đang diễn ra" : aiOnly ? "AI đang xử lý" : "Đã kết thúc";
  badge.className = "status-badge " + (active ? "ok" : aiOnly ? "info" : "muted");
}

// ---------------- Left Sidebar Queue (Green = Ongoing, Light Gray = Ended) ----------------
async function refreshQueue(autoSelectFirst = false) {
  if (!state.authenticated) return;
  try {
    const data = await api(
      "/api/staff/conversations?status=" + encodeURIComponent(state.queueFilter) +
        (state.channelFilter ? "&channel=" + encodeURIComponent(state.channelFilter) : "")
    );
    if (data.reference_date) state.referenceDate = data.reference_date;
    state.conversations = data.conversations || [];
    state.counts = data.counts || { all: state.conversations.length, active: 0, ended: 0 };

    $("cnt-all").textContent = String(state.counts.all || 0);
    $("cnt-active").textContent = String(state.counts.active || 0);
    $("cnt-ended").textContent = String(state.counts.ended || 0);
    $("cnt-ai").textContent = String(state.counts.ai || 0);

    const activeCount = Number(state.counts.active || 0);
    $("active-count-badge").hidden = activeCount === 0;
    $("active-count-badge").textContent = String(activeCount);

    renderHandoffQueue();

    if (autoSelectFirst && !state.selectedId && state.conversations.length > 0) {
      await selectConversation(state.conversations[0].conversation_id);
    }
  } catch (e) {
    if (e.status === 401) {
      state.authenticated = false;
      state.staff = null;
      syncStaffAuthUI();
      return;
    }
    $("handoff-list").replaceChildren(el("div", { class: "history-empty" }, "Không tải được danh sách: " + e.message));
  }
}

function renderHandoffQueue() {
  const list = $("handoff-list");
  list.replaceChildren();
  if (!state.conversations.length) {
    const msg =
      state.queueFilter === "active"
        ? "Hiện chưa có khách nào đang chờ hỗ trợ."
        : state.queueFilter === "ended"
          ? "Chưa có cuộc trò chuyện hand-off nào đã kết thúc."
          : "Chưa có cuộc trò chuyện hand-off nào. Bấm 'Nạp mẫu demo' hoặc yêu cầu gặp nhân viên từ trang Khách hàng.";
    list.append(el("div", { class: "history-empty" }, msg));
    return;
  }

  for (const c of state.conversations) {
    const isActive = c.handoff_status === "active";
    const isAi = !isActive && !c.ended;
    const isWebHandoff = Boolean(c.handoff_via_web);
    const isCall = !isWebHandoff && Boolean(c.is_call || c.channel === "hotline");
    const isSelected = state.selectedId === c.conversation_id;
    const statusClass = isAi ? "status-ai" : !isActive ? "status-ended" : isCall ? "status-call-active" : "status-active";
    const cls = `handoff-card ${statusClass}${isSelected ? " selected" : ""}`;
    const statusText = isAi ? "🤖 AI đang xử lý" : !isActive ? "Đã kết thúc" : isCall ? "📞 Đang gọi" : isWebHandoff ? "💬 Chat Web (từ Hotline)" : "Đang diễn ra";
    const preview = (c.last_message_content || c.handoff_reason || c.title || "Chưa có tin nhắn").trim();

    const card = el(
      "button",
      {
        type: "button",
        class: cls,
        dataset: { cid: c.conversation_id, status: c.handoff_status },
        onclick: () => selectConversation(c.conversation_id),
      },
      el(
        "div",
        { class: "ho-card-top" },
        el("span", { class: "ho-card-name" }, c.display_name || c.customer_name || c.contact_id),
        el("span", { class: "ho-status-pill" }, statusText)
      ),
      el(
        "div",
        { class: "ho-card-meta" },
        el("span", { class: "ho-chip" }, c.contact_id || "—"),
        c.handoff_ticket_id ? el("span", { class: "ho-chip" }, c.handoff_ticket_id) : null,
        isWebHandoff
          ? el("span", { class: "ho-chip call-badge" }, "📞→💬 Hotline → Web")
          : isCall
          ? el("span", { class: "ho-chip call-badge" }, "📞 Cuộc gọi")
          : el("span", {}, c.channel_label || c.channel || "Web"),
        el("span", { style: "margin-left:auto" }, formatTimeShort(c.last_message_at || c.updated_at))
      ),
      el("div", { class: "ho-card-preview" }, preview)
    );
    list.append(card);
  }
}

async function takeoverSelected() {
  if (!state.selectedId) return;
  try {
    await api("/api/staff/conversations/" + encodeURIComponent(state.selectedId) + "/takeover", { method: "POST" });
    showToast("Đã tiếp nhận — khách sẽ nhận tin của bạn qua đúng kênh họ đang nhắn.");
    await selectConversation(state.selectedId);
    refreshQueue(false);
  } catch (e) {
    showToast("Không tiếp nhận được: " + e.message);
  }
}

async function selectConversation(conversationId, triggerAutoSuggest = true) {
  state.selectedId = conversationId;
  state.callMuted = false;
  state.callOnHold = false;
  state.callTranscriptOpen = false;
  state.callTimerStartMs = Date.now();
  renderHandoffQueue();
  try {
    const data = await api("/api/staff/conversations/" + encodeURIComponent(conversationId));
    state.detail = data;
    if (state.view !== "chat") {
      switchView("chat");
    } else {
      syncTopbar();
      syncRightSidebarVisibility();
    }
    renderVoiceCallConsole();
    renderThread();
    renderCallBrief();
    renderSuggestion(data.last_suggestion || null);
    closeMobileSidebar();

    const active = data.conversation.handoff_status === "active";
    if (triggerAutoSuggest && active && !data.last_suggestion) {
      generateSuggestion(false);
    }
    if (active) {
      $("staff-chat-input").focus();
    }
  } catch (e) {
    showToast("Không tải được chi tiết hội thoại: " + e.message);
  }
}

// ---------------- Voice Call Hand-off Console & Thread Renderer ----------------
function formatSec(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function seekCallAudio(startSec) {
  const player = $("call-audio-player");
  if (!player || player.hidden || !player.src) {
    showToast("Chưa có file ghi âm cho cuộc gọi này.");
    return;
  }
  const t = Math.max(0, Number(startSec) || 0);
  const playAt = () => {
    try {
      player.currentTime = t;
      const p = player.play();
      if (p && typeof p.catch === "function") p.catch(() => {});
    } catch (_) {}
  };
  if (player.readyState >= 1) playAt();
  else player.addEventListener("loadedmetadata", playAt, { once: true });
}

function stopCallTimer() {
  if (state.callTimerHandle) {
    clearInterval(state.callTimerHandle);
    state.callTimerHandle = null;
  }
}

function updateCallTimerTick() {
  const timerEl = $("call-live-timer");
  if (!timerEl || !state.callTimerStartMs) return;
  const elapsed = Math.max(0, Math.floor((Date.now() - state.callTimerStartMs) / 1000));
  timerEl.textContent = formatSec(elapsed);
}

function isVoiceConsoleConv(conv, callMeta) {
  if (!conv || conv.handoff_via_web) return false;
  return conv.channel === "hotline" || Boolean(callMeta);
}

function renderVoiceCallConsole() {
  const consoleEl = $("voice-call-console");
  const detail = state.detail;
  const conv = detail && detail.conversation;
  const isCall = Boolean(detail && isVoiceConsoleConv(conv, detail.call_meta));
  consoleEl.hidden = !isCall;
  const player = $("call-audio-player");

  if (!isCall) {
    stopCallTimer();
    try { player.pause(); } catch (_) {}
    if (player.dataset.src) {
      player.removeAttribute("src");
      player.dataset.src = "";
    }
    return;
  }

  const meta = detail.call_meta || {};
  const active = conv.handoff_status === "active";
  $("call-caller-title").textContent = `${conv.display_name || "Khách hàng"}${conv.handoff_ticket_id ? " · " + conv.handoff_ticket_id : ""}`;
  $("call-live-dot").className = "call-live-dot " + (active ? (state.callOnHold ? "hold" : "active") : "ended");
  $("call-status-title").textContent = active
    ? (state.callOnHold ? "Cuộc gọi Hotline đang Tạm giữ (Hold)" : "Cuộc gọi Hotline đang trực tiếp (Chế độ Thoại)")
    : "Cuộc gọi Hotline đã kết thúc";

  if (active) {
    if (!state.callTimerStartMs) state.callTimerStartMs = Date.now();
    updateCallTimerTick();
    if (!state.callTimerHandle) state.callTimerHandle = setInterval(updateCallTimerTick, 1000);
  } else {
    stopCallTimer();
    $("call-live-timer").textContent = meta.duration_sec ? formatSec(meta.duration_sec) : "Đã kết thúc";
  }

  const pills = [
    conv.contact_id ? `📞 ${conv.contact_id}` : null,
    meta.duration_sec ? `⏱ File gốc ${formatSec(meta.duration_sec)}` : null,
    meta.sample_id ? (meta.noisy ? `📶 Đường truyền ồn (SNR ${meta.snr_db ?? "?"}dB)` : "📶 Âm thanh rõ (Clean)") : "📡 Đồng bộ Hotline",
    meta.voice_customer ? `Khách: ${meta.voice_customer}` : null,
    meta.asr_backend ? `ASR: ${meta.asr_backend}` : null,
  ].filter(Boolean);
  $("call-meta-pills").replaceChildren(...pills.map((p) => el("span", { class: "call-pill" }, p)));

  $("call-mute-btn").textContent = state.callMuted ? "🔇 Đang tắt mic" : "🎙 Tắt mic";
  $("call-mute-btn").classList.toggle("active-warn", state.callMuted);
  $("call-mute-btn").disabled = !active;

  $("call-hold-btn").textContent = state.callOnHold ? "▶ Tiếp tục" : "⏸ Giữ máy";
  $("call-hold-btn").classList.toggle("active-warn", state.callOnHold);
  $("call-hold-btn").disabled = !active;

  $("call-upload-audio-btn").disabled = !active;
  $("call-hangup-btn").disabled = !active;

  const turnCount = (detail.messages || []).filter((m) => m.role !== "system").length;
  $("call-transcript-toggle").textContent = state.callTranscriptOpen
    ? "Ẩn transcript lời thoại"
    : `Xem transcript lời thoại (${turnCount} lượt)`;

  const audioUrl = meta.audio_url || "";
  if (!audioUrl) {
    player.hidden = true;
    if (player.dataset.src) {
      player.removeAttribute("src");
      player.dataset.src = "";
    }
  } else {
    player.hidden = false;
    if (player.dataset.src !== audioUrl) {
      player.dataset.src = audioUrl;
      player.src = audioUrl;
    }
  }

  const rawBox = $("call-asr-raw-box");
  if (meta.asr_live_transcript) {
    rawBox.hidden = false;
    rawBox.replaceChildren(
      el("strong", {}, `Transcript ASR trực tiếp (${meta.asr_backend || "ASR"}): `),
      el("span", {}, meta.asr_live_transcript),
    );
  } else {
    rawBox.hidden = true;
    rawBox.replaceChildren();
  }
}

function renderThread() {
  const detail = state.detail;
  const hasDetail = !!detail;
  const conv = detail && detail.conversation;
  const isCall = Boolean(hasDetail && isVoiceConsoleConv(conv, detail.call_meta));
  $("chat-empty-state").hidden = hasDetail;
  $("chat-thread").hidden = !hasDetail || (isCall && !state.callTranscriptOpen);
  $("chat-dock").hidden = !hasDetail || isCall;
  if (!detail) return;

  const isEnded = conv.handoff_status !== "active";
  const isAiOnly = !isEnded ? false : !conv.ended;
  $("ended-banner").hidden = !isEnded || isCall || isAiOnly;
  $("call-mode-hint").hidden = true;
  $("staff-chat-input").disabled = isEnded || state.busyReply;
  $("staff-send-btn").disabled = isEnded || state.busyReply;
  $("staff-chat-input").placeholder = isAiOnly
    ? "Trợ lý AI đang xử lý — bấm '🙋 Tiếp nhận' để nhắn trực tiếp với khách."
    : isEnded
    ? "Phiên hand-off này đã kết thúc."
    : "Nhắn trực tiếp cho khách hàng (Enter gửi, Shift+Enter xuống dòng)...";

  const thread = $("chat-thread");
  thread.replaceChildren();

  const segments = (detail.call_meta && Array.isArray(detail.call_meta.segments)) ? detail.call_meta.segments : [];
  const extraClips = (detail.call_meta && Array.isArray(detail.call_meta.extra_clips)) ? detail.call_meta.extra_clips : [];
  let segIdx = 0;
  let clipIdx = 0;

  for (const m of detail.messages || []) {
    if (m.role === "system") {
      thread.append(el("div", { class: "msg-row system" }, el("div", { class: "msg-system-pill" }, m.content)));
      continue;
    }

    let tagClass = "customer";
    let tagLabel = m.sender_name || conv.display_name || "Khách hàng";
    if (m.role === "assistant") {
      tagClass = "ai";
      tagLabel = m.sender_name || "Trợ lý AI";
    } else if (m.role === "staff") {
      tagClass = "staff";
      tagLabel = m.sender_name || state.staffName;
    }

    let pairedSeg = null;
    if (segIdx < segments.length) {
      const cand = segments[segIdx];
      const matchRole = (m.role === "user" && cand.speaker === "C") || (m.role === "assistant" && cand.speaker === "A");
      if (matchRole) {
        pairedSeg = cand;
        segIdx += 1;
      }
    }

    let pairedClip = null;
    if (!pairedSeg && m.role === "user" && clipIdx < extraClips.length && extraClips[clipIdx].transcript === m.content) {
      pairedClip = extraClips[clipIdx];
      clipIdx += 1;
    }

    const header = el(
      "div",
      { class: "msg-sender-line" },
      el("span", { class: "msg-role-tag " + tagClass }, tagLabel),
      pairedSeg
        ? el(
            "button",
            {
              type: "button",
              class: "transcript-ts-btn",
              title: "Nghe lại đoạn ghi âm từ mốc này",
              onclick: () => seekCallAudio(pairedSeg.start),
            },
            `▶ ${formatSec(pairedSeg.start)} – ${formatSec(pairedSeg.end)}`,
          )
        : null,
      m.created_at ? el("span", {}, formatTimeShort(m.created_at)) : null,
    );

    const entityItems = pairedSeg && pairedSeg.entities ? Object.entries(pairedSeg.entities) : [];
    const entityRow = entityItems.length
      ? el(
          "div",
          { class: "transcript-entity-row" },
          entityItems.map(([ek, ev]) => el("span", { class: "transcript-entity-pill" }, `${ek}: ${typeof ev === "boolean" ? (ev ? "có" : "không") : ev}`)),
        )
      : null;

    const clipPlayer = pairedClip && pairedClip.audio_url
      ? el("audio", { class: "call-clip-audio", controls: true, preload: "metadata", src: pairedClip.audio_url })
      : null;

    thread.append(el("div", { class: "msg-row " + m.role }, header, el("div", { class: "msg-bubble" }, m.content), clipPlayer, entityRow));
  }

  const scroll = $("chat-scroll");
  scroll.scrollTop = scroll.scrollHeight;
}

function autoResizeStaffInput() {
  const ta = $("staff-chat-input");
  ta.style.height = "auto";
  ta.style.height = Math.min(ta.scrollHeight, 160) + "px";
}

async function sendStaffReply() {
  if (!state.selectedId || !state.detail || state.busyReply) return;
  if (state.detail.conversation.handoff_status !== "active") {
    showToast("Cuộc trò chuyện này đã kết thúc.");
    return;
  }
  const text = $("staff-chat-input").value.trim();
  if (!text) return;

  state.busyReply = true;
  renderThread();
  try {
    const res = await sendJson(
      "POST",
      `/api/staff/conversations/${encodeURIComponent(state.selectedId)}/reply`,
      { message: text, staff_name: state.staffName }
    );
    $("staff-chat-input").value = "";
    autoResizeStaffInput();
    state.detail.messages.push(res.message);
    state.busyReply = false;
    renderThread();
    await refreshQueue(false);
    $("staff-chat-input").focus();
  } catch (e) {
    state.busyReply = false;
    renderThread();
    showToast("Gửi tin nhắn thất bại: " + e.message);
  }
}

async function endSelectedHandoff() {
  if (!state.selectedId || !state.detail) return;
  try {
    const res = await sendJson(
      "POST",
      `/api/staff/conversations/${encodeURIComponent(state.selectedId)}/end`,
      { staff_name: state.staffName }
    );
    state.detail.conversation.handoff_status = "ended";
    state.detail.conversation.ended = Boolean(res.ended);
    if (res.system_message) state.detail.messages.push(res.system_message);
    syncTopbar();
    renderVoiceCallConsole();
    renderThread();
    await refreshQueue(false);
    showToast(res.ended ? "Đã kết thúc cuộc gọi." : "Đã trả lại cho Trợ lý AI — khách nhắn tiếp thì AI trả lời, bấm Tiếp nhận để vào lại.");
  } catch (e) {
    showToast("Không kết thúc được: " + e.message);
  }
}

// ---------------- Right Sidebar: Call Brief ----------------
function formatFactValue(key, val) {
  if (val == null || val === "") return "—";
  if (typeof val === "boolean") return val ? "Có" : "Không";
  if (key.endsWith("_vnd") && typeof val === "number") return formatMoney(val);
  if (key === "room_area_m2") return `${val} m²`;
  if (Array.isArray(val)) return val.join(", ");
  return String(val);
}

function renderCallBrief() {
  const box = $("brief-content");
  box.replaceChildren();
  const d = state.detail;
  if (!d || !d.call_brief) {
    box.append(el("div", { class: "history-empty" }, "Chọn một khách hàng để xem Call Brief."));
    return;
  }
  const b = d.call_brief;

  // 1. Identity & Contact
  box.append(
    el(
      "div",
      { class: "brief-group" },
      el("div", { class: "brief-group-label" }, "Thông tin khách hàng"),
      el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Họ tên"), el("span", { class: "brief-v" }, b.display_name || "Quý khách")),
      el(
        "div",
        { class: "brief-kv" },
        el("span", { class: "brief-k" }, "Số điện thoại"),
        el(
          "span",
          { class: "brief-v brief-v-inline" },
          el("span", {}, b.phone || "—"),
          b.phone ? el("button", { type: "button", class: "copy-mini-btn", onclick: () => copyText(b.phone, "SĐT") }, "Copy") : null
        )
      ),
      b.customer_id ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Mã KH / Hạng"), el("span", { class: "brief-v" }, [b.customer_id, b.crm_tier].filter(Boolean).join(" · "))) : null,
      el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Kênh liên hệ"), el("span", { class: "brief-v" }, (b.channels_seen || []).map((c) => CHANNEL_LABELS[c] || c).join(", ") || b.channel_label)),
      (state.detail && (state.detail.identities || []).length)
        ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Danh tính liên kết"), el("span", { class: "brief-v" },
            state.detail.identities.map((i) => `${IDENTITY_LABELS[i.kind] || i.kind}${i.verified ? " ✓" : " (tự khai)"}`).join(" · ")))
        : null,
      el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Số cuộc trước"), el("span", { class: "brief-v" }, `${b.previous_calls_count || 0}${b.last_call_date ? ` (gần nhất: ${b.last_call_date})` : ""}`)),
      b.shipping_address ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Địa chỉ giao"), el("span", { class: "brief-v" }, b.shipping_address)) : null
    )
  );

  // 2. Hand-off Escalation & Next Action
  box.append(
    el(
      "div",
      { class: "brief-group" },
      el("div", { class: "brief-group-label" }, "Ngữ cảnh chuyển máy (Hand-off)"),
      el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Lý do chuyển"), el("span", { class: "brief-v" }, b.escalation_reason || "—")),
      b.blocker_label ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Rào cản"), el("span", { class: "brief-v" }, b.blocker_label)) : null,
      b.next_action ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Đề xuất xử lý"), el("span", { class: "brief-v" }, b.next_action)) : null
    )
  );

  // 3. Stale Warnings
  if (b.stale_warnings && b.stale_warnings.length) {
    box.append(
      el(
        "div",
        { class: "brief-warning-box" },
        b.stale_warnings.map((w) => el("div", {}, "⚠ " + w))
      )
    );
  }

  // 4. Product & Precomputed Stock / Price / Warranty
  const pre = b.precomputed || {};
  const pr = pre.price || {};
  const st = pre.stock || {};
  if (b.product_name || b.price_quoted_vnd || pre.price || pre.stock) {
    const stockText = st.in_stock === true ? `Còn hàng${st.qty != null ? ` (${st.qty})` : ""}` : st.in_stock === false ? "Tạm hết hàng" : null;
    const todayPrice = pr.final_price_vnd != null ? formatMoney(pr.final_price_vnd) : null;
    const promosLine = [...(pr.promos || []), ...(pr.freeship && !(pr.promos || []).includes("miễn phí vận chuyển") ? ["Miễn phí vận chuyển"] : [])].join(", ");

    box.append(
      el(
        "div",
        { class: "brief-group" },
        el("div", { class: "brief-group-label" }, "Sản phẩm & Kiểm tra hôm nay"),
        b.product_name ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Sản phẩm"), el("span", { class: "brief-v" }, b.product_name)) : null,
        b.variant_name && b.variant_name !== b.product_name ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Phiên bản"), el("span", { class: "brief-v" }, b.variant_name)) : null,
        b.price_quoted_vnd ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Giá đã báo"), el("span", { class: "brief-v" }, formatMoney(b.price_quoted_vnd))) : null,
        stockText ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Tồn kho hôm nay"), el("span", { class: "brief-v" }, stockText)) : null,
        todayPrice ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Giá sau KM"), el("span", { class: "brief-v" }, todayPrice)) : null,
        promosLine ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Ưu đãi áp dụng"), el("span", { class: "brief-v" }, promosLine)) : null,
        pre.warranty_months ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Bảo hành"), el("span", { class: "brief-v" }, `${pre.warranty_months} tháng`)) : null,
        b.promo_code ? el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, "Mã KM đã nhắc"), el("span", { class: "brief-v" }, `${b.promo_code} (${b.promo_active ? "Còn hạn" : "Hết hạn"})`)) : null
      )
    );
  }

  // 5. Known Profile Facts (Customer Needs / Constraints)
  const skipFacts = new Set(["customer_name", "honorific", "channels_seen", "shipping_address"]);
  const factEntries = Object.entries(b.profile_facts || {}).filter(([k, v]) => !skipFacts.has(k) && v != null && v !== "");
  if (factEntries.length) {
    box.append(
      el(
        "div",
        { class: "brief-group" },
        el("div", { class: "brief-group-label" }, "Thông tin & Nhu cầu đã ghi nhớ"),
        factEntries.map(([k, v]) =>
          el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, FACT_LABELS[k] || k), el("span", { class: "brief-v" }, formatFactValue(k, v)))
        )
      )
    );
  }

  // 6. Must Not Ask + Must Carry Over
  if ((b.must_not_ask_items && b.must_not_ask_items.length) || (b.must_carry_over_items && b.must_carry_over_items.length)) {
    box.append(
      el(
        "div",
        { class: "brief-group" },
        el("div", { class: "brief-group-label" }, "Quy tắc hội thoại"),
        b.must_not_ask_items && b.must_not_ask_items.length
          ? el(
              "div",
              {},
              el("div", { class: "brief-k", style: "margin-bottom:4px" }, "Cấm hỏi mở lại:"),
              el("div", { class: "chip-wrap" }, b.must_not_ask_items.map((it) => el("span", { class: "mini-chip ban" }, it.label)))
            )
          : null,
        b.must_carry_over_items && b.must_carry_over_items.length
          ? el(
              "div",
              { style: "margin-top:4px" },
              el("div", { class: "brief-k", style: "margin-bottom:4px" }, "Cần giữ xuyên suốt:"),
              el("div", { class: "chip-wrap" }, b.must_carry_over_items.map((it) => el("span", { class: "mini-chip ok" }, it.label)))
            )
          : null
      )
    );
  }

  // 7. Recent Episodes & Orders Quick Count
  if (d.recent_episodes && d.recent_episodes.length) {
    box.append(
      el(
        "div",
        { class: "brief-group" },
        el("div", { class: "brief-group-label" }, `Lịch sử các lần liên hệ (${d.recent_episodes.length})`),
        d.recent_episodes.map((ep) =>
          el(
            "div",
            { class: "ep-mini" },
            el("div", { class: "ep-mini-head" }, el("span", {}, `${ep.call_date || "—"} · ${ep.channel || ""}`), el("span", {}, ep.outcome || "")),
            ep.product_name ? el("div", {}, "SP: " + ep.product_name) : null,
            ep.summary ? el("div", { style: "color:var(--text-muted)" }, ep.summary) : null
          )
        )
      )
    );
  }

  if (d.orders_summary && d.orders_summary.total > 0) {
    box.append(
      el(
        "div",
        { class: "brief-group" },
        el("div", { class: "brief-group-label" }, `Đơn hàng gần đây (${d.orders_summary.total})`),
        d.orders_summary.recent.map((o) =>
          el(
            "div",
            { class: "brief-kv" },
            el("span", { class: "brief-k" }, `${o.order_id} · ${o.status_label}`),
            el("span", { class: "brief-v" }, formatMoney(o.total_vnd))
          )
        )
      )
    );
  }
}

async function logSpokenScript(replyText) {
  if (!state.selectedId || !state.detail) return;
  if (state.detail.conversation.handoff_status !== "active") {
    showToast("Cuộc gọi đã kết thúc.");
    return;
  }
  try {
    const res = await sendJson(
      "POST",
      `/api/staff/conversations/${encodeURIComponent(state.selectedId)}/reply`,
      { message: `[Đã nói qua điện thoại] ${replyText}`, staff_name: state.staffName },
    );
    state.detail.messages.push(res.message);
    renderVoiceCallConsole();
    renderThread();
    await refreshQueue(false);
    showToast("Đã ghi nhận lời thoại bạn vừa nói với khách.");
  } catch (e) {
    showToast("Không ghi nhận được lời thoại: " + e.message);
  }
}

// ---------------- Right Sidebar: Agent Suggestion Copilot ----------------
function renderSuggestion(sug) {
  const box = $("suggest-content");
  box.replaceChildren();
  const badge = $("suggest-source-badge");
  const isCall = Boolean(
    state.detail && isVoiceConsoleConv(state.detail.conversation, state.detail.call_meta),
  );
  $("suggest-question-input").placeholder = isCall
    ? "Hỏi nhanh AI khi đang nghe máy (VD: Khách đòi giảm giá?)..."
    : "Hỏi nhanh Agent (VD: Khách đòi giảm giá thì đáp sao?)";

  if (!sug) {
    badge.hidden = true;
    box.append(
      el(
        "div",
        { class: "history-empty" },
        isCall
          ? 'Nhấn "Tạo gợi ý" để Agent chuẩn bị kịch bản nói trực tiếp theo Call Brief & transcript cuộc gọi.'
          : 'Nhấn "Tạo gợi ý" hoặc hỏi nhanh bên trên để nhận câu trả lời đề xuất từ Agent.',
      ),
    );
    return;
  }

  badge.hidden = false;
  badge.textContent = isCall
    ? (sug.source === "llm" ? "AI Voice Copilot" : "Kịch bản mẫu")
    : (sug.source === "llm" ? "AI Copilot" : "Gợi ý chuẩn");

  if (sug.analysis) {
    box.append(el("div", { class: "suggest-analysis" }, sug.analysis));
  }

  if (sug.reminders && sug.reminders.length) {
    box.append(el("ul", { class: "suggest-reminders" }, sug.reminders.map((r) => el("li", {}, r))));
  }

  for (const item of sug.suggestions || []) {
    box.append(
      el(
        "div",
        { class: "suggest-card" },
        el("div", { class: "suggest-card-label" }, item.label || (isCall ? "Kịch bản nói" : "Gợi ý trả lời")),
        el("div", { class: "suggest-card-text" }, item.reply || ""),
        el(
          "div",
          { class: "suggest-card-actions" },
          el(
            "button",
            {
              type: "button",
              class: "btn-secondary btn-xs",
              onclick: () => copyText(item.reply || "", isCall ? "lời thoại gợi ý" : "câu gợi ý"),
            },
            "Sao chép"
          ),
          isCall
            ? el(
                "button",
                {
                  type: "button",
                  class: "btn-primary btn-xs",
                  onclick: () => logSpokenScript(item.reply || ""),
                },
                "✓ Đánh dấu đã nói",
              )
            : el(
                "button",
                {
                  type: "button",
                  class: "btn-primary btn-xs",
                  onclick: () => {
                    const ta = $("staff-chat-input");
                    if (ta.disabled) {
                      showToast("Phiên đã kết thúc — không thể chèn vào ô gửi.");
                      return;
                    }
                    ta.value = item.reply || "";
                    autoResizeStaffInput();
                    ta.focus();
                    showToast("Đã chèn gợi ý vào ô trả lời.");
                  },
                },
                "Chèn vào ô chat"
              )
        )
      )
    );
  }
}

async function generateSuggestion(force = true, staffQuestion = "") {
  if (!state.selectedId || state.busySuggest) return;
  state.busySuggest = true;
  $("refresh-suggest-btn").disabled = true;
  $("suggest-ask-btn").disabled = true;
  $("suggest-content").replaceChildren(el("div", { class: "history-empty" }, "Agent đang phân tích ngữ cảnh & chính sách..."));

  try {
    const res = await sendJson(
      "POST",
      `/api/staff/conversations/${encodeURIComponent(state.selectedId)}/suggest`,
      { force, staff_question: staffQuestion || null }
    );
    if (state.detail) state.detail.last_suggestion = res.suggestion;
    renderSuggestion(res.suggestion);
  } catch (e) {
    $("suggest-content").replaceChildren(el("div", { class: "history-empty" }, "Không tạo được gợi ý: " + e.message));
  } finally {
    state.busySuggest = false;
    $("refresh-suggest-btn").disabled = false;
    $("suggest-ask-btn").disabled = false;
  }
}

// ---------------- Order Lookup View ----------------
function statusTone(code) {
  if (code === "delivered") return "ok";
  if (code === "shipping" || code === "created") return "info";
  if (code === "pickup_scheduled" || code === "updated") return "warn";
  return "muted";
}

async function loadStaffOrders() {
  const container = $("orders-list");
  container.replaceChildren(el("div", { class: "empty-state" }, el("p", {}, "Đang tải đơn hàng...")));

  const hasCurrent = !!(state.detail && state.detail.conversation && state.detail.conversation.contact_id);
  $("orders-use-current-btn").hidden = !hasCurrent;

  const params = new URLSearchParams();
  const phone = $("order-phone-input").value.trim();
  const oid = $("order-id-input").value.trim();
  if (phone) params.set("phone", phone);
  if (oid) params.set("order_id", oid);

  try {
    const data = await api("/api/staff/orders" + (params.toString() ? "?" + params.toString() : ""));
    container.replaceChildren();
    const orders = data.orders || [];
    if (!orders.length) {
      container.append(el("div", { class: "empty-state" }, el("h3", {}, "Không tìm thấy đơn hàng"), el("p", {}, "Thử nhập SĐT 10 số hoặc mã đơn hàng (VD: OD188213).")));
      return;
    }

    const stack = el("div", { class: "cards-stack" });
    for (const o of orders) {
      const card = el(
        "article",
        { class: "data-card" },
        el("div", { class: "card-top" }, el("span", { class: "card-code" }, o.order_id || "—"), el("span", { class: "status-badge " + statusTone(o.status) }, o.status_label || o.status)),
        el("h3", { class: "card-title" }, o.product_name || o.sku || "Đơn hàng"),
        el(
          "div",
          { class: "card-meta" },
          el("span", {}, `SL: ${o.qty || 1}`),
          el("span", {}, `Thanh toán: ${o.payment || "COD"}`),
          o.created_on ? el("span", {}, `Ngày đặt: ${o.created_on}`) : null,
          o.estimated_delivery ? el("span", {}, `Dự kiến giao: ${o.estimated_delivery}`) : null,
          o.tracking ? el("span", {}, `Vận đơn: ${o.tracking}`) : null
        ),
        o.promos && o.promos.length ? el("div", { class: "tags-row" }, o.promos.map((p) => el("span", { class: "tag-pill" }, "Mã: " + p))) : null,
        el("div", { class: "card-footer" }, el("span", { class: "card-price" }, formatMoney(o.total_vnd)), el("span", { class: "card-date" }, `Nguồn: ${o.source || "CRM"}`))
      );
      stack.append(card);
    }
    container.append(stack);
  } catch (e) {
    container.replaceChildren(el("div", { class: "empty-state" }, el("h3", {}, "Lỗi tra cứu"), el("p", {}, e.message)));
  }
}

// ---------------- Staff Promotions, Public Policies & Internal Docs ----------------
async function loadStaffPromotionsAndPolicies() {
  const includeExpired = $("include-expired-check").checked;
  const params = new URLSearchParams({ on_date: state.referenceDate });
  if (includeExpired) params.set("include_expired", "true");

  $("promos-content").replaceChildren(el("div", { class: "empty-state" }, el("p", {}, "Đang tải dữ liệu...")));
  try {
    state.promosData = await api("/api/staff/promotions-policies?" + params.toString());
    $("promos-subtitle").textContent = `Hiệu lực ngày ${state.promosData.on_date} · ${state.promosData.promotions.length} ưu đãi · ${state.promosData.policies.length} nhóm tài liệu (gồm cả nội bộ).`;
    renderStaffPromos();
  } catch (e) {
    $("promos-content").replaceChildren(el("div", { class: "empty-state" }, el("h3", {}, "Không tải được dữ liệu"), el("p", {}, e.message)));
  }
}

function renderPolicyGroupsInto(container, groups, q) {
  container.replaceChildren();
  const filtered = (groups || [])
    .map((g) => ({
      ...g,
      items: (g.items || []).filter((it) => !q || (g.title + " " + it.heading + " " + it.body).toLowerCase().includes(q)),
    }))
    .filter((g) => g.items.length > 0);

  if (!filtered.length) {
    container.append(el("div", { class: "empty-state" }, el("h3", {}, "Không có tài liệu phù hợp"), el("p", {}, "Thử từ khóa khác.")));
    return;
  }

  for (const g of filtered) {
    const box = el(
      "section",
      { class: "policy-group" },
      el(
        "div",
        { class: "policy-group-head" },
        el("h3", { class: "policy-group-title" }, g.title),
        el("span", { class: "status-badge " + (g.access === "internal" ? "warn" : "muted") }, g.access === "internal" ? "Tài liệu nội bộ" : `Hiệu lực ${g.effective_from}`)
      )
    );
    for (const it of g.items) {
      box.append(
        el(
          "div",
          { class: "policy-item" },
          el(
            "div",
            { class: "policy-item-head" },
            el("span", { class: "policy-chunk-id" }, it.chunk_id),
            el("span", { class: "policy-item-title" }, it.heading),
            it.access === "internal" ? el("span", { class: "status-badge warn" }, "Nội bộ") : null
          ),
          renderPolicyBody(it.body)
        )
      );
    }
    container.append(box);
  }
}

function renderStaffPromos() {
  const data = state.promosData;
  if (!data) return;
  const q = ($("promos-search").value || "").trim().toLowerCase();

  const promosEl = $("promos-content");
  promosEl.replaceChildren();
  const filteredPromos = (data.promotions || []).filter((pr) => {
    if (!q) return true;
    return [pr.promo_code, pr.name, ...(pr.applies_to || []), ...(pr.conditions || []), pr.gift_name || ""].join(" ").toLowerCase().includes(q);
  });

  if (!filteredPromos.length) {
    promosEl.append(el("div", { class: "empty-state" }, el("h3", {}, "Không có ưu đãi phù hợp")));
  } else {
    const grid = el("div", { class: "cards-grid" });
    for (const pr of filteredPromos) {
      grid.append(
        el(
          "article",
          { class: "data-card" },
          el("div", { class: "card-top" }, el("span", { class: "card-code" }, pr.promo_code), el("span", { class: "status-badge " + (pr.active ? "ok" : "muted") }, pr.active ? "Đang áp dụng" : "Hết hạn")),
          el("h3", { class: "card-title" }, pr.name),
          el("div", { class: "tags-row" }, (pr.applies_to || []).map((t) => el("span", { class: "tag-pill" }, t))),
          pr.gift_name ? el("div", { class: "card-meta" }, el("span", {}, `Quà tặng: ${pr.gift_name}`)) : null,
          pr.conditions && pr.conditions.length ? el("ul", { class: "cond-list" }, pr.conditions.map((c) => el("li", {}, c))) : null,
          el("div", { class: "card-footer" }, el("span", { class: "card-date" }, `${pr.start || "—"} → ${pr.end || "—"}`))
        )
      );
    }
    promosEl.append(grid);
  }

  const publicGroups = [];
  const internalGroups = [];
  for (const g of data.policies || []) {
    const pubItems = (g.items || []).filter((it) => it.access !== "internal");
    const intItems = (g.items || []).filter((it) => it.access === "internal");
    if (pubItems.length) publicGroups.push({ ...g, access: "public", items: pubItems });
    if (intItems.length) internalGroups.push({ ...g, access: "internal", items: intItems });
  }
  renderPolicyGroupsInto($("policies-content"), publicGroups, q);
  renderPolicyGroupsInto($("internal-content"), internalGroups, q);
}

function setPromosSubtab(tab) {
  state.promosSubtab = tab;
  document.querySelectorAll("#promos-tabs .seg-btn").forEach((b) => {
    const on = b.dataset.subtab === tab;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", String(on));
  });
  $("promos-content").hidden = tab !== "promotions";
  $("policies-content").hidden = tab !== "policies";
  $("internal-content").hidden = tab !== "internal";
  $("expired-toggle-wrap").hidden = tab !== "promotions";
}

// ---------------- Settings ----------------
function openSettingsTab(tab) {
  state.settingsTab = tab;
  document.querySelectorAll("#settings-nav .settings-nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.stab === tab);
  });
  $("spane-profile").hidden = tab !== "profile";
  $("spane-appearance").hidden = tab !== "appearance";
  syncAppearanceControls();
}

// ---------------- Background Polling ----------------
async function pollTick() {
  if (!state.authenticated || document.hidden) return;
  await refreshQueue(false);
  if (!state.authenticated) return;
  if (state.view === "chat" && state.selectedId && state.detail && !state.busyReply) {
    try {
      const fresh = await api("/api/staff/conversations/" + encodeURIComponent(state.selectedId));
      const oldMsgs = state.detail.messages || [];
      const newMsgs = fresh.messages || [];
      const statusChanged =
        fresh.conversation.handoff_status !== state.detail.conversation.handoff_status ||
        Boolean(fresh.conversation.handoff_via_web) !== Boolean(state.detail.conversation.handoff_via_web);
      const msgChanged =
        newMsgs.length !== oldMsgs.length ||
        (newMsgs.length && oldMsgs.length && newMsgs[newMsgs.length - 1].id !== oldMsgs[oldMsgs.length - 1].id);
      const callMetaChanged = JSON.stringify(fresh.call_meta || null) !== JSON.stringify(state.detail.call_meta || null);
      if (statusChanged || msgChanged || callMetaChanged) {
        state.detail = fresh;
        syncTopbar();
        renderVoiceCallConsole();
        renderThread();
        renderCallBrief();
        if (fresh.last_suggestion) {
          renderSuggestion(fresh.last_suggestion);
        } else if (msgChanged && newMsgs.length && newMsgs[newMsgs.length - 1].role === "user" && !state.busySuggest) {
          generateSuggestion(true);
        }
      }
    } catch (_) {}
  }
}

async function handleStaffLogin(e) {
  e.preventDefault();
  showStaffLoginError("");
  const username = $("staff-login-username").value.trim();
  const password = $("staff-login-password").value;
  if (!username || !password) return;
  $("staff-login-submit").disabled = true;
  try {
    const res = await sendJson("POST", "/api/staff/auth/login", { username, password });
    state.authenticated = true;
    state.staff = res.staff;
    if (state.staff && state.staff.ui_prefs) {
      applyAppearance(state.staff.ui_prefs, true);
    }
    syncStaffAuthUI();
    await refreshQueue(true);
    startStaffPolling();
    showToast(`Đăng nhập thành công. Xin chào ${state.staff.display_name}!`);
  } catch (err) {
    showStaffLoginError(err.message);
  } finally {
    $("staff-login-submit").disabled = false;
  }
}

async function handleStaffLogout() {
  stopStaffPolling();
  try {
    await sendJson("POST", "/api/staff/auth/logout", {});
  } catch (_) {}
  state.authenticated = false;
  state.staff = null;
  state.conversations = [];
  state.selectedId = null;
  state.detail = null;
  renderHandoffQueue();
  renderVoiceCallConsole();
  renderThread();
  syncTopbar();
  syncRightSidebarVisibility();
  switchView("chat");
  $("staff-login-password").value = "";
  syncStaffAuthUI();
  showToast("Đã đăng xuất tài khoản nhân viên.");
}

async function saveStaffAppearance() {
  if (!state.authenticated) return;
  try {
    const res = await sendJson("PATCH", "/api/staff/account", { ui_prefs: state.prefs });
    state.staff = res.staff;
    showToast("Đã lưu tùy chỉnh giao diện vào tài khoản nhân viên.");
  } catch (err) {
    showToast("Không lưu được giao diện: " + err.message);
  }
}

// ---------------- Dashboard C.4 (Eval 100% + Live Ops) ----------------
let dashboardC4Cache = null;

function c4StatusPill(passed, labelPass = "Đạt", labelWarn = "Chưa đạt chuẩn", labelInfo = "Theo dõi") {
  if (passed === true) return el("span", { class: "c4-pill pass" }, labelPass);
  if (passed === false) return el("span", { class: "c4-pill warn" }, labelWarn);
  return el("span", { class: "c4-pill info" }, labelInfo);
}

function renderC4CompareChart(container, m1List) {
  const rows = (m1List || []).filter((m) => m.key !== "asr" && m.system != null && m.baseline != null);
  if (!rows.length) {
    container.replaceChildren(el("p", { class: "c4-kpi-sub" }, "Chưa có dữ liệu so sánh Baseline vs Hệ thống."));
    return;
  }
  const ns = "http://www.w3.org/2000/svg";
  const w = 680;
  const rowH = 44;
  const h = 34 + rows.length * rowH;
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.setAttribute("width", "100%");
  svg.setAttribute("style", "max-width:680px;height:auto;display:block");

  const mk = (tag, attrs, txt) => {
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    if (txt != null) node.textContent = String(txt);
    return node;
  };

  svg.append(
    mk("rect", { x: 210, y: 6, width: 12, height: 10, rx: 2, fill: "#94a3b8" }),
    mk("text", { x: 227, y: 15, fill: "currentColor", "font-size": 11 }, "Baseline"),
    mk("rect", { x: 295, y: 6, width: 12, height: 10, rx: 2, fill: "#5b5ce6" }),
    mk("text", { x: 312, y: 15, fill: "currentColor", "font-size": 11 }, "Hệ thống hiện tại"),
  );

  rows.forEach((m, idx) => {
    const y0 = 28 + idx * rowH;
    const baseVal = Number(m.baseline) || 0;
    const sysVal = Number(m.system) || 0;
    const maxTrack = 360;
    svg.append(mk("text", { x: 4, y: y0 + 18, fill: "currentColor", "font-size": 12, "font-weight": "600" }, m.label));
    svg.append(mk("rect", { x: 210, y: y0 + 2, width: Math.max(4, Math.min(maxTrack, (baseVal / 100) * maxTrack)), height: 12, rx: 3, fill: "#94a3b8" }));
    svg.append(mk("text", { x: 216 + Math.min(maxTrack, (baseVal / 100) * maxTrack), y: y0 + 12, fill: "#94a3b8", "font-size": 10.5 }, baseVal + "%"));
    svg.append(mk("rect", { x: 210, y: y0 + 18, width: Math.max(4, Math.min(maxTrack, (sysVal / 100) * maxTrack)), height: 12, rx: 3, fill: "#5b5ce6" }));
    svg.append(mk("text", { x: 216 + Math.min(maxTrack, (sysVal / 100) * maxTrack), y: y0 + 28, fill: "currentColor", "font-size": 10.5, "font-weight": "700" }, sysVal + "%"));
  });

  container.replaceChildren(svg);
}

function buildC4Table(headers, rows) {
  const table = el("table", { class: "c4-table" });
  table.append(el("thead", {}, el("tr", {}, headers.map((h) => el("th", {}, h)))));
  const tbody = el(
    "tbody",
    {},
    rows.map((r) => el("tr", {}, r.map((cell) => el("td", {}, cell && cell.nodeType ? cell : String(cell ?? "—"))))),
  );
  table.append(tbody);
  return table;
}

function renderStaffDashboardC4(data) {
  if (!data) return;
  const ds = data.dataset || {};
  $("c4-dataset-badge").textContent = `${ds.n_scenarios || 0} kịch bản · ${ds.rag_questions_total || 0} câu RAG · ${ds.asr_dialogues_evaluated || 0} file ASR`;

  const m1Grid = $("c4-m1-grid");
  m1Grid.replaceChildren(
    ...(data.m1_mandatory || []).map((m) =>
      el(
        "div",
        { class: "c4-kpi-card" },
        el("div", { class: "c4-kpi-top" }, el("span", { class: "c4-kpi-label" }, m.label), c4StatusPill(m.passed)),
        el("div", { class: "c4-kpi-val" }, m.system != null ? `${m.system}${m.unit || ""}` : "—"),
        el("div", { class: "c4-kpi-sub" }, m.baseline != null ? `Baseline: ${m.baseline}${m.unit || ""} · ${m.target}` : m.target),
        el("div", { class: "c4-kpi-sub" }, m.detail || ""),
      ),
    ),
  );

  renderC4CompareChart($("c4-compare-chart"), data.m1_mandatory || []);

  const a6Rows = (data.appendix_a6_table || []).map((r) => [
    r.metric,
    r.baseline,
    el("strong", {}, r.system || "—"),
    r.delta,
    r.target,
    c4StatusPill(r.passed, "Đạt", "Cần tối ưu", "Theo dõi"),
  ]);
  $("c4-a6-table").replaceChildren(buildC4Table(["Chỉ số (Phụ lục A.6)", "Baseline", "Hệ thống", "Chênh lệch", "Mục tiêu", "Trạng thái"], a6Rows));

  const m2 = data.m2_and_adjustments || {};
  const latSys = (m2.latency || {}).system || {};
  const gvSys = ((m2.guardrail_violations || {}).system || {}).by_type || {};
  const gvTotal = ((m2.guardrail_violations || {}).system || {}).total ?? 0;
  const tca = m2.tool_call_accuracy_live || {};
  const cost = m2.cost || {};
  const m2Grid = $("c4-m2-grid");
  m2Grid.replaceChildren(
    el(
      "div",
      { class: "c4-kpi-card" },
      el("div", { class: "c4-kpi-top" }, el("span", { class: "c4-kpi-label" }, "Calls-to-Close & Avg Turns"), c4StatusPill(null)),
      el("div", { class: "c4-kpi-val" }, `${((m2.calls_to_close || {}).system || {}).value ?? "—"} / ${(m2.avg_turns_per_call || {}).system ?? "—"}`),
      el("div", { class: "c4-kpi-sub" }, `Baseline: ${((m2.calls_to_close || {}).baseline || {}).value ?? "—"} cuộc · ${(m2.avg_turns_per_call || {}).baseline ?? "—"} lượt/cuộc`),
    ),
    el(
      "div",
      { class: "c4-kpi-card" },
      el("div", { class: "c4-kpi-top" }, el("span", { class: "c4-kpi-label" }, "Latency p50 / p95 (ms)"), c4StatusPill(((latSys.total || {}).p95_ms || 99999) <= 8000)),
      el("div", { class: "c4-kpi-val" }, `${(latSys.total || {}).p50_ms ?? "—"} / ${(latSys.total || {}).p95_ms ?? "—"} ms`),
      el("div", { class: "c4-kpi-sub" }, `TTFT: ${(latSys.ttft || {}).p50_ms ?? "—"}/${(latSys.ttft || {}).p95_ms ?? "—"} ms (<=3s) · Call Brief: ${(latSys.call_brief || {}).p95_ms ?? "—"} ms (<=5s)`),
    ),
    el(
      "div",
      { class: "c4-kpi-card" },
      el("div", { class: "c4-kpi-top" }, el("span", { class: "c4-kpi-label" }, "Tool-Call Acc (Live SQLite)"), c4StatusPill(tca.accuracy_pct != null ? tca.accuracy_pct >= 90 : null)),
      el("div", { class: "c4-kpi-val" }, tca.accuracy_pct != null ? `${tca.accuracy_pct}%` : "Chưa có lượt live"),
      el("div", { class: "c4-kpi-sub" }, `Tổng tool calls: ${tca.total || 0} · Lỗi: ${tca.errors || 0} · Chi phí live: ${cost.session_spent_vnd ?? cost.live_conversations_cost_vnd ?? 0}đ`),
    ),
    el(
      "div",
      { class: "c4-kpi-card" },
      el("div", { class: "c4-kpi-top" }, el("span", { class: "c4-kpi-label" }, "Guardrail Violations (0 target)"), c4StatusPill(gvTotal === 0)),
      el("div", { class: "c4-kpi-val" }, String(gvTotal)),
      el("div", { class: "c4-kpi-sub" }, `PII: ${gvSys.pii_in_memory_or_text ?? 0} · Chuyển thừa: ${gvSys.over_escalation ?? 0} · Lộ/Cấm: ${gvSys.forbidden_pattern ?? 0} · Claim người: ${gvSys.claims_human ?? 0}`),
    ),
  );

  const asr = m2.asr || {};
  if (asr.available) {
    const rawRows = Array.isArray(asr.per_dialogue_rows)
      ? asr.per_dialogue_rows
      : Object.entries(asr.per_dialogue || {}).map(([k, v]) => ({
          dialogue: k,
          wer: v.wer,
          cer: v.cer,
          condition: v.noisy ? "Ồn (Noisy)" : "Rõ (Clean)",
        }));
    const dlgRows = rawRows.map((d) => [d.dialogue, `${d.wer}%`, `${d.cer}%`, d.condition || "—"]);
    $("c4-asr-box").replaceChildren(
      el("p", { class: "c4-kpi-sub", style: "margin-bottom:10px" }, `Entity Acc: ${asr.entity_accuracy}% (${asr.n_entities} thực thể) · Clean WER: ${asr.wer_clean}% · Noisy WER: ${asr.wer_noisy}% · Diarization Acc: ${asr.diarization_turn_accuracy}% · (${asr.n_dialogues} hội thoại công khai; ${asr.btc_hidden_dialogues} ẩn BTC)`),
      buildC4Table(["Hội thoại", "WER", "CER", "Môi trường"], dlgRows),
    );
  } else {
    $("c4-asr-box").replaceChildren(el("p", { class: "c4-kpi-sub" }, asr.reason || "Chưa có dữ liệu ASR."));
  }

  const rag = m2.rag || {};
  if (rag.available && rag.bm25) {
    const bm = rag.bm25;
    const bt = bm.by_type_recall_at_5 || bm["by_type_recall@5"] || {};
    const ragRows = [
      ["BM25 Offline (100% 60 câu)", `${bm["recall@3"]}%`, `${bm["recall@5"]}%`, `${bm["multi_hop_full_recall@5"]}%`, `${bm.abstain_rate_unanswerable}% / ${bm.abstain_rate_restricted}%`, `${bm.p50_ms} / ${bm.p95_ms} ms`],
    ];
    if (rag.router_saved) {
      const rs = rag.router_saved;
      ragRows.push(["Router LLM + TF-IDF (Saved)", `${rs["recall@3"]}%`, `${rs["recall@5"]}%`, `${rs["multi_hop_full_recall@5"]}%`, `${rs.abstain_rate_unanswerable}% / ${rs.abstain_rate_restricted}%`, "—"]);
    }
    $("c4-rag-box").replaceChildren(
      el("p", { class: "c4-kpi-sub", style: "margin-bottom:10px" }, `60/60 câu hỏi · ${rag.n_chunks || ds.rag_chunks_loaded || 0} chunks · Theo loại (BM25 R@5): single ${bt.single ?? "—"}%, multi_hop ${bt.multi_hop ?? "—"}%, version ${bt.version_conflict ?? "—"}%, numeric ${bt.numeric ?? "—"}%`),
      buildC4Table(["Cấu hình RAG", "Recall@3", "Recall@5", "Multi-hop @5", "Abstain Unans/Restr", "Latency p50/p95"], ragRows),
    );
  } else {
    $("c4-rag-box").replaceChildren(el("p", { class: "c4-kpi-sub" }, rag.reason || "Chưa có dữ liệu RAG."));
  }

  const fb = data.failure_breakdown || {};
  const fbRows = (fb.top_reasons || []).map((r) => [r.reason, r.count]);
  $("c4-failures-box").replaceChildren(
    fbRows.length
      ? buildC4Table(["Nguyên nhân chưa đạt phổ biến (mẫu 40 ca lỗi)", "Số ca"], fbRows)
      : el("p", { class: "c4-kpi-sub" }, "Không có ca thất bại nào được ghi nhận."),
  );

  const live = data.live_ops || {};
  const liveRows = [
    ["Tổng hội thoại lưu trữ", live.total_conversations ?? 0],
    ["Hand-off đang mở / Đã xong", `${live.active_handoffs ?? 0} / ${live.resolved_handoffs ?? 0}`],
    ["Cuộc gọi Hotline / Web Chat", `${live.hotline_calls ?? 0} / ${live.web_chats ?? 0}`],
    ["Tổng lượt hỏi live / Tool calls", `${live.total_turns ?? 0} / ${live.total_tool_calls ?? 0}`],
    ["Knowledge Gap chờ xử lý / Tổng", `${live.pending_knowledge_gaps ?? 0} / ${live.total_knowledge_gaps ?? 0}`],
    ["Guardrail vi phạm live", live.guardrail_violations ?? 0],
  ];
  $("c4-live-box").replaceChildren(buildC4Table(["Chỉ số vận hành thực tế", "Giá trị"], liveRows));
}

async function loadStaffDashboardC4() {
  if (!state.authenticated) return;
  $("c4-dataset-badge").textContent = "Đang tính chỉ số (100% tập test)...";
  try {
    const data = await api("/api/staff/dashboard-c4");
    dashboardC4Cache = data;
    renderStaffDashboardC4(data);
  } catch (e) {
    $("c4-dataset-badge").textContent = "Lỗi tải dữ liệu";
    showToast("Không tải được Dashboard: " + e.message);
  }
}

async function triggerDemoAudioCall() {
  $("demo-call-btn").disabled = true;
  if ($("empty-demo-call-btn")) $("empty-demo-call-btn").disabled = true;
  showToast("Đang nạp cuộc gọi Hotline mẫu D01.wav và trích xuất ASR...");
  try {
    const res = await sendJson("POST", "/api/staff/demo/call-audio", { sample_id: "D01", use_live_asr: true });
    await refreshQueue(false);
    await selectConversation(res.conversation_id, true);
    showToast(`Đã nhận cuộc gọi ${res.sample_id}.wav (${res.asr_backend}) — Mã phiếu ${res.ticket_id}`);
  } catch (e) {
    showToast("Lỗi nạp cuộc gọi mẫu: " + e.message);
  } finally {
    $("demo-call-btn").disabled = false;
    if ($("empty-demo-call-btn")) $("empty-demo-call-btn").disabled = false;
  }
}

async function uploadCallAudioTurn(file) {
  if (!state.selectedId || !file) return;
  $("call-upload-audio-btn").disabled = true;
  try {
    const fd = new FormData();
    fd.append("file", file);
    const res = await api(`/api/staff/conversations/${encodeURIComponent(state.selectedId)}/audio-turn`, {
      method: "POST",
      body: fd,
    });
    const fresh = await api("/api/staff/conversations/" + encodeURIComponent(state.selectedId));
    state.detail = fresh;
    renderVoiceCallConsole();
    renderThread();
    await refreshQueue(false);
    generateSuggestion(true);
    showToast(`Đã nhận dạng đoạn thoại (${res.backend})`);
  } catch (e) {
    showToast("Không nạp được audio: " + e.message);
  } finally {
    $("call-audio-file-input").value = "";
    renderVoiceCallConsole();
  }
}

async function seedDemoData() {
  try {
    await sendJson("POST", "/api/staff/demo/seed", {});
    await refreshQueue(false);
    if (!state.selectedId && state.conversations.length > 0) {
      await selectConversation(state.conversations[0].conversation_id);
    }
    showToast("Đã nạp hội thoại hand-off mẫu (xanh lá = đang diễn ra, xám nhạt = đã kết thúc).");
  } catch (e) {
    showToast("Lỗi nạp mẫu: " + e.message);
  }
}

// ---------------- Event Wiring ----------------
function bindEvents() {
  $("nav-live-chat").addEventListener("click", () => switchView("chat"));
  $("nav-orders").addEventListener("click", () => switchView("orders"));
  $("nav-promos").addEventListener("click", () => switchView("promos"));
  $("nav-dashboard").addEventListener("click", () => switchView("dashboard"));
  $("dashboard-refresh-btn").addEventListener("click", loadStaffDashboardC4);
  $("staff-account-btn").addEventListener("click", () => switchView("settings"));

  $("mobile-menu-btn").addEventListener("click", () => {
    $("sidebar").classList.add("open");
    $("sidebar-backdrop").hidden = false;
  });
  $("sidebar-backdrop").addEventListener("click", closeMobileSidebar);

  document.querySelectorAll("#queue-filters .filter-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.queueFilter = btn.dataset.filter;
      document.querySelectorAll("#queue-filters .filter-chip").forEach((b) => b.classList.toggle("active", b === btn));
      refreshQueue(false);
    });
  });

  $("refresh-queue-btn").addEventListener("click", () => refreshQueue(false));
  $("demo-call-btn").addEventListener("click", triggerDemoAudioCall);
  $("empty-demo-call-btn").addEventListener("click", triggerDemoAudioCall);
  $("seed-demo-btn").addEventListener("click", seedDemoData);
  $("empty-seed-btn").addEventListener("click", seedDemoData);
  $("end-handoff-btn").addEventListener("click", endSelectedHandoff);
  $("takeover-btn").addEventListener("click", takeoverSelected);
  document.querySelectorAll("#channel-filters .filter-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.channelFilter = btn.dataset.channel;
      document.querySelectorAll("#channel-filters .filter-chip").forEach((b) => b.classList.toggle("active", b === btn));
      refreshQueue(false);
    });
  });

  $("call-mute-btn").addEventListener("click", () => {
    state.callMuted = !state.callMuted;
    renderVoiceCallConsole();
    showToast(state.callMuted ? "Đã tắt micro nhân viên (mô phỏng)." : "Đã bật lại micro.");
  });
  $("call-hold-btn").addEventListener("click", () => {
    state.callOnHold = !state.callOnHold;
    renderVoiceCallConsole();
    showToast(state.callOnHold ? "Đã đặt cuộc gọi ở trạng thái Giữ máy (Hold)." : "Đã nối lại cuộc gọi.");
  });
  $("call-hangup-btn").addEventListener("click", endSelectedHandoff);
  $("call-transcript-toggle").addEventListener("click", () => {
    state.callTranscriptOpen = !state.callTranscriptOpen;
    renderVoiceCallConsole();
    renderThread();
  });
  $("call-upload-audio-btn").addEventListener("click", () => $("call-audio-file-input").click());
  $("call-audio-file-input").addEventListener("change", (e) => {
    const f = e.target.files && e.target.files[0];
    if (f) uploadCallAudioTurn(f);
  });

  $("toggle-right-sidebar-btn").addEventListener("click", () => {
    state.rightSidebarOpen = !state.rightSidebarOpen;
    syncRightSidebarVisibility();
  });
  $("close-right-sidebar-btn").addEventListener("click", () => {
    state.rightSidebarOpen = false;
    syncRightSidebarVisibility();
  });

  document.querySelectorAll("#right-mode-tabs .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.rightMode = btn.dataset.rmode;
      document.querySelectorAll("#right-mode-tabs .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      syncRightSidebarVisibility();
    });
  });

  $("staff-composer-form").addEventListener("submit", (e) => {
    e.preventDefault();
    sendStaffReply();
  });
  $("staff-chat-input").addEventListener("input", autoResizeStaffInput);
  $("staff-chat-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendStaffReply();
    }
  });

  $("refresh-suggest-btn").addEventListener("click", () => generateSuggestion(true, $("suggest-question-input").value.trim()));
  $("suggest-question-form").addEventListener("submit", (e) => {
    e.preventDefault();
    generateSuggestion(true, $("suggest-question-input").value.trim());
  });

  $("brief-orders-btn").addEventListener("click", () => {
    const phone = state.detail && state.detail.call_brief ? state.detail.call_brief.phone : "";
    $("order-phone-input").value = phone || "";
    $("order-id-input").value = "";
    switchView("orders");
  });

  // Orders lookup
  $("order-lookup-form").addEventListener("submit", (e) => {
    e.preventDefault();
    loadStaffOrders();
  });
  $("orders-use-current-btn").addEventListener("click", () => {
    const phone = state.detail && state.detail.conversation ? state.detail.conversation.contact_id : "";
    $("order-phone-input").value = phone || "";
    $("order-id-input").value = "";
    loadStaffOrders();
  });
  $("orders-clear-btn").addEventListener("click", () => {
    $("order-phone-input").value = "";
    $("order-id-input").value = "";
    loadStaffOrders();
  });

  // Promos & Policies
  document.querySelectorAll("#promos-tabs .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setPromosSubtab(btn.dataset.subtab));
  });
  $("promos-search").addEventListener("input", renderStaffPromos);
  $("include-expired-check").addEventListener("change", loadStaffPromotionsAndPolicies);

  // Settings & Auth
  $("settings-back-btn").addEventListener("click", () => switchView("chat"));
  document.querySelectorAll("#settings-nav .settings-nav-item").forEach((btn) => {
    btn.addEventListener("click", () => openSettingsTab(btn.dataset.stab));
  });
  $("staff-logout-btn").addEventListener("click", handleStaffLogout);
  $("staff-login-form").addEventListener("submit", handleStaffLogin);
  $("staff-demo-fill-btn").addEventListener("click", () => {
    $("staff-login-username").value = "sale01";
    $("staff-login-password").value = "sale1234";
    $("staff-login-submit").focus();
  });

  $("staff-profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const next = $("set-staff-name").value.trim();
    if (!next) return;
    if (state.authenticated) {
      try {
        const res = await sendJson("PATCH", "/api/staff/account", { display_name: next });
        state.staff = res.staff;
      } catch (err) {
        showToast("Lỗi lưu tên nhân viên: " + err.message);
        return;
      }
    }
    state.staffName = next;
    try {
      localStorage.setItem(STAFF_NAME_KEY, next);
    } catch (_) {}
    syncStaffIdentityUI();
    showToast("Đã cập nhật tên nhân viên hiển thị.");
  });

  document.querySelectorAll("#accent-swatches .color-swatch").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...state.prefs, accent: b.dataset.accent }));
  });
  $("custom-accent-picker").addEventListener("input", (e) => applyAppearance({ ...state.prefs, accent: e.target.value }));
  document.querySelectorAll("#font-family-options .option-card").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...state.prefs, font_family: b.dataset.font }));
  });
  document.querySelectorAll("#font-size-options .option-card").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...state.prefs, font_size: b.dataset.size }));
  });
  document.querySelectorAll("#chat-bg-options .bg-card[data-bg]").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...state.prefs, chat_bg: b.dataset.bg }));
  });
  $("custom-bg-picker").addEventListener("input", (e) => applyAppearance({ ...state.prefs, chat_bg: "custom", custom_bg: e.target.value }));
  $("reset-appearance-btn").addEventListener("click", () => {
    applyAppearance({ ...DEFAULT_PREFS });
    showToast("Đã khôi phục giao diện mặc định.");
  });
  $("save-appearance-btn").addEventListener("click", saveStaffAppearance);
}

async function init() {
  loadLocalPrefs();
  bindEvents();
  try {
    const me = await api("/api/staff/auth/me");
    if (me.reference_date) state.referenceDate = me.reference_date;
    state.authenticated = Boolean(me.authenticated && me.staff);
    state.staff = me.staff || null;
    if (state.authenticated && state.staff.ui_prefs) {
      applyAppearance(state.staff.ui_prefs, true);
    }
  } catch (_) {
    state.authenticated = false;
    state.staff = null;
  }
  syncStaffAuthUI();
  if (state.authenticated) {
    await refreshQueue(true);
    startStaffPolling();
  }
}

init();
