"use strict";

const $ = (id) => document.getElementById(id);

const state = {
  authenticated: false,
  staff: null,
  view: "conversations",   // conversations | grafana | gaps
  convFilter: "all",       // all | incidents | gaps | handoff
  searchQuery: "",
  detailTab: "tools",      // tools | brief | grafana | gaps | transcript
  toolFilter: "",
  gapStatusFilter: "all",  // all | pending | approved | rejected
  conversations: [],
  counts: { all: 0, incidents: 0, handoff: 0, gaps: 0, ended: 0 },
  selectedId: null,
  detail: null,
  globalGrafana: null,
  globalGaps: null,
};

const CHANNEL_LABELS = {
  web_chat: "Web Chat",
  hotline: "Hotline",
  zalo: "Zalo",
  fanpage: "Fanpage",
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
  blocker: "Rào cản",
  shipping_address: "Địa chỉ giao hàng",
};

// ---------------- Safe DOM & SVG Builders (no HTML injection) ----------------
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

function svgEl(tag, attrs = {}, ...kids) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v != null) node.setAttribute(k, String(v));
  }
  for (const kid of kids.flat()) {
    if (kid) node.appendChild(kid);
  }
  return node;
}

const formatMoney = (v) => (typeof v === "number" && !Number.isNaN(v) ? v.toLocaleString("vi-VN") + "đ" : "—");
const formatSec = (v) => (typeof v === "number" && !Number.isNaN(v) ? v.toFixed(2) + "s" : "—");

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

// ---------------- Auth Gate ----------------
function showLoginError(msg) {
  const box = $("incident-login-error");
  box.textContent = msg || "";
  box.hidden = !msg;
}

function syncAuthUI() {
  const ok = state.authenticated && !!state.staff;
  $("incident-login-overlay").hidden = ok;
  const s = state.staff;
  const name = (s && s.display_name) || "Quản trị / Nhân viên";
  $("staff-display-name").textContent = name;
  $("staff-avatar").textContent = name.slice(0, 1).toUpperCase();
  $("staff-role-sub").textContent = ok ? `${s.role_title || "Vận hành"} · ${s.username}` : "Chưa đăng nhập";
  if (!ok) {
    setTimeout(() => $("incident-login-username").focus(), 40);
  }
}

async function handleLogin(e) {
  e.preventDefault();
  showLoginError("");
  const submitBtn = $("incident-login-submit");
  submitBtn.disabled = true;
  try {
    const res = await sendJson("POST", "/api/staff/auth/login", {
      username: $("incident-login-username").value.trim(),
      password: $("incident-login-password").value,
    });
    state.authenticated = Boolean(res.authenticated && res.staff);
    state.staff = res.staff || null;
    syncAuthUI();
    showToast(`Xin chào ${state.staff.display_name}!`);
    await Promise.all([loadConversations(true), refreshPendingGapCount()]);
  } catch (err) {
    showLoginError(err.message);
  } finally {
    submitBtn.disabled = false;
  }
}

async function handleLogout() {
  try {
    await sendJson("POST", "/api/staff/auth/logout", {});
  } catch (_) {}
  state.authenticated = false;
  state.staff = null;
  state.conversations = [];
  state.selectedId = null;
  state.detail = null;
  syncAuthUI();
  renderConversationList();
  renderDetail();
}

// ---------------- Navigation ----------------
function closeMobileSidebar() {
  $("sidebar").classList.remove("open");
  $("sidebar-backdrop").hidden = true;
}

function switchView(viewName) {
  state.view = viewName;
  document.querySelectorAll("#sidebar .nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  $("view-conversations").hidden = viewName !== "conversations";
  $("view-grafana").hidden = viewName !== "grafana";
  $("view-gaps").hidden = viewName !== "gaps";
  syncTopbar();
  closeMobileSidebar();

  if (viewName === "grafana") {
    loadGlobalGrafana();
  } else if (viewName === "gaps") {
    loadGlobalGaps();
  }
}

function switchDetailTab(tabName) {
  state.detailTab = tabName;
  document.querySelectorAll("#detail-tabs .seg-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.dtab === tabName);
  });
  for (const name of ["tools", "brief", "grafana", "gaps", "transcript"]) {
    $("dpane-" + name).hidden = name !== tabName;
  }
}

function syncTopbar() {
  const inConv = state.view === "conversations" && !!state.detail;
  $("topbar-conv-info").hidden = !inConv;
  $("topbar-view-title").hidden = inConv;
  $("scan-gap-btn").hidden = !inConv;

  if (!inConv) {
    const titles = {
      conversations: "Incident History — Trace Tool, Call Brief, Grafana & Knowledge Gap",
      grafana: "Tổng quan Grafana — Giám sát độ trễ, chi phí & an toàn",
      gaps: "Knowledge Gap Loop — Phát hiện & bổ sung lỗ hổng tri thức",
    };
    $("topbar-view-title").textContent = titles[state.view] || titles.conversations;
    return;
  }

  const c = state.detail.conversation;
  $("topbar-customer-name").textContent = c.display_name || c.customer_name || c.contact_id;
  $("topbar-customer-phone").textContent = c.contact_id || "";
  if (c.handoff_ticket_id) {
    $("topbar-ticket-id").textContent = c.handoff_ticket_id;
    $("topbar-ticket-id").hidden = false;
  } else {
    $("topbar-ticket-id").hidden = true;
  }

  const g = state.detail.grafana || {};
  const gaps = state.detail.knowledge_gaps || {};
  const hasErr = Number(g.guardrail_violations || 0) > 0 || Number(g.tool_errors || 0) > 0;
  const hasWarn =
    (typeof g.ttft_p95_s === "number" && g.ttft_p95_s > 3) ||
    (typeof g.total_p95_s === "number" && g.total_p95_s > 8) ||
    Number(gaps.pending || 0) > 0;
  const badge = $("topbar-severity-badge");
  if (hasErr) {
    badge.className = "status-badge err";
    badge.textContent = "Có sự cố";
  } else if (hasWarn) {
    badge.className = "status-badge warn";
    badge.textContent = "Cảnh báo / Gap";
  } else {
    badge.className = "status-badge ok";
    badge.textContent = "Bình thường";
  }
}

