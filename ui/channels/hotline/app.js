"use strict";

const $ = (id) => document.getElementById(id);
const PREFS_STORAGE_KEY = "harness_customer_ui_prefs_v2";

const DEFAULT_PREFS = {
  accent: "#e47911",
  font_family: "system",
  font_size: "md",
  chat_bg: "light",
  custom_bg: "#eaeded",
  lang: "vi",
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
  light: { bg: "#eaeded", theme: "light" },
  pure_black: { bg: "#000000", theme: "dark" },
  charcoal: { bg: "#121318", theme: "dark" },
  midnight: { bg: "#081020", theme: "dark" },
  plum: { bg: "#130b1c", theme: "dark" },
};

const I18N = {
  vi: {
    header_badge: "Hotline",
    nav_call: "📞 Cuộc gọi",
    nav_brief: "📋 Call Brief",
    nav_settings: "⚙️ Cài đặt",
    nav_channels: "Các kênh khác",
    nav_staff: "Nhân viên",
    call_title: "📞 Hotline Team4Shop",
    call_sub: "Giọng nói rảnh tay → ASR → Trợ lý AI → TTS (chuyển chat web khi hand-off)",
    quick_brief: "Xem Call Brief",
    dial_phone_label: "Số gọi đến (caller ID)",
    dial_name_label: "Tên khách (tuỳ chọn, khi số chưa có hồ sơ)",
    dial_submit: "📞 Gọi",
    call_hint: "Rảnh tay: cứ nói tự nhiên, ngừng ~0,7 giây là trợ lý trả lời. Nói chen lúc trợ lý đang nói thì trợ lý dừng lại.",
    hang_btn: "Cúp máy",
    brief_title: "Call Brief phiên tư vấn",
    brief_sub: "Tóm tắt cuộc hiện tại và lịch sử của hồ sơ đã được xác nhận.",
    refresh_btn: "Làm mới",
    back_call: "← Quay lại cuộc gọi",
    settings_title: "Cài đặt giao diện",
    settings_sub: "Tùy chỉnh màu sắc, phông chữ, cỡ chữ, nền trang và ngôn ngữ — đồng bộ với trang bán hàng.",
    set_accent: "Chỉnh sửa màu chủ đạo",
    set_font: "Phông chữ",
    set_size: "Cỡ chữ",
    set_bg: "Nền trang & khung gọi",
    set_lang: "Ngôn ngữ",
    set_preview: "Xem trước hội thoại",
    reset_btn: "Khôi phục mặc định",
    save_btn: "Lưu giao diện",
  },
  en: {
    header_badge: "Hotline",
    nav_call: "📞 Voice Call",
    nav_brief: "📋 Call Brief",
    nav_settings: "⚙️ Settings",
    nav_channels: "Other Channels",
    nav_staff: "Staff Portal",
    call_title: "📞 Team4Shop Hotline",
    call_sub: "Hands-free voice → ASR → AI Assistant → TTS (web hand-off)",
    quick_brief: "View Call Brief",
    dial_phone_label: "Caller Phone Number",
    dial_name_label: "Customer Name (optional for new numbers)",
    dial_submit: "📞 Call",
    call_hint: "Hands-free: speak naturally, pause ~0.7s for the assistant to reply. Speaking while playing interrupts audio.",
    hang_btn: "Hang up",
    brief_title: "Consultation Call Brief",
    brief_sub: "Summary of needs, products advised, and long-term memory across calls for this phone number.",
    refresh_btn: "Refresh",
    back_call: "← Back to Call",
    settings_title: "Appearance Settings",
    settings_sub: "Customize accent color, font, size, background theme, and language — synced with the storefront.",
    set_accent: "Accent Color",
    set_font: "Font Family",
    set_size: "Font Size",
    set_bg: "Page & Call Background",
    set_lang: "Language",
    set_preview: "Conversation Preview",
    reset_btn: "Reset Default",
    save_btn: "Save Theme",
  },
};

