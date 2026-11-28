"""Kho SQLite riêng cho trang khách hàng (Customer Portal):
- `customer_accounts`: tài khoản đăng nhập (SĐT, mật khẩu hash scrypt + salt, tên, email, địa chỉ giao hàng, STK ngân hàng dạng bảo mật, cấu hình giao diện `ui_prefs_json`).
- `auth_sessions`: phiên đăng nhập (`HttpOnly` cookie token, hết hạn sau 7 ngày).
- `conversations`, `messages`: lịch sử trò chuyện bền vững.
- `portal_orders`: đơn hàng đã tạo/cập nhật qua web.

- `customers`, `customer_identities`: một khách = một SĐT; mọi danh tính (tài khoản web, Zalo, Facebook) trỏ về SĐT đó.

Nằm chung file DB thống nhất `data/team4shop.db` với bộ nhớ của Agent (customer_profiles, episodic_records, …).
`mcp-memory` vẫn là nơi ghi duy nhất các bảng bộ nhớ; store này chỉ ghi các bảng của portal.
Không đẩy mật khẩu hay STK ngân hàng sang LLM/trace. Schema đánh số trong bảng `schema_version` (component = 'portal').
"""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

CODE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_PORTAL_DB = os.path.join(CODE_DIR, "data", "team4shop.db")   # file DB thống nhất, chung với bộ nhớ Agent
SQLITE_BUSY_TIMEOUT_S = 30   # bộ nhớ Agent giữ khóa ghi suốt 1 lượt (kể cả lúc chờ LLM) → chờ thay vì báo "database is locked"
CONVERSATION_RETENTION_DAYS = int(os.environ.get("CONVERSATION_RETENTION_DAYS", "365"))   # thời hạn lưu hội thoại (NĐ 13/2023: không giữ quá mục đích); 0 = không tự xóa

DEFAULT_UI_PREFS: Dict[str, Any] = {
    "accent": "#5b5ce6",
    "font_family": "system",     # system | clean | serif | mono
    "font_size": "md",           # sm | md | lg | xl
    "chat_bg": "pure_black",     # pure_black | charcoal | midnight | plum | light | custom
    "custom_bg": "#000000",
    "lang": "vi",                # vi | en
}