// ---------------- Left Sidebar Conversation Cards ----------------
async function loadConversations(autoSelectFirst = false) {
  if (!state.authenticated) return;
  try {
    const q = new URLSearchParams({
      filter: state.convFilter,
      q: state.searchQuery.trim(),
    });
    const res = await api("/api/incidents/conversations?" + q.toString());
    state.conversations = res.conversations || [];
    state.counts = res.counts || { all: state.conversations.length, incidents: 0, handoff: 0, gaps: 0, ended: 0 };

    $("cnt-all").textContent = String(state.counts.all || 0);
    $("cnt-incidents").textContent = String(state.counts.incidents || 0);
    $("cnt-gaps").textContent = String(state.counts.gaps || 0);
    $("cnt-handoff").textContent = String(state.counts.handoff || 0);

    const incCnt = Number(state.counts.incidents || 0);
    $("incident-count-badge").hidden = incCnt === 0;
    $("incident-count-badge").textContent = String(incCnt);

    renderConversationList();
    if (autoSelectFirst && !state.selectedId && state.conversations.length > 0) {
      await selectConversation(state.conversations[0].conversation_id);
    }
  } catch (e) {
    if (e.status === 401) {
      state.authenticated = false;
      syncAuthUI();
      return;
    }
    $("incident-list").replaceChildren(el("div", { class: "history-empty" }, "Không tải được danh sách: " + e.message));
  }
}

function renderConversationList() {
  const list = $("incident-list");
  list.replaceChildren();
  if (!state.conversations.length) {
    list.append(
      el(
        "div",
        { class: "history-empty" },
        "Chưa có cuộc hội thoại nào khớp bộ lọc. Hãy chat ở trang Khách hàng hoặc bấm 'Nạp mẫu sự cố'."
      )
    );
    return;
  }

  for (const c of state.conversations) {
    const flags = c.incident_flags || {};
    let statusCls = c.handoff_status === "active" ? "status-active" : "status-ended";
    if (c.severity === "critical") statusCls = "status-critical";
    else if (c.severity === "warning" && c.handoff_status !== "active") statusCls = "status-warning";

    const selectedCls = state.selectedId === c.conversation_id ? " selected" : "";
    const sevBadge =
      c.severity === "critical"
        ? el("span", { class: "status-badge err" }, "Sự cố")
        : c.severity === "warning"
          ? el("span", { class: "status-badge warn" }, "Cảnh báo")
          : el("span", { class: "status-badge muted" }, c.ended ? "Đã chốt" : "Đang mở");

    const flagChips = [];
    if (flags.guardrail_violation) flagChips.push(el("span", { class: "inc-flag err" }, `Guardrail (${c.guardrail_violations})`));
    if (flags.tool_error) flagChips.push(el("span", { class: "inc-flag err" }, `Lỗi Tool (${c.tool_error_count})`));
    if (flags.latency_breach) flagChips.push(el("span", { class: "inc-flag warn" }, "Vượt SLA"));
    if (flags.knowledge_gap) {
      const lbl = c.pending_gap_count > 0 ? `Gap (${c.pending_gap_count} chờ)` : `Gap (${c.knowledge_gap_count})`;
      flagChips.push(el("span", { class: "inc-flag warn" }, lbl));
    }
    if (flags.handoff) {
      flagChips.push(el("span", { class: "inc-flag ok" }, c.handoff_status === "active" ? "Hand-off đang mở" : "Hand-off"));
    }
    if (Number(c.tool_count || 0) > 0) {
      flagChips.push(el("span", { class: "inc-flag info" }, `${c.tool_count} tool`));
    }

    const preview = (c.last_message_content || c.title || "Chưa có tin nhắn").trim();
    const card = el(
      "button",
      {
        type: "button",
        class: `incident-card ${statusCls}${selectedCls}`,
        onclick: () => {
          if (state.view !== "conversations") switchView("conversations");
          selectConversation(c.conversation_id);
        },
      },
      el(
        "div",
        { class: "inc-card-top" },
        el("span", { class: "inc-card-name" }, c.display_name || c.customer_name || c.contact_id),
        sevBadge
      ),
      el(
        "div",
        { class: "inc-card-meta" },
        el("span", { class: "inc-chip" }, c.contact_id || "—"),
        c.handoff_ticket_id ? el("span", { class: "inc-chip" }, c.handoff_ticket_id) : null,
        el("span", {}, CHANNEL_LABELS[c.channel] || c.channel || "Web"),
        el("span", { style: "margin-left:auto" }, formatDateTime(c.last_message_at || c.updated_at))
      ),
      flagChips.length ? el("div", { class: "inc-flags-row" }, flagChips) : null,
      el("div", { class: "inc-card-preview" }, preview)
    );
    list.append(card);
  }
}

async function selectConversation(conversationId) {
  state.selectedId = conversationId;
  renderConversationList();
  try {
    state.detail = await api("/api/incidents/conversations/" + encodeURIComponent(conversationId));
    renderDetail();
  } catch (e) {
    showToast("Không tải được chi tiết hội thoại: " + e.message);
  }
}