const VAD = { startMs: 80, specMs: 200, endSilenceMs: 700, preRollMs: 300, minSpeechMs: 200, fillerAfterMs: 1200, bargeMs: 180 };
let convId = null, micStream = null, ctx = null, proc = null, muted = false, handoffActive = false, currentPhone = "";
let callState = "idle"; // idle | listening | speaking | busy
const capture = new VoiceCapture(VAD);
let streamAbort = null;
const turns = new SerialVoiceQueue(turn => sendTurn(turn.frames, turn.rate, turn.tEnd, turn.draft), () => capture.speaking);
let playQueue = [], playing = null, playToken = 0, filler = null;
let spec = null;
let currentView = "call";
let currentPrefs = { ...DEFAULT_PREFS };
let toastTimer = null;

function t(key) {
  const lang = currentPrefs.lang === "en" ? "en" : "vi";
  return (I18N[lang] && I18N[lang][key]) || I18N.vi[key] || key;
}

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}

function buildEl(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k.startsWith("on") && typeof v === "function") n.addEventListener(k.slice(2), v);
    else n[k] = v;
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return n;
}

function showToast(msg) {
  const box = $("toast");
  box.textContent = msg;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    box.hidden = true;
  }, 3200);
}

function setStatus(text, kind) {
  $("status").textContent = text;
  $("dot").className = "dot " + (kind || "");
}

function addMsg(who, text, meta) {
  const m = el("div", "msg " + who, text);
  const tNode = el("span", "t", meta || "");
  m.append(tNode);
  $("thread").append(m);
  $("thread").scrollTop = $("thread").scrollHeight;
  return tNode;
}

async function api(path, opts) {
  const r = await fetch(path, { credentials: "same-origin", ...(opts || {}) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || ("Lỗi " + r.status));
  return data;
}

// ---------------- Theme, Appearance & View Navigation ----------------
function isLightHex(hex) {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex || "")) return true;
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  return 0.299 * r + 0.587 * g + 0.114 * b > 165;
}

function applyAppearance(prefs, persistLocal = true) {
  const p = { ...DEFAULT_PREFS, ...(prefs || {}) };
  currentPrefs = p;
  const root = document.documentElement;
  root.style.setProperty("--accent", p.accent || DEFAULT_PREFS.accent);
  root.style.setProperty("--font-family", FONT_MAP[p.font_family] || FONT_MAP.system);
  root.style.setProperty("--font-size", SIZE_MAP[p.font_size] || SIZE_MAP.md);

  let bgHex = "#eaeded";
  let theme = "light";
  if (p.chat_bg === "custom") {
    bgHex = p.custom_bg || "#eaeded";
    theme = isLightHex(bgHex) ? "light" : "dark";
  } else {
    const preset = BG_MAP[p.chat_bg] || BG_MAP.light;
    bgHex = preset.bg;
    theme = preset.theme;
  }
  root.style.setProperty("--bg-main", bgHex);
  root.setAttribute("data-theme", theme);
  root.lang = p.lang === "en" ? "en" : "vi";

  if (persistLocal) {
    try {
      localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(p));
    } catch (_) {}
  }
  syncAppearanceControls();
  applyLanguageUI();
}

function loadLocalPrefs() {
  try {
    const raw = localStorage.getItem(PREFS_STORAGE_KEY);
    if (raw) {
      applyAppearance(JSON.parse(raw), false);
      return;
    }
  } catch (_) {}
  applyAppearance(DEFAULT_PREFS, false);
}

function syncAppearanceControls() {
  const p = currentPrefs;
  document.querySelectorAll("#accent-swatches .color-swatch").forEach((b) => {
    b.classList.toggle("active", b.dataset.accent.toLowerCase() === (p.accent || "").toLowerCase());
  });
  $("custom-accent-picker").value = /^#[0-9a-fA-F]{6}$/.test(p.accent || "") ? p.accent : "#e47911";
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
  $("custom-bg-picker").value = /^#[0-9a-fA-F]{6}$/.test(p.custom_bg || "") ? p.custom_bg : "#eaeded";
  $("lang-vi-btn").classList.toggle("active", p.lang !== "en");
  $("lang-en-btn").classList.toggle("active", p.lang === "en");
}

function applyLanguageUI() {
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    node.textContent = t(node.dataset.i18n);
  });
}

async function persistPrefs(toastText) {
  applyAppearance(currentPrefs, true);
  try {
    await fetch("/api/customer/account", {
      method: "PATCH",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ui_prefs: currentPrefs }),
    });
  } catch (_) {}
  if (toastText) showToast(toastText);
}

