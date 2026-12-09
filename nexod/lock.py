"""Ekran kilidi PIN'i.

DİKKAT: Bu bir ekran kilididir, güvenlik sınırı değildir. Bilgisayara asıl giriş
Linux oturum açma ekranı ve disk şifrelemesidir (LUKS). Kilit, başında yokken
Nexo ekranının başkası tarafından kullanılmasını engellemek içindir.
"""
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

from . import config

ITER = 200_000
MAX_FAILS = 5
LOCKOUT_S = 30

_lk = threading.Lock()
_fail = {"n": 0, "until": 0.0}


def _path():
    return config.CONF / "lock.json"


def has_pin() -> bool:
    return _path().exists()


def _hash(pin: str, salt: bytes, it: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, it)


def valid_format(pin: str) -> bool:
    return isinstance(pin, str) and pin.isdigit() and 4 <= len(pin) <= 12


def set_pin(pin: str) -> None:
    if not valid_format(pin):
        raise ValueError("PIN 4-12 haneli rakam olmalı")
    config.ensure_dirs()
    salt = secrets.token_bytes(16)
    data = {"salt": salt.hex(), "hash": _hash(pin, salt, ITER).hex(), "iter": ITER}
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.chmod(tmp, 0o600)
    os.replace(tmp, _path())


def clear_pin() -> None:
    try:
        _path().unlink()
    except FileNotFoundError:
        pass


def verify(pin: str) -> tuple[bool, int]:
    """(doğru mu, beklenmesi gereken saniye). Çok yanlış denemede kısa süre kilitlenir."""
    with _lk:
        now = time.time()
        if now < _fail["until"]:
            return False, int(_fail["until"] - now) + 1
        try:
            d = json.loads(_path().read_text())
            ok = hmac.compare_digest(_hash(str(pin), bytes.fromhex(d["salt"]), int(d["iter"])).hex(), d["hash"])
        except (OSError, ValueError, KeyError):
            return False, 0
        if ok:
            _fail["n"] = 0
            return True, 0
        _fail["n"] += 1
        if _fail["n"] >= MAX_FAILS:
            _fail["n"] = 0
            _fail["until"] = now + LOCKOUT_S
            return False, LOCKOUT_S
        return False, 0