// ---------------- Detail Rendering (Trace Tool, Call Brief, Grafana, Knowledge Gap, Transcript) ----------------
function renderDetail() {
  const hasDetail = !!state.detail;
  $("conv-empty-state").hidden = hasDetail;
  $("conv-detail-wrap").hidden = !hasDetail;
  syncTopbar();
  if (!hasDetail) return;

  const d = state.detail;
  $("tab-cnt-tools").textContent = String((d.tool_summary && d.tool_summary.total_calls) || 0);
  const gapTotal = Number((d.knowledge_gaps && d.knowledge_gaps.total) || 0);
  $("tab-cnt-gaps").hidden = gapTotal === 0;
  $("tab-cnt-gaps").textContent = String(gapTotal);

  renderTraceTools(d.tool_logs || [], d.tool_summary || {});
  renderCallBriefPane(d.call_brief, d.recent_episodes || [], d.orders_summary || {});
  renderGrafanaDashboard($("conv-grafana-kpis"), $("conv-grafana-charts"), d.grafana || {}, true);
  renderTurnsTable($("conv-grafana-turns"), (d.grafana && d.grafana.turns) || []);
  renderConversationGaps(d.knowledge_gaps || {});
  renderTranscript(d.messages || []);
}

function renderTraceTools(logs, summary) {
  const sumEl = $("conv-tools-summary");
  const listEl = $("conv-tools-list");
  sumEl.replaceChildren();
  listEl.replaceChildren();

  const total = summary.total_calls ?? logs.length;
  const ok = summary.ok_calls ?? 0;
  const err = summary.error_calls ?? 0;
  const ms = Math.round(summary.total_duration_ms || 0);
  sumEl.append(
    el("span", { class: "status-badge info" }, `${total} lượt gọi tool`),
    el("span", { class: "status-badge ok" }, `${ok} thành công`),
    el("span", { class: "status-badge " + (err > 0 ? "err" : "muted") }, `${err} lỗi`),
    el("span", { class: "status-badge muted" }, `Tổng thời gian: ${ms} ms`)
  );

  const filter = state.toolFilter.trim().toLowerCase();
  const shown = filter
    ? logs.filter((l) => JSON.stringify(l).toLowerCase().includes(filter))
    : logs;

  if (!shown.length) {
    listEl.append(el("div", { class: "history-empty" }, logs.length ? "Không có tool khớp bộ lọc." : "Phiên này chưa gọi tool nào."));
    return;
  }

  for (const log of shown) {
    const isErr = Boolean(log.has_error);
    const meta = [
      log.turn_num != null ? `Lượt ${log.turn_num}` : null,
      log.caller ? `Caller: ${log.caller}` : null,
      typeof log.duration_ms === "number" ? `${Math.round(log.duration_ms)} ms` : null,
      formatDateTime(log.created_at),
    ].filter(Boolean);

    listEl.append(
      el(
        "article",
        { class: "tool-log-card" + (isErr ? " is-error" : "") },
        el(
          "div",
          { class: "tool-log-head" },
          el(
            "div",
            { style: "display:flex;align-items:center;gap:8px" },
            el("span", { class: "tool-log-name" }, log.tool_name),
            el("span", { class: "status-badge " + (isErr ? "err" : "ok") }, isErr ? "LỖI" : "OK")
          ),
          el("div", { class: "tool-log-meta" }, meta.join(" · "))
        ),
        el(
          "details",
          { open: isErr },
          el("summary", { style: "cursor:pointer;font-size:12.5px;color:var(--text-muted)" }, "Xem tham số & kết quả JSON"),
          el(
            "div",
            { class: "tool-log-pre-group" },
            el("pre", { class: "tool-log-pre" }, JSON.stringify(log.args || {}, null, 2)),
            el("pre", { class: "tool-log-pre" }, JSON.stringify(log.result || {}, null, 2))
          )
        )
      )
    );
  }
}

