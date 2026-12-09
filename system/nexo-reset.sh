#!/usr/bin/env bash
# Nexo fabrika sıfırlaması: YALNIZCA bu kullanıcının Nexo verilerini siler.
# Windows'a, diğer disk bölümlerine, ev klasöründeki belgelerine DOKUNMAZ.
set -euo pipefail

[[ -n "${HOME:-}" && "$HOME" != "/" && -d "$HOME" ]] || { echo "Geçersiz HOME"; exit 1; }

TARGETS=(
  "${NEXO_DATA:-$HOME/.local/share/nexo}"
  "${NEXO_CONF:-$HOME/.config/nexo}"
  "$HOME/.cache/nexo"
)
for t in "${TARGETS[@]}"; do
  # Güvenlik: yol "nexo" ile bitmeli ve HOME altında olmalı
  case "$t" in "$HOME"/*nexo) ;; *) echo "Reddedildi: $t"; exit 1;; esac
  [[ -e "$t" ]] && rm -rf --one-file-system -- "$t"
done
echo "Nexo verileri sıfırlandı. Yeniden giriş yapınca ilk kurulum durumuna dönecek."
