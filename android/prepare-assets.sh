#!/usr/bin/env bash
# Nexo arayüzünü (shell/) telefon uygulamasının assets klasörüne hazırlar.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=android/app/src/main/assets
rm -rf "$OUT"; mkdir -p "$OUT"
cp shell/index.html shell/nexo.css shell/nexo.js shell/wallpaper.js "$OUT/"
cp android/web/android-shim.js android/web/android.css "$OUT/"
python3 - "$OUT/index.html" <<'PY'
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
a = '<link rel="stylesheet" href="/nexo.css">'
b = '<script src="/wallpaper.js"></script>'
assert a in s and b in s, "index.html beklenen biçimde değil"
s = s.replace(a, a + '\n<link rel="stylesheet" href="/android.css">')
s = s.replace(b, '<script src="/android-shim.js"></script>\n' + b)
open(p, "w", encoding="utf-8").write(s)
PY
echo "assets hazır: $(ls "$OUT" | tr '\n' ' ')"
