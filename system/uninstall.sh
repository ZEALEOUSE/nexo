#!/usr/bin/env bash
# Nexo'yu kaldırır. Kullanıcı verisi (hafıza, ayarlar) kalır; silmek için --purge.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "root olarak çalıştır"; exit 1; }
rm -rf /opt/nexo /usr/local/lib/nexo
rm -f /usr/local/bin/nexo-session /usr/share/wayland-sessions/nexo.desktop
if [[ "${1:-}" == "--purge" && -n "${SUDO_USER:-}" ]]; then
  H="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
  rm -rf --one-file-system -- "$H/.local/share/nexo" "$H/.config/nexo" "$H/.cache/nexo"
fi
echo "Nexo kaldırıldı."