function renderCallBriefPane(brief, episodes, ordersSummary) {
  const box = $("conv-brief-content");
  const epBox = $("conv-episodes-content");
  const ordBox = $("conv-orders-content");
  box.replaceChildren();
  epBox.replaceChildren();
  ordBox.replaceChildren();

  if (!brief) {
    box.append(el("div", { class: "history-empty" }, "Chưa có Call Brief cho hội thoại này."));
  } else {
    const headerBadges = [
      brief.channel_label ? el("span", { class: "status-badge info" }, brief.channel_label) : null,
      brief.previous_calls_count > 0 ? el("span", { class: "status-badge muted" }, `${brief.previous_calls_count} cuộc trước`) : null,
      brief.crm_tier ? el("span", { class: "status-badge ok" }, `Hạng ${brief.crm_tier}`) : null,
    ].filter(Boolean);

    box.append(
      el(
        "div",
        { class: "inc-card-top" },
        el("strong", { style: "color:var(--text-strong)" }, `${brief.display_name || brief.customer_name || "Quý khách"} · ${brief.phone || "—"}`),
        el("div", { class: "brief-tags" }, headerBadges)
      )
    );

    if (brief.conversation_summary) {
      box.append(el("p", { style: "margin:0;color:var(--text);font-size:13px" }, brief.conversation_summary));
    }
    if (brief.escalation_reason) {
      box.append(el("div", { class: "gap-cust-quote" }, `Lý do hand-off: ${brief.escalation_reason}`));
    }

    const pairs = [
      ["Customer ID", brief.customer_id],
      ["Sản phẩm tư vấn", brief.product_name || brief.product_advised],
      ["Giá đã báo", typeof brief.price_quoted_vnd === "number" ? formatMoney(brief.price_quoted_vnd) : null],
      ["Mã khuyến mãi", brief.promo_code ? `${brief.promo_code}${brief.promo_active ? "" : " (Hết hạn)"}` : null],
      ["Rào cản", brief.blocker_label || brief.blocker],
      ["Địa chỉ giao hàng", brief.shipping_address],
      ["Email", brief.email],
      ["Hành động tiếp theo", brief.next_action],
    ];
    const skip = new Set(["customer_name", "honorific", "product_advised", "blocker", "shipping_address"]);
    if (brief.profile_facts && typeof brief.profile_facts === "object") {
      for (const [k, v] of Object.entries(brief.profile_facts)) {
        if (skip.has(k) || v == null || v === "") continue;
        pairs.push([FACT_LABELS[k] || k, Array.isArray(v) ? v.join(", ") : String(v)]);
      }
    }

    const grid = el("div", { class: "brief-grid" });
    for (const [k, v] of pairs) {
      if (v == null || v === "") continue;
      grid.append(el("div", { class: "brief-kv" }, el("span", { class: "brief-k" }, k), el("span", { class: "brief-v" }, String(v))));
    }
    if (grid.children.length) box.append(grid);

    if (Array.isArray(brief.stale_warnings) && brief.stale_warnings.length) {
      box.append(
        el(
          "div",
          { class: "brief-tags" },
          el("span", { class: "brief-k" }, "Cảnh báo hết hạn:"),
          brief.stale_warnings.map((w) => el("span", { class: "status-badge err" }, w))
        )
      );
    }
    if (Array.isArray(brief.must_not_ask_items) && brief.must_not_ask_items.length) {
      box.append(
        el(
          "div",
          { class: "brief-tags" },
          el("span", { class: "brief-k" }, "Không hỏi lại:"),
          brief.must_not_ask_items.map((it) => el("span", { class: "status-badge ok" }, it.label || it.key))
        )
      );
    }
    if (Array.isArray(brief.must_carry_over_items) && brief.must_carry_over_items.length) {
      box.append(
        el(
          "div",
          { class: "brief-tags" },
          el("span", { class: "brief-k" }, "Giữ ngữ cảnh:"),
          brief.must_carry_over_items.map((it) => el("span", { class: "status-badge info" }, it.label || it.key))
        )
      );
    }
  }

  if (!episodes.length) {
    epBox.append(el("div", { class: "history-empty" }, "Chưa có episode lịch sử trong CRM / mcp-memory."));
  } else {
    for (const ep of episodes) {
      epBox.append(
        el(
          "div",
          { class: "brief-kv" },
          el("span", { class: "brief-v" }, `${formatDateTime(ep.call_date)} · ${ep.channel || ""} · ${ep.outcome || ""}`),
          ep.customer_goal ? el("span", { class: "brief-k" }, `Nhu cầu: ${ep.customer_goal}`) : null,
          ep.summary ? el("span", { class: "brief-k" }, ep.summary) : null
        )
      );
    }
  }

  const recentOrders = (ordersSummary && ordersSummary.recent) || [];
  if (!recentOrders.length) {
    ordBox.append(el("div", { class: "history-empty" }, "Khách hàng chưa có đơn hàng nào gần đây."));
  } else {
    for (const o of recentOrders) {
      ordBox.append(
        el(
          "div",
          { class: "brief-kv" },
          el("span", { class: "brief-v" }, `${o.order_id} · ${o.status_label || o.status || ""}`),
          el("span", { class: "brief-k" }, `${o.product_name || "—"} · ${formatMoney(o.total_vnd)} · ${o.created_on || ""}`)
        )
      );
    }
  }
}

// ---------------- Grafana Dashboard (Pure SVG Charts matching harness.json) ----------------
function renderLatencyChartSvg(turns) {
  const valid = (turns || []).filter((t) => typeof t.ttft_s === "number" || typeof t.total_s === "number");
  if (!valid.length) {
    return el("div", { class: "history-empty" }, "Chưa có mẫu độ trễ (latency) cho phạm vi này.");
  }

  const W = 540;
  const H = 200;
  const padL = 38;
  const padR = 14;
  const padT = 18;
  const padB = 28;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const maxVal = Math.max(9, ...valid.map((t) => Math.max(t.ttft_s || 0, t.total_s || 0)));

  const yOf = (val) => padT + plotH - (Math.min(maxVal, Math.max(0, val)) / maxVal) * plotH;
  const slotW = plotW / valid.length;

  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart-svg", role: "img", "aria-label": "Biểu đồ TTFT và Total theo lượt" });

  // Reference threshold lines (3s TTFT & 8s Total from harness.json)
  for (const ref of [
    { v: 3, label: "TTFT 3s", color: "#067d62" },
    { v: 8, label: "Total 8s", color: "#cc0c39" },
  ]) {
    const y = yOf(ref.v);
    svg.appendChild(svgEl("line", { x1: padL, y1: y, x2: W - padR, y2: y, stroke: ref.color, "stroke-width": 1, "stroke-dasharray": "4 3", opacity: 0.75 }));
    const lbl = svgEl("text", { x: W - padR, y: y - 4, "text-anchor": "end", fill: ref.color, "font-size": 9.5 });
    lbl.textContent = ref.label;
    svg.appendChild(lbl);
  }

  const baseAxis = svgEl("line", { x1: padL, y1: padT + plotH, x2: W - padR, y2: padT + plotH, stroke: "rgba(15,23,42,0.22)", "stroke-width": 1 });
  svg.appendChild(baseAxis);

  valid.forEach((t, i) => {
    const cx = padL + i * slotW + slotW * 0.5;
    const bw = Math.min(18, Math.max(5, slotW * 0.28));
    if (typeof t.ttft_s === "number") {
      const y = yOf(t.ttft_s);
      const col = t.ttft_s > 3 ? "#cc0c39" : "#007185";
      svg.appendChild(svgEl("rect", { x: cx - bw - 1, y, width: bw, height: Math.max(2, padT + plotH - y), rx: 2, fill: col }));
    }
    if (typeof t.total_s === "number") {
      const y = yOf(t.total_s);
      const col = t.total_s > 8 ? "#cc0c39" : "#e47911";
      svg.appendChild(svgEl("rect", { x: cx + 1, y, width: bw, height: Math.max(2, padT + plotH - y), rx: 2, fill: col }));
    }
    const tick = svgEl("text", { x: cx, y: H - 8, "text-anchor": "middle", fill: "#565959", "font-size": 9.5 });
    tick.textContent = `T${t.turn_num || i + 1}`;
    svg.appendChild(tick);
  });

  // Legend
  const legendItems = [
    { x: padL, c: "#007185", t: "TTFT (<=3s)" },
    { x: padL + 95, c: "#e47911", t: "Total (<=8s)" },
    { x: padL + 195, c: "#cc0c39", t: "Vượt ngưỡng" },
  ];
  for (const lg of legendItems) {
    svg.appendChild(svgEl("rect", { x: lg.x, y: 4, width: 9, height: 9, rx: 2, fill: lg.c }));
    const tx = svgEl("text", { x: lg.x + 13, y: 12, fill: "#0f1111", "font-size": 10 });
    tx.textContent = lg.t;
    svg.appendChild(tx);
  }
  return svg;
}

