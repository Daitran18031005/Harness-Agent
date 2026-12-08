"use strict";
// Giả lập khách nhắn qua Zalo OA / Facebook Messenger: mỗi khách là một phiên riêng, gửi vào đúng webhook thật.
// Trang dùng: <body data-channel="zalo|facebook">. Danh sách khách lưu ở localStorage để tải lại trang không mất.

const CHANNEL = document.body.dataset.channel;
// kênh đã nối thật (có token + URL) → chuyển sang ứng dụng thật, không giả lập nữa
const STORE_KEY = "sim_users_" + CHANNEL;
fetch(`/api/channels/${CHANNEL}/link`).then((r) => r.json()).then((l) => {
  if (l.live) return location.replace(l.url);
  // máy chủ chạy với --reset-chats: bỏ danh sách khách cũ lưu trong trình duyệt, về khách mặc định
  if (l.reset_id && localStorage.getItem(STORE_KEY + "_reset") !== l.reset_id) {
    localStorage.setItem(STORE_KEY + "_reset", l.reset_id);
    localStorage.removeItem(STORE_KEY);
    location.reload();
  }
}).catch(() => {});
const $ = (id) => document.getElementById(id);

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}

const DEFAULT_USERS = CHANNEL === "zalo"
  ? [{ uid: "zalo_u01", name: "Nguyễn Văn An" }, { uid: "zalo_u02", name: "Trần Thị Bình" }]
  : [{ uid: "fb_u01", name: "Lê Minh Châu" }, { uid: "fb_u02", name: "Phạm Thu Dung" }];

let users = [];
try { users = JSON.parse(localStorage.getItem(STORE_KEY) || "null") || DEFAULT_USERS; } catch (_) { users = DEFAULT_USERS; }
// mỗi khách: { uid, name, data (kết quả /sim), pending, waiting, seen }
const sessions = new Map(users.map((u) => [u.uid, { ...u, data: null, pending: "", waiting: false, seen: 0 }]));
let current = users[0] ? users[0].uid : null;

function saveUsers() {
  localStorage.setItem(STORE_KEY, JSON.stringify([...sessions.values()].map(({ uid, name }) => ({ uid, name }))));
}

function webhookPayload(uid, name, text) {
  if (CHANNEL === "zalo") {
    return { event_name: "user_send_text", timestamp: String(Date.now()), sender: { id: uid }, sender_name: name, message: { text } };
  }
  return { object: "page", entry: [{ messaging: [{ sender: { id: uid }, sender_name: name, message: { text } }] }] };
}

