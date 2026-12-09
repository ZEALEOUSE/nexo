"""Sistem katmanı: bilgi, ses, parlaklık, Wi-Fi, uygulama listesi, güç, sıfırlama.

Nexo çekirdeği yazmaz; Linux'un araçlarını (systemctl, nmcli, wpctl, brightnessctl)
güvenli bir şekilde çağırır. Her komut liste olarak verilir, kabuk (shell) kullanılmaz.
"""
import configparser
import glob
import os
import platform
import re
import shlex
import shutil
import subprocess
import time

from . import config, fsapi
from .nova import memory


def run(cmd: list[str], timeout: int = 8) -> tuple[bool, str]:
    if not shutil.which(cmd[0]):
        return False, f"{cmd[0]} bulunamadı"
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, (r.stdout or r.stderr).strip()
    except (subprocess.TimeoutExpired, OSError) as e:
        return False, str(e)


# ---------- bilgi ----------
def _meminfo() -> dict:
    d = {}
    try:
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            d[k] = int(v.split()[0]) * 1024
    except OSError:
        pass
    return d


def battery() -> dict | None:
    for p in glob.glob("/sys/class/power_supply/BAT*"):
        try:
            cap = int(open(p + "/capacity").read())
            st = open(p + "/status").read().strip()
            return {"percent": cap, "status": st}
        except OSError:
            continue
    return None


def get_volume() -> int | None:
    ok, out = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    m = re.search(r"([\d.]+)", out) if ok else None
    return round(float(m.group(1)) * 100) if m else None


def set_volume(pct: int) -> bool:
    pct = max(0, min(int(pct), 100))
    return run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{pct}%"])[0]


def get_brightness() -> int | None:
    ok, out = run(["brightnessctl", "-m"])
    m = re.search(r"(\d+)%", out) if ok else None
    return int(m.group(1)) if m else None


def set_brightness(pct: int) -> bool:
    pct = max(5, min(int(pct), 100))
    return run(["brightnessctl", "set", f"{pct}%"])[0]


def info() -> dict:
    mem = _meminfo()
    du = shutil.disk_usage(config.HOME)
    try:
        up = float(open("/proc/uptime").read().split()[0])
    except OSError:
        up = 0
    return {
        "os": "Nexo",
        "host": platform.node(),
        "kernel": platform.release(),
        "uptime_s": int(up),
        "mem_total": mem.get("MemTotal"),
        "mem_avail": mem.get("MemAvailable"),
        "disk_total": du.total,
        "disk_free": du.free,
        "load": os.getloadavg()[0] if hasattr(os, "getloadavg") else None,
        "battery": battery(),
        "volume": get_volume(),
        "brightness": get_brightness(),
        "time": int(time.time()),
        "dev": config.DEV,
        "live": os.path.exists("/run/live/medium"),  # ISO'dan canlı açılış (henüz kurulmamış)
    }


# ---------- Wi-Fi ----------
def wifi_list() -> list[dict]:
    ok, out = run(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list"], 15)
    res = []
    if ok:
        for line in out.splitlines():
            parts = re.split(r"(?<!\\):", line)
            if len(parts) >= 4 and parts[1]:
                res.append(
                    {
                        "active": parts[0] == "*",
                        "ssid": parts[1].replace("\\:", ":"),
                        "signal": int(parts[2] or 0),
                        "security": parts[3],
                    }
                )
    return res


def wifi_connect(ssid: str, password: str | None) -> tuple[bool, str]:
    cmd = ["nmcli", "dev", "wifi", "connect", ssid]
    if password:
        cmd += ["password", password]
    return run(cmd, 30)


# ---------- uygulamalar ----------
_FIELD = re.compile(r"%[a-zA-Z]")


def apps() -> list[dict]:
    seen = {}
    for d in ("/usr/share/applications", "/usr/local/share/applications", str(config.HOME / ".local/share/applications")):
        for f in glob.glob(d + "/*.desktop"):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(f, encoding="utf-8")
                e = cp["Desktop Entry"]
            except Exception:
                continue
            if e.get("NoDisplay", "false").lower() == "true" or e.get("Hidden", "false").lower() == "true":
                continue
            if e.get("Type") != "Application" or not e.get("Exec"):
                continue
            if e.get("TryExec") and not shutil.which(e["TryExec"]):
                continue  # program kurulu değil (örn. kurucu, kurulumdan sonra silinir)
            aid = os.path.basename(f)
            seen[aid] = {"id": aid, "name": e.get("Name", aid), "exec": e["Exec"], "terminal": e.get("Terminal", "false").lower() == "true"}
    return sorted(seen.values(), key=lambda a: a["name"].lower())


def launch_app(app_id: str) -> tuple[bool, str]:
    """Yalnızca listedeki uygulamalar açılır; keyfi komut çalıştırılmaz."""
    for a in apps():
        if a["id"] == app_id or a["name"].lower() == app_id.lower():
            argv = shlex.split(_FIELD.sub("", a["exec"]))
            if config.DEV:
                return True, f"[dev] açılacaktı: {argv}"
            try:
                subprocess.Popen(argv, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True, a["name"]
            except OSError as e:
                return False, str(e)
    return False, "Uygulama bulunamadı"


def find_app(query: str) -> dict | None:
    q = query.lower().strip()
    best = None
    for a in apps():
        n = a["name"].lower()
        if n == q:
            return a
        if q in n and best is None:
            best = a
    return best


# ---------- terminal ----------
def exec_cmd(cmd: str, cwd: str | None) -> dict:
    d = fsapi.resolve(cwd)
    try:
        r = subprocess.run(["bash", "-c", cmd], cwd=d, capture_output=True, text=True, timeout=20)
        out = (r.stdout + r.stderr)[-20000:]
        return {"code": r.returncode, "out": out}
    except subprocess.TimeoutExpired:
        return {"code": -1, "out": "Zaman aşımı (20 sn)"}


# ---------- güç ----------
POWER = {
    "shutdown": ["systemctl", "poweroff"],
    "reboot": ["systemctl", "reboot"],
    "suspend": ["systemctl", "suspend"],
}


def power(action: str) -> tuple[bool, str]:
    if action == "logout":
        cmd = ["loginctl", "terminate-session", os.environ.get("XDG_SESSION_ID", "self")]
    elif action in POWER:
        cmd = POWER[action]
    else:
        return False, "Geçersiz işlem"
    if config.DEV:
        return True, f"[dev] çalıştırılacaktı: {' '.join(cmd)}"
    return run(cmd, 10)


# ---------- sıfırlama ----------
def reset(scope: str) -> tuple[bool, str]:
    """nova-memory: yalnızca Nova hafızası. settings: ayarlar. factory: Nexo kullanıcı verisi.
    Hiçbir kapsam Windows'a veya başka bölümlere dokunmaz."""
    if scope == "nova-memory":
        memory.wipe()
        return True, "Nova hafızası silindi"
    if scope == "settings":
        try:
            (config.CONF / "settings.json").unlink()
        except FileNotFoundError:
            pass
        return True, "Ayarlar varsayılana döndü"
    if scope == "factory":
        if config.DEV:
            return True, "[dev] fabrika sıfırlaması çalıştırılacaktı"
        if not os.path.exists(config.RESET_SCRIPT):
            return False, "Sıfırlama betiği kurulu değil"
        ok, out = run([config.RESET_SCRIPT], 120)
        return ok, out or "Nexo verileri sıfırlandı"
    return False, "Geçersiz kapsam"
