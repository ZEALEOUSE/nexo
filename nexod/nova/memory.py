"""Nova hafızası: yalnızca bu bilgisayarın diskinde, varsayılan 10 gün sonra otomatik silinir.

Not: Dosya izinleri 0600'dür ve silinen satırlar üzerine yazılır (secure_delete).
Disk düzeyinde şifreleme için kurulumda LUKS/ev klasörü şifrelemesi önerilir;
bu modül kendi başına şifreleme yapmaz.
"""
import os
import sqlite3
import threading
import time

from .. import config

DAY = 86400
_lock = threading.Lock()


def _db() -> sqlite3.Connection:
    config.ensure_dirs()
    p = config.DATA / "memory.db"
    fresh = not p.exists()
    con = sqlite3.connect(p, timeout=5)
    if fresh:
        os.chmod(p, 0o600)
    con.execute("PRAGMA secure_delete=ON")
    con.execute(
        "CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL,"
        " expires INTEGER NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL)"
    )
    con.execute("CREATE INDEX IF NOT EXISTS ix_exp ON messages(expires)")
    return con


def retention_days() -> int:
    return int(config.load_settings()["nova"]["retention_days"])


def add(role: str, content: str) -> None:
    now = int(time.time())
    with _lock, _db() as con:
        con.execute(
            "INSERT INTO messages(ts, expires, role, content) VALUES(?,?,?,?)",
            (now, now + retention_days() * DAY, role, content),
        )


def purge() -> int:
    """Süresi dolan (veya ayar düşürülünce sınırı aşan) kayıtları siler."""
    now = int(time.time())
    cutoff = now - retention_days() * DAY
    with _lock:
        con = _db()
        try:
            n = con.execute("DELETE FROM messages WHERE expires <= ? OR ts < ?", (now, cutoff)).rowcount
            con.commit()
            return n
        finally:
            con.close()


def recent(limit: int = 20) -> list[dict]:
    purge()
    with _lock:
        con = _db()
        try:
            rows = con.execute(
                "SELECT ts, role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        finally:
            con.close()
    return [{"ts": r[0], "role": r[1], "content": r[2]} for r in reversed(rows)]


def wipe() -> None:
    with _lock:
        con = _db()
        try:
            con.execute("DELETE FROM messages")
            con.commit()
            con.execute("VACUUM")
        finally:
            con.close()


def start_purger(interval: int = 3600) -> None:
    def loop():
        while True:
            try:
                purge()
            except Exception:
                pass
            time.sleep(interval)

    threading.Thread(target=loop, daemon=True, name="nova-purger").start()
