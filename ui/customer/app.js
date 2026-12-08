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
    nav_categories: "Ngành hàng",
    nav_orders: "Đơn hàng",
    nav_consult: "Liên hệ tư vấn",
    search_placeholder: "Tìm máy lọc không khí, giày chạy bộ, máy hút sữa...",
    login_short: "Đăng nhập",
    menu_login: "Đăng nhập / Đăng ký",
    menu_orders: "Lịch sử đơn hàng",
    menu_settings: "Cài đặt",
    menu_brief: "Call Brief",
    menu_language: "Ngôn ngữ",
    menu_logout: "Đăng xuất",
    brief_title: "Call Brief phiên tư vấn",
    brief_sub: "Tóm tắt nhu cầu, sản phẩm đã xem và ghi nhớ dài hạn từ các lần tư vấn của bạn.",
    brief_all_recent: "Phiên tư vấn gần nhất",
    brief_login_prompt: "Vui lòng đăng nhập bằng SĐT để xem Call Brief và ghi nhớ tư vấn.",
    brief_empty: "Chưa có dữ liệu Call Brief nào cho tài khoản này.",
    brief_loading: "Đang tải Call Brief...",
    guest_name: "Khách chưa đăng nhập",
    guest_sub: "Đăng nhập SĐT để mua hàng & tư vấn",
    sidebar_departments: "Ngành hàng",
    filter_deals: "Chỉ hiện sản phẩm ưu đãi",
    hero_kicker: "Ưu đãi chính hãng theo dữ liệu kho",
    hero_title: "Khám phá Gia dụng, Thời trang & Mẹ & Bé",
    hero_sub: "Giá giảm trực tiếp từ chương trình đang hiệu lực, miễn phí COD toàn bộ đơn và tư vấn AI theo ngữ cảnh thực tế.",
    back_showcase: "Xem nhóm nổi bật",
    back_store: "Quay lại cửa hàng",
    orders_title: "Lịch sử đơn hàng",
    orders_sub: "Xem toàn bộ đơn hàng của bạn đang xử lý hoặc đã giao thành công.",
    search_btn: "Tìm",
    refresh_btn: "Làm mới",
    drawer_title: "Tư vấn mua sắm",
    drawer_new: "Mới",
    landing_heading: "Bạn cần tư vấn sản phẩm nào?",
    freeze_text: "Hãy đăng ký / đăng nhập trước khi sử dụng",
    chat_placeholder_locked: "Hãy đăng ký / đăng nhập trước khi sử dụng...",
    chat_placeholder: "Hỏi trợ lý về sản phẩm, khuyến mãi, đơn hàng...",
    chat_placeholder_staff: "Nhắn trực tiếp với nhân viên bán hàng...",
    view_detail: "Xem chi tiết",
    ask_consult: "Hỏi tư vấn",
    see_all: "Xem thêm",
    in_stock: "Còn hàng",
    out_of_stock: "Hết hàng",
    set_account: "Thông tin tài khoản",
    set_purchased: "Đơn hàng đã mua",
    set_shipping: "Đơn hàng đang giao",
    set_appearance: "Chỉnh sửa giao diện",
    all_products: "Tất cả sản phẩm",
    deals_label: "Sản phẩm ưu đãi & giảm giá",
    products_unit: "sản phẩm",
    policy_box_title: "Chính sách đang áp dụng",
    showcase_deals: "Ưu đãi & Combo giá tốt",
    showcase_air: "Máy lọc không khí",
    showcase_cooling: "Quạt điện & Nồi chiên",
    showcase_water: "Máy lọc nước & Lõi lọc",
    showcase_fashion: "Thời trang & Giày thể thao",
    showcase_mombaby: "Chăm sóc Mẹ & Bé",
    menu_consult_history: "Lịch sử tư vấn",
    history_title: "Những lần tư vấn trước đó",
    history_back: "Quay lại chat",
    history_empty: "Bạn chưa có phiên tư vấn nào trước đó.",
    history_login_prompt: "Hãy đăng nhập để xem lại những lần tư vấn trước đó.",
    history_loading: "Đang tải danh sách tư vấn...",
    history_status_handoff: "Đang gặp NV",
    history_status_ended: "Đã kết thúc",
    history_status_open: "Đang mở",
    history_msgs_unit: "tin nhắn",
    history_delete_title: "Xóa phiên tư vấn",
    history_delete_confirm: "Xóa phiên tư vấn này khỏi lịch sử?",
    history_deleted_toast: "Đã xóa phiên tư vấn.",
    history_load_err: "Không tải được lịch sử tư vấn: ",
    history_open_err: "Không mở được phiên tư vấn: ",
  },
  en: {
    nav_categories: "Categories",
    nav_orders: "Orders",
    nav_consult: "Live Consultation",
    search_placeholder: "Search air purifiers, running shoes, baby gear...",
    login_short: "Sign in",
    menu_login: "Sign in / Register",
    menu_orders: "Order History",
    menu_settings: "Settings",
    menu_brief: "Call Brief",
    menu_language: "Language",
    menu_logout: "Sign out",
    brief_title: "Consultation Call Brief",
    brief_sub: "Summary of your needs, products discussed, and long-term consultation memory.",
    brief_all_recent: "Latest consultation session",
    brief_login_prompt: "Please sign in to view your Call Brief and consultation memory.",
    brief_empty: "No Call Brief data recorded yet for this account.",
    brief_loading: "Loading Call Brief...",
    guest_name: "Guest Visitor",
    guest_sub: "Sign in with phone to consult & view orders",
    sidebar_departments: "Departments",
    filter_deals: "Deals & offers only",
    hero_kicker: "Live catalog & verified promotions",
    hero_title: "Home Appliances, Sportswear & Mother & Baby",
    hero_sub: "Discounted pricing computed live from active DB promotions, free COD fee across all orders, and context-aware AI consultation.",
    back_showcase: "Back to Showcase",
    back_store: "Back to Store",
    orders_title: "Order History",
    orders_sub: "Track your active shipments and completed orders.",
    search_btn: "Find",
    refresh_btn: "Refresh",
    drawer_title: "Live Consultation",
    drawer_new: "New",
    landing_heading: "How can we help you shop today?",
    freeze_text: "Please sign in or register before chatting",
    chat_placeholder_locked: "Please sign in or register before chatting...",
    chat_placeholder: "Ask assistant about products, promos, orders...",
    chat_placeholder_staff: "Message sales specialist directly...",
    view_detail: "Details",
    ask_consult: "Ask AI",
    see_all: "See more",
    in_stock: "In stock",
    out_of_stock: "Out of stock",
    set_account: "Account Info",
    set_purchased: "Purchased Orders",
    set_shipping: "Shipping Orders",
    set_appearance: "Appearance",
    all_products: "All Products",
    deals_label: "Active Deals & Discounts",
    products_unit: "items",
    policy_box_title: "Active Store Policies",
    showcase_deals: "Top Deals & Bundles",
    showcase_air: "Air Purifiers",
    showcase_cooling: "Fans & Air Fryers",
    showcase_water: "Water Purifiers & Filters",
    showcase_fashion: "Shoes & Outerwear",
    showcase_mombaby: "Mother & Baby Care",
    menu_consult_history: "Consultation History",
    history_title: "Previous Consultations",
    history_back: "Back to chat",
    history_empty: "No previous consultations yet.",
    history_login_prompt: "Sign in to view your previous consultations.",
    history_loading: "Loading consultation history...",
    history_status_handoff: "Live Agent",
    history_status_ended: "Ended",
    history_status_open: "Active",
    history_msgs_unit: "msgs",
    history_delete_title: "Delete consultation",
    history_delete_confirm: "Delete this consultation from history?",
    history_deleted_toast: "Consultation deleted.",
    history_load_err: "Could not load consultation history: ",
    history_open_err: "Could not open consultation: ",
  },
};

const state = {
  authenticated: false,
  account: null,
  referenceDate: "2026-10-15",
  view: "store",             // store | orders | brief | settings
  briefConvId: "",
  drawerOpen: false,
  historyOpen: false,
  catSidebarCollapsed: false,
  settingsTab: "account",
  catalogData: null,
  selectedCategory: "all",
  searchQuery: "",
  dealsOnly: false,
  conversationId: null,
  conversationTitle: "",
  conversationSource: "portal",
  conversationEnded: false,
  handoffStatus: "none",
  handoffTicketId: null,
  pollTimer: null,
  messages: [],
  conversations: [],
  pendingPhone: "",
  pendingIsAudio: false,
  audioObjectUrl: null,
  prefs: { ...DEFAULT_PREFS },
  busy: false,
};

function t(key) {
  const lang = state.prefs.lang === "en" ? "en" : "vi";
  return (I18N[lang] && I18N[lang][key]) || I18N.vi[key] || key;
}

// Safe DOM builder using text nodes only (prevents XSS)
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

function svgIcon(paths, size = 15) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", String(size));
  svg.setAttribute("height", String(size));
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.9");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  for (const d of paths) {
    const p = document.createElementNS(ns, "path");
    p.setAttribute("d", d);
    svg.appendChild(p);
  }
  return svg;
}

const formatMoney = (v) => (typeof v === "number" && !Number.isNaN(v) ? v.toLocaleString("vi-VN") + "đ" : "—");

