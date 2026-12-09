#!/usr/bin/env bash
# Nexo kurulumu — Ubuntu 24.04 / Debian 12+ üzerinde, root olarak çalıştırılır.
#   sudo ./system/install.sh [--voice]
# Mevcut masaüstünü SİLMEZ: giriş ekranına "Nexo" oturumu eklenir. Sorun olursa
# giriş ekranında eski oturumu seçip normal Ubuntu'ya dönebilirsin.
set -euo pipefail

VOICE=0
[[ "${1:-}" == "--voice" ]] && VOICE=1
[[ $EUID -eq 0 ]] || { echo "root olarak çalıştır: sudo $0"; exit 1; }
command -v apt-get >/dev/null || { echo "Bu betik apt tabanlı sistemler içindir (Ubuntu/Debian)."; exit 1; }

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST=/opt/nexo

echo "==> Paketler kuruluyor"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv cage network-manager brightnessctl wireplumber \
  pipewire-pulse alsa-utils espeak-ng xdg-utils fonts-inter

# Kiosk tarayıcı: kuruluysa onu kullan, yoksa kurmayı dene
have_browser() { for b in chromium chromium-browser google-chrome google-chrome-stable firefox; do command -v "$b" >/dev/null && return 0; done; return 1; }
if ! have_browser; then
  apt-get install -y chromium || apt-get install -y chromium-browser || apt-get install -y firefox || true
fi
have_browser || { echo "Uyarı: tarayıcı bulunamadı. Chromium veya Firefox kurup tekrar çalıştır."; }

echo "==> Dosyalar $DEST altına kopyalanıyor"
rm -rf "$DEST"
mkdir -p "$DEST"
cp -r "$SRC/nexod" "$SRC/shell" "$DEST/"
find "$DEST" -name __pycache__ -type d -prune -exec rm -rf {} +
chmod -R go-w "$DEST"

if [[ $VOICE -eq 1 ]]; then
  echo "==> Ses katmanı (Hey Nova) kuruluyor — internet ve ~1 GB alan gerekir"
  apt-get install -y libportaudio2
  python3 -m venv --system-site-packages "$DEST/venv"
  "$DEST/venv/bin/pip" install --quiet sounddevice numpy faster-whisper
  # Whisper modellerini şimdiden indir (ilk "Hey Nova"da beklememek için)
  "$DEST/venv/bin/python" -c "from faster_whisper import WhisperModel as W; W('tiny'); W('small')" || true
fi

echo "==> Oturum ve yardımcı betikler"
install -Dm755 "$SRC/system/nexo-session" /usr/local/bin/nexo-session
install -Dm755 "$SRC/system/nexo-inner" /usr/local/lib/nexo/nexo-inner
install -Dm755 "$SRC/system/nexo-reset.sh" /usr/local/lib/nexo/nexo-reset.sh
install -Dm644 "$SRC/system/nexo.desktop" /usr/share/wayland-sessions/nexo.desktop

cat <<'MSG'

Nexo kuruldu.
 1. Oturumu kapat.
 2. Giriş ekranında kullanıcı adının yanındaki dişli simgesinden "Nexo" oturumunu seç.
 3. Nova'yı konuşturmak için: Ayarlar > Nova > Claude API anahtarı.
Geri dönmek için aynı yerden eski oturumu seçmen yeterli.
MSG
