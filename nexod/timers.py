"""Zamanlayıcılar/hatırlatıcılar. Diske yazılır; nexod yeniden başlasa da kaybolmaz."""
import json
import os
import threading
import time

from . import config, notify

MAX_TIMERS = 20
MAX_SECONDS = 24 * 3600
GRACE = 600  # kapalıyken kaçan zamanlayıcı en fazla 10 dk geç de olsa bildirilir

_lock = threading.Lock()
_timers: dict[int, dict] = {}
_next = 0


def _file():
    return config.DATA / "timers.json"


def _save() -> None:
    config.ensure_dirs()
    data = [{"id": t["id"], "label": t["label"], "due": t["due"]} for t in _timers.values()]
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.chmod(tmp, 0o600)
    os.replace(tmp, _file())


def _fire(tid: int) -> None:
    with _lock:
        t = _timers.pop(tid, None)
        if t:
            _save()
    if t:
        notify.push("Zamanlayıcı", t["label"] or "Süre doldu", "alarm")


def _arm(tid: int, label: str, due: float) -> None:
    timer = threading.Timer(max(0.0, due - time.time()), _fire, args=(tid,))
    timer.daemon = True
    _timers[tid] = {"id": tid, "label": label, "due": due, "t": timer}
    timer.start()


def add(seconds: float, label: str = "") -> dict:
    global _next
    seconds = float(seconds)
    if not 1 <= seconds <= MAX_SECONDS:
        raise ValueError("Süre 1 saniye ile 24 saat arasında olmalı")
    with _lock:
        if len(_timers) >= MAX_TIMERS:
            raise ValueError("En fazla 20 zamanlayıcı kurulabilir")
        _next += 1
        _arm(_next, str(label).strip()[:80], time.time() + seconds)
        _save()
        return {"id": _next, "label": str(label).strip()[:80], "seconds": int(seconds)}


def active() -> list[dict]:
    now = time.time()
    with _lock:
        return sorted(
            ({"id": t["id"], "label": t["label"], "remaining": max(0, int(t["due"] - now))} for t in _timers.values()),
            key=lambda x: x["remaining"],
        )


def cancel(tid: int) -> bool:
    with _lock:
        t = _timers.pop(int(tid), None)
        if t:
            t["t"].cancel()
            _save()
        return t is not None


def restore() -> None:
    global _next
    try:
        data = json.loads(_file().read_text())
    except (OSError, ValueError):
        return
    now = time.time()
    with _lock:
        for t in data:
            _next = max(_next, int(t["id"]))
            if t["due"] >= now - GRACE:
                _arm(int(t["id"]), t["label"], float(t["due"]))
        _save()