function formatDateTime(isoStr) {
  if (!isoStr) return "—";
  const raw = String(isoStr).trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    const [y, m, d] = raw.split("-");
    return `${d}/${m}/${y}`;
  }
  const normalized = raw.includes(" ") && !raw.includes("T") ? raw.replace(" ", "T") : raw;
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return raw.slice(0, 16);
  const pad = (n) => String(n).padStart(2, "0");
  return `${pad(d.getHours())}:${pad(d.getMinutes())} · ${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
}

let toastTimer = null;
function showToast(msg) {
  const box = $("toast");
  box.textContent = msg;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    box.hidden = true;
  }, 3200);
}

async function api(path, options) {
  const res = await fetch(path, { credentials: "same-origin", ...(options || {}) });
  let data = null;
  try {
    data = await res.json();
  } catch (_) {}
  if (!res.ok) {
    const detail = data && (data.detail || data.message);
    const err = new Error(detail ? (typeof detail === "string" ? detail : JSON.stringify(detail)) : `HTTP ${res.status}`);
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

// ---------------- Appearance & Bilingual i18n Engine ----------------
function isLightHex(hex) {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex || "")) return true;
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

function syncAppearanceControls() {
  const p = state.prefs;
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
  $("product-search-input").placeholder = t("search_placeholder");
  $("hero-kicker").textContent = t("hero_kicker");
  $("hero-title").textContent = t("hero_title");
  $("hero-sub").textContent = t("hero_sub");
  $("landing-heading").textContent = t("landing_heading");
  $("drawer-history-btn").title = t("history_title");
  $("drawer-history-btn").setAttribute("aria-label", t("history_title"));
  $("menu-history-btn").title = t("history_title");
  const freezeSpan = $("chat-freeze-banner").querySelector("span");
  if (freezeSpan) freezeSpan.textContent = t("freeze_text");
  syncAuthUI();
  if (state.historyOpen) {
    renderConversationHistory();
  }
  if (state.catalogData) {
    renderCategorySidebar();
    renderStorePolicyStrip();
    renderStorefront();
  }
}

async function switchLanguage(lang) {
  const nextLang = lang === "en" ? "en" : "vi";
  applyAppearance({ ...state.prefs, lang: nextLang }, true);
  showToast(nextLang === "en" ? "Language switched to English." : "Đã chuyển ngôn ngữ sang Tiếng Việt.");
  if (state.authenticated) {
    try {
      const res = await sendJson("PATCH", "/api/customer/account", { ui_prefs: { lang: nextLang } });
      state.account = res.account;
    } catch (_) {}
  }
}

function loadLocalPrefs() {
  try {
    const raw = localStorage.getItem(PREFS_STORAGE_KEY);
    if (raw) applyAppearance(JSON.parse(raw), false);
    else applyAppearance(DEFAULT_PREFS, false);
  } catch (_) {
    applyAppearance(DEFAULT_PREFS, false);
  }
}

// ---------------- Storefront Catalog & Amazon-Style Renderer ----------------
async function loadCatalog() {
  try {
    const data = await api("/api/customer/products");
    if (data.reference_date) state.referenceDate = data.reference_date;
    state.catalogData = data;
    renderCategorySidebar();
    renderStorePolicyStrip();
    renderStorefront();
  } catch (e) {
    $("showcase-grid").replaceChildren(el("div", { class: "empty-state" }, "Không tải được danh mục: " + e.message));
  }
}

function renderStorePolicyStrip() {
  const strip = $("store-policy-strip");
  const box = $("sidebar-policy-box");
  strip.replaceChildren();
  box.replaceChildren();
  const isEn = state.prefs.lang === "en";
  const policies = (state.catalogData && state.catalogData.store_policies) || [];
  const highlights = isEn
    ? ["Free COD fee on all orders", "Free South VN home appliance shipping", "Official 12-24m warranty", "Transparent 7-30d returns"]
    : ["Miễn phí thu hộ COD toàn bộ đơn", "Miễn ship gia dụng miền Nam", "Bảo hành chính hãng 12–24 tháng", "Đổi trả minh bạch theo chính sách"];
  for (const h of highlights) {
    strip.append(el("span", { class: "policy-chip" }, h));
  }
  box.append(el("div", { class: "sidebar-policy-title" }, t("policy_box_title")));
  for (const grp of policies.slice(0, 4)) {
    const first = (grp.items || [])[0];
    if (!first) continue;
    box.append(el("div", { class: "sidebar-policy-item" }, "• " + (first.heading || grp.title)));
  }
}

function renderCategorySidebar() {
  const list = $("category-list");
  list.replaceChildren();
  const cats = (state.catalogData && state.catalogData.categories) || [];
  const isEn = state.prefs.lang === "en";
  for (const c of cats) {
    const label = isEn ? c.label_en : c.label_vi;
    const isParent = !c.parent;
    const btn = el(
      "button",
      {
        type: "button",
        class: `cat-item ${isParent ? "parent" : "sub"}` + (state.selectedCategory === c.key ? " active" : ""),
        onclick: () => selectCategory(c.key),
      },
      el("span", {}, label)
    );
    list.append(btn);
  }
}

function selectCategory(catKey) {
  state.selectedCategory = catKey || "all";
  if (state.view !== "store") switchView("store");
  renderCategorySidebar();
  renderStorefront();
  if (window.innerWidth <= 980) {
    setCategorySidebarCollapsed(true);
  }
}

function foldVi(str) {
  return String(str || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/gi, "d")
    .toLowerCase();
}

function getFilteredProducts() {
  const all = (state.catalogData && state.catalogData.products) || [];
  const q = foldVi(state.searchQuery.trim());
  const cat = state.selectedCategory;
  return all.filter((p) => {
    if (cat && cat !== "all" && p.category !== cat && !p.category.startsWith(cat + "/")) {
      return false;
    }
    if (state.dealsOnly) {
      const hasDeal = p.has_discount || (p.promos || []).some((pr) => ["gift", "percent_second_item", "fixed", "percent"].includes(pr.type));
      if (!hasDeal) return false;
    }
    if (q) {
      const hay = foldVi(`${p.sku} ${p.name} ${p.brand} ${p.category_label_vi} ${p.category_label_en} ${(p.attributes && p.attributes.features) || ""}`);
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderPriceBlock(p) {
  const wrap = el("div", { class: "price-block" }, el("span", { class: "price-sale" }, formatMoney(p.sale_price_vnd)));
  if (p.has_discount && p.original_price_vnd > p.sale_price_vnd) {
    wrap.append(
      el("span", { class: "price-orig" }, formatMoney(p.original_price_vnd)),
      el("span", { class: "price-pct" }, `-${p.discount_percent}%`)
    );
  }
  return wrap;
}

function renderDealBadgeRow(p) {
  const isEn = state.prefs.lang === "en";
  const badge = isEn ? p.deal_badge_en : p.deal_badge_vi;
  if (!badge) return null;
  const isGift = !p.has_discount && p.promos && p.promos.some((x) => x.type === "gift");
  return el("div", { class: "deal-row" }, el("span", { class: "deal-badge" + (isGift ? " gift" : "") }, badge));
}

function renderShowcaseTile(p) {
  const isEn = state.prefs.lang === "en";
  const shipPromo = (p.promos || []).find((pr) => pr.type === "freeship" || pr.type === "gift" || pr.type === "percent_second_item");
  const note = shipPromo ? (isEn ? shipPromo.badge_en : shipPromo.badge_vi) : p.brand;
  return el(
    "button",
    {
      type: "button",
      class: "showcase-tile",
      onclick: () => openProductDetail(p.sku),
    },
    el(
      "div",
      { class: "tile-img-wrap" },
      p.image_url
        ? el("img", { src: p.image_url, alt: p.name, loading: "lazy" })
        : el("span", { class: "tile-title" }, p.sku)
    ),
    renderDealBadgeRow(p),
    el("div", { class: "tile-title", title: p.name }, p.name),
    renderPriceBlock(p),
    note ? el("div", { class: "tile-policy-note" }, note) : null
  );
}

function renderProductCard(p) {
  const isEn = state.prefs.lang === "en";
  const stockOk = Number(p.stock || 0) > 0;
  const visiblePromos = (p.promos || []).slice(0, 3);
  return el(
    "article",
    { class: "product-card", dataset: { sku: p.sku } },
    el(
      "div",
      { class: "product-img-box", onclick: () => openProductDetail(p.sku) },
      el("img", { src: p.image_url, alt: p.name, loading: "lazy" })
    ),
    el(
      "div",
      { class: "product-brand" },
      el("span", {}, p.brand || p.sku),
      el("span", { class: "badge " + (stockOk ? "ok" : "err") }, stockOk ? t("in_stock") : t("out_of_stock"))
    ),
    el("h3", { class: "product-name", onclick: () => openProductDetail(p.sku) }, p.name),
    renderDealBadgeRow(p),
    renderPriceBlock(p),
    el(
      "div",
      { class: "product-policies" },
      visiblePromos.map((pr) => el("span", { class: "promo-tag", title: pr.name }, isEn ? pr.badge_en : pr.badge_vi))
    ),
    el(
      "div",
      { class: "product-card-actions" },
      el("button", { type: "button", class: "btn-secondary btn-sm", onclick: () => openProductDetail(p.sku) }, t("view_detail")),
      el("button", { type: "button", class: "btn-primary btn-sm", onclick: () => askConsultantAboutProduct(p) }, t("ask_consult"))
    )
  );
}

function renderStorefront() {
  if (!state.catalogData) return;
  const all = state.catalogData.products || [];
  const filtered = getFilteredProducts();
  const isHomeShowcase = state.selectedCategory === "all" && !state.searchQuery.trim() && !state.dealsOnly;

  $("catalog-toolbar").hidden = isHomeShowcase;
  $("showcase-grid").hidden = !isHomeShowcase;
  $("catalog-grid").hidden = isHomeShowcase;

  if (isHomeShowcase) {
    const sg = $("showcase-grid");
    sg.replaceChildren();
    const dealItems = [
      ...all.filter((p) => p.has_discount),
      ...all.filter((p) => !p.has_discount && (p.promos || []).some((pr) => ["gift", "percent_second_item"].includes(pr.type))),
    ];
    const blocks = [
      {
        title: t("showcase_deals"),
        action: () => {
          $("deals-only-check").checked = true;
          state.dealsOnly = true;
          renderStorefront();
        },
        items: dealItems.slice(0, 4),
      },
      {
        title: t("showcase_air"),
        action: () => selectCategory("gia-dung/may-loc-khong-khi"),
        items: all.filter((p) => p.category === "gia-dung/may-loc-khong-khi").slice(0, 4),
      },
      {
        title: t("showcase_cooling"),
        action: () => selectCategory("gia-dung"),
        items: all.filter((p) => p.category === "gia-dung/noi-chien" || p.category === "gia-dung/quat").slice(0, 4),
      },
      {
        title: t("showcase_fashion"),
        action: () => selectCategory("thoi-trang"),
        items: all.filter((p) => p.department === "thoi-trang").slice(0, 4),
      },
      {
        title: t("showcase_mombaby"),
        action: () => selectCategory("me-be"),
        items: all.filter((p) => p.department === "me-be").slice(0, 4),
      },
      {
        title: t("showcase_water"),
        action: () => selectCategory("gia-dung/may-loc-nuoc"),
        items: all.filter((p) => ["gia-dung/may-loc-nuoc", "gia-dung/combo", "gia-dung/phu-kien"].includes(p.category)).slice(0, 4),
      },
    ];

    for (const blk of blocks) {
      if (!blk.items.length) continue;
      sg.append(
        el(
          "section",
          { class: "showcase-card" },
          el(
            "div",
            { class: "showcase-card-head" },
            el("h2", { class: "showcase-card-title" }, blk.title),
            el("button", { type: "button", class: "showcase-more-btn", onclick: blk.action }, t("see_all") + " ›")
          ),
          el("div", { class: "showcase-tiles" }, blk.items.map(renderShowcaseTile))
        )
      );
    }
    return;
  }

  const isEn = state.prefs.lang === "en";
  const catObj = (state.catalogData.categories || []).find((c) => c.key === state.selectedCategory);
  const crumbs = [];
  if (catObj) crumbs.push(isEn ? catObj.label_en : catObj.label_vi);
  if (state.dealsOnly) crumbs.push(t("deals_label"));
  if (state.searchQuery.trim()) crumbs.push(`"${state.searchQuery.trim()}"`);
  $("catalog-breadcrumb").textContent = crumbs.join(" · ") || t("all_products");
  $("catalog-count").textContent = `(${filtered.length} ${t("products_unit")})`;

  const cg = $("catalog-grid");
  cg.replaceChildren();
  if (!filtered.length) {
    cg.append(el("div", { class: "empty-state" }, "Không tìm thấy sản phẩm phù hợp."));
    return;
  }
  for (const p of filtered) {
    cg.append(renderProductCard(p));
  }
}

function openProductDetail(sku) {
  const all = (state.catalogData && state.catalogData.products) || [];
  const p = all.find((x) => x.sku === sku);
  if (!p) return;
  const isEn = state.prefs.lang === "en";
  $("product-modal-title").textContent = p.name;
  const body = $("product-modal-body");
  body.replaceChildren();

  const attrs = p.attributes || {};
  const specItems = [];
  if (attrs.features) specItems.push(attrs.features);
  if (attrs.room_area_m2) specItems.push(`Phòng ~${attrs.room_area_m2}m²`);
  if (attrs.warranty_months) specItems.push(`Bảo hành ${attrs.warranty_months} tháng`);
  if (attrs.child_safe_lock) specItems.push("Có khóa trẻ em");
  if (attrs.saving_vnd) specItems.push(`Tiết kiệm ${formatMoney(attrs.saving_vnd)} khi mua combo`);

  const variantWrap = (p.variants || []).length
    ? el(
        "div",
        { class: "detail-specs" },
        p.variants.slice(0, 12).map((v) =>
          el(
            "span",
            { class: "variant-chip" + (Number(v.stock || 0) <= 0 ? " out" : "") },
            `Size ${v.size} · ${v.color}`
          )
        )
      )
    : null;

  const promoStack = el(
    "div",
    { class: "cards-stack" },
    (p.promos || []).map((pr) =>
      el(
        "div",
        { class: "brief-kv" },
        el("span", { class: "brief-v" }, `${pr.promo_code} — ${pr.name}`),
        el(
          "span",
          { class: "brief-k" },
          [`HSD: ${pr.end || "—"}`, ...(pr.conditions || [])].filter(Boolean).join(" · ")
        )
      )
    )
  );

  body.append(
    el(
      "div",
      { class: "detail-layout" },
      el("div", { class: "detail-img-box" }, el("img", { src: p.image_url, alt: p.name })),
      el(
        "div",
        { class: "detail-info" },
        el("div", { class: "order-meta" }, el("span", {}, `SKU: ${p.sku}`), el("span", {}, p.brand || "—"), el("span", {}, isEn ? p.category_label_en : p.category_label_vi)),
        renderDealBadgeRow(p),
        renderPriceBlock(p),
        specItems.length ? el("div", { class: "detail-specs" }, specItems.map((s) => el("span", { class: "promo-tag" }, s))) : null,
        variantWrap,
        promoStack,
        el(
          "div",
          { class: "modal-actions" },
          el(
            "button",
            {
              type: "button",
              class: "btn-primary",
              onclick: () => {
                closeProductModal();
                askConsultantAboutProduct(p);
              },
            },
            t("ask_consult")
          )
        )
      )
    )
  );
  $("product-modal").hidden = false;
}

function closeProductModal() {
  $("product-modal").hidden = true;
}

function askConsultantAboutProduct(p) {
  state.historyOpen = false;
  setChatDrawerOpen(true);
  const priceTxt = formatMoney(p.sale_price_vnd);
  const prompt =
    state.prefs.lang === "en"
      ? `Tell me more about ${p.name} (${p.sku}), listed at ${priceTxt} and any applicable promotions.`
      : `Tư vấn giúp mình sản phẩm ${p.name} (${p.sku}), giá ${priceTxt} và các khuyến mãi đang áp dụng nhé.`;
  if (!state.authenticated) {
    $("chat-input").value = prompt;
    openAuthModal("phone");
    return;
  }
  sendMessage(prompt);
}

// ---------------- Sidebars & Right Chat Drawer Toggle ----------------
function setCategorySidebarCollapsed(collapsed) {
  state.catSidebarCollapsed = Boolean(collapsed);
  $("category-sidebar").classList.toggle("collapsed", state.catSidebarCollapsed);
  $("cat-sidebar-toggle").setAttribute("aria-expanded", String(!state.catSidebarCollapsed));
  $("sidebar-backdrop").hidden = state.catSidebarCollapsed || window.innerWidth > 980;
}

function setChatDrawerOpen(open) {
  state.drawerOpen = Boolean(open);
  $("chat-drawer").hidden = !state.drawerOpen;
  $("header-consult-btn").classList.toggle("active", state.drawerOpen);
  $("header-consult-btn").setAttribute("aria-expanded", String(state.drawerOpen));
  syncComposerMount();
  if (state.drawerOpen && state.authenticated && !state.historyOpen) {
    $("chat-input").focus();
  }
}

function toggleAccountMenu(forceState = null) {
  const menu = $("account-menu");
  const nextOpen = forceState !== null ? Boolean(forceState) : menu.hidden;
  menu.hidden = !nextOpen;
  $("account-btn").setAttribute("aria-expanded", String(nextOpen));
}

// ---------------- Safe Rich Assistant Content ----------------
const MONEY_RE = /(\d{1,3}(?:\.\d{3})+\s?(?:đ|VNĐ|VND)|\d{1,3}(?:\.\d{3})+đ)/;

function formatInlineMoney(text) {
  return String(text)
    .split(MONEY_RE)
    .map((part, idx) => (idx % 2 === 1 ? el("b", {}, part) : part));
}

function renderAssistantContent(text) {
  const lines = String(text || "").split("\n");
  const wrap = el("div");
  for (const line of lines) {
    if (!line.trim()) continue;
    wrap.append(el("p", {}, formatInlineMoney(line)));
  }
  return wrap;
}

// ---------------- Auth Gate & Composer Freeze ----------------
function syncAuthUI() {
  const loggedIn = state.authenticated && !!state.account;
  const acc = state.account;

  if (loggedIn) {
    const label = acc.honorific ? `${acc.honorific[0].toUpperCase() + acc.honorific.slice(1)} ${acc.name}` : acc.name;
    $("account-avatar").textContent = (acc.name || "K").slice(0, 1).toUpperCase();
    $("account-header-label").textContent = acc.name;
    $("account-menu-name").textContent = label;
    $("account-menu-sub").textContent = acc.phone;
    const greet = $("landing-greeting");
    greet.textContent = `Xin chào ${acc.honorific ? acc.honorific + " " + acc.name : acc.name}`;
    greet.hidden = false;
  } else {
    $("account-avatar").textContent = "?";
    $("account-header-label").textContent = t("login_short");
    $("account-menu-name").textContent = t("guest_name");
    $("account-menu-sub").textContent = t("guest_sub");
    $("landing-greeting").hidden = true;
  }

  $("menu-login-btn").hidden = loggedIn;
  $("menu-logout-btn").hidden = !loggedIn;
  $("drawer-brief-btn").hidden = !loggedIn;
  $("chat-freeze-banner").hidden = loggedIn;

  const frozen = !loggedIn;
  $("composer-form").classList.toggle("frozen", frozen);
  $("suggestions").classList.toggle("frozen", frozen);
  $("chat-input").disabled = frozen || state.busy;
  $("send-btn").disabled = frozen || state.busy;
  $("mic-btn").disabled = frozen || state.busy;
  $("attach-btn").disabled = frozen || state.busy;
  $("upload-audio-btn").disabled = frozen || state.busy;
  $("chat-input").placeholder = frozen ? t("chat_placeholder_locked") : t("chat_placeholder");
  document.querySelectorAll(".suggestion-row").forEach((b) => {
    b.disabled = frozen || state.busy;
  });

  if (!loggedIn) {
    clearAudioPreview();
  }
  syncComposerMount();
}

function syncComposerMount() {
  const preview = $("audio-preview-bar");
  const form = $("composer-form");
  const hasThread = state.authenticated && state.messages.length > 0;
  $("chat-landing").hidden = hasThread;
  $("chat-thread").hidden = !hasThread;
  $("chat-dock").hidden = !hasThread;
  const target = hasThread ? $("dock-composer-mount") : $("landing-composer-mount");
  if (preview && preview.parentNode !== target) {
    target.appendChild(preview);
  }
  if (form.parentNode !== target) {
    target.appendChild(form);
  }

  const canEnd =
    state.authenticated &&
    state.drawerOpen &&
    hasThread &&
    state.conversationSource === "portal" &&
    !!state.conversationId &&
    !state.conversationEnded;
  const canHandoff = canEnd && state.handoffStatus !== "active";  // đã được trả lại AI vẫn gọi lại nhân viên được
  $("request-handoff-btn").hidden = !canHandoff;
  $("end-chat-btn").hidden = !canEnd;

  const liveHandoff =
    state.authenticated &&
    state.conversationSource === "portal" &&
    state.handoffStatus === "active";
  $("handoff-banner").hidden = !liveHandoff;
  $("consult-handoff-dot").hidden = !liveHandoff;
  if (liveHandoff) {
    $("handoff-ticket-badge").hidden = !state.handoffTicketId;
    $("handoff-ticket-badge").textContent = state.handoffTicketId || "";
    $("chat-input").placeholder = t("chat_placeholder_staff");
  } else if (state.authenticated) {
    $("chat-input").placeholder = t("chat_placeholder");
  }
  $("drawer-history-panel").hidden = !state.historyOpen;
  $("drawer-history-btn").classList.toggle("active", state.historyOpen);
  $("drawer-history-btn").setAttribute("aria-expanded", String(state.historyOpen));
  if (state.historyOpen) {
    $("chat-scroll").hidden = true;
    $("chat-dock").hidden = true;
    $("handoff-banner").hidden = true;
  } else {
    $("chat-scroll").hidden = false;
    $("chat-dock").hidden = !hasThread;
    $("handoff-banner").hidden = !liveHandoff;
  }
  syncHandoffPolling();
}

function autoResizeInput() {
  const ta = $("chat-input");
  ta.style.height = "auto";
  ta.style.height = Math.min(ta.scrollHeight, 120) + "px";
}

function setBusy(isBusy) {
  state.busy = isBusy;
  syncAuthUI();
  $("end-chat-btn").disabled = isBusy;
  $("request-handoff-btn").disabled = isBusy;
}

// ---------------- Navigation ----------------
function switchView(viewName) {
  state.view = viewName;
  toggleAccountMenu(false);

  $("view-store").hidden = viewName !== "store";
  $("view-orders").hidden = viewName !== "orders";
  $("view-brief").hidden = viewName !== "brief";
  $("view-settings").hidden = viewName !== "settings";

  if (viewName === "orders") {
    loadOrdersInto($("orders-list"), "all", $("order-id-input").value.trim());
  } else if (viewName === "brief") {
    loadCustomerBrief(state.briefConvId || state.conversationId || "");
  } else if (viewName === "settings") {
    openSettingsTab(state.settingsTab);
  }
}

function resetCurrentConversationState() {
  state.conversationId = null;
  state.conversationTitle = "";
  state.conversationSource = "portal";
  state.conversationEnded = false;
  state.handoffStatus = "none";
  state.handoffTicketId = null;
  state.messages = [];
  clearAudioPreview();
}

function startNewChat() {
  resetCurrentConversationState();
  state.historyOpen = false;
  renderChatThread();
}

// ---------------- Auth Modal Multi-Step Flow ----------------
function showAuthError(msg) {
  const box = $("auth-error");
  if (!msg) {
    box.hidden = true;
    box.textContent = "";
    return;
  }
  box.textContent = msg;
  box.hidden = false;
}

function showAuthStep(step) {
  showAuthError("");
  for (const s of ["phone", "login", "activate", "notfound", "register"]) {
    $("auth-step-" + s).hidden = s !== step;
  }
  const titles = {
    phone: "Đăng nhập / Đăng ký",
    login: "Đăng nhập tài khoản",
    activate: "Kích hoạt tài khoản",
    notfound: "Số điện thoại chưa đăng ký",
    register: "Tạo tài khoản mới",
  };
  $("auth-modal-title").textContent = titles[step] || "Đăng nhập / Đăng ký";
  if (step === "phone") $("auth-phone-input").focus();
  else if (step === "login") $("auth-login-password").focus();
  else if (step === "activate") $("auth-activate-name").focus();
  else if (step === "register") $("reg-name").focus();
}

function openAuthModal(step = "phone") {
  $("auth-modal").hidden = false;
  showAuthStep(step);
}

function closeAuthModal() {
  $("auth-modal").hidden = true;
  showAuthError("");
}

async function onAuthenticated(account, message) {
  state.authenticated = true;
  state.account = account;
  closeAuthModal();
  if (account && account.ui_prefs) {
    applyAppearance(account.ui_prefs, true);
  }
  syncAuthUI();
  await loadCatalog();
  await resumeOpenConversation();
  if (state.view === "orders") {
    await loadOrdersInto($("orders-list"), "all", "");
  } else if (state.view === "settings") {
    populateSettingsAccountForm();
  }
  showToast(message || `Chào mừng ${account.name}!`);
}

async function checkPhoneNumber(rawPhone) {
  showAuthError("");
  const phone = String(rawPhone || "").trim();
  if (!phone) return;
  $("auth-check-btn").disabled = true;
  try {
    const res = await sendJson("POST", "/api/customer/auth/check-phone", { phone });
    state.pendingPhone = res.phone;
    if (res.status === "login") {
      $("auth-login-phone").textContent = res.phone;
      $("auth-login-password").value = "";
      showAuthStep("login");
    } else if (res.status === "activate") {
      $("auth-activate-phone").textContent = res.phone;
      $("auth-activate-desc").textContent = res.message;
      $("auth-activate-name").value = "";
      $("auth-activate-password").value = "";
      $("auth-activate-email").value = "";
      showAuthStep("activate");
    } else {
      $("auth-notfound-phone").textContent = res.phone;
      showAuthStep("notfound");
    }
  } catch (err) {
    showAuthError(err.message);
  } finally {
    $("auth-check-btn").disabled = false;
  }
}

async function handleCheckPhone(e) {
  e.preventDefault();
  await checkPhoneNumber($("auth-phone-input").value.trim());
}

async function handleLogin(e) {
  e.preventDefault();
  showAuthError("");
  try {
    const res = await sendJson("POST", "/api/customer/auth/login", {
      phone: state.pendingPhone,
      password: $("auth-login-password").value,
    });
    await onAuthenticated(res.account, `Đăng nhập thành công. Xin chào ${res.account.name}!`);
  } catch (err) {
    showAuthError(err.message);
  }
}

async function handleActivate(e) {
  e.preventDefault();
  showAuthError("");
  try {
    const res = await sendJson("POST", "/api/customer/auth/activate", {
      phone: state.pendingPhone,
      confirm_name: $("auth-activate-name").value.trim(),
      password: $("auth-activate-password").value,
      email: $("auth-activate-email").value.trim() || null,
    });
    await onAuthenticated(res.account, "Đã kích hoạt tài khoản và đồng bộ hồ sơ thành công!");
  } catch (err) {
    showAuthError(err.message);
  }
}

async function handleRegister(e) {
  e.preventDefault();
  showAuthError("");
  try {
    const res = await sendJson("POST", "/api/customer/auth/register", {
      name: $("reg-name").value.trim(),
      phone: $("reg-phone").value.trim(),
      password: $("reg-password").value,
      shipping_address: $("reg-address").value.trim(),
      email: $("reg-email").value.trim() || null,
      bank_account: $("reg-bank").value.trim() || null,
    });
    await onAuthenticated(res.account, "Tạo tài khoản mới thành công!");
  } catch (err) {
    showAuthError(err.message);
  }
}

async function handleLogout() {
  try {
    await sendJson("POST", "/api/customer/auth/logout", {});
  } catch (_) {}
  state.authenticated = false;
  state.account = null;
  state.conversations = [];
  state.conversationId = null;
  state.conversationTitle = "";
  state.briefConvId = "";
  state.handoffStatus = "none";
  state.handoffTicketId = null;
  state.historyOpen = false;
  stopHandoffPolling();
  clearAudioPreview();
  state.messages = [];
  renderChatThread();
  renderConversationHistory();
  syncAuthUI();
  switchView("store");
  await loadCatalog();
  showToast("Đã đăng xuất tài khoản.");
}

// ---------------- Consultation History Drawer Panel ----------------
function setDrawerHistoryOpen(open, refresh = true) {
  state.historyOpen = Boolean(open);
  syncComposerMount();
  if (state.historyOpen) {
    renderConversationHistory();
    if (refresh && state.authenticated) {
      loadConversationHistory(false);
    }
  } else if (state.drawerOpen && state.authenticated) {
    $("chat-input").focus();
  }
}

function channelDisplayLabel(ch) {
  const map = {
    hotline: "Hotline",
    zalo: "Zalo",
    fanpage: "Fanpage",
    web_chat: "Web Chat",
  };
  return map[ch] || ch || "Web Chat";
}

function renderConversationHistory() {
  const list = $("drawer-history-list");
  const countEl = $("drawer-history-count");
  list.replaceChildren();

  if (!state.authenticated) {
    countEl.hidden = true;
    list.append(
      el(
        "div",
        { class: "empty-state" },
        el("p", {}, t("history_login_prompt")),
        el("button", { type: "button", class: "btn-primary", onclick: () => openAuthModal("phone") }, t("menu_login"))
      )
    );
    return;
  }

  if (!state.conversations.length) {
    countEl.hidden = true;
    list.append(el("div", { class: "empty-state" }, t("history_empty")));
    return;
  }

  countEl.textContent = String(state.conversations.length);
  countEl.hidden = false;

  for (const c of state.conversations) {
    let statusBadge = null;
    if (c.source === "memory_episode") {
      statusBadge = el("span", { class: "badge info" }, channelDisplayLabel(c.channel));
    } else if (c.handoff_status === "active") {
      const label = c.handoff_ticket_id ? `${t("history_status_handoff")} (${c.handoff_ticket_id})` : t("history_status_handoff");
      statusBadge = el("span", { class: "badge ok" }, label);
    } else if (c.ended) {
      statusBadge = el("span", { class: "badge muted" }, t("history_status_ended"));
    } else {
      statusBadge = el("span", { class: "badge info" }, t("history_status_open"));
    }

    const metaParts = [formatDateTime(c.updated_at || c.created_at || c.call_date)];
    if (c.source === "memory_episode") {
      if (c.outcome) metaParts.push(c.outcome);
    } else {
      if (c.channel) metaParts.push(channelDisplayLabel(c.channel));
      if (Number(c.message_count || 0) > 0) metaParts.push(`${c.message_count} ${t("history_msgs_unit")}`);
    }

    const mainBtn = el(
      "button",
      {
        type: "button",
        class: "history-item-main",
        onclick: () => openConversation(c.conversation_id),
      },
      el(
        "div",
        { class: "history-item-top" },
        el("span", { class: "history-item-title" }, c.title || "Phiên tư vấn"),
        statusBadge
      ),
      el("div", { class: "history-item-meta" }, metaParts.join(" · ")),
      c.summary ? el("div", { class: "history-item-summary" }, c.summary) : null
    );

    const delBtn =
      c.source === "portal"
        ? el(
            "button",
            {
              type: "button",
              class: "history-del-btn",
              title: t("history_delete_title"),
              "aria-label": t("history_delete_title"),
              onclick: (e) => {
                e.stopPropagation();
                deleteConversation(c.conversation_id);
              },
            },
            svgIcon(["M3 6h18", "M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6", "M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"], 14)
          )
        : null;

    list.append(
      el(
        "div",
        { class: "history-item" + (c.conversation_id === state.conversationId ? " active" : "") },
        mainBtn,
        delBtn
      )
    );
  }
}

async function loadConversationHistory(silent = false) {
  if (!state.authenticated) {
    state.conversations = [];
    renderConversationHistory();
    return;
  }
  if (!silent && state.historyOpen && !state.conversations.length) {
    $("drawer-history-list").replaceChildren(el("div", { class: "empty-state" }, t("history_loading")));
  }
  try {
    const res = await api("/api/customer/conversations");
    state.conversations = res.conversations || [];
    if (state.historyOpen) {
      renderConversationHistory();
    }
  } catch (e) {
    if (!silent && state.historyOpen) {
      $("drawer-history-list").replaceChildren(el("div", { class: "empty-state" }, t("history_load_err") + e.message));
    }
  }
}

// Sau đăng nhập/tải lại trang: mở lại cuộc đang chờ nhân viên, hoặc cuộc chưa kết thúc gần nhất
async function resumeOpenConversation() {
  await loadConversationHistory(true);
  if (state.conversationId) return;
  const portal = state.conversations.filter((c) => c.source === "portal");
  // đang chờ nhân viên > còn mở > gần nhất (đã đóng vẫn hiện lịch sử; khách nhắn tiếp thì AI trả lời trong cuộc đó)
  const target = portal.find((c) => c.handoff_status === "active") || portal.find((c) => !c.ended) || portal[0];
  if (target) {
    await openConversation(target.conversation_id);
    if (target.handoff_status === "active") {
      setChatDrawerOpen(true);
    }
  }
}

async function openConversation(conversationId) {
  try {
    const data = await api("/api/customer/conversations/" + encodeURIComponent(conversationId));
    const conv = data.conversation;
    state.conversationId = conv.conversation_id;
    state.conversationTitle = conv.title || "";
    state.conversationSource = conv.source || "portal";
    state.conversationEnded = Boolean(conv.ended);
    state.handoffStatus = conv.handoff_status || "none";
    state.handoffTicketId = conv.handoff_ticket_id || null;
    state.messages = (conv.messages || []).map((m) => ({
      id: m.id,
      role: m.role,
      content: m.content,
      sender_name: m.sender_name || null,
      created_at: m.created_at || null,
    }));
    clearAudioPreview();
    state.historyOpen = false;
    renderChatThread(false);
    if (state.drawerOpen && state.authenticated) {
      $("chat-input").focus();
    }
  } catch (e) {
    showToast(t("history_open_err") + e.message);
  }
}

async function deleteConversation(conversationId) {
  if (!window.confirm(t("history_delete_confirm"))) return;
  try {
    await api("/api/customer/conversations/" + encodeURIComponent(conversationId), { method: "DELETE" });
    state.conversations = state.conversations.filter((c) => c.conversation_id !== conversationId);
    if (state.conversationId === conversationId) {
      resetCurrentConversationState();
      renderChatThread(false);
    }
    renderConversationHistory();
    showToast(t("history_deleted_toast"));
  } catch (e) {
    showToast(t("history_open_err") + e.message);
  }
}

// ---------------- Handoff Polling & Chat Rendering ----------------
function stopHandoffPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function pollActiveHandoffOnce() {
  if (
    !state.authenticated ||
    state.conversationSource !== "portal" ||
    !state.conversationId ||
    state.handoffStatus !== "active" ||
    state.busy
  ) {
    return;
  }
  try {
    const data = await api("/api/customer/conversations/" + encodeURIComponent(state.conversationId));
    const conv = data.conversation;
    const nextMsgs = (conv.messages || []).map((m) => ({
      id: m.id,
      role: m.role,
      content: m.content,
      sender_name: m.sender_name || null,
      created_at: m.created_at || null,
    }));
    const nextStatus = conv.handoff_status || "none";
    const nextEnded = Boolean(conv.ended);
    const changed =
      nextMsgs.length !== state.messages.length ||
      nextStatus !== state.handoffStatus ||
      nextEnded !== state.conversationEnded ||
      (nextMsgs.length && state.messages.length && nextMsgs[nextMsgs.length - 1].content !== state.messages[state.messages.length - 1].content);

    if (changed) {
      state.messages = nextMsgs;
      state.handoffStatus = nextStatus;
      state.handoffTicketId = conv.handoff_ticket_id || state.handoffTicketId;
      state.conversationEnded = nextEnded;
      renderChatThread(false);
    }
    if (state.handoffStatus !== "active") {
      stopHandoffPolling();
    }
  } catch (_) {}
}

function syncHandoffPolling() {
  const shouldPoll =
    state.authenticated &&
    state.conversationSource === "portal" &&
    !!state.conversationId &&
    state.handoffStatus === "active";
  if (!shouldPoll) {
    stopHandoffPolling();
    return;
  }
  if (!state.pollTimer) {
    state.pollTimer = setInterval(pollActiveHandoffOnce, 2500);
  }
}

function renderChatThread(showTyping = false) {
  const thread = $("chat-thread");
  thread.replaceChildren();

  for (const msg of state.messages) {
    if (msg.role === "system") {
      const sysText = msg.created_at ? `${msg.content} · ${formatDateTime(msg.created_at)}` : msg.content;
      thread.append(el("div", { class: "msg-row system" }, el("div", { class: "msg-system-pill" }, sysText)));
      continue;
    }
    if (msg.role === "staff") {
      const label = msg.sender_name || "Nhân viên tư vấn";
      thread.append(
        el(
          "div",
          { class: "msg-row staff" },
          el("span", { class: "msg-sender-badge" }, label),
          el("div", { class: "msg-bubble" }, msg.content),
          msg.created_at ? el("span", { class: "msg-time" }, formatDateTime(msg.created_at)) : null
        )
      );
      continue;
    }
    const bubble =
      msg.role === "assistant"
        ? el("div", { class: "msg-bubble" }, renderAssistantContent(msg.content))
        : el("div", { class: "msg-bubble" }, msg.content);
    thread.append(
      el(
        "div",
        { class: "msg-row " + msg.role },
        bubble,
        msg.created_at ? el("span", { class: "msg-time" }, formatDateTime(msg.created_at)) : null
      )
    );
  }

  if (showTyping) {
    const dots = el("div", { class: "typing-dots", "aria-label": "Trợ lý đang trả lời" }, el("span"), el("span"), el("span"));
    thread.append(el("div", { class: "msg-row assistant" }, dots));
  }

  syncComposerMount();
  const scroll = $("chat-scroll");
  scroll.scrollTop = scroll.scrollHeight;
}

async function sendMessage(rawText, isAudio = false) {
  if (!state.authenticated) {
    openAuthModal("phone");
    return;
  }
  const text = (rawText != null ? rawText : $("chat-input").value).trim();
  if (!text || state.busy) return;
  if (!state.drawerOpen) setChatDrawerOpen(true);

  const effectiveAudio = Boolean(isAudio || state.pendingIsAudio);
  const wasActiveHandoff = state.handoffStatus === "active";
  $("chat-input").value = "";
  autoResizeInput();
  clearAudioPreview();
  state.messages.push({ role: "user", content: text, created_at: new Date().toISOString() });
  renderChatThread(!wasActiveHandoff);
  setBusy(true);

  try {
    const res = await sendJson("POST", "/api/customer/chat", {
      conversation_id: state.conversationSource === "portal" ? state.conversationId : null,
      channel: (state.account && state.account.channel) || "web_chat",
      call_date: state.referenceDate,
      message: text,
      is_audio: effectiveAudio,
    });
    state.conversationId = res.conversation_id;
    state.conversationTitle = res.title;
    state.conversationSource = "portal";
    state.conversationEnded = false;
    state.handoffStatus = res.handoff_status || state.handoffStatus || "none";
    state.handoffTicketId = res.handoff_ticket_id || state.handoffTicketId || null;

    if (res.answer != null) {
      state.messages.push({
        role: "assistant",
        content: res.answer,
        created_at: res.created_at || new Date().toISOString(),
      });
    } else if (res.handoff_active) {
      showToast("Tin nhắn đã gửi trực tiếp đến nhân viên bán hàng.");
    }

    if (res.handoff_status === "active" && res.answer != null) {
      const fresh = await api("/api/customer/conversations/" + encodeURIComponent(state.conversationId));
      state.messages = (fresh.conversation.messages || []).map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        sender_name: m.sender_name || null,
        created_at: m.created_at || null,
      }));
    }
    renderChatThread(false);
    loadConversationHistory(true);
  } catch (e) {
    if (e.status === 401) {
      state.messages.pop();
      await handleLogout();
      openAuthModal("phone");
      return;
    }
    state.messages.push({ role: "assistant", content: "Xin lỗi, hiện không gửi được tin nhắn: " + e.message });
    renderChatThread(false);
  } finally {
    setBusy(false);
    if (state.authenticated && state.drawerOpen) $("chat-input").focus();
  }
}

async function requestHandoff() {
  if (!state.conversationId || state.busy || state.handoffStatus === "active") return;
  setBusy(true);
  try {
    const res = await sendJson(
      "POST",
      `/api/customer/conversations/${encodeURIComponent(state.conversationId)}/request-handoff`,
      {}
    );
    state.handoffStatus = res.handoff_status || "active";
    state.handoffTicketId = res.handoff_ticket_id || null;
    if (res.system_message && res.system_message.content) {
      state.messages.push({
        id: res.system_message.id,
        role: "system",
        content: res.system_message.content,
        sender_name: "Hệ thống",
      });
    }
    renderChatThread(false);
    loadConversationHistory(true);
    showToast(`Đã kết nối nhân viên (${res.handoff_ticket_id || "Hand-off"}).`);
  } catch (e) {
    showToast("Không thể chuyển nhân viên: " + e.message);
  } finally {
    setBusy(false);
  }
}

async function endCurrentChat() {
  if (!state.conversationId || state.busy) return;
  setBusy(true);
  try {
    await sendJson("POST", `/api/customer/conversations/${encodeURIComponent(state.conversationId)}/end`, {});
    state.conversationEnded = true;
    if (state.handoffStatus === "active") {
      state.handoffStatus = "ended";
      state.messages.push({ role: "system", content: "Khách hàng đã kết thúc phiên trò chuyện.", sender_name: "Hệ thống" });
    }
    renderChatThread(false);
    loadConversationHistory(true);
    showToast("Đã kết thúc phiên và lưu thông tin tư vấn.");
  } catch (e) {
    showToast("Lỗi khi kết thúc phiên: " + e.message);
  } finally {
    setBusy(false);
  }
}

// ---------------- Audio Upload & ASR ----------------
function clearAudioPreview() {
  if (state.audioObjectUrl) {
    URL.revokeObjectURL(state.audioObjectUrl);
    state.audioObjectUrl = null;
  }
  state.pendingIsAudio = false;
  const bar = $("audio-preview-bar");
  const player = $("audio-player");
  if (player) {
    player.pause();
    player.removeAttribute("src");
    player.load();
  }
  if (bar) bar.hidden = true;
  if ($("audio-file-name")) $("audio-file-name").textContent = "";
  if ($("audio-status-text")) {
    $("audio-status-text").textContent = "";
    delete $("audio-status-text").dataset.tone;
  }
  if ($("audio-input")) $("audio-input").value = "";
}

async function uploadAudioFile(file) {
  if (!file || state.busy) return;
  if (!state.authenticated) {
    openAuthModal("phone");
    return;
  }
  if (state.audioObjectUrl) {
    URL.revokeObjectURL(state.audioObjectUrl);
    state.audioObjectUrl = null;
  }
  state.pendingIsAudio = false;
  state.audioObjectUrl = URL.createObjectURL(file);
  $("audio-file-name").textContent = file.name;
  $("audio-status-text").textContent = "Đang nhận dạng...";
  $("audio-status-text").dataset.tone = "info";
  $("audio-player").src = state.audioObjectUrl;
  $("audio-preview-bar").hidden = false;

  setBusy(true);
  showToast("Đang chuyển file audio thành văn bản...");
  try {
    const fd = new FormData();
    fd.append("file", file);
    const res = await api("/api/customer/asr", { method: "POST", body: fd });
    $("chat-input").value = res.text;
    autoResizeInput();
    state.pendingIsAudio = true;
    const backendLabel = res.backend === "openai-whisper" ? "Đã nhận dạng và chuẩn hóa (Whisper)" : `Đã nhận dạng và chuẩn hóa (${res.backend})`;
    $("audio-status-text").textContent = backendLabel;
    $("audio-status-text").dataset.tone = "ok";
    $("chat-input").focus();
    showToast(`${backendLabel}. Kiểm tra và nhấn Gửi.`);
  } catch (e) {
    state.pendingIsAudio = false;
    $("audio-status-text").textContent = "Lỗi: " + e.message;
    $("audio-status-text").dataset.tone = "err";
    showToast("ASR lỗi: " + e.message);
  } finally {
    $("audio-input").value = "";
    setBusy(false);
  }
}

// ---------------- Customer Call Brief Renderer (Long-term Memory Summary) ----------------
function populateBriefSelect(selectedId) {
  const select = $("brief-conv-select");
  if (!select) return;
  select.replaceChildren(el("option", { value: "" }, t("brief_all_recent")));
  for (const c of state.conversations || []) {
    if (!c || !c.conversation_id || String(c.conversation_id).startsWith("ep::")) continue;
    const label = `${c.title || c.conversation_id}${c.updated_at ? " · " + formatDateTime(c.updated_at) : ""}`;
    select.append(el("option", { value: c.conversation_id }, label));
  }
  select.value = selectedId && !String(selectedId).startsWith("ep::") ? selectedId : "";
}

function renderCustomerCallBrief(data) {
  const box = $("brief-content");
  if (!box) return;
  const b = (data && data.call_brief) || {};
  const episodes = Array.isArray(data && data.recent_episodes) ? data.recent_episodes : [];
  const hasAny = Boolean(
    b.customer_name || b.product_advised || b.blocker || episodes.length
    || (b.must_not_ask_items && b.must_not_ask_items.length)
    || (b.must_carry_over_items && b.must_carry_over_items.length)
  );
  if (!hasAny) {
    box.replaceChildren(el("div", { class: "brief-card" }, el("p", { class: "panel-sub" }, t("brief_empty"))));
    return;
  }

  const kv = (label, val) => el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, label), el("span", { class: "brief-v" }, val || "—"));
  const cards = [];

  const titleText = (data && data.conversation_title) || t("brief_title");
  const head = el("div", { class: "brief-card-head" }, el("h3", {}, titleText));
  if (b.blocker_label || b.blocker) {
    head.append(el("span", { class: "brief-pill" }, b.blocker_label || b.blocker));
  }

  const grid = el(
    "div",
    { class: "brief-grid" },
    kv(state.prefs.lang === "en" ? "Customer" : "Khách hàng", `${b.customer_name || "Quý khách"} (${b.honorific || "anh/chị"})`),
    kv(state.prefs.lang === "en" ? "Phone" : "Số điện thoại", b.phone || "—"),
    kv(state.prefs.lang === "en" ? "Shipping Address" : "Địa chỉ giao hàng", b.shipping_address || "Chưa cập nhật"),
    kv(state.prefs.lang === "en" ? "Product Discussed" : "Sản phẩm quan tâm", b.product_name || b.product_advised || "Chưa xác định"),
    kv(state.prefs.lang === "en" ? "Issue / Blocker" : "Vấn đề / Chặn đơn", b.blocker_label || b.blocker || "Không có"),
  );

  const facts = b.profile_facts && typeof b.profile_facts === "object" ? b.profile_facts : {};
  for (const [fk, fv] of Object.entries(facts)) {
    if (fv == null || fv === "" || fk === "product_advised" || fk === "blocker") continue;
    grid.append(kv(fk, Array.isArray(fv) ? fv.join(", ") : typeof fv === "object" ? JSON.stringify(fv) : String(fv)));
  }

  const mainCard = el("div", { class: "brief-card" }, head, grid);

  const mustNotAsk = Array.isArray(b.must_not_ask_items) ? b.must_not_ask_items : [];
  if (mustNotAsk.length) {
    mainCard.append(
      el("div", { class: "brief-k", style: "margin-top:12px" }, state.prefs.lang === "en" ? "Remembered Info (Do Not Re-ask)" : "Thông tin đã nhớ (Không hỏi lại)"),
      el("div", { class: "brief-tags" }, mustNotAsk.map((it) => el("span", { class: "brief-pill ok" }, it.label || it.key))),
    );
  }
  const mustCarry = Array.isArray(b.must_carry_over_items) ? b.must_carry_over_items : [];
  if (mustCarry.length) {
    mainCard.append(
      el("div", { class: "brief-k", style: "margin-top:12px" }, state.prefs.lang === "en" ? "Carry-Over Context" : "Ngữ cảnh mang sang nhân viên / phiên sau"),
      el("div", { class: "brief-tags" }, mustCarry.map((it) => el("span", { class: "brief-pill" }, it.label || it.key))),
    );
  }
  cards.push(mainCard);

  const epCard = el(
    "div",
    { class: "brief-card" },
    el("div", { class: "brief-card-head" }, el("h3", {}, state.prefs.lang === "en" ? "Long-Term Memory Episodes" : "Trí nhớ dài hạn theo phiên tư vấn")),
  );
  if (!episodes.length) {
    epCard.append(el("p", { class: "panel-sub" }, state.prefs.lang === "en" ? "No recorded episodic memory entries yet." : "Chưa có bản ghi trí nhớ dài hạn nào."));
  } else {
    const epList = el("div", { class: "brief-grid" });
    for (const ep of episodes) {
      const priceText = ep.price_quoted_vnd != null ? ` · Báo giá: ${formatMoney(ep.price_quoted_vnd)}` : "";
      epList.append(
        el(
          "div",
          { class: "brief-kv" },
          el("span", { class: "brief-k" }, `${formatDateTime(ep.call_date)} · ${ep.channel || "web"} · ${ep.outcome || "—"}`),
          el("span", { class: "brief-v" }, `${ep.customer_goal || "Tư vấn sản phẩm"}${ep.product_name ? " — " + ep.product_name : ""}${priceText}`),
          ep.summary ? el("span", { class: "brief-k", style: "margin-top:4px" }, ep.summary) : null,
        ),
      );
    }
    epCard.append(epList);
  }
  cards.push(epCard);
  box.replaceChildren(...cards);
}

async function loadCustomerBrief(convId) {
  const box = $("brief-content");
  if (!box) return;
  if (!state.authenticated) {
    box.replaceChildren(
      el(
        "div",
        { class: "brief-card" },
        el("p", { class: "panel-sub" }, t("brief_login_prompt")),
        el("button", { type: "button", class: "btn-primary btn-sm", onclick: () => openAuthModal("phone") }, t("login_short")),
      ),
    );
    return;
  }
  if (!state.conversations.length) {
    try {
      const convRes = await api("/api/customer/conversations");
      state.conversations = convRes.conversations || [];
    } catch (_) {}
  }
  const targetId = convId && !String(convId).startsWith("ep::") ? String(convId) : "";
  state.briefConvId = targetId;
  populateBriefSelect(targetId);
  box.replaceChildren(el("div", { class: "brief-card" }, el("p", { class: "panel-sub" }, t("brief_loading"))));
  try {
    const qs = targetId ? `?conversation_id=${encodeURIComponent(targetId)}` : "";
    const data = await api(`/api/customer/inspector${qs}`);
    renderCustomerCallBrief(data);
  } catch (e) {
    box.replaceChildren(el("div", { class: "brief-card" }, el("p", { class: "panel-sub" }, e.message || "Không tải được Call Brief.")));
  }
}

// ---------------- Orders Renderer (Main View & Settings Tabs) ----------------
function statusTone(code) {
  if (code === "delivered") return "ok";
  if (code === "shipping" || code === "created") return "info";
  if (code === "pickup_scheduled" || code === "updated") return "warn";
  return "muted";
}

async function loadOrdersInto(container, statusGroup = "all", orderIdFilter = "") {
  container.replaceChildren();
  if (!state.authenticated) {
    container.append(
      el(
        "div",
        { class: "empty-state" },
        el("p", {}, "Hãy đăng nhập để xem lịch sử đơn hàng của bạn."),
        el("button", { type: "button", class: "btn-primary", onclick: () => openAuthModal("phone") }, t("menu_login"))
      )
    );
    return;
  }

  container.append(el("div", { class: "empty-state" }, "Đang tải danh sách đơn hàng..."));
  try {
    const q = new URLSearchParams({ status_group: statusGroup });
    if (orderIdFilter) q.set("order_id", orderIdFilter);
    const data = await api("/api/customer/orders?" + q.toString());
    container.replaceChildren();
    if (!data.orders.length) {
      container.append(el("div", { class: "empty-state" }, "Không có đơn hàng nào phù hợp."));
      return;
    }

    const grid = el("div", { class: "cards-stack" });
    for (const o of data.orders) {
      const itemsText = (o.lines || []).map((ln) => `${ln.product_name} × ${ln.qty}`).join(" · ");
      const meta = [
        o.created_on ? `Ngày đặt: ${o.created_on}` : null,
        o.total_vnd != null ? `Tổng tiền: ${formatMoney(o.total_vnd)}` : null,
        o.payment ? `Thanh toán: ${o.payment}` : null,
        o.estimated_delivery ? `Dự kiến giao: ${o.estimated_delivery}` : null,
      ].filter(Boolean);

      grid.append(
        el(
          "article",
          { class: "data-card" },
          el(
            "div",
            { class: "card-top" },
            el("span", { class: "card-code" }, o.order_id),
            el("span", { class: "badge " + statusTone(o.status) }, o.status_label)
          ),
          el("div", { style: "font-weight:600" }, itemsText || o.product_name),
          el("div", { class: "order-meta" }, meta.map((m) => el("span", {}, m)))
        )
      );
    }
    container.append(grid);
  } catch (e) {
    container.replaceChildren(el("div", { class: "empty-state" }, "Không tải được đơn hàng: " + e.message));
  }
}

// ---------------- Settings Page ----------------
function populateSettingsAccountForm() {
  const acc = state.account;
  if (!acc) return;
  $("set-name").value = acc.name || "";
  $("set-phone").value = acc.phone || "";
  $("set-email").value = acc.email || "";
  $("set-address").value = acc.shipping_address || "";
  $("set-bank").value = "";
  $("set-bank-hint").textContent = acc.has_bank_account
    ? `Đang lưu tài khoản ngân hàng: ${acc.bank_account_masked}`
    : "Chưa lưu tài khoản ngân hàng.";
}

function openSettingsTab(tab) {
  state.settingsTab = tab;
  document.querySelectorAll("#settings-nav .settings-nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.stab === tab);
  });
  for (const name of ["account", "purchased", "shipping", "appearance"]) {
    $("spane-" + name).hidden = name !== tab;
  }
  if (tab === "account") {
    populateSettingsAccountForm();
  } else if (tab === "purchased") {
    loadOrdersInto($("settings-purchased-list"), "purchased", "");
  } else if (tab === "shipping") {
    loadOrdersInto($("settings-shipping-list"), "shipping", "");
  } else if (tab === "appearance") {
    syncAppearanceControls();
  }
}

async function handleSaveAccountInfo(e) {
  e.preventDefault();
  if (!state.authenticated) return;
  const payload = {
    name: $("set-name").value.trim(),
    email: $("set-email").value.trim(),
    shipping_address: $("set-address").value.trim(),
  };
  const bankVal = $("set-bank").value.trim();
  if (bankVal) payload.bank_account = bankVal;
  try {
    const res = await sendJson("PATCH", "/api/customer/account", payload);
    state.account = res.account;
    populateSettingsAccountForm();
    syncAuthUI();
    showToast("Đã cập nhật thông tin tài khoản.");
  } catch (err) {
    showToast("Lỗi cập nhật: " + err.message);
  }
}

async function saveAppearanceToAccount() {
  if (!state.authenticated) {
    showToast("Đã lưu tạm giao diện trên trình duyệt.");
    return;
  }
  try {
    const res = await sendJson("PATCH", "/api/customer/account", { ui_prefs: state.prefs });
    state.account = res.account;
    showToast("Đã lưu tùy chỉnh giao diện vào tài khoản.");
  } catch (err) {
    showToast("Không lưu được giao diện: " + err.message);
  }
}

// ---------------- Event Wiring ----------------
function bindEvents() {
  $("brand-home-btn").addEventListener("click", () => {
    state.selectedCategory = "all";
    state.searchQuery = "";
    state.dealsOnly = false;
    $("product-search-input").value = "";
    $("product-search-clear").hidden = true;
    $("deals-only-check").checked = false;
    switchView("store");
    renderCategorySidebar();
    renderStorefront();
  });

  $("cat-sidebar-toggle").addEventListener("click", () => setCategorySidebarCollapsed(!state.catSidebarCollapsed));
  $("cat-close-btn").addEventListener("click", () => setCategorySidebarCollapsed(true));
  $("sidebar-backdrop").addEventListener("click", () => setCategorySidebarCollapsed(true));

  $("product-search-form").addEventListener("submit", (e) => {
    e.preventDefault();
    state.searchQuery = $("product-search-input").value;
    if (state.view !== "store") switchView("store");
    renderStorefront();
  });
  $("product-search-input").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    $("product-search-clear").hidden = !state.searchQuery;
    if (state.view !== "store") switchView("store");
    renderStorefront();
  });
  $("product-search-clear").addEventListener("click", () => {
    $("product-search-input").value = "";
    $("product-search-clear").hidden = true;
    state.searchQuery = "";
    renderStorefront();
  });
  $("deals-only-check").addEventListener("change", (e) => {
    state.dealsOnly = Boolean(e.target.checked);
    if (state.view !== "store") switchView("store");
    renderStorefront();
  });
  $("catalog-reset-btn").addEventListener("click", () => $("brand-home-btn").click());

  $("header-orders-btn").addEventListener("click", () => switchView("orders"));
  $("header-consult-btn").addEventListener("click", () => setChatDrawerOpen(!state.drawerOpen));
  $("close-chat-btn").addEventListener("click", () => setChatDrawerOpen(false));
  $("drawer-history-btn").addEventListener("click", () => setDrawerHistoryOpen(!state.historyOpen));
  $("drawer-history-close-btn").addEventListener("click", () => setDrawerHistoryOpen(false));
  $("drawer-history-refresh-btn").addEventListener("click", () => loadConversationHistory(false));
  $("drawer-brief-btn").addEventListener("click", () => {
    setDrawerOpen(false);
    state.briefConvId = state.conversationId && !String(state.conversationId).startsWith("ep::") ? state.conversationId : "";
    switchView("brief");
  });
  $("drawer-new-chat-btn").addEventListener("click", () => startNewChat());

  // Account Dropdown Menu (Far right icon)
  $("account-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    toggleAccountMenu();
  });
  document.addEventListener("click", (e) => {
    if (!$("account-menu").hidden && !$("account-menu").contains(e.target) && !$("account-btn").contains(e.target)) {
      toggleAccountMenu(false);
    }
  });
  $("menu-login-btn").addEventListener("click", () => {
    toggleAccountMenu(false);
    openAuthModal("phone");
  });
  $("menu-orders-btn").addEventListener("click", () => switchView("orders"));
  $("menu-history-btn").addEventListener("click", () => {
    toggleAccountMenu(false);
    state.historyOpen = true;
    setChatDrawerOpen(true);
    setDrawerHistoryOpen(true);
  });
  $("menu-settings-btn").addEventListener("click", () => {
    if (!state.authenticated) {
      toggleAccountMenu(false);
      openAuthModal("phone");
    } else {
      switchView("settings");
    }
  });
  $("menu-brief-btn").addEventListener("click", () => {
    if (!state.authenticated) {
      toggleAccountMenu(false);
      openAuthModal("phone");
    } else {
      switchView("brief");
    }
  });
  $("brief-back-store-btn").addEventListener("click", () => switchView("store"));
  $("brief-refresh-btn").addEventListener("click", () => loadCustomerBrief($("brief-conv-select").value));
  $("brief-conv-select").addEventListener("change", (e) => loadCustomerBrief(e.target.value));
  $("menu-logout-btn").addEventListener("click", () => {
    toggleAccountMenu(false);
    handleLogout();
  });
  $("lang-vi-btn").addEventListener("click", () => switchLanguage("vi"));
  $("lang-en-btn").addEventListener("click", () => switchLanguage("en"));

  // Product modal close
  $("product-modal-close").addEventListener("click", closeProductModal);
  $("product-modal").addEventListener("click", (e) => {
    if (e.target === $("product-modal")) closeProductModal();
  });

  // Chat composer & audio upload inside right drawer
  $("freeze-login-btn").addEventListener("click", () => openAuthModal("phone"));
  $("composer-form").addEventListener("click", () => {
    if (!state.authenticated) openAuthModal("phone");
  });
  $("composer-form").addEventListener("submit", (e) => {
    e.preventDefault();
    sendMessage();
  });
  $("composer-form").addEventListener("dragover", (e) => {
    e.preventDefault();
    if (state.authenticated && !state.busy) $("composer-form").classList.add("drag-over");
  });
  $("composer-form").addEventListener("dragleave", () => $("composer-form").classList.remove("drag-over"));
  $("composer-form").addEventListener("drop", (e) => {
    e.preventDefault();
    $("composer-form").classList.remove("drag-over");
    const dropped = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (dropped) uploadAudioFile(dropped);
  });
  $("chat-input").addEventListener("input", autoResizeInput);
  $("chat-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });
  $("attach-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    if (!state.authenticated) return openAuthModal("phone");
    $("audio-input").click();
  });
  $("upload-audio-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    if (!state.authenticated) return openAuthModal("phone");
    $("audio-input").click();
  });
  $("mic-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    if (!state.authenticated) return openAuthModal("phone");
    $("audio-input").click();
  });
  $("audio-clear-btn").addEventListener("click", () => clearAudioPreview());
  $("audio-input").addEventListener("change", (e) => uploadAudioFile(e.target.files[0]));

  document.querySelectorAll(".suggestion-row").forEach((btn) => {
    btn.addEventListener("click", () => sendMessage(btn.dataset.prompt));
  });
  $("request-handoff-btn").addEventListener("click", requestHandoff);
  $("end-chat-btn").addEventListener("click", endCurrentChat);

  // Orders view
  $("order-lookup-form").addEventListener("submit", (e) => {
    e.preventDefault();
    loadOrdersInto($("orders-list"), "all", $("order-id-input").value.trim());
  });
  $("orders-refresh-btn").addEventListener("click", () => loadOrdersInto($("orders-list"), "all", $("order-id-input").value.trim()));
  $("orders-back-store-btn").addEventListener("click", () => switchView("store"));

  // Settings navigation & forms
  $("settings-back-btn").addEventListener("click", () => switchView("store"));
  document.querySelectorAll("#settings-nav .settings-nav-item").forEach((btn) => {
    btn.addEventListener("click", () => openSettingsTab(btn.dataset.stab));
  });
  $("settings-account-form").addEventListener("submit", handleSaveAccountInfo);
  $("settings-logout-btn").addEventListener("click", handleLogout);

  // Appearance controls
  document.querySelectorAll("#accent-swatches .color-swatch").forEach((btn) => {
    btn.addEventListener("click", () => applyAppearance({ ...state.prefs, accent: btn.dataset.accent }));
  });
  $("custom-accent-picker").addEventListener("input", (e) => applyAppearance({ ...state.prefs, accent: e.target.value }));
  document.querySelectorAll("#font-family-options .option-card").forEach((btn) => {
    btn.addEventListener("click", () => applyAppearance({ ...state.prefs, font_family: btn.dataset.font }));
  });
  document.querySelectorAll("#font-size-options .option-card").forEach((btn) => {
    btn.addEventListener("click", () => applyAppearance({ ...state.prefs, font_size: btn.dataset.size }));
  });
  document.querySelectorAll("#chat-bg-options .bg-card[data-bg]").forEach((btn) => {
    btn.addEventListener("click", () => applyAppearance({ ...state.prefs, chat_bg: btn.dataset.bg }));
  });
  $("custom-bg-picker").addEventListener("input", (e) =>
    applyAppearance({ ...state.prefs, chat_bg: "custom", custom_bg: e.target.value })
  );
  $("reset-appearance-btn").addEventListener("click", () => {
    applyAppearance({ ...DEFAULT_PREFS });
    showToast("Đã khôi phục giao diện mặc định.");
  });
  $("save-appearance-btn").addEventListener("click", saveAppearanceToAccount);

  // Auth modal wiring
  $("auth-close-btn").addEventListener("click", closeAuthModal);
  $("auth-modal").addEventListener("click", (e) => {
    if (e.target === $("auth-modal")) closeAuthModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!$("auth-modal").hidden) closeAuthModal();
      else if (!$("product-modal").hidden) closeProductModal();
      else if (!$("account-menu").hidden) toggleAccountMenu(false);
      else if (state.historyOpen) setDrawerHistoryOpen(false);
    }
  });
  document.querySelectorAll("[data-auth-back]").forEach((btn) => {
    btn.addEventListener("click", () => showAuthStep(btn.dataset.authBack));
  });
  document.querySelectorAll("[data-demo-phone]").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("auth-phone-input").value = btn.dataset.demoPhone || "";
      $("auth-phone-input").focus();
    });
  });
  $("auth-step-phone").addEventListener("submit", handleCheckPhone);
  $("auth-step-login").addEventListener("submit", handleLogin);
  $("auth-step-activate").addEventListener("submit", handleActivate);
  $("auth-go-register-btn").addEventListener("click", () => {
    $("reg-phone").value = state.pendingPhone;
    $("reg-name").value = "";
    $("reg-password").value = "";
    $("reg-address").value = "";
    $("reg-email").value = "";
    $("reg-bank").value = "";
    showAuthStep("register");
  });
  $("auth-step-register").addEventListener("submit", handleRegister);
}

async function handleIncomingHandoffParams() {
  const params = new URLSearchParams(window.location.search);
  const phone = (params.get("phone") || "").trim();
  const wantsHandoff = params.get("handoff") === "1";
  if (!phone && !wantsHandoff) return;

  window.history.replaceState({}, "", window.location.pathname);
  if (!state.authenticated) {
    setChatDrawerOpen(true);
    openAuthModal("phone");
    if (phone) {
      $("auth-phone-input").value = phone;
      await checkPhoneNumber(phone);
    }
    return;
  }

  await resumeOpenConversation();
  const cleanUrlPhone = phone.replace(/\D/g, "");
  const cleanAccPhone = String((state.account && state.account.phone) || "").replace(/\D/g, "");
  if (cleanUrlPhone && cleanAccPhone && cleanUrlPhone !== cleanAccPhone) {
    showToast(`Bạn đang đăng nhập bằng ${state.account.phone}. Hãy đăng xuất và đăng nhập bằng ${phone} để vào phiên hand-off từ cuộc gọi.`);
  }
}

async function init() {
  loadLocalPrefs();
  if (window.innerWidth <= 980) {
    setCategorySidebarCollapsed(true);
  }
  bindEvents();
  try {
    const me = await api("/api/customer/auth/me");
    if (me.reference_date) state.referenceDate = me.reference_date;
    state.authenticated = Boolean(me.authenticated && me.account);
    state.account = me.account || null;
    if (state.authenticated && state.account.ui_prefs) {
      applyAppearance(state.account.ui_prefs, true);
    }
  } catch (_) {
    state.authenticated = false;
    state.account = null;
  }
  syncAuthUI();
  await loadCatalog();
  if (state.authenticated) {
    await resumeOpenConversation();
  }
  await handleIncomingHandoffParams();
}

init();