function switchView(name) {
  currentView = name;
  $("view-call").hidden = name !== "call";
  $("view-brief").hidden = name !== "brief";
  $("view-settings").hidden = name !== "settings";
  $("nav-call-btn").classList.toggle("active", name === "call");
  $("nav-brief-btn").classList.toggle("active", name === "brief");
  $("nav-settings-btn").classList.toggle("active", name === "settings");
  if (name === "brief") {
    loadCallBrief();
  }
}

// ---------------- Call Brief View ----------------
const formatMoney = (v) => (typeof v === "number" && !Number.isNaN(v) ? v.toLocaleString("vi-VN") + "đ" : "—");

function renderCallBrief(data) {
  const box = $("brief-content");
  const b = (data && data.call_brief) || {};
  const episodes = (data && Array.isArray(data.recent_episodes)) ? data.recent_episodes : [];
  const kv = (label, val) => buildEl("div", { class: "brief-kv" }, buildEl("span", { class: "brief-k" }, label), buildEl("span", { class: "brief-v" }, val || "—"));

  const head = buildEl(
    "div",
    { class: "brief-card-head" },
    buildEl("h3", {}, data && data.has_history ? "Hồ sơ khách hàng từ Call Brief" : "Khách hàng mới (chưa có lịch sử trước đó)")
  );
  if (b.blocker_label || b.blocker) {
    head.append(buildEl("span", { class: "brief-pill" }, b.blocker_label || b.blocker));
  }

  const grid = buildEl(
    "div",
    { class: "brief-grid" },
    kv(currentPrefs.lang === "en" ? "Customer" : "Khách hàng", `${b.customer_name || "Quý khách"} (${b.honorific || "anh/chị"})`),
    kv(currentPrefs.lang === "en" ? "Phone" : "Số điện thoại", b.phone || (data && data.phone) || "—"),
    kv(currentPrefs.lang === "en" ? "Shipping Address" : "Địa chỉ giao hàng", b.shipping_address || "Chưa có địa chỉ giao hàng đầy đủ"),
    kv(currentPrefs.lang === "en" ? "Known Locality" : "Khu vực khách đã cung cấp", b.known_location || "Chưa cập nhật"),
    kv(currentPrefs.lang === "en" ? "Product Discussed" : "Sản phẩm quan tâm", b.product_name || b.product_advised || "Chưa xác định"),
    kv(currentPrefs.lang === "en" ? "Price Quoted" : "Giá đã báo", b.price_quoted_vnd != null ? formatMoney(b.price_quoted_vnd) : "—"),
    kv(currentPrefs.lang === "en" ? "Issue / Blocker" : "Vấn đề / Rào cản", (b.blocker_label || b.blocker || "Chưa ghi nhận") + ((b.history_context || {}).blocker_is_historical ? " (ghi nhận lần trước, cần xác nhận lại)" : ""))
  );

  const facts = b.profile_facts && typeof b.profile_facts === "object" ? b.profile_facts : {};
  for (const [fk, fv] of Object.entries(facts)) {
    if (fv == null || fv === "" || ["product_advised", "blocker", "customer_name", "honorific", "shipping_address", "known_location", "price_quoted_vnd"].includes(fk)) continue;
    const label = (b.fact_labels || {})[fk] || fk;
    const value = fk.endsWith("_vnd") && typeof fv === "number" ? formatMoney(fv) : Array.isArray(fv) ? fv.join(", ") : typeof fv === "object" ? JSON.stringify(fv) : String(fv);
    grid.append(kv(label, value));
  }

  const mainCard = buildEl("div", { class: "brief-card" }, head, grid);
  const historical = b.history_context || {};
  if (historical.pending_decision && !historical.blocker_is_historical) {
    grid.append(kv("Rào cản ghi nhận lần trước", `${historical.pending_decision} (${historical.recorded_on || "không rõ ngày"}; thông tin lịch sử)`));
  }

  if (b.suggested_opening) {
    mainCard.append(
      buildEl("div", { class: "brief-k", style: "margin-top:12px" }, currentPrefs.lang === "en" ? "Suggested Continuity Opening" : "Câu chào tiếp nối gợi ý"),
      buildEl("div", { class: "brief-kv", style: "margin-top:4px" }, buildEl("span", { class: "brief-v" }, b.suggested_opening))
    );
  }

  const mustNotAsk = Array.isArray(b.must_not_ask_items) ? b.must_not_ask_items : [];
  if (mustNotAsk.length) {
    mainCard.append(
      buildEl("div", { class: "brief-k", style: "margin-top:12px" }, currentPrefs.lang === "en" ? "Remembered Info (Do Not Re-ask)" : "Thông tin đã nhớ (Không hỏi lại)"),
      buildEl("div", { class: "brief-tags" }, mustNotAsk.map((it) => buildEl("span", { class: "brief-pill ok" }, it.label || it.key)))
    );
  }

  const mustCarry = Array.isArray(b.must_carry_over_items) ? b.must_carry_over_items : [];
  if (mustCarry.length) {
    mainCard.append(
      buildEl("div", { class: "brief-k", style: "margin-top:12px" }, currentPrefs.lang === "en" ? "Carry-Over Context" : "Ngữ cảnh mang sang nhân viên / phiên sau"),
      buildEl("div", { class: "brief-tags" }, mustCarry.map((it) => buildEl("span", { class: "brief-pill" }, it.label || it.key)))
    );
  }

  const epCard = buildEl(
    "div",
    { class: "brief-card" },
    buildEl("div", { class: "brief-card-head" }, buildEl("h3", {}, currentPrefs.lang === "en" ? "Long-Term Memory Episodes" : "Trí nhớ dài hạn theo phiên tư vấn"))
  );
  if (!episodes.length) {
    epCard.append(buildEl("p", { class: "panel-sub" }, currentPrefs.lang === "en" ? "No recorded episodic memory entries yet." : "Chưa có bản ghi trí nhớ dài hạn nào."));
  } else {
    const epList = buildEl("div", { class: "brief-grid" });
    for (const ep of episodes) {
      const priceText = ep.price_quoted_vnd != null ? ` · Báo giá: ${formatMoney(ep.price_quoted_vnd)}` : "";
      epList.append(
        buildEl(
          "div",
          { class: "brief-kv" },
          buildEl("span", { class: "brief-k" }, `${ep.call_date || "—"} · ${ep.channel || "hotline"} · ${ep.outcome || "—"}`),
          buildEl("span", { class: "brief-v" }, `${ep.customer_goal || "Tư vấn sản phẩm"}${ep.product_name ? " — " + ep.product_name : ""}${priceText}`),
          ep.summary ? buildEl("span", { class: "brief-k", style: "margin-top:4px" }, ep.summary) : null
        )
      );
    }
    epCard.append(epList);
  }

  box.replaceChildren(mainCard, epCard);
}

