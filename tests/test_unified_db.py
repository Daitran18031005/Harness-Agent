"""DB thống nhất: portal + bộ nhớ Agent chung 1 file; migration portal đánh số; bảng khách thống nhất; sao lưu."""
import os
import sqlite3
import tempfile
import unittest

from tests import _helpers  # noqa: F401

from api.customer_store import CustomerPortalStore
from scripts.backup_db import backup
from scripts.migrate_unified_db import MEMORY_TABLES, migrate
from src.memory.sqlite_store import SQLiteStore


OLD_PORTAL_SCHEMA = """
CREATE TABLE customer_accounts (account_id TEXT PRIMARY KEY, phone TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  name TEXT NOT NULL, honorific TEXT, email TEXT, shipping_address TEXT, bank_account_masked TEXT, bank_account_raw TEXT,
  customer_id TEXT, channel TEXT, ui_prefs_json TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE conversations (conversation_id TEXT PRIMARY KEY, contact_id TEXT NOT NULL, customer_id TEXT, customer_name TEXT,
  honorific TEXT, channel TEXT NOT NULL, call_date TEXT NOT NULL, session_id TEXT, title TEXT NOT NULL, created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL, ended INTEGER NOT NULL DEFAULT 0);
CREATE TABLE channel_links (external_ref TEXT PRIMARY KEY, phone TEXT NOT NULL, display_name TEXT, verified INTEGER NOT NULL DEFAULT 0, linked_at TEXT NOT NULL);
INSERT INTO customer_accounts VALUES ('acc_1','0938611825','x','Tươi','chị',NULL,NULL,NULL,NULL,'C009','web_chat','{}','2026-11-01','2026-11-01');
INSERT INTO conversations VALUES ('c1','0912000111','C010','Hùng','anh','hotline','2026-11-01',NULL,'t','2026-11-01','2026-11-01',1);
INSERT INTO channel_links VALUES ('zalo:u1','0938611825','Tươi Zalo',1,'2026-11-02'), ('fb:p1','0977000222','Lan',0,'2026-11-03');
"""


class UnifiedDbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name

    def _old_files(self):
        portal = os.path.join(self.d, "customer_portal.db")
        with sqlite3.connect(portal) as c:
            c.executescript(OLD_PORTAL_SCHEMA)
        memory = os.path.join(self.d, "demo.db")
        mem = SQLiteStore(memory)
        mem._conn.execute("INSERT INTO identity_links VALUES ('h1', 'C009', '2026-11-01')")
        mem._conn.execute("INSERT INTO episodic_records (customer_id, session_id, created_at) VALUES ('C009', 'S1#1', '2026-11-01')")
        mem._conn.commit()
        mem.close()
        return portal, memory

    def test_migrate_merges_both_files_and_converts_channel_links(self):
        portal, memory = self._old_files()
        dst = os.path.join(self.d, "team4shop.db")
        res = migrate(dst, portal, memory)
        self.assertEqual(res["status"], "ok", res)
        self.assertEqual(migrate(dst, portal, memory)["status"], "skip")     # chạy lại không ghi đè
        with sqlite3.connect(dst) as c:
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue(set(MEMORY_TABLES) <= tables)
            self.assertTrue({"customer_accounts", "conversations", "customers", "customer_identities", "schema_version"} <= tables)
            self.assertNotIn("channel_links", tables)
            self.assertEqual(c.execute("SELECT master_customer_id FROM identity_links").fetchone()[0], "C009")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM episodic_records").fetchone()[0], 1)
        store = CustomerPortalStore(dst)
        self.addCleanup(store.close)
        self.assertEqual(store.schema_version(), 2)
        self.assertEqual(store.get_customer("0938611825")["customer_id"], "C009")
        self.assertEqual(store.get_customer("0912000111")["display_name"], "Hùng")          # từ cuộc chat hotline
        kinds = {(i["kind"], i["verified"]) for i in store.list_identities("0938611825")}
        self.assertEqual(kinds, {("web_account", True), ("zalo", True)})
        self.assertEqual(store.get_channel_link("fb:p1")["phone"], "0977000222")
        self.assertIsNone(store.get_channel_link("zalo:khong-co"))

    def test_portal_and_memory_share_one_file(self):
        db = os.path.join(self.d, "team4shop.db")
        mem = SQLiteStore(db)
        store = CustomerPortalStore(db)
        self.addCleanup(store.close)
        self.addCleanup(mem.close)
        acc = store.create_account("0901234567", "secret123", "Minh")
        mem.begin_turn()
        mem._conn.execute("INSERT INTO identity_links VALUES ('h2', 'C1', '2026-11-01')")
        mem.commit_turn()
        self.assertEqual(store.list_identities("0901234567")[0]["value"], acc["account_id"])
        store.update_account(acc["account_id"], customer_id="C1")
        self.assertEqual(store.get_customer("0901234567")["customer_id"], "C1")
        with sqlite3.connect(db) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM identity_links").fetchone()[0], 1)

    def test_deleting_conversation_cascades(self):
        store = CustomerPortalStore(os.path.join(self.d, "x.db"))
        self.addCleanup(store.close)
        cid = store.create_conversation(contact_id="0901234567", channel="web_chat", call_date="2026-11-01")["conversation_id"]
        store.add_message(cid, "user", "alo")
        store.delete_conversation(cid)
        self.assertEqual(store._conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 0)

    def test_close_stale_calls_only_touches_ai_hotline(self):
        store = CustomerPortalStore(":memory:")
        self.addCleanup(store.close)
        call = store.create_conversation(contact_id="0901", channel="hotline", call_date="2026-11-01")["conversation_id"]
        live = store.create_conversation(contact_id="0902", channel="hotline", call_date="2026-11-01")["conversation_id"]
        store.start_handoff(live, "HT-1", "x")
        chat = store.create_conversation(contact_id="0903", channel="web_chat", call_date="2026-11-01")["conversation_id"]
        self.assertEqual(store.close_stale_calls(), 1)
        self.assertEqual([store.get_conversation(c)["ended"] for c in (call, live, chat)], [True, False, False])

    def test_backup_keeps_last_n(self):
        db = os.path.join(self.d, "team4shop.db")
        CustomerPortalStore(db).close()
        out = os.path.join(self.d, "bk")
        import time
        for _ in range(3):
            path = backup(db, out, keep=2)
            time.sleep(1.1)
        self.assertEqual(len(os.listdir(out)), 2)
        with sqlite3.connect(path) as c:
            self.assertEqual(c.execute("SELECT version FROM schema_version WHERE component='portal'").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
