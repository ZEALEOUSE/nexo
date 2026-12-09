"""Bildirimler: son 50 bildirim bellekte tutulur ve SSE ile arayüze gönderilir."""
import collections
import threading
import time

from . import bus

_lock = threading.Lock()
_items: collections.deque = collections.deque(maxlen=50)
_next_id = 0


def push(title: str, body: str = "", level: str = "info") -> dict:
    global _next_id
    if level not in ("info", "warn", "alarm"):
        level = "info"
    with _lock:
        _next_id += 1
        item = {"id": _next_id, "ts": int(time.time()), "title": str(title)[:80], "body": str(body)[:400], "level": level}
        _items.append(item)
    bus.publish("notify", **item)
    return item


def history() -> list[dict]:
    with _lock:
        return list(reversed(_items))


def clear() -> None:
    with _lock:
        _items.clear()
