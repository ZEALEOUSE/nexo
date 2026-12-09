# Nexo

Kişisel, minimal, yapay zekâ odaklı masaüstü işletim sistemi. Ubuntu/Debian (Linux çekirdeği) üzerinde çalışır;
çekirdek, sürücüler ve Wi-Fi/ses gibi düşük seviye işleri Linux yapar. Nexo; masaüstü kabuğunu,
yerel sunucusunu (`nexod`) ve yapay zekâ asistanı **Nova**'yı ekler.

```
┌──────────────── Nexo oturumu (cage: tek uygulamalı Wayland) ────────────────┐
│  Tarayıcı kiosk ──►  Nexo Shell (shell/)   masaüstü, görev çubuğu, başlat,  │
│                      Dosyalar, Ayarlar, Terminal, Metin, Nova orb           │
│        │ HTTP + SSE (yalnızca 127.0.0.1, oturum çerezi)                     │
│        ▼                                                                    │
│  nexod (nexod/)  dosyalar · ayarlar · ses/parlaklık · Wi-Fi · uygulamalar   │
│                  güç/sıfırlama · Nova (hafıza + Claude API + çevrimdışı)    │
│        ▲                                                                    │
│  nova-voice (nexod/nova/voice.py)  "Hey …" uyandırma → STT → yanıt → TTS    │
└─────────────────────────────────────────────────────────────────────────────┘
        Linux: systemctl · nmcli · wpctl · brightnessctl · NetworkManager
```

## Dizin yapısı

| Yol | İş |
|---|---|
| `nexod/server.py` | Yerel sunucu, kimlik doğrulama, API uçları, SSE olayları |
| `nexod/fsapi.py` | Ev klasörüne hapsedilmiş dosya işlemleri (silmek = çöp kutusu) |
| `nexod/sysapi.py` | Sistem bilgisi, ses, parlaklık, Wi-Fi, uygulama listesi/başlatma, güç, sıfırlama |
| `nexod/notify.py`, `nexod/timers.py` | Bildirimler ve zamanlayıcılar (diske yazılır, yeniden başlatmada kaybolmaz) |
| `nexod/nova/wake.py` | "Hey Nova" eşleştirici (Türkçe uyumlu bulanık eşleşme) |
| `nexod/lock.py` | Ekran kilidi PIN'i (PBKDF2, 5 yanlış denemede 30 sn bekleme) |
| `nexod/nova/memory.py` | Nova hafızası: SQLite, varsayılan **10 gün** sonra otomatik silinir |
| `nexod/nova/brain.py` | Claude API araç çağırma + internet yokken kural tabanlı yedek |
| `nexod/nova/voice.py` | Uyandırma sözcüğü, konuşma tanıma, sesli yanıt (isteğe bağlı) |
| `shell/` | Arayüz: `index.html`, `nexo.css`, `nexo.js`, `wallpaper.js` (duvar kâğıtları) |
| `system/` | `install.sh`, `nexo-session`, `nexo-reset.sh`, `uninstall.sh`, oturum girişi |
| `tests/` | `python3 -m unittest discover -s tests -v` |

## Geliştirme kipinde dene (kurulum gerektirmez)

```bash
NEXO_DEV=1 python3 -m nexod
# çıktıdaki http://127.0.0.1:7777/?k=... adresini tarayıcıda aç
```
`NEXO_DEV=1` iken kapatma/yeniden başlatma/fabrika sıfırlama gerçekten çalışmaz, yalnızca simüle edilir.

## Bağımsız işletim sistemi olarak (ISO) — önerilen yol

Nexo'yu "Ubuntu'nun içinde bir oturum" olarak değil, **kendi başına açılan bir sistem** olarak kullanmak için `iso/` klasörü var.
Bilgisayar açılınca GRUB menüsünde **Nexo** yazar, giriş ekranı veya Ubuntu masaüstü görünmez; doğrudan Nexo açılır.
Altta hâlâ Linux çekirdeği vardır (Android ve ChromeOS da böyledir); ama kullanıcı olarak başka bir sistem görmezsin.

**1a) ISO'yu bulutta ürettir (Linux gerekmez, önerilen).** GitHub'ın ücretsiz sunucusu senin yerine derler; sen hazır ISO'yu indirirsin:

1. github.com'da ücretsiz hesap aç › sağ üstte **+ › New repository** › ad: `nexo` › **Public** seç (ücretsiz depolama için gerekli; içinde kişisel veri/anahtar yok) › Create.
2. Bu zip'i bilgisayarında aç. Depo sayfasında **uploading an existing file** bağlantısına tıkla ve açtığın klasörün **içindekileri** (`nexod`, `shell`, `system`, `iso`, `.github`, `VERSION`, `README.md`...) sürükle bırak › **Commit changes**.
3. Üstteki **Actions** sekmesi › soldan **Nexo ISO üret** › **Run workflow** › yeşil düğme. 40-70 dakika sürer; kapatıp gidebilirsin.
4. Bitince çalıştırmaya tıkla › en altta **Artifacts › nexo-iso** indir (zip içinden `nexo-0.6.iso` çıkar).
5. **Rufus**: ISO'yu seç › USB'yi seç › Başla (istenirse "DD görüntüsü kipinde yaz"). Veya VirtualBox'a ISO olarak tak.

`.github` klasörü yüklenmezse: **Add file › Create new file**, ad kutusuna `.github/workflows/build-iso.yml` yaz ve zip'teki aynı dosyanın içeriğini yapıştır.

Hata verirse aynı sayfadan **build-log** indirip son 30 satırını bana gönder.

**1b) Ya da kendi bilgisayarında üret** (Linux gerekir). Windows'ta en kolayı WSL2:

```powershell
wsl --install -d Ubuntu          # PowerShell (yönetici), sonra bilgisayarı yeniden başlat
```
```bash
# Ubuntu (WSL) terminalinde; dosyaları Linux tarafına (~) kopyala, /mnt/c altında yavaş olur
cp /mnt/c/Users/<kullanıcı>/Downloads/nexo-os-v0.6.zip ~ && cd ~ && unzip nexo-os-v0.6.zip && cd nexo
sudo ./iso/build-iso.sh                  # 20-40 dk sürer, internet ve ~20 GB boş alan ister
cp nexo-0.6.iso /mnt/c/Users/<kullanıcı>/Desktop/
```
Hızlı deneme için `FAST=1 sudo -E ./iso/build-iso.sh` (daha büyük ama çok daha hızlı sıkıştırır). Yarıda kesilirse `REUSE=1` ile devam eder.
"Hey Nova" ses katmanı da isteniyorsa `NEXO_VOICE=1 sudo -E ./iso/build-iso.sh`.

**2) Önce sanal makinede dene:** VirtualBox › Yeni › Tür: Linux, Sürüm: Debian (64-bit) › 4 GB RAM, 2 işlemci › diski 30 GB ›
Ayarlar › Depolama'dan ISO'yu tak › Başlat. Menüde **Nexo** seçilir; doğrudan Nexo açılır (canlı oturum, kalıcı değil).
Ekran sorunu olursa menüden *"güvenli grafik"* girişini dene. Sanal makinede yazılım çizimi otomatik açılır.

