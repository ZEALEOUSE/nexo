#!/usr/bin/env bash
# Nexo ISO üretici: Debian tabanlı, doğrudan Nexo'ya açılan canlı + kurulabilir disk görüntüsü üretir.
#
#   sudo ./iso/build-iso.sh            # nexo-<sürüm>.iso üretir (bulunduğun klasöre)
#   NEXO_VOICE=1 sudo -E ./iso/build-iso.sh   # "Hey Nova" ses katmanıyla (daha büyük, daha uzun sürer)
#
# Gereken: Debian/Ubuntu tabanlı bir bilgisayar (Windows'ta WSL2 Ubuntu olur), internet, ~20 GB boş alan.
# Süre: ilk seferde 20-40 dk. Yarıda kesilirse REUSE=1 ile kaldığı yerden devam eder.
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "root olarak çalıştır: sudo $0"; exit 1; }
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$(dirname "$HERE")"
WORK="${WORK:-/var/tmp/nexo-build}"
SUITE="${SUITE:-bookworm}"
MIRROR="${MIRROR:-http://deb.debian.org/debian}"
VER="$(cat "$SRC/VERSION" 2>/dev/null || echo dev)"
OUT="${OUT:-$PWD/nexo-$VER.iso}"
ROOT="$WORK/rootfs"
ISO="$WORK/iso"

say() { echo; echo "==> $*"; }
mounted() { mountpoint -q "$1" 2>/dev/null; }
unmount_all() {
  for m in dev/pts dev proc sys; do mounted "$ROOT/$m" && umount -l "$ROOT/$m" || true; done
}
trap unmount_all EXIT

say "Yapı araçları kuruluyor"
command -v apt-get >/dev/null || { echo "Bu betik apt tabanlı bir sistem ister (Debian/Ubuntu/WSL Ubuntu)."; exit 1; }
apt-get update -y
apt-get install -y debootstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin grub-common mtools dosfstools rsync debian-archive-keyring

df -k "$(dirname "$WORK")" | awk 'NR==2 && $4 < 15000000 { print "Uyarı: boş alan 15 GB altında, yapı yarıda kesilebilir." }'

say "Temel sistem indiriliyor (debootstrap $SUITE)"
if [[ "${REUSE:-0}" = 1 && -f "$ROOT/.debootstrap-done" ]]; then
  echo "  REUSE=1: önceki temel sistem kullanılıyor"
else
  unmount_all
  rm -rf "$ROOT"
  mkdir -p "$WORK"
  debootstrap --arch=amd64 --variant=minbase --components=main,contrib,non-free,non-free-firmware \
    --include=ca-certificates,gnupg,locales "$SUITE" "$ROOT" "$MIRROR"
  touch "$ROOT/.debootstrap-done"
fi

say "Nexo dosyaları sisteme kopyalanıyor"
mkdir -p "$ROOT/opt/nexo" "$ROOT/tmp/nexo-build"
rsync -a --delete --exclude __pycache__ "$SRC/nexod" "$SRC/shell" "$ROOT/opt/nexo/"
cp "$SRC/VERSION" "$ROOT/opt/nexo/VERSION" 2>/dev/null || true
rsync -a --delete "$SRC/system" "$HERE/overlay" "$HERE/chroot-setup.sh" "$ROOT/tmp/nexo-build/"

say "Sistem içinde kurulum çalışıyor (en uzun adım)"
mount --bind /dev "$ROOT/dev"
mount -t devpts devpts "$ROOT/dev/pts"
mount -t proc proc "$ROOT/proc"
mount -t sysfs sys "$ROOT/sys"
cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"; chmod +x "$ROOT/usr/sbin/policy-rc.d"  # chroot'ta servis başlatma
chroot "$ROOT" /usr/bin/env -i HOME=/root TERM="${TERM:-xterm}" PATH=/usr/sbin:/usr/bin:/sbin:/bin \
  SUITE="$SUITE" NEXO_VOICE="${NEXO_VOICE:-0}" bash /tmp/nexo-build/chroot-setup.sh
rm -f "$ROOT/usr/sbin/policy-rc.d"
unmount_all

say "ISO ağacı hazırlanıyor"
rm -rf "$ISO"
mkdir -p "$ISO/live" "$ISO/boot/grub"
VMLINUZ="$(ls "$ROOT"/boot/vmlinuz-* | sort -V | tail -1)"
INITRD="$(ls "$ROOT"/boot/initrd.img-* | sort -V | tail -1)"
cp "$VMLINUZ" "$ISO/live/vmlinuz"
cp "$INITRD" "$ISO/live/initrd.img"

say "Sıkıştırılmış sistem görüntüsü (squashfs) oluşturuluyor"
COMP=(-comp xz -b 1M)
[[ "${FAST:-0}" = 1 ]] && COMP=(-comp gzip)   # FAST=1: daha büyük ama çok daha hızlı (deneme için)
mksquashfs "$ROOT" "$ISO/live/filesystem.squashfs" "${COMP[@]}" -noappend -e .debootstrap-done

say "Önyükleme menüsü (GRUB)"
LIVE_ARGS="boot=live components quiet username=nexo hostname=nexo locales=tr_TR.UTF-8 keyboard-layouts=tr timezone=Europe/Istanbul"
cat > "$ISO/boot/grub/grub.cfg" <<GRUB
set default=0
set timeout=5
set menu_color_normal=light-gray/black
set menu_color_highlight=white/blue

menuentry "Nexo" {
    linux /live/vmlinuz $LIVE_ARGS
    initrd /live/initrd.img
}
menuentry "Nexo (guvenli grafik: yazilim cizimi)" {
    linux /live/vmlinuz $LIVE_ARGS nexo.safe
    initrd /live/initrd.img
}
menuentry "Nexo (hata ayiklama: rapor goster)" {
    linux /live/vmlinuz $LIVE_ARGS nexo.debug
    initrd /live/initrd.img
}
menuentry "Nexo (bellege yukle: USB cikarilabilir)" {
    linux /live/vmlinuz $LIVE_ARGS toram
    initrd /live/initrd.img
}
GRUB

say "ISO yazılıyor: $OUT"
grub-mkrescue -o "$OUT" "$ISO" -- -volid NEXO >/dev/null 2>&1 || grub-mkrescue -o "$OUT" "$ISO" -- -volid NEXO
sha256sum "$OUT" | tee "$OUT.sha256"

echo
echo "Tamam: $OUT ($(du -h "$OUT" | cut -f1))"
echo "Test: VirtualBox'ta yeni makine > Linux/Debian 64 bit > 4 GB RAM > bu ISO'yu tak."
