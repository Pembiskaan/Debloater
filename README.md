# ⚡ PyTweaker Pro — Tek Dosyalık Windows Tuning Paketi

Windows 10/11 için **tek dosya**, harici bağımlılığı olmayan, Python ile yazılmış
gelişmiş optimizasyon / debloat / tuning aracı. Donanımını otomatik algılar
(**Intel/AMD CPU**, **NVIDIA/AMD/Intel GPU**) ve sistemine uygun tweak'leri sunar.

```
python pytweaker.py            # interaktif menü (yönetici olarak çalıştırın!)
python pytweaker.py --apply gaming
python pytweaker.py --restore  # her şeyi geri al
```

> En kolayı: **`kur.cmd`** dosyasını çift tıklayın — Python yoksa önce yükler
> (winget → yoksa python.org), sonra script'i otomatik yönetici olarak başlatır.

> ⚠️ **Yönetici hakları gerekir.** Araç her işlemi `backups/` altına yazar ve
> `--restore` ile tek komutta geri alınabilir. Ek olarak Windows Sistem Geri
> Yükleme Noktası oluşturmayı dener.

---

## Öne çıkanlar

| Modül | Ne yapar |
|---|---|
| 🔍 **Donanım algılama** | CPU satıcüsü/adı, tüm GPU'lar (hibrit dahil), RAM, dizüstü/masaüstü, OS build |
| ⚡ **CPU & Güç** | Ultimate Performance planı, çekirdek park etmeyi kapatma, min %100 CPU durumu, ASPM/USB askı kapama, C-state kapatma (uzman) |
| 🎮 **GPU** | HAGS, MSI kesme modu, NVIDIA telemetri/PowerMizer, AMD ULPS+görevler, Intel servisleri, MPO kapama |
| 🧠 **Bellek** | Çekirdek sayfalama kapama, LargeSystemCache, Prefetch/Superfetch kapama (SSD), bellek sıkıştırma, svchost birleştirme |
| 🌐 **Ağ** | Nagle kapama (tüm arayüzler), NetworkThrottlingIndex, RSS/RSC, CTCP, TCP autotuning, ağ onarımı |
| 🎯 **Gecikme & Oyun** | MMCSS Games profili, SystemResponsiveness, dinamik tick/HPET (bcdedit), GameDVR kapama, fare ivmesi kapama |
| 🖌️ **Görsel** | Animasyon/şeffaflık kapama, Win11 klasik sağ tık menüsü, widget/Copilot düğmesi temizliği |
| 🔒 **Gizlilik** | 35+ kayıt defteri ayarı + 14 telemetri zamanlanmış görevi |
| ⚙️ **Servisler** | 3 katman (Güvenli/Dengeli/Agresif) + Xbox grubu + kullanıcı şablonları — durum raporu |
| 🧹 **Debloat & Bakım** | 35+ UWP bloatware, OneDrive, başlangıç yöneticisi, temp/DO temizliği, SFC/DISM, TRIM |

Toplam **66 tweak**, 4 hazır profil: `safe` · `balanced` · `gaming` · `aggressive`

## Komutlar

```
python pytweaker.py                    # interaktif menü
python pytweaker.py --info             # donanım raporu
python pytweaker.py --list             # tweak kataloğu
python pytweaker.py --apply safe|balanced|gaming|aggressive
python pytweaker.py --dry-run --apply aggressive   # sadece göster
python pytweaker.py -y --apply balanced            # sormadan uygula
python pytweaker.py --restore          # son yedeği geri al
python pytweaker.py --no-colors
python pytweaker.py --selftest         # geliştirici: dry-run turu
```

## Güvenlik modeli

1. **Journal:** her reg/servis/görev/powercfg değişikliği `backups/<zaman>/changes.jsonl`
   dosyasına eski haliyle yazılır → `--restore` hepsini tersten geri alır.
2. **Reg export:** her anahtara ilk dokunuşta `.reg` yedeği alınır → istenirse
   anahtarın tam eski hali geri yüklenebilir.
3. **Sistem geri yükleme noktası:** değişiklik öncesi sorulur (atlanabilir).
4. **Risk seviyeleri:** her tweak `DÜŞÜK/ORTA/YÜKSEK` etiketlidir; yüksek riskliler
   ayrıca uyarır. Defender/SmartScreen gibi güvenlik bileşenlerine dokunulmaz.

## Gereksinimler

- Windows 10 (1903+) / Windows 11, Python 3.8+ (yalnızca standart kütüphane)
- Yönetici olarak çalıştırılmış terminal

### Kurulum (CMD)

pip paketi **gerekmez** — yalnızca Python yüklenmeli:

```cmd
:: Python yoksa (Windows 10 1709+ / 11 - winget):
winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements

:: winget yoksa (python.org, sessiz kurulum + PATH):
curl -L -o %TEMP%\py-setup.exe https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe
%TEMP%\py-setup.exe /quiet InstallAllUsers=1 PrependPath=1

:: Kontrol:
python --version

:: Tweaker'ı yönetici (UAC) ile başlat:
powershell -Command "Start-Process python -ArgumentList 'C:\YOLO\pytweaker.py' -Verb RunAs"
```

Ya da hiç uğraşmadan `kur.cmd`'yi çift tıklayın (hepsini otomatik yapar).

---
*Sorumluluk reddi: Bu araç sistem ayarlarını değiştirir. Kullanım tamamen sizin
sorumluluğunuzdadır; önemli veriler için yedek alın.*