**3) Gerçek bilgisayara kur (Windows'un yanında):** ISO'yu Rufus (DD kipi) veya balenaEtcher ile USB'ye yaz, bilgisayarı USB'den aç
(Secure Boot'u BIOS'ta kapat, ilk sürümde imzalı önyükleyici yok). Nexo açılınca **Başlat › Nexo'yu Kur** (Calamares kurucusu):
"Yan yana kur" ile Windows'un yanına, **disk şifrelemeyi (LUKS) işaretleyerek** kur. Windows GRUB menüsünde otomatik görünür (os-prober açık).

**Kurulu sistemin davranışı:** Tek kullanıcılı; açılışta otomatik giriş yapılır ve doğrudan Nexo açılır (disk şifrelemesi parolası sorulur,
sonra ekran kilidi PIN'i Alt+L ile). Sorun çıkarsa Ctrl+Alt+F2 ile komut satırına geçip `cat ~/.cache/nexo/nexod.log` bakabilirsin.

> **Dürüst not:** ISO kiti burada çalıştırılamadı (bu ortamda Debian depolarına erişim yok). Betikler sözdizimi ve mantık olarak
> denetlendi, oturum katmanı (`nexo-inner`) sahte tarayıcıyla uçtan uca denendi; ama ISO'nun ilk üretimi ve ilk açılışı gerçek ortamda
> bir-iki düzeltme isteyebilir. Hata çıkarsa çıktıyı bana gönder, düzeltiriz. Kurucu (Calamares) yazıları şimdilik kısmen Debian markalıdır.

## Duvar kâğıtları

Hepsi özgün, kodla çizilir ve **vurgu rengine uyar** (rengi değiştirince duvar kâğıdı da değişir). Ayarlar › Görünüm'den seçilir:

| Ad | Tarz |
|---|---|
| **Nexus Ağı** (varsayılan) | Birbirine bağlanan düğümler, merkezde parlayan hub, yayılan halkalar (animasyonlu) |
| **Neon Izgara** | Retro oyun ufku, güneş, kayan perspektif ızgara (animasyonlu) |
| **Hex Arena** | Oyun HUD'u gibi altıgen hücreler, parlayan birkaç hücre |
| **Portal** | Yavaş dönen halkalar ve parçacıklar (animasyonlu) |
| **Piksel Uzay** | Retro oyun tarzı piksel gezegen, halka ve yıldızlar |
| Aurora · Gece · Grafit | Sade gradyanlar |
| **Kendi görselin** | Ev klasöründeki png/jpg/webp/gif; Dosyalar'da görsele "Duvar" düğmesiyle de yapılır |

Kendi Nexus Games logon veya görselin varsa ev klasörüne koyup "Kendi görselin" ile ayarlayabilirsin. Hazır marka/logo içermiyorum;
başkasına ait bir oyunun logosunu veya karakterini kendi görselin olarak koymak senin sorumluluğundadır.
Animasyonlar sekme gizliyken durur; "Animasyonlu duvar kâğıtlarını oynat" kutusundan kapatılabilir ve sistem "hareketi azalt" ayarına uyar.

## Alternatif: mevcut Ubuntu'ya oturum olarak kur (çift önyükleme)

1. **Hazırlık (Windows'ta):** yedek al · BitLocker kurtarma anahtarını kaydet · Hızlı Başlatma'yı kapat ·
   Disk Yönetimi'nde C: sürücüsünü küçült (Nexo için 100–150 GB boş alan bırak).
2. **Ubuntu 24.04 LTS** kur (USB ile). Kurulumda "Windows Boot Manager'ın yanına kur" ve **disk şifrelemeyi (LUKS)** seç.
   Nova hafızası dosya izinleriyle (0600) korunur; asıl şifreleme LUKS'tur.
3. Bu klasörü Ubuntu'ya kopyala ve çalıştır:
   ```bash
   sudo ./system/install.sh          # temel kurulum
   sudo ./system/install.sh --voice  # + "Hey ..." ses katmanı (internet, ~1 GB)
   ```
4. Oturumu kapat → giriş ekranında kullanıcı adının yanındaki dişliden **Nexo** oturumunu seç.
   Eski Ubuntu masaüstü hâlâ seçilebilir; Nexo'da sorun çıkarsa geri dönersin.
5. Ayarlar → Nova → Claude API anahtarını gir.

Kaldırmak: `sudo ./system/uninstall.sh` (verileri de silmek için `--purge`).

## Güvenlik modeli

- `nexod` yalnızca `127.0.0.1` dinler; Host başlığı doğrulanır (DNS rebinding), oturum çerezi `HttpOnly; SameSite=Strict`,
  durum değiştiren isteklerde `X-Nexo` başlığı + Origin kontrolü vardır. Belirteç her açılışta yenilenir, `0600` dosyada durur.
- Dosya işlemleri ev klasörüne hapsedilir (`..` ve symlink kaçışları engellenir). Terminal kullanıcı yetkisiyle çalışır (root değil).
- Nova dosyaları yalnızca **okuyabilir**; yazamaz/silemez. Kapatma gibi işlemleri istediğinde ekranda **onay penceresi** çıkar.
- **Ekran kilidi (Alt+L):** PIN, tuzlu PBKDF2 ile saklanır ve 5 yanlış denemede 30 sn kilitlenir. Bu bir *ekran* kilididir;
  asıl giriş güvenliği Linux oturum şifren ve LUKS disk şifrelemendir.
- Fabrika sıfırlaması yalnızca `~/.local/share/nexo`, `~/.config/nexo`, `~/.cache/nexo` dizinlerini siler; Windows'a ve diğer bölümlere dokunmaz.
- Nova buluttaki Claude'u kullanırken, konuştuğun metin Anthropic API'sine gider; hafıza ise yalnızca bu bilgisayarda tutulur.
  İnternet yoksa Nova çevrimdışı kipte yalnızca basit komutları (uygulama aç, ses, parlaklık, saat, güç) yapar.

## Bilinen sınırlar / sıradaki işler

- **"Hey Nova":** Varsayılan kip (`stt`) eğitim gerektirmez: küçük bir Whisper modeli kısa konuşma parçalarını yazıya çevirir,
  içinde "Nova" geçerse uyanır; komutu aynı cümlede söyleyebilirsin ("Hey Nova, saat kaç?"). Eşleştirme mantığı testlerden geçti,
  ama **gerçek mikrofonla denenmedi**: gürültülü odada yanlış uyanma/kaçırma olabilir, eşikler `nexod/nova/voice.py` başında ayarlanır.
  İşlemciyi daha az yormasını istersen Ayarlar › Nova › Uyandırma alanına bir openWakeWord model adı yaz.
- Ses katmanı, Wayland oturumu, kurulum betikleri ve gerçek donanım (ses, parlaklık, Wi-Fi, güç) **geliştirme ortamında test edilemedi**;
  ilk gerçek denemeyi önce sanal makinede (VirtualBox/QEMU) yap. API ve arayüz otomatik testlerden geçti.
- Fabrika sıfırlaması ve güç işlemleri `NEXO_DEV=1` dışında gerçektir.
- İlk açılışta sihirbaz çıkar (ad, renk, API anahtarı, PIN); Nova seni adınla karşılar.
- Nova zamanlayıcı/hatırlatıcı kurabilir ("10 dakika sonra su içmemi hatırlat"); süre dolunca ekranda bildirim ve sesli alarm çıkar.
- Sıradaki: görev çubuğu simgeleri için sistem tepsisi, Wi-Fi/ses hızlı ayar paneli.

## Nexo Launcher (Android)

Telefonda Nexo, Android'in üstünde çalışan bir **ana ekran uygulaması**dır (`android/`). Telefonun sistemine dokunmaz;
istediğin an eski ana ekranı seçersin ya da uygulamayı silersin.

- Arayüz masaüstündekiyle aynıdır (`shell/`); `android/web/android-shim.js` sunucunun (nexod) yerine geçer.
- Telefondaki uygulamalar Başlat menüsünde (simgeleriyle) listelenir; Nova "kamerayı aç" gibi komutlarla açabilir.
- Nova: API anahtarı Android Keystore ile şifrelenerek saklanır, konuşma geçmişi uygulamanın özel alanında tutulur (10 gün).
- Derleme: GitHub › Actions › **Nexo APK üret** → `nexo-apk` içindeki `app-debug.apk`.
- Bilinen sınırlar (v0.1): "Hey Nova" sesli uyandırma yok (küreye dokun), zamanlayıcılar yalnızca Nexo açıkken çalar,
  Dosyalar/Terminal/Güç yok (telefonda anlamsız), duvar kâğıdı Nexo'nun kendi canvas duvar kâğıtlarıdır.

## Ekran açılmazsa (sorun giderme)

- Nexo ekranı açılamazsa sistem önce **yazılım çizimiyle otomatik yeniden dener**; yine olmazsa konsolda kalır.
- Başka bir konsol için **Sağ Ctrl + F2** (VirtualBox) ya da Ctrl+Alt+F2: parolasız otomatik açılır. Orada `nexo-doctor` yaz;
  süreçleri, ekran kartını, oturumu ve günlüklerin son satırlarını tek ekranda gösterir.
- Günlükler: `~/.cache/nexo/` (`cage.log`, `nexod.log`, `browser.log`).