DEFAULT_CUSTOMER_UI_PREFS: Dict[str, Any] = {
    **DEFAULT_UI_PREFS,
    "accent": "#e47911",
    "chat_bg": "light",
    "custom_bg": "#eaeded",
    "lang": "vi",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS customer_accounts (
    account_id TEXT PRIMARY KEY,
    phone TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    honorific TEXT,
    email TEXT,
    shipping_address TEXT,
    bank_account_masked TEXT,
    bank_account_raw TEXT,
    customer_id TEXT,
    channel TEXT NOT NULL DEFAULT 'web_chat',
    ui_prefs_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_acc_phone ON customer_accounts(phone);

CREATE TABLE IF NOT EXISTS auth_sessions (
    token TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES customer_accounts(account_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sess_acc ON auth_sessions(account_id);

CREATE TABLE IF NOT EXISTS conversations (
    conversation_id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL,
    customer_id TEXT,
    customer_name TEXT,
    honorific TEXT,
    channel TEXT NOT NULL DEFAULT 'web_chat',
    call_date TEXT NOT NULL,
    session_id TEXT,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    ended INTEGER NOT NULL DEFAULT 0,
    handoff_status TEXT NOT NULL DEFAULT 'none',
    handoff_ticket_id TEXT,
    handoff_reason TEXT,
    handoff_brief_json TEXT,
    assigned_staff_name TEXT,
    handoff_started_at TEXT,
    handoff_ended_at TEXT,
    last_suggestion_json TEXT,
    last_call_brief_json TEXT,
    last_gap_scan_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_conv_contact ON conversations(contact_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_conv_customer ON conversations(customer_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    sender_name TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conversation_id, id ASC);

CREATE TABLE IF NOT EXISTS portal_orders (
    order_id TEXT PRIMARY KEY,
    contact_id TEXT,
    customer_id TEXT,
    sku TEXT,
    product_name TEXT,
    qty INTEGER NOT NULL DEFAULT 1,
    total_vnd INTEGER,
    payment TEXT,
    status TEXT,
    created_on TEXT,
    estimated_delivery TEXT,
    promos_json TEXT,
    details_json TEXT,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_contact ON portal_orders(contact_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_orders_customer ON portal_orders(customer_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS staff_accounts (
    staff_id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role_title TEXT NOT NULL DEFAULT 'Nhân viên bán hàng',
    email TEXT,
    ui_prefs_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_staff_username ON staff_accounts(username);

CREATE TABLE IF NOT EXISTS staff_sessions (
    token TEXT PRIMARY KEY,
    staff_id TEXT NOT NULL REFERENCES staff_accounts(staff_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_staff_sess_id ON staff_sessions(staff_id);

CREATE TABLE IF NOT EXISTS conversation_tool_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    turn_num INTEGER,
    call_id TEXT,
    tool_name TEXT NOT NULL,
    caller TEXT,
    args_json TEXT,
    result_json TEXT,
    duration_ms REAL,
    has_error INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tool_log_conv ON conversation_tool_logs(conversation_id, id ASC);

CREATE TABLE IF NOT EXISTS conversation_turn_traces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    turn_num INTEGER,
    call_name TEXT,
    customer_text TEXT,
    ttft_ms INTEGER,
    total_ms INTEGER,
    call_brief_ms INTEGER,
    llm_calls INTEGER,
    rounds_before_first_token INTEGER,
    final_round_ttft_ms INTEGER,
    tool_ms INTEGER,
    vnd_cost REAL DEFAULT 0,
    prompt_tokens INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    cached_tokens INTEGER DEFAULT 0,
    guardrail_approved INTEGER NOT NULL DEFAULT 1,
    guardrail_violation TEXT,
    order_gate_json TEXT,
    tool_error_count INTEGER NOT NULL DEFAULT 0,
    tool_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_turn_trace_conv ON conversation_turn_traces(conversation_id, id ASC);

CREATE TABLE IF NOT EXISTS conversation_knowledge_gaps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gap_code TEXT NOT NULL,
    conversation_id TEXT REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    turn_num INTEGER,
    query TEXT NOT NULL,
    customer_text TEXT,
    seen INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'pending',
    answer TEXT NOT NULL DEFAULT '',
    must_say_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT 'conversation',
    reviewed_by TEXT,
    reviewed_at TEXT,
    applied_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_kg_conv ON conversation_knowledge_gaps(conversation_id, id ASC);
CREATE INDEX IF NOT EXISTS idx_kg_status ON conversation_knowledge_gaps(status, updated_at DESC);

"""


def default_portal_db_path() -> str:
    """CUSTOMER_PORTAL_DB_PATH > HARNESS_DB_PATH (run_demo đặt) > data/team4shop.db — mặc định cùng file với bộ nhớ demo."""
    env = os.environ.get("CUSTOMER_PORTAL_DB_PATH", "").strip() or os.environ.get("HARNESS_DB_PATH", "").strip()
    return os.path.abspath(env) if env else DEFAULT_PORTAL_DB


def _make_title(text: str, max_len: int = 44) -> str:
    clean = " ".join((text or "").strip().split())
    if not clean:
        return "Trò chuyện mới"
    return clean if len(clean) <= max_len else clean[: max_len - 1].rstrip() + "…"


def hash_password(password: str) -> str:
    """Hash mật khẩu an toàn bằng scrypt + salt ngẫu nhiên 16 byte (thuần stdlib)."""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt_hex, dk_hex = stored.split("$", 2)
        if algo != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def mask_bank_account(raw: Optional[str]) -> Optional[str]:
    clean = "".join((raw or "").split())
    if not clean:
        return None
    if len(clean) <= 4:
        return "****"
    return "*" * (len(clean) - 4) + clean[-4:]


def normalize_phone(raw: str) -> str:
    digits = "".join(ch for ch in (raw or "") if ch.isdigit())
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits


def _merge_ui_prefs(
    existing_json: Optional[str],
    updates: Optional[Dict[str, Any]],
    defaults: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    base = defaults or DEFAULT_UI_PREFS
    merged = dict(base)
    try:
        merged.update(json.loads(existing_json or "{}"))
    except Exception:
        pass
    if updates:
        for k in base:
            if k in updates and updates[k] is not None:
                merged[k] = updates[k]
    return merged


def _public_account(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "account_id": row["account_id"],
        "phone": row["phone"],
        "name": row["name"],
        "honorific": row.get("honorific"),
        "email": row.get("email") or "",
        "shipping_address": row.get("shipping_address") or "",
        "bank_account_masked": row.get("bank_account_masked") or "",
        "has_bank_account": bool(row.get("bank_account_masked")),
        "customer_id": row.get("customer_id"),
        "channel": row.get("channel") or "web_chat",
        "ui_prefs": _merge_ui_prefs(row.get("ui_prefs_json"), None, defaults=DEFAULT_CUSTOMER_UI_PREFS),
        "created_at": row.get("created_at"),
    }


def _public_staff(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "staff_id": row["staff_id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "role_title": row.get("role_title") or "Nhân viên bán hàng",
        "email": row.get("email") or "",
        "ui_prefs": _merge_ui_prefs(row.get("ui_prefs_json"), None),
        "created_at": row.get("created_at"),
    }


def _decode_json_dict(raw: Optional[str]) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _decode_json_list(raw: Optional[str]) -> List[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _portal_m1_columns(c: sqlite3.Connection) -> None:
    """v1: cột hand-off / kênh cho DB tạo từ trước (idempotent)."""
    conv_cols = {r[1] for r in c.execute("PRAGMA table_info(conversations)").fetchall()}
    for col, col_def in [
        ("handoff_status", "TEXT NOT NULL DEFAULT 'none'"),
        ("handoff_ticket_id", "TEXT"),
        ("handoff_reason", "TEXT"),
        ("handoff_brief_json", "TEXT"),
        ("assigned_staff_name", "TEXT"),
        ("handoff_started_at", "TEXT"),
        ("handoff_ended_at", "TEXT"),
        ("last_suggestion_json", "TEXT"),
        ("last_call_brief_json", "TEXT"),
        ("last_gap_scan_at", "TEXT"),
        ("external_ref", "TEXT"),
    ]:
        if col not in conv_cols:
            c.execute(f"ALTER TABLE conversations ADD COLUMN {col} {col_def}")
    if "sender_name" not in {r[1] for r in c.execute("PRAGMA table_info(messages)").fetchall()}:
        c.execute("ALTER TABLE messages ADD COLUMN sender_name TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS idx_conv_handoff ON conversations(handoff_status, updated_at DESC)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_conv_external ON conversations(external_ref, updated_at DESC)")


def _portal_m2_unified_customers(c: sqlite3.Connection) -> None:
    """v2: bảng khách thống nhất. SĐT là khóa của khách; tài khoản web / Zalo / Facebook là danh tính trỏ về SĐT.
    Chuyển dữ liệu từ customer_accounts, channel_links (bỏ bảng này) và các cuộc chat có contact_id là SĐT."""
    c.executescript("""
    CREATE TABLE IF NOT EXISTS customers (
        phone TEXT PRIMARY KEY,
        customer_id TEXT,
        display_name TEXT,
        honorific TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_customers_cid ON customers(customer_id);
    CREATE TABLE IF NOT EXISTS customer_identities (
        kind TEXT NOT NULL CHECK (kind IN ('web_account', 'zalo', 'facebook')),
        value TEXT NOT NULL,
        phone TEXT NOT NULL REFERENCES customers(phone) ON DELETE CASCADE ON UPDATE CASCADE,
        display_name TEXT,
        verified INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (kind, value)
    );
    CREATE INDEX IF NOT EXISTS idx_identities_phone ON customer_identities(phone);
    """)
    now = datetime.now().isoformat(timespec="seconds")
    c.execute(
        "INSERT OR IGNORE INTO customers (phone, customer_id, display_name, honorific, created_at, updated_at) "
        "SELECT phone, customer_id, name, honorific, created_at, updated_at FROM customer_accounts"
    )
    c.execute(
        "INSERT OR IGNORE INTO customer_identities (kind, value, phone, display_name, verified, created_at, updated_at) "
        "SELECT 'web_account', account_id, phone, name, 1, created_at, updated_at FROM customer_accounts"
    )
    has_links = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='channel_links'").fetchone()
    if has_links:
        c.execute(
            "INSERT OR IGNORE INTO customers (phone, display_name, created_at, updated_at) "
            "SELECT phone, display_name, linked_at, linked_at FROM channel_links"
        )
        c.execute(
            "INSERT OR IGNORE INTO customer_identities (kind, value, phone, display_name, verified, created_at, updated_at) "
            "SELECT CASE WHEN external_ref LIKE 'zalo:%' THEN 'zalo' ELSE 'facebook' END, "
            "substr(external_ref, instr(external_ref, ':') + 1), phone, display_name, verified, linked_at, linked_at "
            "FROM channel_links WHERE external_ref LIKE 'zalo:%' OR external_ref LIKE 'fb:%'"
        )
        c.execute("DROP TABLE channel_links")
    # khách chỉ có cuộc chat (vd gọi hotline / demo) mà contact_id là SĐT 10 số
    for r in c.execute(
        "SELECT contact_id, MAX(customer_id), MAX(customer_name), MAX(honorific), MIN(created_at) FROM conversations "
        "WHERE length(contact_id) = 10 AND contact_id GLOB '0[0-9]*' GROUP BY contact_id"
    ).fetchall():
        c.execute(
            "INSERT OR IGNORE INTO customers (phone, customer_id, display_name, honorific, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (r[0], r[1], r[2], r[3], r[4] or now, now),
        )


PORTAL_MIGRATIONS = [(1, _portal_m1_columns), (2, _portal_m2_unified_customers)]
IDENTITY_PREFIX = {"zalo:": "zalo", "fb:": "facebook"}


def _split_external_ref(external_ref: str) -> Tuple[str, str]:
    for prefix, kind in IDENTITY_PREFIX.items():
        if external_ref.startswith(prefix):
            return kind, external_ref[len(prefix):]
    raise ValueError(f"external_ref không hợp lệ: {external_ref!r}")


class CustomerPortalStore:
    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path if db_path == ":memory:" else os.path.abspath(db_path or default_portal_db_path())
        self._lock = threading.RLock()
        if self.db_path != ":memory:":
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=SQLITE_BUSY_TIMEOUT_S)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys=ON")
        if self.db_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)
        self._migrate_schema()
        self._conn.commit()
        self.purge_expired_conversations()

    def _migrate_schema(self) -> None:
        """Chạy lần lượt các migration chưa áp dụng (bảng `schema_version`, component 'portal'); mỗi bản 1 giao dịch."""
        c = self._conn
        c.execute("CREATE TABLE IF NOT EXISTS schema_version (component TEXT PRIMARY KEY, version INTEGER NOT NULL, applied_at TEXT NOT NULL)")
        row = c.execute("SELECT version FROM schema_version WHERE component = 'portal'").fetchone()
        current = row["version"] if row else 0
        for version, fn in PORTAL_MIGRATIONS:
            if version <= current:
                continue
            try:
                fn(c)
                c.execute(
                    "INSERT INTO schema_version (component, version, applied_at) VALUES ('portal', ?, ?) "
                    "ON CONFLICT(component) DO UPDATE SET version = excluded.version, applied_at = excluded.applied_at",
                    (version, datetime.now().isoformat(timespec="seconds")),
                )
                c.commit()
            except Exception:
                c.rollback()
                raise

    def schema_version(self) -> int:
        row = self._conn.execute("SELECT version FROM schema_version WHERE component = 'portal'").fetchone()
        return int(row["version"]) if row else 0

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.commit()
                    if self.db_path != ":memory:":
                        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error:
                    pass
                self._conn.close()
                self._conn = None

    # ------------------------------------------------------------------ accounts & auth
    def get_account_by_phone(self, phone: str) -> Optional[Dict[str, Any]]:
        norm = normalize_phone(phone)
        if not norm:
            return None
        with self._lock:
            row = self._conn.execute("SELECT * FROM customer_accounts WHERE phone = ?", (norm,)).fetchone()
            return dict(row) if row else None

    def get_public_account_by_phone(self, phone: str) -> Optional[Dict[str, Any]]:
        raw = self.get_account_by_phone(phone)
        return _public_account(raw) if raw else None

    def get_account_by_id(self, account_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM customer_accounts WHERE account_id = ?", (account_id,)).fetchone()
            return _public_account(dict(row)) if row else None

    def create_account(
        self,
        phone: str,
        password: str,
        name: str,
        honorific: Optional[str] = None,
        email: Optional[str] = None,
        shipping_address: Optional[str] = None,
        bank_account: Optional[str] = None,
        customer_id: Optional[str] = None,
        channel: str = "web_chat",
    ) -> Dict[str, Any]:
        norm = normalize_phone(phone)
        if not norm:
            raise ValueError("Số điện thoại không hợp lệ")
        now = datetime.now().isoformat(timespec="seconds")
        aid = "acc_" + uuid.uuid4().hex[:16]
        pw_hash = hash_password(password)
        bank_masked = mask_bank_account(bank_account)
        with self._lock:
            self._conn.execute(
                "INSERT INTO customer_accounts (account_id, phone, password_hash, name, honorific, email, "
                "shipping_address, bank_account_masked, bank_account_raw, customer_id, channel, ui_prefs_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    aid,
                    norm,
                    pw_hash,
                    name.strip(),
                    honorific,
                    (email or "").strip() or None,
                    (shipping_address or "").strip() or None,
                    bank_masked,
                    (bank_account or "").strip() or None,
                    customer_id,
                    channel or "web_chat",
                    json.dumps(DEFAULT_CUSTOMER_UI_PREFS, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            self._conn.commit()
        self.upsert_customer(norm, customer_id=customer_id, display_name=name.strip(), honorific=honorific)
        self.add_identity("web_account", aid, norm, name.strip(), verified=True)
        return self.get_account_by_id(aid) or {}

    def authenticate(self, phone: str, password: str) -> Optional[Dict[str, Any]]:
        raw = self.get_account_by_phone(phone)
        if not raw:
            return None
        if not verify_password(password, raw["password_hash"]):
            return None
        return _public_account(raw)

    def update_account(
        self,
        account_id: str,
        name: Optional[str] = None,
        email: Optional[str] = None,
        shipping_address: Optional[str] = None,
        bank_account: Optional[str] = None,
        customer_id: Optional[str] = None,
        ui_prefs: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            row = self._conn.execute("SELECT * FROM customer_accounts WHERE account_id = ?", (account_id,)).fetchone()
            if row is None:
                return None
            cur = dict(row)
            new_name = name.strip() if (name is not None and name.strip()) else cur["name"]
            new_email = email.strip() if email is not None else cur.get("email")
            if new_email == "":
                new_email = None
            new_addr = shipping_address.strip() if shipping_address is not None else cur.get("shipping_address")
            if new_addr == "":
                new_addr = None
            if bank_account is not None:
                bclean = bank_account.strip()
                new_bank_raw = bclean or None
                new_bank_masked = mask_bank_account(bclean)
            else:
                new_bank_raw = cur.get("bank_account_raw")
                new_bank_masked = cur.get("bank_account_masked")
            new_cid = customer_id if customer_id is not None else cur.get("customer_id")
            if ui_prefs is not None:
                merged_prefs = _merge_ui_prefs(cur.get("ui_prefs_json"), ui_prefs, defaults=DEFAULT_CUSTOMER_UI_PREFS)
                prefs_json = json.dumps(merged_prefs, ensure_ascii=False)
            else:
                prefs_json = cur.get("ui_prefs_json") or json.dumps(DEFAULT_CUSTOMER_UI_PREFS, ensure_ascii=False)

            self._conn.execute(
                "UPDATE customer_accounts SET name = ?, email = ?, shipping_address = ?, bank_account_masked = ?, "
                "bank_account_raw = ?, customer_id = ?, ui_prefs_json = ?, updated_at = ? WHERE account_id = ?",
                (new_name, new_email, new_addr, new_bank_masked, new_bank_raw, new_cid, prefs_json, now, account_id),
            )
            self._conn.commit()
        self.upsert_customer(cur["phone"], customer_id=new_cid, display_name=new_name)
        return self.get_account_by_id(account_id)

    def create_auth_session(self, account_id: str, ttl_days: int = 7) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now()
        exp = now + timedelta(days=ttl_days)
        with self._lock:
            self._conn.execute(
                "INSERT INTO auth_sessions (token, account_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (token, account_id, now.isoformat(timespec="seconds"), exp.isoformat(timespec="seconds")),
            )
            self._conn.commit()
        return token

    def get_account_by_token(self, token: Optional[str]) -> Optional[Dict[str, Any]]:
        if not token:
            return None
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            row = self._conn.execute(
                "SELECT a.*, s.expires_at FROM auth_sessions s JOIN customer_accounts a ON a.account_id = s.account_id WHERE s.token = ?",
                (token,),
            ).fetchone()
            if row is None:
                return None
            if row["expires_at"] < now:
                self._conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
                self._conn.commit()
                return None
            return _public_account(dict(row))

    def delete_auth_session(self, token: Optional[str]) -> None:
        if not token:
            return
        with self._lock:
            self._conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
            self._conn.commit()

    # ------------------------------------------------------------------ staff accounts & auth
    def get_staff_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        clean = (username or "").strip().lower()
        if not clean:
            return None
        with self._lock:
            row = self._conn.execute("SELECT * FROM staff_accounts WHERE username = ?", (clean,)).fetchone()
            return dict(row) if row else None

    def get_staff_by_id(self, staff_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM staff_accounts WHERE staff_id = ?", (staff_id,)).fetchone()
            return _public_staff(dict(row)) if row else None

    def create_staff_account(
        self,
        username: str,
        password: str,
        display_name: str,
        role_title: str = "Nhân viên bán hàng",
        email: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean = (username or "").strip().lower()
        if not clean:
            raise ValueError("Tên đăng nhập nhân viên không hợp lệ")
        now = datetime.now().isoformat(timespec="seconds")
        sid = "stf_" + uuid.uuid4().hex[:16]
        pw_hash = hash_password(password)
        with self._lock:
            self._conn.execute(
                "INSERT INTO staff_accounts (staff_id, username, password_hash, display_name, role_title, email, ui_prefs_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    sid,
                    clean,
                    pw_hash,
                    display_name.strip(),
                    (role_title or "Nhân viên bán hàng").strip(),
                    (email or "").strip() or None,
                    json.dumps(DEFAULT_UI_PREFS, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            self._conn.commit()
        return self.get_staff_by_id(sid) or {}

    def authenticate_staff(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        raw = self.get_staff_by_username(username)
        if not raw:
            return None
        if not verify_password(password, raw["password_hash"]):
            return None
        return _public_staff(raw)

    def update_staff_account(
        self,
        staff_id: str,
        display_name: Optional[str] = None,
        email: Optional[str] = None,
        ui_prefs: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            row = self._conn.execute("SELECT * FROM staff_accounts WHERE staff_id = ?", (staff_id,)).fetchone()
            if row is None:
                return None
            cur = dict(row)
            new_name = display_name.strip() if (display_name is not None and display_name.strip()) else cur["display_name"]
            new_email = email.strip() if email is not None else cur.get("email")
            if new_email == "":
                new_email = None
            prefs_json = (
                json.dumps(_merge_ui_prefs(cur.get("ui_prefs_json"), ui_prefs), ensure_ascii=False)
                if ui_prefs is not None
                else (cur.get("ui_prefs_json") or json.dumps(DEFAULT_UI_PREFS, ensure_ascii=False))
            )
            self._conn.execute(
                "UPDATE staff_accounts SET display_name = ?, email = ?, ui_prefs_json = ?, updated_at = ? WHERE staff_id = ?",
                (new_name, new_email, prefs_json, now, staff_id),
            )
            self._conn.commit()
        return self.get_staff_by_id(staff_id)

    def create_staff_session(self, staff_id: str, ttl_days: int = 7) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now()
        exp = now + timedelta(days=ttl_days)
        with self._lock:
            self._conn.execute(
                "INSERT INTO staff_sessions (token, staff_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (token, staff_id, now.isoformat(timespec="seconds"), exp.isoformat(timespec="seconds")),
            )
            self._conn.commit()
        return token

    def get_staff_by_token(self, token: Optional[str]) -> Optional[Dict[str, Any]]:
        if not token:
            return None
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            row = self._conn.execute(
                "SELECT a.*, s.expires_at FROM staff_sessions s JOIN staff_accounts a ON a.staff_id = s.staff_id WHERE s.token = ?",
                (token,),
            ).fetchone()
            if row is None:
                return None
            if row["expires_at"] < now:
                self._conn.execute("DELETE FROM staff_sessions WHERE token = ?", (token,))
                self._conn.commit()
                return None
            return _public_staff(dict(row))

    def delete_staff_session(self, token: Optional[str]) -> None:
        if not token:
            return
        with self._lock:
            self._conn.execute("DELETE FROM staff_sessions WHERE token = ?", (token,))
            self._conn.commit()

    # ------------------------------------------------------------------ conversations & hand-off
    def create_conversation(
        self,
        contact_id: str,
        channel: str,
        call_date: str,
        session_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        customer_name: Optional[str] = None,
        honorific: Optional[str] = None,
        title: str = "Trò chuyện mới",
        conversation_id: Optional[str] = None,
        external_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.now().isoformat(timespec="seconds")
        cid = conversation_id or f"conv_{uuid.uuid4().hex[:8]}_{uuid.uuid4().hex[:8]}"
        with self._lock:
            self._conn.execute(
                "INSERT INTO conversations (conversation_id, contact_id, customer_id, customer_name, honorific, "
                "channel, call_date, session_id, title, created_at, updated_at, ended, external_ref) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                (cid, contact_id, customer_id, customer_name, honorific, channel, call_date, session_id, title, now, now, external_ref),
            )
            self._conn.commit()
        return self.get_conversation(cid) or {}

    def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM conversations WHERE conversation_id = ?", (conversation_id,)
            ).fetchone()
            if row is None:
                return None
            msgs = self._conn.execute(
                "SELECT id, role, content, sender_name, created_at FROM messages WHERE conversation_id = ? ORDER BY id ASC",
                (conversation_id,),
            ).fetchall()
            out = dict(row)
            out["ended"] = bool(out["ended"])
            out["handoff_status"] = out.get("handoff_status") or "none"
            out["handoff_brief"] = _decode_json_dict(out.pop("handoff_brief_json", None))
            out["last_suggestion"] = _decode_json_dict(out.pop("last_suggestion_json", None))
            out["last_call_brief"] = _decode_json_dict(out.pop("last_call_brief_json", None))
            out["source"] = "portal"
            out["messages"] = [dict(m) for m in msgs]
            return out

    def list_conversations(
        self,
        contact_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        limit: int = 40,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            clauses: List[str] = []
            params: List[Any] = []
            if contact_id:
                clauses.append("c.contact_id = ?")
                params.append(contact_id)
            if customer_id:
                clauses.append("c.customer_id = ?")
                params.append(customer_id)
            if not clauses:
                return []
            where = " OR ".join(clauses)
            rows = self._conn.execute(
                "SELECT c.*, "
                "(SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS message_count, "
                "(SELECT COUNT(*) FROM conversation_tool_logs t WHERE t.conversation_id = c.conversation_id) AS tool_count "
                f"FROM conversations c WHERE {where} "
                "ORDER BY c.updated_at DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["ended"] = bool(d["ended"])
                d["handoff_status"] = d.get("handoff_status") or "none"
                d.pop("handoff_brief_json", None)
                d.pop("last_suggestion_json", None)
                d.pop("last_call_brief_json", None)
                d["source"] = "portal"
                out.append(d)
            return out

    # ------------------------------------------------------------------ tool logs & call brief snapshots
    def add_tool_logs(
        self,
        conversation_id: str,
        turn_num: Optional[int],
        entries: List[Dict[str, Any]],
    ) -> int:
        if not entries:
            return 0
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            count = 0
            for e in entries:
                tool_name = str(e.get("tool") or e.get("name") or "").strip()
                if not tool_name:
                    continue
                args = e.get("args") if isinstance(e.get("args"), dict) else {}
                res = e.get("result") if isinstance(e.get("result"), dict) else {}
                has_err = 1 if res.get("error") else 0
                ts = str(e.get("timestamp") or now)
                dur = e.get("duration_ms")
                self._conn.execute(
                    "INSERT INTO conversation_tool_logs "
                    "(conversation_id, turn_num, call_id, tool_name, caller, args_json, result_json, duration_ms, has_error, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        conversation_id,
                        turn_num,
                        e.get("call_id"),
                        tool_name,
                        e.get("caller"),
                        json.dumps(args, ensure_ascii=False),
                        json.dumps(res, ensure_ascii=False),
                        float(dur) if isinstance(dur, (int, float)) else None,
                        has_err,
                        ts,
                    ),
                )
                count += 1
            self._conn.commit()
            return count

    def list_tool_logs(
        self,
        conversation_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            if conversation_id:
                rows = self._conn.execute(
                    "SELECT t.*, c.title AS conversation_title "
                    "FROM conversation_tool_logs t "
                    "JOIN conversations c ON c.conversation_id = t.conversation_id "
                    "WHERE t.conversation_id = ? "
                    "ORDER BY t.id DESC LIMIT ?",
                    (conversation_id, limit),
                ).fetchall()
            else:
                clauses: List[str] = []
                params: List[Any] = []
                if contact_id:
                    clauses.append("c.contact_id = ?")
                    params.append(contact_id)
                if customer_id:
                    clauses.append("c.customer_id = ?")
                    params.append(customer_id)
                if not clauses:
                    return []
                where = " OR ".join(clauses)
                rows = self._conn.execute(
                    "SELECT t.*, c.title AS conversation_title "
                    "FROM conversation_tool_logs t "
                    "JOIN conversations c ON c.conversation_id = t.conversation_id "
                    f"WHERE {where} "
                    "ORDER BY t.id DESC LIMIT ?",
                    (*params, limit),
                ).fetchall()
            out = []
            for r in reversed(rows):
                d = dict(r)
                d["args"] = _decode_json_dict(d.pop("args_json", None)) or {}
                d["result"] = _decode_json_dict(d.pop("result_json", None)) or {}
                d["has_error"] = bool(d.get("has_error"))
                out.append(d)
            return out

    def list_all_tool_logs(self, limit: int = 1000) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT t.*, c.title AS conversation_title "
                "FROM conversation_tool_logs t "
                "JOIN conversations c ON c.conversation_id = t.conversation_id "
                "ORDER BY t.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out = []
            for r in reversed(rows):
                d = dict(r)
                d["args"] = _decode_json_dict(d.pop("args_json", None)) or {}
                d["result"] = _decode_json_dict(d.pop("result_json", None)) or {}
                d["has_error"] = bool(d.get("has_error"))
                out.append(d)
            return out

    def save_call_brief(self, conversation_id: str, brief_dict: Dict[str, Any]) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE conversations SET last_call_brief_json = ? WHERE conversation_id = ?",
                (json.dumps(brief_dict or {}, ensure_ascii=False), conversation_id),
            )
            self._conn.commit()

    # ------------------------------------------------------------------ turn telemetry (Grafana) & knowledge gap loop
    def add_turn_trace(
        self,
        conversation_id: str,
        turn_num: Optional[int],
        trace_row: Optional[Dict[str, Any]],
        tool_entries: Optional[List[Dict[str, Any]]] = None,
    ) -> int:
        row = trace_row if isinstance(trace_row, dict) else {}
        lat = row.get("latency") if isinstance(row.get("latency"), dict) else {}
        detail = row.get("latency_detail") if isinstance(row.get("latency_detail"), dict) else {}
        cost = row.get("llm_cost") if isinstance(row.get("llm_cost"), dict) else {}
        guardrail = row.get("guardrail") if isinstance(row.get("guardrail"), dict) else {}
        gate = row.get("order_gate") if isinstance(row.get("order_gate"), list) else []

        tools_list = tool_entries if tool_entries is not None else (row.get("tool_calls") or [])
        tool_count = len(tools_list)
        tool_error_count = 0
        for tc in tools_list:
            res = tc.get("result") if isinstance(tc, dict) else None
            if isinstance(res, dict) and res.get("error"):
                tool_error_count += 1

        violation = guardrail.get("violation")
        approved = 0 if (violation or guardrail.get("approved") is False) else 1
        now = datetime.now().isoformat(timespec="seconds")

        def _opt_int(v: Any) -> Optional[int]:
            return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO conversation_turn_traces ("
                "conversation_id, turn_num, call_name, customer_text, ttft_ms, total_ms, call_brief_ms, "
                "llm_calls, rounds_before_first_token, final_round_ttft_ms, tool_ms, "
                "vnd_cost, prompt_tokens, completion_tokens, cached_tokens, "
                "guardrail_approved, guardrail_violation, order_gate_json, tool_error_count, tool_count, created_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    conversation_id,
                    turn_num if turn_num is not None else _opt_int(row.get("turn")),
                    str(row.get("call") or "") or None,
                    (str(row.get("customer_text") or "")[:400]) or None,
                    _opt_int(lat.get("ttft_ms")),
                    _opt_int(lat.get("total_ms")),
                    _opt_int(row.get("call_brief_latency_ms")),
                    _opt_int(cost.get("llm_calls")),
                    _opt_int(detail.get("rounds_before_first_token")),
                    _opt_int(detail.get("final_round_ttft_ms")),
                    _opt_int(detail.get("tool_ms")),
                    float(cost.get("vnd_cost") or 0),
                    int(cost.get("prompt_tokens") or 0),
                    int(cost.get("completion_tokens") or 0),
                    int(cost.get("cached_tokens") or 0),
                    approved,
                    str(violation) if violation else None,
                    json.dumps(gate, ensure_ascii=False),
                    tool_error_count,
                    tool_count,
                    str(row.get("created_at") or now),
                ),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def list_turn_traces(
        self,
        conversation_id: Optional[str] = None,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            if conversation_id:
                rows = self._conn.execute(
                    "SELECT t.*, c.title AS conversation_title "
                    "FROM conversation_turn_traces t "
                    "JOIN conversations c ON c.conversation_id = t.conversation_id "
                    "WHERE t.conversation_id = ? "
                    "ORDER BY t.id ASC LIMIT ?",
                    (conversation_id, limit),
                ).fetchall()
            else:
                raw_rows = self._conn.execute(
                    "SELECT t.*, c.title AS conversation_title "
                    "FROM conversation_turn_traces t "
                    "JOIN conversations c ON c.conversation_id = t.conversation_id "
                    "ORDER BY t.id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
                rows = list(reversed(raw_rows))
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["guardrail_approved"] = bool(d.get("guardrail_approved", 1))
                d["order_gate"] = _decode_json_list(d.pop("order_gate_json", None))
                out.append(d)
            return out

    def mark_gap_scanned(self, conversation_id: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "UPDATE conversations SET last_gap_scan_at = ? WHERE conversation_id = ?",
                (now, conversation_id),
            )
            self._conn.commit()

    def upsert_conversation_gaps(
        self,
        conversation_id: str,
        found_gaps: List[Dict[str, Any]],
        source: str = "conversation",
        rescan: bool = False,
    ) -> List[Dict[str, Any]]:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            existing_rows = self._conn.execute(
                "SELECT * FROM conversation_knowledge_gaps WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchall()
            by_q: Dict[str, Dict[str, Any]] = {
                str(r["query"] or "").strip().lower(): dict(r) for r in existing_rows
            }
            total_count = int(
                self._conn.execute("SELECT COUNT(*) FROM conversation_knowledge_gaps").fetchone()[0]
            )
            for item in found_gaps or []:
                raw_query = str(item.get("query") or "").strip()
                norm_q = raw_query.lower()
                if not norm_q:
                    continue
                cust_txt = (str(item.get("customer_text") or "").strip()) or None
                turn_num = item.get("turn_num")
                item_count = int(item.get("count") or 1)
                if norm_q in by_q:
                    cur_gap = by_q[norm_q]
                    new_seen = max(int(cur_gap.get("seen") or 1), item_count) if rescan else (int(cur_gap.get("seen") or 1) + item_count)
                    self._conn.execute(
                        "UPDATE conversation_knowledge_gaps SET seen = ?, "
                        "customer_text = COALESCE(?, customer_text), "
                        "turn_num = COALESCE(turn_num, ?), updated_at = ? WHERE id = ?",
                        (new_seen, cust_txt, turn_num, now, cur_gap["id"]),
                    )
                    cur_gap["seen"] = new_seen
                else:
                    total_count += 1
                    gap_code = f"KG-L{total_count:02d}"
                    self._conn.execute(
                        "INSERT INTO conversation_knowledge_gaps "
                        "(gap_code, conversation_id, turn_num, query, customer_text, seen, status, answer, must_say_json, source, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, 'pending', '', '[]', ?, ?, ?)",
                        (gap_code, conversation_id, turn_num, raw_query, cust_txt, item_count, source, now, now),
                    )
                    by_q[norm_q] = {"gap_code": gap_code, "seen": item_count, "query": raw_query}
            self._conn.execute(
                "UPDATE conversations SET last_gap_scan_at = ? WHERE conversation_id = ?",
                (now, conversation_id),
            )
            self._conn.commit()
        return self.list_conversation_gaps(conversation_id=conversation_id)

    def _decode_gap_row(self, row: Any) -> Dict[str, Any]:
        d = dict(row)
        d["must_say"] = _decode_json_list(d.pop("must_say_json", None))
        d["gap_ref"] = f"db:{d['id']}"
        return d

    def list_conversation_gaps(
        self,
        conversation_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            clauses: List[str] = []
            params: List[Any] = []
            if conversation_id:
                clauses.append("g.conversation_id = ?")
                params.append(conversation_id)
            if status and status in ("pending", "approved", "rejected"):
                clauses.append("g.status = ?")
                params.append(status)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = self._conn.execute(
                "SELECT g.*, c.title AS conversation_title, c.contact_id AS contact_id, "
                "c.customer_name AS customer_name, c.channel AS channel "
                "FROM conversation_knowledge_gaps g "
                "LEFT JOIN conversations c ON c.conversation_id = g.conversation_id "
                f"{where} "
                "ORDER BY g.id DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
            return [self._decode_gap_row(r) for r in rows]

    def get_conversation_gap(self, gap_id: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT g.*, c.title AS conversation_title, c.contact_id AS contact_id, "
                "c.customer_name AS customer_name, c.channel AS channel "
                "FROM conversation_knowledge_gaps g "
                "LEFT JOIN conversations c ON c.conversation_id = g.conversation_id "
                "WHERE g.id = ?",
                (gap_id,),
            ).fetchone()
            return self._decode_gap_row(row) if row else None

    def update_conversation_gap(
        self,
        gap_id: int,
        status: Optional[str] = None,
        answer: Optional[str] = None,
        must_say: Optional[List[str]] = None,
        reviewed_by: Optional[str] = None,
        mark_applied: bool = False,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            row = self._conn.execute("SELECT * FROM conversation_knowledge_gaps WHERE id = ?", (gap_id,)).fetchone()
            if row is None:
                return None
            cur = dict(row)
            new_status = status if status in ("pending", "approved", "rejected") else cur["status"]
            new_answer = answer if answer is not None else (cur.get("answer") or "")
            new_must_say = json.dumps(list(must_say), ensure_ascii=False) if must_say is not None else (cur.get("must_say_json") or "[]")
            new_reviewer = reviewed_by if reviewed_by is not None else cur.get("reviewed_by")
            new_reviewed_at = now if (status is not None or answer is not None or reviewed_by is not None) else cur.get("reviewed_at")
            new_applied_at = now if mark_applied else cur.get("applied_at")
            self._conn.execute(
                "UPDATE conversation_knowledge_gaps SET status = ?, answer = ?, must_say_json = ?, "
                "reviewed_by = ?, reviewed_at = ?, applied_at = ?, updated_at = ? WHERE id = ?",
                (new_status, new_answer, new_must_say, new_reviewer, new_reviewed_at, new_applied_at, now, gap_id),
            )
            self._conn.commit()
        return self.get_conversation_gap(gap_id)

    def list_all_conversations_for_incidents(self, limit: int = 120) -> List[Dict[str, Any]]:
        """Liệt kê toàn bộ hội thoại kèm thống kê tool, Grafana telemetry và Knowledge Gap cho trang Incident History."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT c.*, "
                "COALESCE(mc.msg_count, 0) AS message_count, "
                "ms.last_message_content, ms.last_message_role, ms.last_message_at, "
                "COALESCE(tl.tool_count, 0) AS tool_count, "
                "COALESCE(tl.tool_error_count, 0) AS tool_error_count, "
                "COALESCE(tt.turn_count, 0) AS turn_count, "
                "tt.max_ttft_ms, tt.max_total_ms, tt.max_call_brief_ms, tt.avg_ttft_ms, "
                "COALESCE(tt.total_cost_vnd, 0) AS total_cost_vnd, "
                "COALESCE(tt.guardrail_violations, 0) AS guardrail_violations, "
                "COALESCE(kg.gap_count, 0) AS knowledge_gap_count, "
                "COALESCE(kg.pending_gap_count, 0) AS pending_gap_count "
                "FROM conversations c "
                "LEFT JOIN ("
                "  SELECT m1.conversation_id, COUNT(*) AS msg_count, "
                "  MAX(m1.id) AS last_msg_id "
                "  FROM messages m1 GROUP BY m1.conversation_id"
                ") mc ON mc.conversation_id = c.conversation_id "
                "LEFT JOIN ("
                "  SELECT m2.id, m2.content AS last_message_content, "
                "  m2.role AS last_message_role, m2.created_at AS last_message_at "
                "  FROM messages m2"
                ") ms ON ms.id = mc.last_msg_id "
                "LEFT JOIN ("
                "  SELECT conversation_id, COUNT(*) AS tool_count, SUM(has_error) AS tool_error_count "
                "  FROM conversation_tool_logs GROUP BY conversation_id"
                ") tl ON tl.conversation_id = c.conversation_id "
                "LEFT JOIN ("
                "  SELECT conversation_id, COUNT(*) AS turn_count, "
                "  MAX(ttft_ms) AS max_ttft_ms, MAX(total_ms) AS max_total_ms, "
                "  MAX(call_brief_ms) AS max_call_brief_ms, AVG(ttft_ms) AS avg_ttft_ms, "
                "  SUM(vnd_cost) AS total_cost_vnd, "
                "  SUM(CASE WHEN guardrail_approved = 0 OR guardrail_violation IS NOT NULL THEN 1 ELSE 0 END) AS guardrail_violations "
                "  FROM conversation_turn_traces GROUP BY conversation_id"
                ") tt ON tt.conversation_id = c.conversation_id "
                "LEFT JOIN ("
                "  SELECT conversation_id, COUNT(*) AS gap_count, "
                "  SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending_gap_count "
                "  FROM conversation_knowledge_gaps GROUP BY conversation_id"
                ") kg ON kg.conversation_id = c.conversation_id "
                "ORDER BY c.updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["ended"] = bool(d["ended"])
                d["handoff_status"] = d.get("handoff_status") or "none"
                handoff_brief = _decode_json_dict(d.pop("handoff_brief_json", None)) or {}
                last_brief = _decode_json_dict(d.pop("last_call_brief_json", None)) or {}
                d.pop("last_suggestion_json", None)
                brief = handoff_brief if handoff_brief else last_brief
                d["product_advised"] = brief.get("product_advised")
                d["product_name"] = brief.get("product_name")
                d["blocker"] = brief.get("blocker")
                d["handoff_via_web"] = bool(brief.get("handoff_via_web"))
                d["has_call_meta"] = bool(brief.get("call_meta"))
                d["source"] = "portal"
                out.append(d)
            return out

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        session_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        customer_name: Optional[str] = None,
        honorific: Optional[str] = None,
        sender_name: Optional[str] = None,
        assigned_staff_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            row = self._conn.execute(
                "SELECT title FROM conversations WHERE conversation_id = ?", (conversation_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"Unknown conversation_id: {conversation_id}")
            cur = self._conn.execute(
                "INSERT INTO messages (conversation_id, role, content, sender_name, created_at) VALUES (?, ?, ?, ?, ?)",
                (conversation_id, role, content, sender_name, now),
            )
            new_title = row["title"]
            if role == "user" and new_title == "Trò chuyện mới":
                new_title = _make_title(content)
            extra_sql = ", last_suggestion_json = NULL" if role == "user" else ""
            self._conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ?, "
                "session_id = COALESCE(?, session_id), "
                "customer_id = COALESCE(?, customer_id), "
                "customer_name = COALESCE(?, customer_name), "
                "honorific = COALESCE(?, honorific), "
                "assigned_staff_name = COALESCE(?, assigned_staff_name)"
                f"{extra_sql} "
                "WHERE conversation_id = ?",
                (new_title, now, session_id, customer_id, customer_name, honorific, assigned_staff_name, conversation_id),
            )
            self._conn.commit()
            return {
                "id": cur.lastrowid,
                "role": role,
                "content": content,
                "sender_name": sender_name,
                "created_at": now,
                "title": new_title,
            }

    def find_active_handoff(self, contact_id: Optional[str], customer_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Phiếu chuyển nhân viên đang mở của khách (theo SĐT hoặc customer_id) — 1 khách chỉ 1 phiếu."""
        for c in self.list_conversations(contact_id=contact_id, customer_id=customer_id, limit=200):
            # phiếu của Zalo/FB trả lời qua kênh đó, không gộp với chat web
            if c["handoff_status"] == "active" and not c.get("external_ref"):
                return self.get_conversation(c["conversation_id"])
        return None

    # ------------------------------------------------------------------ khách thống nhất
    def upsert_customer(
        self,
        phone: str,
        customer_id: Optional[str] = None,
        display_name: Optional[str] = None,
        honorific: Optional[str] = None,
    ) -> None:
        """Tạo/cập nhật khách theo SĐT; giá trị None giữ nguyên giá trị cũ."""
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "INSERT INTO customers (phone, customer_id, display_name, honorific, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(phone) DO UPDATE SET customer_id = COALESCE(excluded.customer_id, customer_id), "
                "display_name = COALESCE(excluded.display_name, display_name), honorific = COALESCE(excluded.honorific, honorific), "
                "updated_at = excluded.updated_at",
                (phone, customer_id, display_name, honorific, now, now),
            )
            self._conn.commit()

    def get_customer(self, phone: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            r = self._conn.execute("SELECT * FROM customers WHERE phone = ?", (phone,)).fetchone()
            return dict(r) if r else None

    def list_identities(self, phone: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT kind, value, display_name, verified, created_at FROM customer_identities WHERE phone = ? ORDER BY created_at",
                (phone,),
            ).fetchall()
            return [{**dict(r), "verified": bool(r["verified"])} for r in rows]

    def add_identity(self, kind: str, value: str, phone: str, display_name: Optional[str] = None, verified: bool = False) -> None:
        """Gắn danh tính (web_account / zalo / facebook) vào khách có SĐT `phone` (tạo khách nếu chưa có)."""
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "INSERT INTO customers (phone, display_name, created_at, updated_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(phone) DO UPDATE SET display_name = COALESCE(display_name, excluded.display_name)",
                (phone, display_name, now, now),
            )
            self._conn.execute(
                "INSERT INTO customer_identities (kind, value, phone, display_name, verified, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(kind, value) DO UPDATE SET phone = excluded.phone, "
                "display_name = COALESCE(excluded.display_name, display_name), verified = MAX(verified, excluded.verified), "
                "updated_at = excluded.updated_at",
                (kind, value, phone, display_name, 1 if verified else 0, now, now),
            )
            self._conn.commit()

    def get_channel_link(self, external_ref: str) -> Optional[Dict[str, Any]]:
        """Danh tính Zalo/FB (`zalo:<id>` / `fb:<psid>`) → SĐT đã liên kết, hoặc None."""
        kind, value = _split_external_ref(external_ref)
        with self._lock:
            r = self._conn.execute(
                "SELECT phone, display_name, verified, updated_at FROM customer_identities WHERE kind = ? AND value = ?",
                (kind, value),
            ).fetchone()
        if not r:
            return None
        return {"external_ref": external_ref, "phone": r["phone"], "display_name": r["display_name"],
                "verified": int(r["verified"]), "linked_at": r["updated_at"]}

    def link_channel(self, external_ref: str, phone: str, display_name: Optional[str] = None, verified: bool = False) -> None:
        """Gắn mã người dùng Zalo/FB với SĐT và chuyển các cuộc chat cũ của mã đó sang SĐT."""
        kind, value = _split_external_ref(external_ref)
        self.add_identity(kind, value, phone, display_name, verified)
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "UPDATE conversations SET contact_id = ?, updated_at = ? WHERE external_ref = ?",
                (phone, now, external_ref),
            )
            self._conn.commit()

    def start_handoff(
        self,
        conversation_id: str,
        ticket_id: str,
        reason: str,
        brief_dict: Optional[Dict[str, Any]] = None,
        assigned_staff_name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now().isoformat(timespec="seconds")
        brief_json = json.dumps(brief_dict or {}, ensure_ascii=False)
        with self._lock:
            cur = self._conn.execute(
                "UPDATE conversations SET handoff_status = 'active', ended = 0, "
                "handoff_ticket_id = ?, handoff_reason = ?, handoff_brief_json = ?, "
                "assigned_staff_name = COALESCE(?, assigned_staff_name), "
                "handoff_started_at = COALESCE(handoff_started_at, ?), handoff_ended_at = NULL, "
                "last_suggestion_json = NULL, updated_at = ? "
                "WHERE conversation_id = ?",
                (ticket_id, reason, brief_json, assigned_staff_name, now, now, conversation_id),
            )
            if cur.rowcount == 0:
                return None
            self._conn.commit()
        return self.get_conversation(conversation_id)

    def update_handoff_brief(
        self,
        conversation_id: str,
        brief_dict: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now().isoformat(timespec="seconds")
        brief_json = json.dumps(brief_dict or {}, ensure_ascii=False)
        with self._lock:
            cur = self._conn.execute(
                "UPDATE conversations SET handoff_brief_json = ?, updated_at = ? "
                "WHERE conversation_id = ?",
                (brief_json, now, conversation_id),
            )
            if cur.rowcount == 0:
                return None
            self._conn.commit()
        return self.get_conversation(conversation_id)

    def end_handoff(
        self,
        conversation_id: str,
        staff_name: Optional[str] = None,
        close_conversation: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Kết thúc phiếu nhân viên. close_conversation=False (kênh chat): cuộc chat vẫn mở, khách nhắn tiếp thì AI trả lời."""
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            cur = self._conn.execute(
                "UPDATE conversations SET handoff_status = 'ended', ended = ?, "
                "handoff_ended_at = ?, "
                "assigned_staff_name = COALESCE(?, assigned_staff_name), "
                "updated_at = ? WHERE conversation_id = ?",
                (1 if close_conversation else 0, now, staff_name, now, conversation_id),
            )
            if cur.rowcount == 0:
                return None
            self._conn.commit()
        return self.get_conversation(conversation_id)

    def save_suggestion(self, conversation_id: str, suggestion_dict: Dict[str, Any]) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE conversations SET last_suggestion_json = ? WHERE conversation_id = ?",
                (json.dumps(suggestion_dict or {}, ensure_ascii=False), conversation_id),
            )
            self._conn.commit()

    def list_handoff_conversations(self, status: str = "all", limit: int = 80, channel: Optional[str] = None) -> List[Dict[str, Any]]:
        """Hội thoại cho trang nhân viên: all | active (cần nhân viên) | ai (AI đang xử lý) | ended; lọc theo kênh."""
        with self._lock:
            clauses: List[str] = []
            args: List[Any] = []
            if status == "active":
                clauses.append("c.handoff_status = 'active'")
            elif status == "ended":
                clauses.append("(c.handoff_status = 'ended' OR (COALESCE(c.handoff_status, 'none') = 'none' AND c.ended = 1))")
            elif status == "ai":
                clauses.append("COALESCE(c.handoff_status, 'none') = 'none' AND c.ended = 0")
            if channel:
                clauses.append("c.channel = ?")
                args.append(channel)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            params: Tuple[Any, ...] = (*args, limit)
            rows = self._conn.execute(
                "SELECT c.*, "
                "(SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) AS message_count, "
                "(SELECT m.content FROM messages m WHERE m.conversation_id = c.conversation_id ORDER BY m.id DESC LIMIT 1) AS last_message_content, "
                "(SELECT m.role FROM messages m WHERE m.conversation_id = c.conversation_id ORDER BY m.id DESC LIMIT 1) AS last_message_role, "
                "(SELECT m.created_at FROM messages m WHERE m.conversation_id = c.conversation_id ORDER BY m.id DESC LIMIT 1) AS last_message_at "
                f"FROM conversations c {where} "
                "ORDER BY CASE c.handoff_status WHEN 'active' THEN 0 WHEN 'ended' THEN 2 ELSE 1 END, c.updated_at DESC "
                "LIMIT ?",
                params,
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["ended"] = bool(d["ended"])
                d["handoff_status"] = d.get("handoff_status") or "none"
                brief = _decode_json_dict(d.pop("handoff_brief_json", None)) or {}
                d.pop("last_suggestion_json", None)
                d.pop("last_call_brief_json", None)
                d["product_advised"] = brief.get("product_advised")
                d["product_name"] = brief.get("product_name")
                d["blocker"] = brief.get("blocker")
                d["handoff_via_web"] = bool(brief.get("handoff_via_web"))
                d["has_call_meta"] = bool(brief.get("call_meta"))
                d["source"] = "portal"
                out.append(d)
            return out

    def count_handoffs(self, channel: Optional[str] = None) -> Dict[str, int]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT CASE WHEN COALESCE(handoff_status, 'none') = 'none' AND ended = 1 THEN 'ended' "
                "ELSE COALESCE(handoff_status, 'none') END AS st, COUNT(*) AS cnt FROM conversations "
                "WHERE (? IS NULL OR channel = ?) GROUP BY st",
                (channel, channel),
            ).fetchall()
            counts = {"active": 0, "ended": 0, "ai": 0}
            for r in rows:
                counts["ai" if r["st"] == "none" else r["st"]] = int(r["cnt"])
            counts["all"] = counts["active"] + counts["ended"] + counts["ai"]
            return counts

    def update_session(self, conversation_id: str, session_id: str, ended: bool = False) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "UPDATE conversations SET session_id = ?, ended = ?, updated_at = ? WHERE conversation_id = ?",
                (session_id, 1 if ended else 0, now, conversation_id),
            )
            self._conn.commit()

    def close_stale_calls(self) -> int:
        """Lúc server khởi động: phiên gọi chỉ sống trong RAM, nên mọi cuộc hotline AI còn ghi 'đang mở' thực ra đã cúp máy."""
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            cur = self._conn.execute(
                "UPDATE conversations SET ended = 1, updated_at = ? WHERE channel = 'hotline' AND ended = 0 "
                "AND COALESCE(handoff_status, 'none') != 'active'",
                (now,),
            )
            self._conn.commit()
            return cur.rowcount

    def mark_ended(self, conversation_id: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "UPDATE conversations SET ended = 1, updated_at = ? WHERE conversation_id = ?",
                (now, conversation_id),
            )
            self._conn.commit()

    def erase_customer(self, phone: str) -> Dict[str, Any]:
        """Xóa toàn bộ dữ liệu cổng khách của một SĐT (NĐ 13/2023: xóa theo yêu cầu của chủ thể): hội thoại theo SĐT / mã khách / mã Zalo-FB
        đã liên kết (kèm tin nhắn, nhật ký tool, trace, thiếu sót tri thức — CASCADE), đơn trên cổng, tài khoản web (kèm phiên đăng nhập),
        khách + danh tính kênh. Trả customer_id (để xóa tiếp bộ nhớ Agent) và số dòng đã xóa từng loại."""
        with self._lock:
            c = self._conn
            row = c.execute("SELECT customer_id FROM customers WHERE phone = ?", (phone,)).fetchone()
            acc = c.execute("SELECT customer_id FROM customer_accounts WHERE phone = ?", (phone,)).fetchone()
            cid = (row["customer_id"] if row else None) or (acc["customer_id"] if acc else None)
            prefix = {v: k for k, v in IDENTITY_PREFIX.items()}
            refs = [prefix[r["kind"]] + r["value"] for r in c.execute("SELECT kind, value FROM customer_identities WHERE phone = ?", (phone,))
                    if r["kind"] in prefix]
            ph = ",".join("?" * len(refs))
            conv_sql = "DELETE FROM conversations WHERE contact_id = ?" + (" OR customer_id = ?" if cid else "")                 + (f" OR external_ref IN ({ph}) OR contact_id IN ({ph})" if refs else "")
            conv_args = [phone] + ([cid] if cid else []) + (refs + refs if refs else [])
            out = {"customer_id": cid,
                   "conversations": c.execute(conv_sql, conv_args).rowcount,
                   "orders": c.execute("DELETE FROM portal_orders WHERE contact_id = ?" + (" OR customer_id = ?" if cid else ""),
                                       [phone] + ([cid] if cid else [])).rowcount,
                   "accounts": c.execute("DELETE FROM customer_accounts WHERE phone = ?", (phone,)).rowcount,
                   "identities": len(refs),
                   "customers": c.execute("DELETE FROM customers WHERE phone = ?", (phone,)).rowcount}
            c.commit()
            if self.db_path != ":memory:":
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")      # dữ liệu đã xóa không còn nằm trong file -wal
        return out

    def purge_expired_conversations(self, days: Optional[int] = None) -> int:
        """Thời hạn lưu: xóa hội thoại không cập nhật quá `days` ngày (mặc định CONVERSATION_RETENTION_DAYS) cùng tin nhắn, nhật ký tool,
        trace lượt, thiếu sót tri thức của nó (ON DELETE CASCADE). Giữ cuộc đang chờ/đang có nhân viên. days <= 0 → không xóa. Trả số hội thoại đã xóa."""
        days = CONVERSATION_RETENTION_DAYS if days is None else days
        if days <= 0:
            return 0
        cutoff = (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
        with self._lock:
            cur = self._conn.execute("DELETE FROM conversations WHERE updated_at < ? AND handoff_status NOT IN ('active', 'pending')", (cutoff,))
            self._conn.commit()
            return cur.rowcount

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # ------------------------------------------------------------------ orders
    def upsert_order(
        self,
        order_id: str,
        contact_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        sku: Optional[str] = None,
        product_name: Optional[str] = None,
        qty: int = 1,
        total_vnd: Optional[int] = None,
        payment: Optional[str] = None,
        status: Optional[str] = None,
        created_on: Optional[str] = None,
        estimated_delivery: Optional[str] = None,
        promos: Optional[List[str]] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            existing = self._conn.execute("SELECT * FROM portal_orders WHERE order_id = ?", (order_id,)).fetchone()
            if existing:
                old = dict(existing)
                old_details = json.loads(old["details_json"]) if old.get("details_json") else {}
                merged_details = {**old_details, **(details or {})}
                self._conn.execute(
                    "UPDATE portal_orders SET contact_id = COALESCE(?, contact_id), customer_id = COALESCE(?, customer_id), "
                    "sku = COALESCE(?, sku), product_name = COALESCE(?, product_name), qty = COALESCE(?, qty), "
                    "total_vnd = COALESCE(?, total_vnd), payment = COALESCE(?, payment), status = COALESCE(?, status), "
                    "created_on = COALESCE(?, created_on), estimated_delivery = COALESCE(?, estimated_delivery), "
                    "promos_json = COALESCE(?, promos_json), details_json = ?, updated_at = ? WHERE order_id = ?",
                    (
                        contact_id,
                        customer_id,
                        sku,
                        product_name,
                        qty,
                        total_vnd,
                        payment,
                        status,
                        created_on,
                        estimated_delivery,
                        json.dumps(promos, ensure_ascii=False) if promos is not None else None,
                        json.dumps(merged_details, ensure_ascii=False),
                        now,
                        order_id,
                    ),
                )
            else:
                self._conn.execute(
                    "INSERT INTO portal_orders (order_id, contact_id, customer_id, sku, product_name, qty, total_vnd, "
                    "payment, status, created_on, estimated_delivery, promos_json, details_json, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        order_id,
                        contact_id,
                        customer_id,
                        sku,
                        product_name,
                        qty or 1,
                        total_vnd,
                        payment,
                        status or "created",
                        created_on,
                        estimated_delivery,
                        json.dumps(promos or [], ensure_ascii=False),
                        json.dumps(details or {}, ensure_ascii=False),
                        now,
                    ),
                )
            self._conn.commit()

    def list_orders(
        self,
        contact_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        order_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            clauses, params = [], []
            if order_id:
                clauses.append("order_id = ?")
                params.append(order_id)
            if contact_id:
                clauses.append("contact_id = ?")
                params.append(contact_id)
            if customer_id:
                clauses.append("customer_id = ?")
                params.append(customer_id)
            if not clauses:
                return []
            where = " OR ".join(clauses) if not order_id else " AND ".join(clauses[:1])
            rows = self._conn.execute(
                f"SELECT * FROM portal_orders WHERE {where} ORDER BY COALESCE(created_on, updated_at) DESC, updated_at DESC",
                tuple(params if not order_id else params[:1]),
            ).fetchall()
            return self._decode_order_rows(rows)

    def _decode_order_rows(self, rows: List[Any]) -> List[Dict[str, Any]]:
        out = []
        for r in rows:
            d = dict(r)
            d["promos"] = json.loads(d.pop("promos_json") or "[]")
            d["details"] = json.loads(d.pop("details_json") or "{}")
            out.append(d)
        return out

    def list_all_orders(
        self,
        phone: Optional[str] = None,
        customer_id: Optional[str] = None,
        order_id: Optional[str] = None,
        limit: int = 80,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            clauses: List[str] = []
            params: List[Any] = []
            if order_id and order_id.strip():
                clauses.append("LOWER(order_id) LIKE ?")
                params.append(f"%{order_id.strip().lower()}%")
            if phone and phone.strip():
                clauses.append("contact_id = ?")
                params.append(normalize_phone(phone) or phone.strip())
            if customer_id and customer_id.strip():
                clauses.append("customer_id = ?")
                params.append(customer_id.strip())
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = self._conn.execute(
                f"SELECT * FROM portal_orders {where} "
                "ORDER BY COALESCE(created_on, updated_at) DESC, updated_at DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
            return self._decode_order_rows(rows)
