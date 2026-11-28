"""Gộp DB cũ của demo vào một file thống nhất `data/team4shop.db`.

    python scripts/migrate_unified_db.py            # chỉ chạy khi team4shop.db chưa có
    python scripts/migrate_unified_db.py --dry-run  # chỉ in số dòng sẽ chuyển

Nguồn: `data/customer_portal.db` (tài khoản, chat, nhân viên, đơn, log) + `data/demo.db` (bộ nhớ Agent).
File cũ giữ nguyên làm bản sao lưu. Không đụng `data/harness_memory.db` (DB chấm điểm).
Tắt `run_demo.py` trước khi chạy để file nguồn không đang bị ghi.
"""
import argparse
import os
import sqlite3
from contextlib import closing
import sys

CODE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, CODE)

MEMORY_TABLES = ("customer_profiles", "episodic_records", "working_sessions", "identity_links")
OLD_PORTAL = os.path.join(CODE, "data", "customer_portal.db")
OLD_MEMORY = os.path.join(CODE, "data", "demo.db")


def _count(path: str, table: str) -> int:
    with closing(sqlite3.connect(path)) as c:
        exists = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        return c.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] if exists else 0


def migrate(dst: str, portal_src: str = OLD_PORTAL, memory_src: str = OLD_MEMORY, dry_run: bool = False) -> dict:
    if os.path.exists(dst):
        return {"status": "skip", "reason": f"{dst} đã có"}
    has_portal, has_memory = os.path.exists(portal_src), os.path.exists(memory_src)
    if not (has_portal or has_memory):
        return {"status": "skip", "reason": "không có DB cũ để gộp"}
    plan = {t: _count(memory_src, t) for t in MEMORY_TABLES} if has_memory else {}
    if dry_run:
        return {"status": "dry-run", "portal_src": portal_src if has_portal else None, "memory_rows": plan}

    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    try:
        if has_portal:
            # backup API đọc cả phần còn trong WAL, chép nguyên schema + dữ liệu portal
            with closing(sqlite3.connect(portal_src)) as src, closing(sqlite3.connect(tmp)) as out:
                src.backup(out)
        from api.customer_store import CustomerPortalStore
        from src.memory.sqlite_store import SQLiteStore

        CustomerPortalStore(tmp).close()      # migration portal (v2: bảng khách thống nhất)
        mem = SQLiteStore(tmp)                # tạo schema bộ nhớ đúng phiên bản
        mem.close()
        copied = {}
        if has_memory:
            with closing(sqlite3.connect(tmp)) as out:
                out.execute("ATTACH DATABASE ? AS old", (memory_src,))
                for t in MEMORY_TABLES:
                    if not out.execute("SELECT 1 FROM old.sqlite_master WHERE type='table' AND name=?", (t,)).fetchone():
                        continue
                    new_cols = [r[1] for r in out.execute(f'PRAGMA main.table_info("{t}")')]
                    old_cols = {r[1] for r in out.execute(f'PRAGMA old.table_info("{t}")')}
                    cols = ", ".join(f'"{c}"' for c in new_cols if c in old_cols)
                    cur = out.execute(f'INSERT OR IGNORE INTO main."{t}" ({cols}) SELECT {cols} FROM old."{t}"')
                    copied[t] = cur.rowcount
                out.commit()
                out.execute("DETACH DATABASE old")
        os.replace(tmp, dst)
        return {"status": "ok", "dst": dst, "portal_copied": has_portal, "memory_copied": copied}
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def main(argv=None) -> int:
    from src.memory.sqlite_store import UNIFIED_DB_PATH

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--dst", default=UNIFIED_DB_PATH)
    a = ap.parse_args(argv)
    print(migrate(a.dst, dry_run=a.dry_run))
    return 0


if __name__ == "__main__":
    sys.exit(main())