let briefLoadVersion = 0;

function updateCallBriefBanner(data) {
  const b = data.call_brief || {};
  const resolved = b.customer_id && !b.customer_id.startsWith("AMB-") && b.blocker !== "ambiguous_identity";
  $("brief").hidden = !resolved;
  if (resolved) {
    const parts = [b.customer_name || "Quý khách", `${b.previous_calls_count || 0} cuộc trước`];
    if (b.last_call_date) parts.push(`gần nhất ${b.last_call_date}`);
    if (b.product_name || b.product_advised) parts.push(b.product_name || b.product_advised);
    $("brief").textContent = "📋 Call Brief — " + parts.join(" · ") + " (bấm xem chi tiết)";
  }
}

async function loadCallBrief(options = {}) {
  const requestCall = options.conversationId ?? convId;
  const version = ++briefLoadVersion;
  const phone = (currentPhone || $("phone").value || "").trim();
  $("brief-phone-badge").textContent = phone || "—";
  const box = $("brief-content");
  if (!phone) {
    box.replaceChildren(buildEl("div", { class: "brief-card" }, buildEl("p", { class: "panel-sub" }, "Hãy nhập SĐT ở màn hình Cuộc gọi trước khi xem Call Brief.")));
    return;
  }
  if (!options.background) box.replaceChildren(buildEl("div", { class: "brief-card" }, buildEl("p", { class: "panel-sub" }, "Đang tải Call Brief...")));
  try {
    const q = new URLSearchParams({ phone });
    if (requestCall) q.set("conversation_id", requestCall);
    const data = await api("/api/call/brief?" + q.toString());
    if (convId !== requestCall || version !== briefLoadVersion) return;
    updateCallBriefBanner(data);
    renderCallBrief(data);
  } catch (e) {
    if (convId !== requestCall || version !== briefLoadVersion) return;
    box.replaceChildren(buildEl("div", { class: "brief-card" }, buildEl("p", { class: "panel-sub" }, "Không tải được Call Brief: " + e.message)));
  }
}

