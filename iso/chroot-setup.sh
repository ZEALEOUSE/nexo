#!/usr/bin/env bash
# Sanal kök dizinin (chroot) İÇİNDE çalışır. build-iso.sh tarafından çağrılır.
set -eu
export DEBIAN_FRONTEND=noninteractive LANG=C LC_ALL=C
B=/tmp/nexo-build
SUITE="${SUITE:-bookworm}"
say() { echo; echo "  --> $*"; }

say "APT kaynakları ($SUITE)"
cat > /etc/apt/sources.list <<APT
deb http://deb.debian.org/debian $SUITE main contrib non-free non-free-firmware
deb http://deb.debian.org/debian $SUITE-updates main contrib non-free non-free-firmware
deb http://security.debian.org/debian-security $SUITE-security main contrib non-free non-free-firmware
APT
apt-get update

say "Çekirdek ve canlı sistem"
apt-get install -y --no-install-recommends \
  linux-image-amd64 systemd-sysv initramfs-tools \
  sudo udev kmod dbus dbus-user-session libpam-systemd policykit-1 \
  locales console-setup keyboard-configuration less nano curl ca-certificates unzip \
  systemd-timesyncd usbutils pciutils

say "Canlı sistem (tavsiye edilen paketlerle: user-setup canlı kullanıcıyı oluşturur)"
apt-get install -y live-boot live-config live-config-systemd user-setup tzdata

say "Ağ, ses, ekran ve donanım yazılımları"
apt-get install -y --no-install-recommends \
  network-manager wpasupplicant iw wireless-regdb \
  pipewire pipewire-pulse pipewire-alsa wireplumber alsa-utils \
  cage xwayland chromium firefox-esr brightnessctl espeak-ng xdg-utils \
  libgl1-mesa-dri mesa-vulkan-drivers libgbm1 libegl1 libgles2 libglx-mesa0 \
  fonts-inter fonts-noto-core fonts-noto-color-emoji \
  firmware-linux firmware-iwlwifi firmware-realtek firmware-atheros firmware-misc-nonfree \
  intel-microcode amd64-microcode \
  python3 python3-venv

say "Disk araçları ve önyükleyici (Windows ile yan yana kurulum için os-prober dahil)"
apt-get install -y --no-install-recommends \
  grub-common grub2-common grub-pc-bin grub-efi-amd64-bin efibootmgr os-prober mtools \
  parted gdisk ntfs-3g dosfstools e2fsprogs cryptsetup cryptsetup-initramfs

say "Kurucu (Calamares)"
apt-get install -y calamares calamares-settings-debian qtwayland5

say "Yerel ayarlar: Türkçe, İstanbul, Türkçe Q klavye"
sed -i 's/^# *\(tr_TR.UTF-8\)/\1/; s/^# *\(en_US.UTF-8\)/\1/' /etc/locale.gen
locale-gen
update-locale LANG=tr_TR.UTF-8
ln -sf /usr/share/zoneinfo/Europe/Istanbul /etc/localtime
echo Europe/Istanbul > /etc/timezone
cat > /etc/default/keyboard <<KBD
XKBMODEL="pc105"
XKBLAYOUT="tr"
XKBVARIANT=""
XKBOPTIONS=""
BACKSPACE="guess"
KBD
echo nexo > /etc/hostname
printf '127.0.0.1\tlocalhost\n127.0.1.1\tnexo\n' > /etc/hosts

say "Nexo dosyaları"
install -Dm755 "$B/system/nexo-session"  /usr/local/bin/nexo-session
install -Dm755 "$B/system/nexo-doctor"   /usr/local/bin/nexo-doctor
install -Dm755 "$B/system/nexo-inner"    /usr/local/lib/nexo/nexo-inner
install -Dm755 "$B/system/nexo-reset.sh" /usr/local/lib/nexo/nexo-reset.sh
cp -a "$B/overlay/." /
chmod +x /usr/local/lib/nexo/agetty-wrapper /usr/local/bin/nexo-session
chmod -R go-w /opt/nexo
if [ "${NEXO_VOICE:-0}" = "1" ]; then
  say "Ses katmanı (Hey Nova)"
  apt-get install -y libportaudio2 python3-pip
  python3 -m venv --system-site-packages /opt/nexo/venv
  /opt/nexo/venv/bin/pip install --quiet sounddevice numpy faster-whisper
  /opt/nexo/venv/bin/python -c "from faster_whisper import WhisperModel as W; W('tiny'); W('small')" || true
fi

say "Marka: Nexo (adlar, önyükleme menüsü, Windows'u bulma)"
sed -i 's/^NAME=.*/NAME="Nexo"/; s/^PRETTY_NAME=.*/PRETTY_NAME="Nexo (Debian tabanlı)"/' /etc/os-release || true
touch /etc/default/grub
sed -i '/^GRUB_DISTRIBUTOR=/d; /^GRUB_DISABLE_OS_PROBER=/d; /^GRUB_CMDLINE_LINUX_DEFAULT=/d' /etc/default/grub
cat >> /etc/default/grub <<GRUB
GRUB_DISTRIBUTOR="Nexo"
GRUB_DISABLE_OS_PROBER=false
GRUB_CMDLINE_LINUX_DEFAULT="quiet"
GRUB
# Kurucudaki Debian yazılarını Nexo yap (en iyi çaba)
for f in /etc/calamares/branding/*/branding.desc; do
  [ -f "$f" ] && sed -i 's/Debian GNU\/Linux/Nexo/g; s/\bDebian\b/Nexo/g' "$f" || true
done
# Debian'ın kendi "Debian'ı kur" kısayolunu gizle; bizimki "Nexo'yu Kur" görünür
for f in /usr/share/applications/calamares.desktop /usr/share/applications/install-debian.desktop; do
  [ -f "$f" ] && echo 'NoDisplay=true' >> "$f" || true
done

say "Servisler"
systemctl enable NetworkManager systemd-timesyncd

say "Doğrulama: canlı kullanıcıyı oluşturan paketler kurulu mu?"
for pkg in live-boot live-config live-config-systemd user-setup sudo cage chromium calamares; do
  if dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q "install ok installed"; then echo "  var: $pkg"; else echo "  HATA: kurulu değil: $pkg"; exit 1; fi
done
ls /lib/live/config/ | sed 's/^/  live-config adımı: /'

say "Başlangıç görüntüsü (initramfs) güncelleniyor"
update-initramfs -u -k all

say "Temizlik"
apt-get clean
rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/* /root/.cache
: > /etc/machine-id
rm -f /var/lib/dbus/machine-id
echo "  chroot kurulumu tamam"
