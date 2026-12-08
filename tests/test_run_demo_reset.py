"""--reset-chats: xóa chat/đơn portal/liên kết kênh, giữ tài khoản khách và nhân viên."""
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

from tests import _helpers  # noqa: F401
from scripts.run_demo import reset_chats


class ResetChatsTest(unittest.TestCase):
    def test_clears_chats_keeps_accounts(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "t.db")
            with closing(sqlite3.connect(db)) as c, c:
                c.executescript("""
                    CREATE TABLE conversations(id TEXT); INSERT INTO conversations VALUES('c1');
                    CREATE TABLE messages(id TEXT); INSERT INTO messages VALUES('m1');
                    CREATE TABLE portal_orders(id TEXT); INSERT INTO portal_orders VALUES('OD1');
                    CREATE TABLE customer_identities(kind TEXT, value TEXT, phone TEXT);
                    INSERT INTO customer_identities VALUES('web_account','acc1','0900000001'), ('zalo','u1','0977345678');
                    CREATE TABLE customer_accounts(phone TEXT); INSERT INTO customer_accounts VALUES('0900000001');
                    CREATE TABLE customers(phone TEXT); INSERT INTO customers VALUES('0900000001'), ('0977345678');
                    CREATE TABLE staff_accounts(id TEXT); INSERT INTO staff_accounts VALUES('s1');
                """)
            reset_chats(db)
            with closing(sqlite3.connect(db)) as c, c:
                n = lambda t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                self.assertEqual([n(t) for t in ("conversations", "messages", "portal_orders")], [0, 0, 0])
                self.assertEqual(c.execute("SELECT kind FROM customer_identities").fetchall(), [("web_account",)])
                self.assertEqual(c.execute("SELECT phone FROM customers").fetchall(), [("0900000001",)])
                self.assertEqual((n("customer_accounts"), n("staff_accounts")), (1, 1))


if __name__ == "__main__":
    unittest.main()