// ---------------- Handoff Card & Audio Queue ----------------
function showHandoffCard(ticketId, webUrl) {
  const card = $("handoff-card");
  const url = webUrl || (`/ui/customer/?phone=${encodeURIComponent(currentPhone)}&handoff=1`);
  const title = el("strong", "", `💬 Đã chuyển sang nhân viên hỗ trợ${ticketId ? " · " + ticketId : ""}`);
  const desc = el("div", "", `Đăng nhập trang web bằng SĐT ${currentPhone} để chat trực tiếp (đã chuyển sẵn nội dung cuộc gọi).`);
  const link = document.createElement("a");
  link.className = "btn call";
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = "💬 Mở trang web & chat với nhân viên";
  card.replaceChildren(title, desc, link);
  card.hidden = false;
}

function prepareAudio(item) {
  if (item.audio_b64 && !item.preparedAudio) {
    const audio = new Audio("data:" + item.audio_mime + ";base64," + item.audio_b64);
    audio.preload = "auto";
    audio.load();
    item.preparedAudio = audio;
  }
}

function playOne(item) {
  return new Promise(resolve => {
    let started = false;
    const onStart = () => { if (!started) { started = true; item.onStart?.(); } };
    const fallback = () => {
      const text = item.speech_text || item.text;
      if (started || !window.speechSynthesis || !text) { resolve(); return; }
      const u = new SpeechSynthesisUtterance(text);
      u.lang = "vi-VN"; u.onstart = onStart;
      playing = {stop: () => { speechSynthesis.cancel(); resolve(); }};
      u.onend = u.onerror = resolve;
      speechSynthesis.speak(u);
    };
    if (item.audio_b64) {
      prepareAudio(item);
      const audio = item.preparedAudio;
      playing = {stop: () => { audio.pause(); resolve(); }};
      audio.onplaying = onStart;
      audio.onended = resolve; audio.onerror = fallback;
      audio.play().catch(fallback);
    } else fallback();
  });
}

async function drain(token) {
  while (playQueue.length && token === playToken) {
    const item = playQueue.shift();
    await playOne(item);
    // A stale drain must not clear the next turn's playback state.
    if (token === playToken) playing = null;
  }
}

function enqueue(item) {
  prepareAudio(item); // Decode the next chunk while the current chunk plays.
  playQueue.push(item);
  if (!playing && playQueue.length === 1) drain(playToken);
}

function stopSpeaking() {
  playToken++;
  playQueue = [];
  if (playing) playing.stop();
  playing = null;
}

const isPlaying = () => !!playing || playQueue.length > 0;

// ---------------- Micro + VAD ----------------
async function openMic() {
  micStream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  ctx = new (window.AudioContext || window.webkitAudioContext)();
  const src = ctx.createMediaStreamSource(micStream);
  proc = ctx.createScriptProcessor(2048, 1, 1);
  proc.onaudioprocess = (e) => onFrame(e.inputBuffer.getChannelData(0));
  src.connect(proc);
  proc.connect(ctx.destination);
}

function closeMic() {
  if (proc) { proc.disconnect(); proc = null; }
  if (ctx) { ctx.close(); ctx = null; }
  if (micStream) { micStream.getTracks().forEach((tr) => tr.stop()); micStream = null; }
}