async function postWebhook(payload) {
  const r = await fetch(`/api/channels/${CHANNEL}/webhook`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Gửi lỗi");
  return r.json();
}

async function fetchSession(s) {
  const r = await fetch(`/api/channels/${CHANNEL}/sim/${encodeURIComponent(s.uid)}/messages`);
  if (!r.ok) {
    s.error = (await r.json().catch(() => ({}))).detail || "Lỗi";
    return;
  }
  s.error = "";
  s.data = await r.json();
  const msgs = s.data.messages || [];
  const last = msgs[msgs.length - 1];
  const pendingSaved = s.pending && msgs.some((m) => m.role === "user" && m.content === s.pending);
  if (pendingSaved && last && (last.role !== "user" || s.data.handoff_status === "active")) {
    s.waiting = false;
    s.pending = "";
  }
  if (s.uid === current) s.seen = msgs.length;
}

function lastText(s) {
  const msgs = (s.data && s.data.messages) || [];
  if (s.pending) return "Bạn: " + s.pending;
  const m = msgs[msgs.length - 1];
  return m ? (m.role === "user" ? "Bạn: " : "") + m.content : "Chưa có tin nhắn";
}

function renderList() {
  const list = $("user-list");
  list.replaceChildren();
  for (const s of sessions.values()) {
    const unread = ((s.data && s.data.messages) || []).length - s.seen;
    const btn = el("button", "user-item" + (s.uid === current ? " active" : ""));
    btn.type = "button";
    btn.setAttribute("aria-current", s.uid === current ? "true" : "false");
    btn.append(el("span", "avatar", (s.name || "?").trim().split(/\s+/).pop()[0] || "?"));
    const body = el("span", "user-body");
    const top = el("span", "user-top");
    top.append(el("b", null, s.name));
    if (s.data && s.data.linked_phone) top.append(el("span", "phone-tag", s.data.linked_phone));
    body.append(top, el("span", "user-last", lastText(s)));
    btn.append(body);
    if (unread > 0 && s.uid !== current) btn.append(el("span", "unread", String(unread)));
    btn.addEventListener("click", () => { current = s.uid; s.seen = ((s.data && s.data.messages) || []).length; renderAll(); $("text").focus(); });
    list.append(btn);
  }
}

function renderChat() {
  const s = sessions.get(current);
  $("chat").hidden = !s;
  $("no-user").hidden = !!s;
  if (!s) return;
  $("chat-name").textContent = s.name;
  const d = s.data || {};
  const status = [];
  status.push(d.handoff_status === "active" ? "Đang chat với nhân viên" : d.handoff_status === "ended" ? "Nhân viên đã kết thúc hỗ trợ" : "Trợ lý AI");
  status.push(d.linked_phone ? `SĐT ${d.linked_phone}${d.verified ? " (đã xác minh)" : " (tự khai)"}` : "Chưa liên kết SĐT");
  $("chat-status").textContent = s.error || status.join(" · ");
  $("share-phone").hidden = CHANNEL !== "zalo" || !!(d.linked_phone && d.verified);

  const thread = $("thread");
  thread.replaceChildren();
  const msgs = d.messages || [];
  if (!msgs.length && !s.pending) thread.append(el("div", "hint", "Gửi tin nhắn đầu tiên để bắt đầu. Ví dụ: “Shop ơi tư vấn máy lọc không khí cho phòng 25m²”."));
  for (const m of msgs) {
    if (m.role === "system") { thread.append(el("div", "msg system", m.content)); continue; }
    const b = el("div", "msg " + (m.role === "user" ? "me" : "them"));
    if (m.role !== "user") b.append(el("span", "sender", m.sender_name || (m.role === "staff" ? "Nhân viên" : "Trợ lý AI")));
    b.append(document.createTextNode(m.content));
    thread.append(b);
  }
  if (s.pending && !msgs.some((m) => m.role === "user" && m.content === s.pending)) thread.append(el("div", "msg me", s.pending));
  if (s.waiting) thread.append(el("div", "typing", "Đang soạn tin…"));
  thread.scrollTop = thread.scrollHeight;
}

function renderAll() { renderList(); renderChat(); }

async function refreshAll() {
  await Promise.all([...sessions.values()].map((s) => fetchSession(s).catch(() => {})));
  renderAll();
}

$("composer").addEventListener("submit", async (e) => {
  e.preventDefault();
  const s = sessions.get(current);
  const text = $("text").value.trim();
  if (!s || !text) return;
  $("send").disabled = true;
  try {
    await postWebhook(webhookPayload(s.uid, s.name, text));
    $("text").value = "";
    s.pending = text;
    s.waiting = true;
    renderAll();
  } catch (err) {
    s.error = err.message;
    renderChat();
  } finally {
    $("send").disabled = false;
    $("text").focus();
  }
});

$("share-phone").addEventListener("click", async () => {
  // giả lập nút "Chia sẻ thông tin" của Zalo: Zalo gửi SĐT đã xác minh qua sự kiện user_submit_info
  const s = sessions.get(current);
  const phone = window.prompt("Số điện thoại Zalo của khách (Zalo xác nhận):", "09");
  if (!s || !phone) return;
  try {
    await postWebhook({ event_name: "user_submit_info", timestamp: String(Date.now()), sender: { id: s.uid }, info: { name: s.name, phone } });
    await refreshAll();
  } catch (err) { s.error = err.message; renderChat(); }
});

$("add-user").addEventListener("submit", (e) => {
  e.preventDefault();
  const name = $("new-name").value.trim();
  if (!name) return;
  const uid = (CHANNEL === "zalo" ? "zalo_" : "fb_") + Math.random().toString(36).slice(2, 8);
  sessions.set(uid, { uid, name, data: null, pending: "", waiting: false, seen: 0 });
  current = uid;
  $("new-name").value = "";
  saveUsers();
  refreshAll();
});

$("remove-user").addEventListener("click", () => {
  if (!current || !window.confirm("Bỏ khách này khỏi danh sách giả lập? (lịch sử chat trên hệ thống vẫn giữ)")) return;
  sessions.delete(current);
  current = sessions.keys().next().value || null;
  saveUsers();
  renderAll();
});

renderAll();
refreshAll();
setInterval(() => { if (!document.hidden) refreshAll(); }, 1500);
