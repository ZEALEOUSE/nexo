# Nexo: tty1'de giris yapilinca masaustunu baslat. Diger konsollar (Sag Ctrl+F2 ...) normal kalir.
if [ "$(tty 2>/dev/null)" = "/dev/tty1" ] && [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${NEXO_STARTED:-}" ] && [ -x /usr/local/bin/nexo-session ]; then
  export NEXO_STARTED=1
  /usr/local/bin/nexo-session
  if [ "$?" -eq 3 ]; then
    echo
    echo "Nexo masaustu acilamadi. Durumu gormek icin sunu yaz:  nexo-doctor"
    echo "Tekrar denemek icin:  nexo-session     Guvenli grafikle acmak icin yeniden baslatip 2. menu satirini sec."
  else
    exit 0
  fi
fi