function onFrame(input) {
  if (!convId || muted) return;
  const event = capture.accept(input, ctx.sampleRate, isPlaying(), !turns.busy && !turns.pending.length);
  $("level").style.width = Math.min(100, event.rms / (event.on * 2) * 100) + "%";
  if (event.started) {
    // Stop stale speech, but let the server finish/record any already-started action.
    if (turns.busy || isPlaying()) stopSpeaking();
    callState = "speaking";
    setStatus(turns.busy ? "Đang giữ lời nói thêm của khách…" : "Đang nghe khách nói…", "rec");
  }
  if (event.cancelSpeculation && spec) abortSpec();
  if (event.speculate) spec = speculate(event.speculate, ctx.sampleRate);
  if (event.discarded) { callState = turns.busy ? "busy" : "listening"; turns.drain(); }
  if (event.utterance) {
    const draft = spec; spec = null;
    callState = "busy";
    turns.enqueue({frames: event.utterance, rate: ctx.sampleRate, tEnd: performance.now(), draft});
    if (turns.pending.length) setStatus("Đã giữ lời nói thêm — đang chờ xử lý tiếp", "busy");
  }
}

function speculate(frames, rate) {
  const fd = new FormData();
  fd.append("file", toWav16k(frames, rate), "spec.wav");
  return fetch(`/api/call/${encodeURIComponent(convId)}/speculate`, { method: "POST", body: fd })
    .then((r) => (r.ok ? r.json() : {})).then((j) => j.draft_id || null).catch(() => null);
}

function abortSpec() {
  spec = null;
  fetch(`/api/call/${encodeURIComponent(convId)}/speculate/abort`, { method: "POST" }).catch(() => {});
}

function toWav16k(frames, rate) {
  const total = frames.reduce((n, f) => n + f.length, 0);
  const all = new Float32Array(total);
  let o = 0;
  for (const f of frames) { all.set(f, o); o += f.length; }
  const ratio = rate / 16000, n = Math.floor(total / ratio);
  const pcm = new Int16Array(n);
  for (let i = 0; i < n; i++) {
    const a = Math.floor(i * ratio), b = Math.min(total, Math.floor((i + 1) * ratio));
    let s = 0;
    for (let j = a; j < b; j++) s += all[j];
    const v = Math.max(-1, Math.min(1, s / Math.max(1, b - a)));
    pcm[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
  }
  const buf = new ArrayBuffer(44 + pcm.length * 2), dv = new DataView(buf);
  const w = (off, str) => { for (let i = 0; i < str.length; i++) dv.setUint8(off + i, str.charCodeAt(i)); };
  w(0, "RIFF"); dv.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
  dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
  dv.setUint32(24, 16000, true); dv.setUint32(28, 32000, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true);
  w(36, "data"); dv.setUint32(40, pcm.length * 2, true);
  new Int16Array(buf, 44).set(pcm);
  return new Blob([buf], { type: "audio/wav" });
}

// ---------------- Turn Streaming ----------------
async function sendTurn(frames, rate, tEnd, draft) {
  setStatus("Đang nhận dạng giọng nói (Gipformer)…", "busy");
  const token = playToken, requestCall = convId;
  const controller = new AbortController(); streamAbort = controller;
  let firstAudioAt = null, firstKind = "", contentAt = null, fillerTimer = null, aiMeta = null, asrMs = 0, agentMs = 0, tts0 = 0;
  const markFirst = (kind) => { if (firstAudioAt === null) { firstAudioAt = performance.now(); firstKind = kind; } };
  fillerTimer = setTimeout(() => {
    if (filler && contentAt === null && token === playToken) enqueue({ ...filler, onStart: () => markFirst("câu đệm") });
  }, VAD.fillerAfterMs);
  const fmt = () => {
    if (!aiMeta) return;
    const parts = [`ASR ${asrMs} ms`, `Agent ${agentMs} ms`, `TTS cụm đầu ${tts0} ms`];
    if (firstAudioAt !== null) parts.push(`âm thanh đầu ${Math.round(firstAudioAt - tEnd)} ms (${firstKind})`);
    if (contentAt !== null) parts.push(`nội dung ${Math.round(contentAt - tEnd)} ms`);
    aiMeta.textContent = parts.join(" · ");
  };
  try {
    const fd = new FormData();
    fd.append("file", toWav16k(frames, rate), "turn.wav");
    const draftId = draft ? await draft : null;
    if (draftId) fd.append("draft_id", draftId);
    const r = await fetch(`/api/call/${encodeURIComponent(requestCall)}/turn_stream`, { method: "POST", body: fd, signal: controller.signal });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || ("Lỗi " + r.status));
    const reader = r.body.getReader(), dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (convId !== requestCall) { reader.cancel(); break; }
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let nl;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl).trim();
        buf = buf.slice(nl + 1);
        if (!line) continue;
        const ev = JSON.parse(line);
        if (ev.stage === "asr") {
          asrMs = ev.asr_ms;
          if (ev.transcript) {
            const meta = addMsg("me", ev.transcript, `ASR ${ev.asr_ms} ms`);
            if (ev.transcript_raw && ev.transcript_raw !== ev.transcript) meta.title = "Nghe được: " + ev.transcript_raw;
          }
          if (!capture.speaking) setStatus("Trợ lý đang xử lý (tra sản phẩm, giá, chính sách)…", "busy");
        } else if (ev.stage === "agent") {
          agentMs = ev.agent_ms;
          aiMeta = addMsg("ai", ev.answer, "");
          // The caller may only have introduced themselves in this turn.
          // Refresh the banner and full view once the turn has been saved.
          void loadCallBrief({ conversationId: requestCall, background: true });
          if (ev.handoff_active) {
            handoffActive = true;
            showHandoffCard(ev.handoff_ticket_id, ev.web_chat_url);
            setStatus("Đã chuyển sang nhân viên trên Web — mời đăng nhập bằng SĐT", "live");
          } else {
            if (!capture.speaking) setStatus("Trợ lý đang nói…", "live");
          }
        } else if (ev.stage === "audio") {
          if (ev.index === 0) tts0 = ev.tts_ms;
          if (token !== playToken) continue;
          enqueue({
            ...ev,
            onStart: () => {
              markFirst(ev.ack ? "câu xác nhận" : "nội dung");
              if (!ev.ack && contentAt === null) contentAt = performance.now();
              fmt();
            },
          });
        } else if (ev.stage === "error") {
          throw new Error(ev.detail);
        }
        fmt();
      }
    }
  } catch (err) {
    if (err.name !== "AbortError" && convId === requestCall) setStatus("Lỗi: " + err.message, "");
  } finally {
    clearTimeout(fillerTimer);
    if (convId !== requestCall) return;
    if (streamAbort === controller) streamAbort = null;
    if (!capture.speaking) callState = "listening";
    const wait = () => {
      if (convId !== requestCall) return;
      if (isPlaying()) return setTimeout(wait, 200);
      if (callState === "listening" && !turns.pending.length) {
        setStatus(handoffActive ? "Đã chuyển sang nhân viên trên Web — mời mở trang web bằng SĐT" : "Đang nghe máy — cứ nói tự nhiên", "live");
      }
    };
    wait();
  }
}