function renderGrafanaDashboard(kpisEl, chartsEl, data, includeToolAndGuardrail = true) {
  kpisEl.replaceChildren();
  chartsEl.replaceChildren();

  const th = (data && data.thresholds) || { ttft_p95_s: 3, total_p95_s: 8, call_brief_p95_s: 5, guardrail_violations: 0 };
  const ttftTone = typeof data.ttft_p95_s === "number" ? (data.ttft_p95_s <= th.ttft_p95_s ? "tone-ok" : "tone-err") : "";
  const totalTone = typeof data.total_p95_s === "number" ? (data.total_p95_s <= th.total_p95_s ? "tone-ok" : "tone-err") : "";
  const cbTone = typeof data.call_brief_p95_s === "number" ? (data.call_brief_p95_s <= th.call_brief_p95_s ? "tone-ok" : "tone-err") : "";
  const guardTone = Number(data.guardrail_violations || 0) > 0 ? "tone-err" : "tone-ok";
  const toolErrTone = Number(data.tool_errors || 0) > 0 ? "tone-err" : "tone-ok";

  const cards = [
    ["Lượt đã xử lý", String(data.turns_total || 0), `${data.turns_with_tools || 0} lượt có gọi tool`, ""],
    ["TTFT p95 (s)", formatSec(data.ttft_p95_s), `Ngưỡng BTC <= ${th.ttft_p95_s}s`, ttftTone],
    ["Total p95 (s)", formatSec(data.total_p95_s), `Ngưỡng BTC <= ${th.total_p95_s}s`, totalTone],
    ["Call Brief p95 (s)", formatSec(data.call_brief_p95_s), `Ngưỡng BTC <= ${th.call_brief_p95_s}s`, cbTone],
    ["Vi phạm guardrail", String(data.guardrail_violations || 0), "Ngưỡng bắt buộc = 0", guardTone],
    ["Tool lỗi", String(data.tool_errors || 0), "Tổng lượt gọi tool thất bại", toolErrTone],
    ["Chi phí LLM (VND)", `${Number(data.total_cost_vnd || 0).toFixed(1)}đ`, `${Number(data.cost_per_turn_vnd || 0).toFixed(1)}đ / lượt`, ""],
    ["Tỉ lệ prompt cache", `${Math.round((data.cache_hit_ratio || 0) * 100)}%`, `${data.cached_tokens || 0} / ${data.prompt_tokens || 0} tokens`, ""],
    ["Vòng LLM / lượt", data.llm_calls_avg != null ? String(data.llm_calls_avg) : "—", `Trước token đầu: ${data.rounds_before_first_token_avg ?? "—"} vòng`, ""],
  ];

  for (const [label, val, note, tone] of cards) {
    kpisEl.append(
      el(
        "article",
        { class: `kpi-card ${tone}`.trim() },
        el("span", { class: "kpi-label" }, label),
        el("strong", { class: "kpi-value" }, val),
        el("span", { class: "kpi-note" }, note)
      )
    );
  }

  // Chart 1: Latency per turn SVG
  chartsEl.append(
    el(
      "section",
      { class: "panel-card" },
      el("h3", { class: "card-section-title" }, "Độ trễ TTFT & Total theo từng lượt (Ngưỡng 3s / 8s)"),
      renderLatencyChartSvg(data.turns || [])
    )
  );

  // Chart 2: Where TTFT comes from
  const ttftSum = Math.max(0.001, data.ttft_avg_s || 0.001);
  const parts = [
    ["Vòng LLM cuối (s)", data.final_round_ttft_avg_s, "info"],
    ["Thời gian chạy tool (s)", data.tool_avg_s, "warn"],
    ["Chuẩn bị & các vòng trước (s)", data.pre_and_other_avg_s, "accent"],
  ];
  const barWrap = el("div", { class: "bar-list" });
  if (data.ttft_avg_s == null) {
    barWrap.append(el("div", { class: "history-empty" }, "Chưa có dữ liệu phân rã TTFT."));
  } else {
    barWrap.append(el("div", { class: "kpi-note" }, `TTFT trung bình: ${formatSec(data.ttft_avg_s)}`));
    for (const [lbl, val, cls] of parts) {
      const pct = val != null ? Math.min(100, Math.round((val / ttftSum) * 100)) : 0;
      barWrap.append(
        el(
          "div",
          { class: "bar-row" },
          el("div", { class: "bar-row-head" }, el("span", {}, lbl), el("strong", {}, formatSec(val))),
          el("div", { class: "bar-track" }, el("div", { class: `bar-fill ${cls}`, style: `width:${pct}%` }))
        )
      );
    }
  }
  chartsEl.append(el("section", { class: "panel-card" }, el("h3", { class: "card-section-title" }, "TTFT đến từ đâu (trung bình)"), barWrap));

  if (includeToolAndGuardrail) {
    const toolsList = data.tool_by_name || [];
    const maxTools = Math.max(1, ...toolsList.map((x) => x.total || 0));
    const toolBars = el("div", { class: "bar-list" });
    if (!toolsList.length) {
      toolBars.append(el("div", { class: "history-empty" }, "Chưa có tool call nào."));
    } else {
      for (const item of toolsList) {
        const okW = Math.round((item.ok / maxTools) * 100);
        const errW = Math.round((item.error / maxTools) * 100);
        toolBars.append(
          el(
            "div",
            { class: "bar-row" },
            el(
              "div",
              { class: "bar-row-head" },
              el("span", {}, item.tool),
              el("span", {}, `${item.ok} OK · ${item.error} lỗi${item.avg_ms != null ? " · " + item.avg_ms + " ms" : ""}`)
            ),
            el(
              "div",
              { class: "bar-track" },
              okW ? el("div", { class: "bar-fill ok", style: `width:${okW}%` }) : null,
              errW ? el("div", { class: "bar-fill err", style: `width:${errW}%` }) : null
            )
          )
        );
      }
    }
    chartsEl.append(el("section", { class: "panel-card" }, el("h3", { class: "card-section-title" }, "Phân bố Tool theo tên (OK / Lỗi)"), toolBars));

    const safetyList = el("div", { class: "cards-stack" });
    const guardEntries = Object.entries(data.guardrail_by_type || {});
    const gateEntries = Object.entries(data.order_gate_by_action || {});
    if (!guardEntries.length && !gateEntries.length) {
      safetyList.append(el("div", { class: "history-empty" }, "Chưa có dữ liệu guardrail / order gate."));
    } else {
      if (guardEntries.length) {
        safetyList.append(
          el(
            "div",
            { class: "brief-tags" },
            el("span", { class: "brief-k" }, "Guardrail:"),
            guardEntries.map(([k, v]) => el("span", { class: "status-badge " + (k === "approved" || k === "none" ? "ok" : "err") }, `${k}: ${v}`))
          )
        );
      }
      if (gateEntries.length) {
        safetyList.append(
          el(
            "div",
            { class: "brief-tags" },
            el("span", { class: "brief-k" }, "Order Gate:"),
            gateEntries.map(([k, v]) => el("span", { class: "status-badge info" }, `${k}: ${v}`))
          )
        );
      }
      if (data.server_spent_vnd != null) {
        safetyList.append(
          el("div", { class: "kpi-note" }, `Chi phí máy chủ hiện tại: ${data.server_spent_vnd}đ${data.server_cap_vnd != null ? " / trần " + data.server_cap_vnd + "đ" : ""}`)
        );
      }
    }
    chartsEl.append(el("section", { class: "panel-card" }, el("h3", { class: "card-section-title" }, "An toàn Guardrail & Order Gate"), safetyList));
  }
}

