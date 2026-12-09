# Nexo: tty1'de giriş yapılınca masaüstünü başlat. Diğer konsollar (Sağ Ctrl+F2 ...) normal kalır.
if [ "$(tty 2>/dev/null)" = "/dev/tty1" ] && [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${NEXO_STARTED:-}" ] && [ -x /usr/local/bin/nexo-session ]; then
  export NEXO_STARTED=1
  /usr/local/bin/nexo-session
  if [ "$?" -eq 3 ]; then
    echo
    echo "Nexo masaüstü açılamadı. Durumu görmek için şunu yaz:  nexo-doctor"
    echo "Tekrar denemek için:  nexo-session     Güvenli grafikle açmak için yeniden başlatıp 2. menü satırını seç."
  else
    exit 0
  fi
fi
