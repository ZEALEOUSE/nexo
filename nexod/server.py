"""nexod: Nexo'nun yerel sunucusu. Yalnızca 127.0.0.1'e bağlanır.

Güvenlik katmanları:
  - Host başlığı doğrulaması (DNS rebinding'e karşı)
  - Oturum çerezi (HttpOnly, SameSite=Strict) veya Bearer belirteci (ses süreci için)
  - Durum değiştiren isteklerde X-Nexo başlığı + Origin kontrolü (CSRF'e karşı)
  - Dosya yolları ev klasörüne hapsedilir; çalıştırılabilir uygulamalar listeyle sınırlıdır
"""
import hmac
import json
import mimetypes
import queue
import threading
import time
import urllib.parse
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import bus, config, fsapi, lock, notify, sysapi, timers
from .nova import brain, memory

MAX_BODY = 2_000_000


class State:
    token = ""


def _api_get(path: str, q: dict):
    if path == "/api/state":
        return sysapi.info()
    if path == "/api/settings":
        return {**config.load_settings(), "has_key": bool(config.api_key()), "has_pin": lock.has_pin()}
    if path == "/api/fs/list":
        return fsapi.list_dir(q.get("path"), q.get("hidden") == "1")
    if path == "/api/fs/read":
        return fsapi.read_text(q["path"])
    if path == "/api/fs/search":
        return {"results": fsapi.search(q.get("q", ""))}
    if path == "/api/fs/images":
        return {"images": fsapi.images()}
    if path == "/api/apps":
        return {"apps": sysapi.apps()}
    if path == "/api/wifi":
        return {"networks": sysapi.wifi_list()}
    if path == "/api/notifications":
        return {"items": notify.history()}
    if path == "/api/timers":
        return {"timers": timers.active()}
    if path == "/api/nova/history":
        return {"messages": memory.recent(60), "retention_days": memory.retention_days()}
    raise LookupError(path)


def _api_post(path: str, b: dict):
    if path == "/api/settings":
        return config.save_settings(b.get("patch", {}))
    if path == "/api/settings/key":
        config.set_api_key(str(b["key"]))
        return {"has_key": True}
    if path == "/api/settings/volume":
        return {"ok": sysapi.set_volume(b["percent"])}
    if path == "/api/settings/brightness":
        return {"ok": sysapi.set_brightness(b["percent"])}
    if path == "/api/wifi/connect":
        ok, msg = sysapi.wifi_connect(str(b["ssid"]), b.get("password"))
        return {"ok": ok, "message": msg}
    if path == "/api/fs/write":
        return fsapi.write_text(b["path"], b.get("text", ""))
    if path == "/api/fs/mkdir":
        return fsapi.mkdir(b["path"])
    if path == "/api/fs/rename":
        return fsapi.rename(b["src"], b["dst"])
    if path == "/api/fs/trash":
        return fsapi.trash(b["path"])
    if path == "/api/launch":
        ok, msg = sysapi.launch_app(str(b["id"]))
        return {"ok": ok, "message": msg}
    if path == "/api/exec":
        return sysapi.exec_cmd(str(b["cmd"]), b.get("cwd"))
    if path == "/api/power":
        if b.get("confirm") is not True:
            raise PermissionError("Onay gerekli")
        action = str(b.get("action"))
        if action not in ("shutdown", "reboot", "suspend", "logout"):
            raise ValueError("Geçersiz işlem")
        bus.publish("power", action=action)

        def later():
            time.sleep(1.5)  # arayüz veda ekranını gösterebilsin
            sysapi.power(action)

        threading.Thread(target=later, daemon=True).start()
        return {"ok": True, "action": action, "dev": config.DEV}
    if path == "/api/reset":
        scope = str(b.get("scope"))
        need = "NEXO" if scope == "factory" else True
        if b.get("confirm") != need:
            raise PermissionError("Onay gerekli")
        ok, msg = sysapi.reset(scope)
        return {"ok": ok, "message": msg}
    if path == "/api/notify":
        return notify.push(str(b.get("title", "Nexo")), str(b.get("body", "")), str(b.get("level", "info")))
    if path == "/api/notifications/clear":
        notify.clear()
        return {"ok": True}
    if path == "/api/timers":
        return timers.add(float(b["seconds"]), str(b.get("label", "")))
    if path == "/api/timers/cancel":
        return {"ok": timers.cancel(int(b["id"]))}
    if path == "/api/setup/complete":
        if config.load_settings()["user"]["setup_done"]:
            raise PermissionError("Kurulum zaten tamamlanmış")
        patch = {"user": {"name": str(b.get("name", "")), "setup_done": True}}
        if b.get("accent"):
            patch["appearance"] = {"accent": str(b["accent"])}
        if b.get("api_key"):
            config.set_api_key(str(b["api_key"]))
        if b.get("pin") and not lock.has_pin():
            lock.set_pin(str(b["pin"]))
        config.save_settings(patch)
        return {"ok": True}
    if path == "/api/lock/verify":
        ok, wait = lock.verify(str(b.get("pin", "")))
        return {"ok": ok, "wait": wait}
    if path == "/api/lock/set":
        if lock.has_pin() and not lock.verify(str(b.get("current", "")))[0]:
            raise PermissionError("Mevcut PIN yanlış")
        lock.set_pin(str(b.get("pin", "")))
        return {"ok": True}
    if path == "/api/lock/clear":
        if not lock.verify(str(b.get("current", "")))[0]:
            raise PermissionError("Mevcut PIN yanlış")
        lock.clear_pin()
        return {"ok": True}
    if path == "/api/nova/ask":
        return {"reply": brain.ask(str(b.get("text", "")))}
    if path == "/api/nova/wake":
        bus.publish("nova_state", state="listening")
        return {"ok": True}
    if path == "/api/nova/idle":
        bus.publish("nova_state", state="idle")
        return {"ok": True}
    if path == "/api/nova/forget":
        memory.wipe()
        return {"ok": True}
    raise LookupError(path)