function renderTurnsTable(container, turns) {
  container.replaceChildren();
  if (!turns.length) {
    container.append(el("div", { class: "history-empty" }, "Chưa ghi nhận lượt trace nào cho phiên này."));
    return;
  }
  const thead = el(
    "thead",
    {},
    el("tr", {}, ["Lượt", "TTFT", "Total", "Call Brief", "Tool (ms)", "LLM vòng", "Chi phí", "Guardrail", "Tool lỗi"].map((h) => el("th", {}, h)))
  );
  const tbody = el("tbody");
  for (const t of turns) {
    tbody.append(
      el(
        "tr",
        {},
        el("td", {}, `#${t.turn_num}`),
        el("td", {}, formatSec(t.ttft_s)),
        el("td", {}, formatSec(t.total_s)),
        el("td", {}, formatSec(t.call_brief_s)),
        el("td", {}, formatSec(t.tool_s)),
        el("td", {}, t.llm_calls ?? "—"),
        el("td", {}, `${Number(t.vnd_cost || 0).toFixed(1)}đ`),
        el("td", {}, el("span", { class: "status-badge " + (t.guardrail_approved ? "ok" : "err") }, t.guardrail_violation || (t.guardrail_approved ? "approved" : "violation"))),
        el("td", {}, String(t.tool_error_count || 0))
      )
    );
  }
  container.append(el("table", { class: "data-table" }, thead, tbody));
}

// ---------------- Knowledge Gap Loop Cards (Shared between Per-Conv & Global Views) ----------------
function renderGapCard(gap, onUpdated) {
  const statusVal = gap.status || "pending";
  const badgeCls = statusVal === "approved" ? "ok" : statusVal === "rejected" ? "err" : "warn";
  const badgeLbl = statusVal === "approved" ? "Đã duyệt" : statusVal === "rejected" ? "Từ chối" : "Chờ duyệt";

  const statusSel = el(
    "select",
    { class: "field-select" },
    el("option", { value: "pending", selected: statusVal === "pending" }, "Chờ duyệt (pending)"),
    el("option", { value: "approved", selected: statusVal === "approved" }, "Duyệt bổ sung (approved)"),
    el("option", { value: "rejected", selected: statusVal === "rejected" }, "Từ chối (rejected)")
  );
  const answerInput = el("textarea", {
    class: "field-textarea",
    placeholder: "Nhập câu trả lời chuẩn đã kiểm chứng để nạp vào bo-sung-tri-thuc.md khi Apply...",
    value: gap.answer || "",
  });
  const mustSayInput = el("input", {
    type: "text",
    class: "field-input field-input-sm",
    placeholder: "Từ khóa must_say cho test hồi quy (ngăn cách dấu phẩy)",
    value: Array.isArray(gap.must_say) ? gap.must_say.join(", ") : "",
  });
  const saveBtn = el("button", { type: "button", class: "btn-primary btn-sm" }, "Lưu đánh giá");

  saveBtn.addEventListener("click", async () => {
    saveBtn.disabled = true;
    try {
      const mustSay = mustSayInput.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      await sendJson("PATCH", "/api/incidents/knowledge-gaps/" + encodeURIComponent(gap.gap_ref), {
        status: statusSel.value,
        answer: answerInput.value.trim(),
        must_say: mustSay,
      });
      showToast(`Đã lưu trạng thái ${gap.gap_code || gap.gap_ref}.`);
      if (onUpdated) await onUpdated();
    } catch (e) {
      showToast("Không lưu được: " + e.message);
    } finally {
      saveBtn.disabled = false;
    }
  });

  const metaParts = [
    gap.gap_code || gap.id,
    gap.source === "eval_trace" ? "Nguồn: Trace đánh giá" : "Nguồn: Hội thoại trực tiếp",
    `Số lần gặp: ${gap.seen || 1}`,
    gap.conversation_title ? `Phiên: ${gap.conversation_title}` : null,
    gap.turn_num != null ? `Lượt ${gap.turn_num}` : null,
    gap.reviewed_by ? `Duyệt bởi ${gap.reviewed_by}` : null,
    gap.applied_at ? `Đã Apply lúc ${formatDateTime(gap.applied_at)}` : null,
  ].filter(Boolean);

  return el(
    "article",
    { class: `gap-card status-${statusVal}` },
    el(
      "div",
      { class: "gap-card-head" },
      el("span", { class: "gap-query" }, `Truy vấn thiếu hụt: "${gap.query || "—"}"`),
      el("span", { class: `status-badge ${badgeCls}` }, badgeLbl)
    ),
    el("div", { class: "tool-log-meta" }, metaParts.join(" · ")),
    gap.customer_text ? el("div", { class: "gap-cust-quote" }, `Khách hỏi: "${gap.customer_text}"`) : null,
    el(
      "div",
      { class: "gap-form-grid" },
      el("label", { class: "form-label" }, el("span", {}, "Trạng thái duyệt"), statusSel),
      el(
        "div",
        { class: "cards-stack" },
        el("label", { class: "form-label" }, el("span", {}, "Câu trả lời bổ sung vào Kho Tri Thức"), answerInput),
        el("label", { class: "form-label" }, el("span", {}, "Cụm bắt buộc kiểm thử (must_say)"), mustSayInput)
      )
    ),
    el("div", { class: "gap-form-actions" }, saveBtn)
  );
}

