<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <b>Türkçe</b> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Last Z: Survival Shooter için yardımcı pilotunuz** — günlük rutin botu, ittifak yönetim araçları, özel teknoloji danışmanı, izole sunucu istihbarat modülü ve yerel LLM sohbet botu. Tümü oyun sürecine canlı Lua enjeksiyonu ile çalışır: tıklama yok, makro yok, OCR yok.

<sub>Hayran projesidir, resmi bir bağlantısı yoktur. *Last Z: Survival Shooter* yayıncısının tescilli markasıdır; burada hiçbir oyun varlığı kullanılmaz.</sub>

🌐 **Dil seçicili dokümantasyon sitesi**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Çevrimiçi bir oyunu otomatikleştirmek Hizmet Şartlarını (ToS) ihlal edebilir.
> Risk size aittir — bu proje **tekrarlayan günlük tıklamaları azaltmak ve ittifak subaylarının (R4/R5) topluluklarını yönetmesine yardımcı olmak** için geliştirilmiştir.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Özellikler

| | |
|---|---|
| **`daily`** | Tam günlük rutin: teknoloji bağışları, ittifak yardımları, posta (18 grup), görevler, etkinlik, hediyeler, VIP, savaş bileti, PVE, kaynak & yakıt toplama, radar olayları |
| **`watch`** | 7/24 arka plan servisi: her 45sn yeni yardımlar · biten radarlar · posta · hediyeler · **hastane toplu iyileştirme (~2s)** · **ödül pencerelerini kapatma** · **resmi haberler ve hediye kodları** · **saldırı uyarıları** (Windows bildirimi + sesli alarm). Olay güdümlü kuyruklar (<1sn) + 60sn yedek tarama |
| **`dashboard`** | Masaüstü paneli (`lastz-companion.exe`, `📌` sabitleme ve **`🎨` sezonluk tema seçici `❄ S2 Everfrost` / `Classic`**): **Status** (ittifak KPI kartları `#sıra/N`, canlı **Bugünkü VS Düellosu** çubuğu + İlk 5, tıklanabilir **İttifak Sağlığı** + canlı olaylar), **Activity** (Bugün/Hafta/Toplam çevrimiçi süreleri), **Reports** (**Eski Üyeler** dahil tıklanabilir KPI filtreleri, `Score 0–100`, `ΔGüç`, `ΔÖldürme`, `Katkı`, `VS`, çift tıklama ile **Oyuncu Detay Kartı** & **CSV Dışa Aktarma**), **Tech** (21 araştırma dalınız için **5 tıklanabilir KPI kartı** ve ilerleme çubuklu özel danışman — sohbete asla gönderilmez), **Intel** (izole rakip analizi + başvuru tarama), **Logs**, **About** ve grafik **Settings** |
| **`🛰 Intel`** | Resmi [Last Z Radar API v1](https://api.lastzradar.com/) üzerine kurulu **%100 izole istihbarat modülü** (Frida yok, sohbet bağlantısı yok, ayrı SQLite önbelleği `intel_cache.db`, oyun kapalıyken de çalışır): **S2 Tehdit Seviyeleri (`S / A / B / C` + `★ Sunucunuz`)**, 30 günlük soğuk önbellek & **`⚡ Competitive`** (~%82 kota tasarrufu), ittifak dosyaları (HQ dağılımı, asker türleri, 4 birlik, Hive koordinatları, canlı harita) ve **3 Kaynaklı Başvuru Ön Tarama (`🧾 Applies`, %100 salt okunur)** + **`⚡ Cache only (0 req)`** modu |
| **`chatbot`** | İttifak sohbeti + R4/R5 subay odasını izler; oyun sorularını yerel LLM (`LM Studio`, `game_knowledge.md`, `?` olmadan da çok dilli) ile yanıtlar. Otomatik **günlük VS hatırlatıcıları** + sohbet içi rapor komutları (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <ad>`, `!cmds`) |
| **`rank`** | 4 ittifak sıralama sekmesinin tamamı (güç, öldürme, günlük/haftalık katkı) + üye listesi — **OCR olmadan kesin sunucu verileri**, her ~30 dk SQLite (`ranking/lastz.db`) içine kaydedilir ve **haftalık otomatik yedekleme** (`ranking/backups/`) yapar |
| **`do`** | **Doğal dil → oyun içi Lua.** LLM belgelenmiş API'yi (`bot/game_api.md`) okur, kodu üretir ve çalıştırır |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion genel bakış">
</p>

### Masaüstü Paneli (`❄ S2 Everfrost` & `Classic` Temaları)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="lastz-companion paneli — Status">
</p>

| Reports (KPI Filtreleri · Score · Delta · VS) | Tech Danışmanı (21 Dal · KPI Kartları) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (S2 Seviyeleri · Rakip Tarama · Başvurular)** | **Activity (Canlı Çevrimiçi · Saatler)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>Tüm ekran görüntüleri anonimleştirilmiş demo verileri içerir. Üst çubuktan <b>❄ S2 Everfrost</b> ve <b>Classic</b> temaları arasında anında geçiş yapabilir, gelecek sezonlar için <code>img/themes/</code> klasörüne yeni paketler ekleyebilirsiniz.</sub>

## Hızlı Başlangıç

### 1. Windows Kurulumu (önerilen — Python gerektirmez)
1. Son sürümden [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (veya taşınabilir `lastz-companion.zip`) dosyasını indirin.
2. Oyun (`Survival.exe`) açıkken **lastz-companion** uygulamasını kurup başlatın. Güncellemelerde `config.json` ve `ranking/lastz.db` dosyalarınız korunur.
3. Üst çubuktan dili (**`🌐 EN / ES / Auto`**) ve temayı (**`🎨 S2 Everfrost / Classic`**) seçin. **Settings** içinden sohbet botu, LLM, `heal_speedup`, `donate_gold_cap` (F2P için varsayılan **`0`** elmas/gün), özel **Last Z Radar API Key** (yalnızca yerel `config.local.json` içinde saklanır) ve **SQLite Yedekleme / Geri Yükleme** ayarlarını yönetin.

> **Antivirüs/SmartScreen**: Resmi sürümler **SignPath ile Authenticode imzalıdır**, ancak Frida enjeksiyonu ilk çalıştırmada sezgisel uyarı tetikleyebilir. Tüm kod açık kaynaklı ve denetlenebilir. Ayrıntılar [Wiki SSS](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ) sayfasında.

### 2. Kaynak Koddan (Geliştiriciler)
[`install.bat`](install.bat) dosyasına çift tıklayın — gerekirse Python'ı (`winget` ile) ve `frida`'yı kurar:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # tam günlük rutin
python -u lastz_agent.py watch        # 7/24 otonom servis
python -u dashboard.py                # görsel masaüstü paneli
```

## Score Metodolojisi (0–100) & Intel Özeti

- **Adil Score (`0–100`):** `Score = (Üretim × 0.85) + (Etkili Aktivite × 0.15)` — farm hesapları hariç yüzdelik dilimler (Haftalık VS 25, Haftalık Katkı 22, `ΔÖldürme` 15, `ΔGüç` 10, Günlük Katkı 8, 4 Haftalık VS 5) + **savaş koruması**; üretim olmadan AFK çevrimiçi kalmak `0` puan verir.
- **Last Z Radar Intel (`🛰 Intel`):** `https://api.lastzradar.com/` üzerinden ücretsiz API anahtarı (`1.000 istek/gün` ücretsiz) alıp **🛰 Intel → 🔑 Key** bölümüne yapıştırın. **`⚡ Competitive`** ~%82 kota tasarrufu sağlar; **`🧾 Applies`** başvuruları salt okunur olarak Oyun + Radar + `lastz.db` ile karşılaştırır.

## Tam Dokümantasyon & Wiki

- [Wiki (rehberler & SSS)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.tr)
- Tam teknik referans: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## Yazar & Lisans

Açık kaynaklı topluluk projesi. Lisans: **GPL-3.0**.
