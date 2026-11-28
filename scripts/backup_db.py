"""Sao lưu DB thống nhất (an toàn cả khi server đang chạy — dùng backup API của SQLite).

    python scripts/backup_db.py              # → data/backups/team4shop_YYYYMMDD_HHMMSS.db, giữ 10 bản mới nhất
    python scripts/backup_db.py --keep 20

Khôi phục: tắt server, chép bản sao lưu đè lên data/team4shop.db (xoá team4shop.db-wal / -shm nếu có).
"""
import argparse
import glob
import os
import sqlite3
from contextlib import closing
import sys
from datetime import datetime

CODE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, CODE)
BACKUP_DIR = os.path.join(CODE, "data", "backups")


def backup(db_path: str, backup_dir: str = BACKUP_DIR, keep: int = 10) -> str:
    if not os.path.exists(db_path):
        raise FileNotFoundError(db_path)
    os.makedirs(backup_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(db_path))[0]
    dst = os.path.join(backup_dir, f"{stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
    with closing(sqlite3.connect(db_path, timeout=30)) as src, closing(sqlite3.connect(dst)) as out:
        src.backup(out)
    old = sorted(glob.glob(os.path.join(backup_dir, f"{stem}_*.db")))
    for f in old[:-keep] if keep > 0 else []:
        os.remove(f)
    return dst


def main(argv=None) -> int:
    from src.memory.sqlite_store import demo_db_path

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=demo_db_path())
    ap.add_argument("--keep", type=int, default=10)
    a = ap.parse_args(argv)
    print("Đã sao lưu:", backup(a.db, keep=a.keep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