class Handler(BaseHTTPRequestHandler):
    server_version = "nexod"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # ---- yardımcılar ----
    def _hosts(self):
        return {f"127.0.0.1:{config.PORT}", f"localhost:{config.PORT}"}

    def _auth(self) -> bool:
        a = self.headers.get("Authorization", "")
        if a.startswith("Bearer ") and hmac.compare_digest(a[7:], State.token):
            return True
        c = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        m = c.get("nexo_session")
        return bool(m and hmac.compare_digest(m.value, State.token))

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _guard(self, mutating: bool) -> bool:
        if self.headers.get("Host", "") not in self._hosts():
            self._json(403, {"error": "host"})
            return False
        if not self._auth():
            self._json(401, {"error": "Oturum yok"})
            return False
        if mutating:
            origin = self.headers.get("Origin")
            if self.headers.get("X-Nexo") != "1" or (origin and urllib.parse.urlparse(origin).netloc not in self._hosts()):
                self._json(403, {"error": "csrf"})
                return False
        return True

    # ---- GET ----
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if self.headers.get("Host", "") not in self._hosts():
            return self._json(403, {"error": "host"})
        if u.path == "/" and "k" in q:  # başlatıcı belirteçle gelir, çerez verip yönlendiririz
            if hmac.compare_digest(q["k"], State.token):
                return self._send(
                    302, b"", "text/plain",
                    {"Location": "/", "Set-Cookie": f"nexo_session={State.token}; HttpOnly; SameSite=Strict; Path=/"},
                )
            return self._json(403, {"error": "geçersiz anahtar"})
        if u.path.startswith("/api/"):
            if not self._guard(False):
                return
            if u.path == "/api/state":  # arayüz çalıştı: oturum betiği bunu bekliyor
                try:
                    (config.RUNTIME / "ui-ok").touch()
                except OSError:
                    pass
            if u.path == "/api/events":
                return self._sse()
            if u.path == "/api/fs/raw":  # duvar kâğıdı görselleri
                try:
                    data, ctype = fsapi.read_image(q["path"])
                    return self._send(200, data, ctype)
                except Exception as e:
                    return self._err(e)
            try:
                return self._json(200, _api_get(u.path, q))
            except Exception as e:
                return self._err(e)
        if not self._auth():
            return self._send(403, "Nexo oturumu gerekli. Nexo başlatıcısı ile aç.".encode(), "text/plain; charset=utf-8")
        name = "index.html" if u.path == "/" else u.path.lstrip("/")
        f = (config.SHELL_DIR / name).resolve()
        if config.SHELL_DIR.resolve() not in f.parents or not f.is_file():
            return self._json(404, {"error": "yok"})
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        self._send(200, f.read_bytes(), ctype)

    # ---- POST ----
    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        if n < 0 or n > MAX_BODY:  # gövde okunmadan bağlantı kapatılır
            self.close_connection = True
            return self._json(413, {"error": "geçersiz veya çok büyük gövde"})
        raw = self.rfile.read(n) if n else b""  # reddedilen isteklerde de gövdeyi tüket
        if not self._guard(True):
            return
        try:
            b = json.loads(raw or b"{}")
            if not isinstance(b, dict):
                raise ValueError("JSON nesnesi bekleniyordu")
            self._json(200, _api_post(u.path, b))
        except Exception as e:
            self._err(e)

    def _err(self, e: Exception):
        code = 500
        if isinstance(e, PermissionError):
            code = 403
        elif isinstance(e, (LookupError, FileNotFoundError)):
            code = 404
        elif isinstance(e, (ValueError, KeyError, FileExistsError, NotADirectoryError, IsADirectoryError, TypeError)):
            code = 400
        msg = f"eksik alan: {e}" if isinstance(e, KeyError) else str(e)
        self._json(code, {"error": msg})

    def _sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        q = bus.subscribe()
        try:
            self.wfile.write(b": hazir\n\n")
            self.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=15)
                    self.wfile.write(b"data: " + json.dumps(ev, ensure_ascii=False).encode() + b"\n\n")
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            bus.unsubscribe(q)
            self.close_connection = True


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError)):
            return  # tarayıcı bağlantıyı kapattı, zararsız
        super().handle_error(request, client_address)


def serve() -> None:
    config.ensure_dirs()
    State.token = config.new_token()
    memory.start_purger()
    timers.restore()
    srv = Server(("127.0.0.1", config.PORT), Handler)
    print(f"nexod hazır: http://127.0.0.1:{config.PORT}/?k={State.token}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
