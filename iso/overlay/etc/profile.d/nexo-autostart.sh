# Nexo: tty1'de giriş yapılınca masaüstünü başlat. Diğer konsollar (Ctrl+Alt+F2...) normal kalır.
if [ "$(tty 2>/dev/null)" = "/dev/tty1" ] && [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${NEXO_STARTED:-}" ] && [ -x /usr/local/bin/nexo-session ]; then
  export NEXO_STARTED=1
  _nexo_t0=$(date +%s)
  /usr/local/bin/nexo-session
  # 10 saniyeden önce kapandıysa sonsuz yeniden başlatma döngüsüne girme; komut satırına dön
  if [ $(( $(date +%s) - _nexo_t0 )) -ge 10 ]; then exit 0; fi
  echo "Nexo 10 saniyeden önce kapandı. Günlükler: ~/.cache/nexo/ (nexod.log, browser.log)"
  echo "Tekrar denemek için: nexo-session"
fi