function renderConversationGaps(kg) {
  const statusEl = $("conv-gap-scan-status");
  const listEl = $("conv-gaps-list");
  listEl.replaceChildren();
  const items = kg.items || [];
  const scanned = kg.scanned_at ? formatDateTime(kg.scanned_at) : "Chưa quét";
  statusEl.textContent = `Quét tự động gần nhất: ${scanned} · Phát hiện ${kg.total || 0} lỗ hổng (${kg.pending || 0} chờ duyệt, ${kg.approved || 0} đã duyệt).`;

  if (!items.length) {
    listEl.append(
      el(
        "div",
        { class: "panel-card" },
        el("div", { class: "history-empty" }, "Không phát hiện Knowledge Gap nào trong cuộc trò chuyện này (mọi câu hỏi chính sách đều có câu trả lời hợp lệ hoặc không gặp [PB-05]).")
      )
    );
    return;
  }

  for (const g of items) {
    listEl.append(
      renderGapCard(g, async () => {
        if (state.selectedId) await selectConversation(state.selectedId);
        await Promise.all([loadConversations(false), refreshPendingGapCount()]);
      })
    );
  }
}

function renderTranscript(messages) {
  const wrap = $("conv-transcript-list");
  wrap.replaceChildren();
  if (!messages.length) {
    wrap.append(el("div", { class: "history-empty" }, "Chưa có tin nhắn nào trong hội thoại này."));
    return;
  }
  const roleLabel = { user: "Khách hàng", assistant: "Trợ lý AI", staff: "Nhân viên", system: "Hệ thống" };
  for (const m of messages) {
    wrap.append(
      el(
        "article",
        { class: `msg-card role-${m.role || "system"}` },
        el(
          "div",
          { class: "msg-card-head" },
          el("strong", {}, m.sender_name || roleLabel[m.role] || m.role),
          el("span", {}, formatDateTime(m.created_at))
        ),
        el("div", { class: "msg-card-body" }, m.content || "")
      )
    );
  }
}

// ---------------- Global Views: Grafana & Knowledge Gap Loop ----------------
async function loadGlobalGrafana() {
  if (!state.authenticated) return;
  try {
    const data = await api("/api/incidents/grafana");
    state.globalGrafana = data;
    renderGrafanaDashboard($("global-grafana-kpis"), $("global-grafana-charts"), data, false);
    // Reuse bottom charts area for Tool & Guardrail + turns summary
    renderGrafanaDashboard(el("div"), $("global-grafana-tables"), data, true);
    // Keep only the last 2 cards (Tool + Safety) in global-grafana-tables
    const children = Array.from($("global-grafana-tables").children);
    if (children.length >= 4) {
      children[0].remove();
      children[1].remove();
    }
    const preview = (data.prometheus_preview || []).join("\n");
    $("prometheus-preview-pre").textContent = preview || "Chưa có số đo Prometheus nào được ghi qua API trực tiếp.";
  } catch (e) {
    showToast("Không tải được Grafana telemetry: " + e.message);
  }
}

async function refreshPendingGapCount() {
  if (!state.authenticated) return;
  try {
    const res = await api("/api/incidents/knowledge-gaps?status=all");
    const pending = Number((res.counts && res.counts.pending) || 0);
    $("gap-pending-badge").hidden = pending === 0;
    $("gap-pending-badge").textContent = String(pending);
  } catch (_) {}
}