// ---------------- Event Wiring ----------------
async function checkStatus() {
  try {
    const s = await api("/api/call/status");
    const w = [];
    if (!s.asr) w.push("ASR Gipformer chưa sẵn sàng (thiếu model_ASR/).");
    if (!s.tts) w.push("TTS VieNeu chưa sẵn sàng — đang dùng giọng đọc của trình duyệt.");
    $("warn").textContent = w.join(" ");
  } catch (e) {
    $("warn").textContent = e.message;
  }
}

function bindEvents() {
  $("nav-call-btn").addEventListener("click", () => switchView("call"));
  $("nav-brief-btn").addEventListener("click", () => switchView("brief"));
  $("nav-settings-btn").addEventListener("click", () => switchView("settings"));
  $("quick-brief-btn").addEventListener("click", () => switchView("brief"));
  $("brief").addEventListener("click", () => switchView("brief"));
  $("brief-refresh-btn").addEventListener("click", loadCallBrief);
  $("brief-back-btn").addEventListener("click", () => switchView("call"));
  $("settings-back-btn").addEventListener("click", () => switchView("call"));

  // Appearance controls
  document.querySelectorAll("#accent-swatches .color-swatch").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...currentPrefs, accent: b.dataset.accent }, true));
  });
  $("custom-accent-picker").addEventListener("input", (e) => applyAppearance({ ...currentPrefs, accent: e.target.value }, true));

  document.querySelectorAll("#font-family-options .option-card").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...currentPrefs, font_family: b.dataset.font }, true));
  });
  document.querySelectorAll("#font-size-options .option-card").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...currentPrefs, font_size: b.dataset.size }, true));
  });
  document.querySelectorAll("#chat-bg-options .bg-card[data-bg]").forEach((b) => {
    b.addEventListener("click", () => applyAppearance({ ...currentPrefs, chat_bg: b.dataset.bg }, true));
  });
  $("custom-bg-picker").addEventListener("input", (e) => applyAppearance({ ...currentPrefs, chat_bg: "custom", custom_bg: e.target.value }, true));

  $("lang-vi-btn").addEventListener("click", () => {
    currentPrefs.lang = "vi";
    persistPrefs("Đã chuyển ngôn ngữ sang Tiếng Việt.");
  });
  $("lang-en-btn").addEventListener("click", () => {
    currentPrefs.lang = "en";
    persistPrefs("Language switched to English.");
  });

  $("reset-appearance-btn").addEventListener("click", () => {
    currentPrefs = { ...DEFAULT_PREFS };
    persistPrefs("Đã khôi phục giao diện mặc định.");
  });
  $("save-appearance-btn").addEventListener("click", () => {
    persistPrefs("Đã lưu giao diện đồng bộ với trang bán hàng!");
  });

  // Voice Call actions
  $("dial").addEventListener("submit", async (e) => {
    e.preventDefault();
    capture.reset(); turns.reset();
    handoffActive = false;
    currentPhone = $("phone").value.trim();
    $("handoff-card").hidden = true;
    $("call-btn").disabled = true;
    $("thread").replaceChildren();
    $("brief-content").replaceChildren();
    $("brief").hidden = true;
    setStatus("Đang kết nối…", "busy");
    try {
      await openMic();
      const res = await api("/api/call/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone: currentPhone, name: $("name").value.trim() || null }),
      });
      convId = res.conversation_id;
      api("/api/call/filler").then((f) => { filler = f; }).catch(() => {});
      if (res.has_history) {
        const b = res.brief;
        const parts = [`Khách cũ: ${b.customer_name || ""}`, `${b.previous_calls_count || 0} cuộc trước`];
        if (b.last_call_date) parts.push(`gần nhất ${b.last_call_date}`);
        if (b.product_advised) parts.push(`đã tư vấn ${b.product_advised}`);
        $("brief").textContent = "📋 Call Brief — " + parts.join(" · ") + " (bấm xem chi tiết)";
        $("brief").hidden = false;
      }
      $("dial").hidden = true;
      $("controls").hidden = false;
      addMsg("ai", res.greeting, res.has_history ? "Lời chào theo Call Brief" : "Lời chào");
      callState = "listening";
      setStatus("Trợ lý đang chào…", "live");
      enqueue({ ...res, text: res.greeting, onStart: () => {} });
    } catch (err) {
      closeMic();
      setStatus("Không gọi được: " + err.message, "");
      $("call-btn").disabled = false;
    }
  });

  $("mute").addEventListener("click", () => {
    muted = !muted;
    $("mute").textContent = muted ? "🎙️ Bật mic" : "🔇 Tắt mic";
    $("mute").setAttribute("aria-pressed", String(muted));
    if (muted) {
      callState = callState === "busy" ? "busy" : "listening";
      capture.reset();
      turns.drain();
      setStatus("Mic đang tắt", "");
    } else {
      setStatus("Đang nghe máy — cứ nói tự nhiên", "live");
    }
  });

  $("hang").addEventListener("click", async () => {
    stopSpeaking();
    if (streamAbort) streamAbort.abort();
    streamAbort = null; capture.reset(); turns.reset();
    closeMic();
    const id = convId;
    const keptHandoff = handoffActive;
    convId = null;
    callState = "idle";
    if (id) {
      try { await api(`/api/call/${encodeURIComponent(id)}/end`, { method: "POST" }); } catch (_) {}
    }
    $("controls").hidden = true;
    $("brief-content").replaceChildren();
    $("brief").hidden = true;
    $("dial").hidden = false;
    $("call-btn").disabled = false;
    setStatus(
      keptHandoff
        ? "Đã cúp máy Hotline — phiên hỗ trợ với nhân viên vẫn đang mở trên trang web"
        : "Đã cúp máy — có thể gọi lại và xác nhận tên để tiếp tục đúng hồ sơ",
      ""
    );
  });
}

function init() {
  loadLocalPrefs();
  bindEvents();
  checkStatus();
}

init();
