"""nexod testleri. Çalıştır:  cd nexo && python3 -m unittest discover -s tests -v"""
import http.client
import json
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TMP = pathlib.Path(tempfile.mkdtemp(prefix="nexo-test-"))
HOME = TMP / "home"
(HOME / "Belgeler").mkdir(parents=True)
(HOME / "Belgeler" / "not.txt").write_text("merhaba")
os.environ.update(
    NEXO_DEV="1", NEXO_USER_HOME=str(HOME), NEXO_RUNTIME=str(TMP / "run"), NEXO_PORT="7799",
    NEXO_DATA=str(HOME / ".local/share/nexo"), NEXO_CONF=str(HOME / ".config/nexo"),
)
os.environ.pop("ANTHROPIC_API_KEY", None)

from nexod import config, lock, notify, server, sysapi, timers  # noqa: E402
from nexod.nova.wake import split_wake  # noqa: E402
from nexod.nova import brain  # noqa: E402
from nexod.nova import memory  # noqa: E402


def req(method, path, body=None, auth=True, headers=None, host=None):
    c = http.client.HTTPConnection("127.0.0.1", 7799, timeout=10)
    h = {"Host": host or "127.0.0.1:7799"}
    if auth:
        h["Authorization"] = "Bearer " + server.State.token
    if method == "POST":
        h["X-Nexo"] = "1"
    h.update(headers or {})
    c.request(method, path, json.dumps(body) if body is not None else None, h)
    r = c.getresponse()
    raw = r.read()
    try:
        return r.status, json.loads(raw)
    except ValueError:
        return r.status, raw


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config.ensure_dirs()
        server.State.token = config.new_token()
        cls.srv = server.Server(("127.0.0.1", 7799), server.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(TMP, ignore_errors=True)

    # ---- kimlik doğrulama ----
    def test_auth_required(self):
        self.assertEqual(req("GET", "/api/state", auth=False)[0], 401)
        self.assertEqual(req("GET", "/", auth=False)[0], 403)

    def test_bad_host_rejected(self):
        self.assertEqual(req("GET", "/api/state", host="evil.com")[0], 403)

    def test_csrf_header_and_origin(self):
        c = http.client.HTTPConnection("127.0.0.1", 7799)
        c.request("POST", "/api/nova/forget", "{}", {"Host": "127.0.0.1:7799", "Authorization": "Bearer " + server.State.token})
        self.assertEqual(c.getresponse().status, 403)  # X-Nexo yok
        s, _ = req("POST", "/api/nova/forget", {}, headers={"Origin": "http://evil.com"})
        self.assertEqual(s, 403)

    def test_token_link_sets_cookie(self):
        c = http.client.HTTPConnection("127.0.0.1", 7799)
        c.request("GET", "/?k=" + server.State.token, headers={"Host": "127.0.0.1:7799"})
        r = c.getresponse()
        self.assertEqual(r.status, 302)
        self.assertIn("HttpOnly", r.getheader("Set-Cookie"))
        self.assertIn("SameSite=Strict", r.getheader("Set-Cookie"))

    # ---- dosyalar ----
    def test_list_and_read(self):
        s, j = req("GET", "/api/fs/list?path=Belgeler")
        self.assertEqual(s, 200)
        self.assertEqual(j["items"][0]["name"], "not.txt")
        s, j = req("GET", "/api/fs/read?path=" + str(HOME / "Belgeler/not.txt"))
        self.assertEqual(j["text"], "merhaba")

    def test_path_escape_blocked(self):
        for p in ("/etc", "../../etc", str(HOME / ".." / "..")):
            self.assertEqual(req("GET", "/api/fs/list?path=" + p)[0], 403, p)

    def test_symlink_escape_blocked(self):
        link = HOME / "kacis"
        link.symlink_to("/etc")
        self.assertEqual(req("GET", "/api/fs/list?path=" + str(link))[0], 403)
        link.unlink()

    def test_write_trash_home_protected(self):
        f = str(HOME / "yeni.txt")
        self.assertEqual(req("POST", "/api/fs/write", {"path": f, "text": "x"})[0], 200)
        self.assertEqual(req("POST", "/api/fs/trash", {"path": f})[0], 200)
        self.assertFalse(os.path.exists(f))
        self.assertEqual(req("POST", "/api/fs/trash", {"path": str(HOME)})[0], 403)

    # ---- güç ve sıfırlama ----
    def test_power_needs_confirm(self):
        self.assertEqual(req("POST", "/api/power", {"action": "shutdown"})[0], 403)
        self.assertEqual(req("POST", "/api/power", {"action": "rm -rf", "confirm": True})[0], 400)
        s, j = req("POST", "/api/power", {"action": "reboot", "confirm": True})
        self.assertEqual((s, j["dev"]), (200, True))

    def test_factory_reset_needs_typed_word(self):
        self.assertEqual(req("POST", "/api/reset", {"scope": "factory", "confirm": True})[0], 403)
        self.assertEqual(req("POST", "/api/reset", {"scope": "factory", "confirm": "nexo"})[0], 403)
        self.assertEqual(req("POST", "/api/reset", {"scope": "factory", "confirm": "NEXO"})[0], 200)

    # ---- Nova hafızası ----
    def test_memory_ttl_purge(self):
        memory.wipe()
        memory.add("user", "eski")
        con = memory._db()
        con.execute("UPDATE messages SET expires=?, ts=?", (int(time.time()) - 5, int(time.time()) - 11 * 86400))
        con.commit(); con.close()
        memory.add("user", "yeni")
        self.assertEqual([m["content"] for m in memory.recent()], ["yeni"])

    def test_memory_expiry_is_10_days_by_default(self):
        memory.wipe()
        memory.add("user", "x")
        con = memory._db()
        ts, exp = con.execute("SELECT ts, expires FROM messages").fetchone()
        con.close()
        self.assertEqual(exp - ts, 10 * 86400)

    def test_memory_file_private(self):
        memory.add("user", "x")
        mode = os.stat(config.DATA / "memory.db").st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_retention_shortened_drops_old(self):
        memory.wipe()
        memory.add("user", "x")
        con = memory._db()
        con.execute("UPDATE messages SET ts=?", (int(time.time()) - 3 * 86400,))
        con.commit(); con.close()
        config.save_settings({"nova": {"retention_days": 2}})
        self.assertEqual(memory.recent(), [])
        config.save_settings({"nova": {"retention_days": 10}})

    # ---- Nova beyni (çevrimdışı kip) ----
    def test_nova_offline_clock_and_power_confirmation(self):
        s, j = req("POST", "/api/nova/ask", {"text": "saat kaç"})
        self.assertTrue(j["reply"].startswith("Saat "))
        s, j = req("POST", "/api/nova/ask", {"text": "bilgisayarı kapat"})
        self.assertIn("onay", j["reply"].lower())  # hemen kapatmaz, onay ister

    # ---- ilk kurulum ve kilit ----
    def test_setup_and_lock_flow(self):
        lock.clear_pin(); lock._fail.update(n=0, until=0.0)
        s, j = req("GET", "/api/settings")
        self.assertEqual((j["user"]["setup_done"], j["has_pin"]), (False, False))
        s, _ = req("POST", "/api/setup/complete", {"name": "Ada" + "x" * 60, "accent": "#a78bfa", "pin": "1234"})
        self.assertEqual(s, 200)
        self.assertEqual(req("POST", "/api/setup/complete", {"name": "Hacker", "pin": "9999"})[0], 403)  # bir kez
        s, j = req("GET", "/api/settings")
        self.assertEqual(len(j["user"]["name"]), 40)
        self.assertTrue(j["user"]["setup_done"] and j["has_pin"])
        self.assertEqual(j["appearance"]["accent"], "#a78bfa")
        self.assertIn("Ada", brain._system())  # Nova adını bilir
        self.assertEqual(os.stat(config.CONF / "lock.json").st_mode & 0o777, 0o600)
        self.assertNotIn("1234", (config.CONF / "lock.json").read_text())  # düz metin PIN yok
        self.assertFalse(req("POST", "/api/lock/verify", {"pin": "0000"})[1]["ok"])
        self.assertTrue(req("POST", "/api/lock/verify", {"pin": "1234"})[1]["ok"])
        # PIN değiştirme mevcut PIN ister, biçim doğrulanır
        self.assertEqual(req("POST", "/api/lock/set", {"pin": "5555", "current": "0000"})[0], 403)
        self.assertEqual(req("POST", "/api/lock/set", {"pin": "ab", "current": "1234"})[0], 400)
        self.assertEqual(req("POST", "/api/lock/set", {"pin": "5555", "current": "1234"})[0], 200)
        # deneme sınırı: 5 yanlış → bekleme; bekleme sırasında doğru PIN de reddedilir
        for _ in range(5):
            r = req("POST", "/api/lock/verify", {"pin": "0000"})[1]
        self.assertGreater(r["wait"], 0)
        self.assertFalse(req("POST", "/api/lock/verify", {"pin": "5555"})[1]["ok"])
        lock._fail.update(n=0, until=0.0)
        self.assertEqual(req("POST", "/api/lock/clear", {"current": "0000"})[0], 403)
        self.assertEqual(req("POST", "/api/lock/clear", {"current": "5555"})[0], 200)
        self.assertFalse(req("GET", "/api/settings")[1]["has_pin"])

    # ---- uygulama listesi ----
    def test_tryexec_hides_missing_programs(self):
        d = HOME / ".local/share/applications"
        d.mkdir(parents=True, exist_ok=True)
        (d / "var.desktop").write_text("[Desktop Entry]\nType=Application\nName=Var\nExec=sh\nTryExec=sh\n")
        (d / "yok.desktop").write_text("[Desktop Entry]\nType=Application\nName=Yok\nExec=yok-program\nTryExec=yok-program-xyz\n")
        names = [a["name"] for a in sysapi.apps()]
        self.assertIn("Var", names)
        self.assertNotIn("Yok", names)
        self.assertIn("live", req("GET", "/api/state")[1])

    # ---- duvar kâğıdı ----
    def test_wallpaper_validation(self):
        req("POST", "/api/settings", {"patch": {"appearance": {"wallpaper": "../../etc/passwd", "accent": "red"}}})
        ap = req("GET", "/api/settings")[1]["appearance"]
        self.assertEqual((ap["wallpaper"], ap["accent"][0]), ("nexus", "#"))
        req("POST", "/api/settings", {"patch": {"appearance": {"wallpaper": "grid", "animate": False}}})
        ap = req("GET", "/api/settings")[1]["appearance"]
        self.assertEqual((ap["wallpaper"], ap["animate"]), ("grid", False))
        req("POST", "/api/settings", {"patch": {"appearance": {"wallpaper": "nexus", "animate": True}}})

    def test_raw_image_endpoint_is_restricted(self):
        png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6300010000050001")
        (HOME / "Belgeler" / "duvar.png").write_bytes(png)
        (HOME / "Belgeler" / "kod.svg").write_text("<svg onload=alert(1)/>")
        s, body = req("GET", "/api/fs/raw?path=" + str(HOME / "Belgeler/duvar.png"))
        self.assertEqual((s, body[:4]), (200, b"\x89PNG"))
        self.assertEqual(req("GET", "/api/fs/raw?path=" + str(HOME / "Belgeler/kod.svg"))[0], 400)   # svg yok
        self.assertEqual(req("GET", "/api/fs/raw?path=" + str(HOME / "Belgeler/not.txt"))[0], 400)   # görsel değil
        self.assertEqual(req("GET", "/api/fs/raw?path=/etc/hostname")[0], 403)                        # ev dışı
        self.assertEqual(req("GET", "/api/fs/raw", auth=False)[0], 401)
        imgs = req("GET", "/api/fs/images")[1]["images"]
        self.assertEqual([i["name"] for i in imgs], ["duvar.png"])

    # ---- Hey Nova eşleştirici ----
    def test_wake_matches_and_extracts_command(self):
        cases = {"Hey Nova, saat kaç?": "saat kaç", "hey nova": "", "Hey, Növa!": "", "hey no va ses 40 yap": "ses 40 yap",
                 "Nova'ya sor: hava nasıl": "sor: hava nasıl", "NOVA": ""}
        for text, rest in cases.items():
            self.assertEqual(split_wake(text), (True, rest), text)

    def test_wake_ignores_similar_words(self):
        for text in ("inovasyon konuşuyoruz", "yeni bir şey", "nöbet değişimi", "hey siri", "novel okuyorum", "not al lütfen", ""):
            self.assertEqual(split_wake(text)[0], False, text)

    # ---- bildirim ve zamanlayıcı ----
    def test_notify_api(self):
        notify.clear()
        s, j = req("POST", "/api/notify", {"title": "Merhaba", "body": "dünya", "level": "bogus"})
        self.assertEqual((s, j["level"]), (200, "info"))
        self.assertEqual(req("GET", "/api/notifications")[1]["items"][0]["title"], "Merhaba")
        req("POST", "/api/notifications/clear", {})
        self.assertEqual(req("GET", "/api/notifications")[1]["items"], [])

    def test_timer_fires_notification_and_validates(self):
        notify.clear()
        self.assertEqual(req("POST", "/api/timers", {"seconds": 0})[0], 400)
        self.assertEqual(req("POST", "/api/timers", {"seconds": 999999})[0], 400)
        s, t = req("POST", "/api/timers", {"seconds": 1, "label": "çay"})
        self.assertEqual(s, 200)
        self.assertEqual(req("GET", "/api/timers")[1]["timers"][0]["label"], "çay")
        time.sleep(1.6)
        self.assertEqual(req("GET", "/api/timers")[1]["timers"], [])
        item = req("GET", "/api/notifications")[1]["items"][0]
        self.assertEqual((item["level"], item["body"]), ("alarm", "çay"))

    def test_timer_cancel_and_persistence(self):
        t = timers.add(3600, "uzun")
        self.assertTrue((config.DATA / "timers.json").exists())
        self.assertEqual(os.stat(config.DATA / "timers.json").st_mode & 0o777, 0o600)
        # yeniden başlatma benzetimi: bellekteki zamanlayıcıları bırak, diskten yükle
        with timers._lock:
            for x in timers._timers.values():
                x["t"].cancel()
            timers._timers.clear()
        timers.restore()
        self.assertEqual([x["label"] for x in timers.active()], ["uzun"])
        self.assertTrue(timers.cancel(t["id"]))
        self.assertFalse(timers.cancel(t["id"]))

    def test_nova_offline_sets_timer(self):
        s, j = req("POST", "/api/nova/ask", {"text": "10 dakika sonra su içmemi hatırlat"})
        self.assertIn("10 dakika", j["reply"])
        a = [x for x in timers.active() if x["label"] == "su içmemi"]
        self.assertEqual(len(a), 1)
        timers.cancel(a[0]["id"])

    def test_static_shell_served_with_cookie(self):
        c = http.client.HTTPConnection("127.0.0.1", 7799)
        c.request("GET", "/nexo.js", headers={"Host": "127.0.0.1:7799", "Cookie": "nexo_session=" + server.State.token})
        self.assertEqual(c.getresponse().status, 200)
        c = http.client.HTTPConnection("127.0.0.1", 7799)
        c.request("GET", "/../nexod/config.py", headers={"Host": "127.0.0.1:7799", "Cookie": "nexo_session=" + server.State.token})
        self.assertEqual(c.getresponse().status, 404)


if __name__ == "__main__":
    unittest.main()