async function loadGlobalGaps() {
  if (!state.authenticated) return;
  try {
    const res = await api("/api/incidents/knowledge-gaps?status=" + encodeURIComponent(state.gapStatusFilter));
    state.globalGaps = res;
    const c = res.counts || { all: 0, pending: 0, approved: 0, rejected: 0 };
    $("gcnt-all").textContent = String(c.all || 0);
    $("gcnt-pending").textContent = String(c.pending || 0);
    $("gcnt-approved").textContent = String(c.approved || 0);
    $("gcnt-rejected").textContent = String(c.rejected || 0);

    $("gap-pending-badge").hidden = Number(c.pending || 0) === 0;
    $("gap-pending-badge").textContent = String(c.pending || 0);

    const listEl = $("global-gaps-list");
    listEl.replaceChildren();
    const items = res.items || [];
    if (!items.length) {
      listEl.append(el("div", { class: "history-empty" }, "Không có mục Knowledge Gap nào trong trạng thái đã chọn."));
    } else {
      for (const g of items) {
        listEl.append(
          renderGapCard(g, async () => {
            await loadGlobalGaps();
            await loadConversations(false);
          })
        );
      }
    }
    $("supplement-preview-pre").textContent = (res.supplement_markdown || "").trim() || "Chưa có mục bổ sung nào được áp dụng.";
  } catch (e) {
    showToast("Không tải được Knowledge Gap Loop: " + e.message);
  }
}

async function applyKnowledgeGaps() {
  try {
    const res = await sendJson("POST", "/api/incidents/knowledge-gaps/apply", {});
    showToast(`Đã áp dụng ${res.applied_count} mục đã duyệt vào bo-sung-tri-thuc.md và kịch bản hồi quy.`);
    await Promise.all([
      state.selectedId ? selectConversation(state.selectedId) : Promise.resolve(),
      state.view === "gaps" ? loadGlobalGaps() : refreshPendingGapCount(),
      loadConversations(false),
    ]);
  } catch (e) {
    showToast("Lỗi khi Apply Knowledge Gap: " + e.message);
  }
}

async function seedIncidentDemo() {
  try {
    const res = await sendJson("POST", "/api/incidents/demo/seed", {});
    showToast(
      res.seeded && res.seeded.length
        ? `Đã nạp ${res.seeded.length} hội thoại sự cố & Knowledge Gap mẫu.`
        : "Dữ liệu sự cố mẫu đã tồn tại sẵn."
    );
    await Promise.all([loadConversations(true), refreshPendingGapCount()]);
    if (state.view === "grafana") await loadGlobalGrafana();
    if (state.view === "gaps") await loadGlobalGaps();
  } catch (e) {
    showToast("Không nạp được mẫu: " + e.message);
  }
}

async function scanSelectedConversationGaps() {
  if (!state.selectedId) return;
  try {
    const res = await sendJson("POST", `/api/incidents/conversations/${encodeURIComponent(state.selectedId)}/scan-gaps`, {});
    showToast(`Đã quét xong Knowledge Gap Loop (${res.total} lỗ hổng).`);
    await Promise.all([selectConversation(state.selectedId), loadConversations(false), refreshPendingGapCount()]);
  } catch (e) {
    showToast("Quét Knowledge Gap thất bại: " + e.message);
  }
}

// ---------------- Event Wiring & Init ----------------
function bindEvents() {
  $("mobile-menu-btn").addEventListener("click", () => {
    $("sidebar").classList.add("open");
    $("sidebar-backdrop").hidden = false;
  });
  $("sidebar-backdrop").addEventListener("click", closeMobileSidebar);

  document.querySelectorAll("#sidebar .nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  $("refresh-incidents-btn").addEventListener("click", () => loadConversations(false));
  $("refresh-all-btn").addEventListener("click", async () => {
    await loadConversations(false);
    if (state.view === "conversations" && state.selectedId) await selectConversation(state.selectedId);
    else if (state.view === "grafana") await loadGlobalGrafana();
    else if (state.view === "gaps") await loadGlobalGaps();
  });

  $("incident-search-form").addEventListener("submit", (e) => {
    e.preventDefault();
    loadConversations(false);
  });
  $("incident-search-input").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    loadConversations(false);
  });

  document.querySelectorAll("#incident-filters .filter-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.convFilter = chip.dataset.filter;
      document.querySelectorAll("#incident-filters .filter-chip").forEach((c) => c.classList.toggle("active", c === chip));
      loadConversations(false);
    });
  });

  document.querySelectorAll("#detail-tabs .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchDetailTab(btn.dataset.dtab));
  });

  $("tool-filter-input").addEventListener("input", (e) => {
    state.toolFilter = e.target.value;
    if (state.detail) renderTraceTools(state.detail.tool_logs || [], state.detail.tool_summary || {});
  });

  $("seed-incident-btn").addEventListener("click", seedIncidentDemo);
  $("empty-seed-btn").addEventListener("click", seedIncidentDemo);
  $("scan-gap-btn").addEventListener("click", scanSelectedConversationGaps);
  $("conv-scan-now-btn").addEventListener("click", scanSelectedConversationGaps);
  $("conv-apply-gaps-btn").addEventListener("click", applyKnowledgeGaps);

  $("global-grafana-refresh-btn").addEventListener("click", loadGlobalGrafana);
  $("global-gaps-refresh-btn").addEventListener("click", loadGlobalGaps);
  $("global-apply-gaps-btn").addEventListener("click", applyKnowledgeGaps);

  document.querySelectorAll("#gap-status-filters .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.gapStatusFilter = btn.dataset.gstatus;
      document.querySelectorAll("#gap-status-filters .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      loadGlobalGaps();
    });
  });

  $("incident-login-form").addEventListener("submit", handleLogin);
  $("incident-demo-fill-btn").addEventListener("click", () => {
    $("incident-login-username").value = "sale01";
    $("incident-login-password").value = "sale1234";
    $("incident-login-username").focus();
  });
  $("incident-logout-btn").addEventListener("click", handleLogout);
}

async function init() {
  bindEvents();
  try {
    const me = await api("/api/staff/auth/me");
    state.authenticated = Boolean(me.authenticated && me.staff);
    state.staff = me.staff || null;
  } catch (_) {
    state.authenticated = false;
    state.staff = null;
  }
  syncAuthUI();
  if (state.authenticated) {
    await Promise.all([loadConversations(true), refreshPendingGapCount()]);
  }
}

init();
