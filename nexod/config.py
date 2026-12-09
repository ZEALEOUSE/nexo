"""Nexo yapılandırma: yollar, varsayılan ayarlar, oturum belirteci."""
import json
import os
import pathlib
import re
import secrets
import threading

DEV = os.environ.get("NEXO_DEV") == "1"  # DEV=1: güç/sıfırlama işlemleri gerçekten yapılmaz

HOME = pathlib.Path(os.environ.get("NEXO_USER_HOME", os.path.expanduser("~"))).resolve()
DATA = pathlib.Path(os.environ.get("NEXO_DATA", HOME / ".local/share/nexo"))
CONF = pathlib.Path(os.environ.get("NEXO_CONF", HOME / ".config/nexo"))
RUNTIME = pathlib.Path(
    os.environ.get(
        "NEXO_RUNTIME",
        os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), f"nexo-{os.getuid()}"),
    )
)
PORT = int(os.environ.get("NEXO_PORT", "7777"))
SHELL_DIR = pathlib.Path(__file__).resolve().parent.parent / "shell"
RESET_SCRIPT = os.environ.get("NEXO_RESET_SCRIPT", "/usr/local/lib/nexo/nexo-reset.sh")

WALLPAPERS = ("aurora", "midnight", "graphite", "nexus", "grid", "hex", "portal", "pixel", "custom")

DEFAULT_SETTINGS = {
    "appearance": {"accent": "#38bdf8", "theme": "dark", "wallpaper": "nexus", "wallpaper_image": "", "animate": True},
    "nova": {
        "name": "Nova",
        "wake_word": "stt",  # "stt" = Hey Nova (konuşma tanıma ile); veya openWakeWord model adı
        "retention_days": 10,
        "voice_reply": True,
        "model": "claude-sonnet-5-5",
        "language": "tr",
    },
    "system": {"hostname_label": "Nexo"},
    "user": {"name": "", "setup_done": False},
}

_lock = threading.Lock()


def _private_dir(p: pathlib.Path) -> None:
    p.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p, 0o700)
    except OSError:
        pass


def ensure_dirs() -> None:
    for d in (DATA, CONF, RUNTIME):
        _private_dir(d)


def _merge(base: dict, extra: dict) -> dict:
    out = json.loads(json.dumps(base))
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        elif k in out:
            out[k] = v
    return out


def load_settings() -> dict:
    p = CONF / "settings.json"
    with _lock:
        try:
            return _merge(DEFAULT_SETTINGS, json.loads(p.read_text()))
        except (OSError, ValueError):
            return json.loads(json.dumps(DEFAULT_SETTINGS))


def save_settings(patch: dict) -> dict:
    cur = load_settings()
    new = _merge(cur, patch)
    ret = int(new["nova"]["retention_days"])
    new["nova"]["retention_days"] = max(1, min(ret, 90))
    ap = new["appearance"]
    if ap["wallpaper"] not in WALLPAPERS:
        ap["wallpaper"] = "nexus"
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(ap["accent"])):
        ap["accent"] = "#38bdf8"
    ap["wallpaper_image"] = str(ap["wallpaper_image"])[:500]
    ap["animate"] = bool(ap["animate"])
    new["user"]["name"] = str(new["user"]["name"]).strip()[:40]
    new["user"]["setup_done"] = bool(new["user"]["setup_done"])
    ensure_dirs()
    with _lock:
        tmp = CONF / "settings.json.tmp"
        tmp.write_text(json.dumps(new, indent=2, ensure_ascii=False))
        os.chmod(tmp, 0o600)
        os.replace(tmp, CONF / "settings.json")
    return new


def api_key() -> str | None:
    """Claude API anahtarı: ortam değişkeni veya ~/.config/nexo/nova.key (0600)."""
    k = os.environ.get("ANTHROPIC_API_KEY")
    if k:
        return k.strip()
    try:
        return (CONF / "nova.key").read_text().strip() or None
    except OSError:
        return None


def set_api_key(key: str) -> None:
    ensure_dirs()
    p = CONF / "nova.key"
    p.write_text(key.strip())
    os.chmod(p, 0o600)


def new_token() -> str:
    ensure_dirs()
    tok = secrets.token_urlsafe(32)
    p = RUNTIME / "token"
    p.write_text(tok)
    os.chmod(p, 0o600)
    return tok
