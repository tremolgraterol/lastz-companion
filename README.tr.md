<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <b>Türkçe</b> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Last Z: Survival Shooter için yardımcı pilotunuz** — rutin botu, ittifak yönetim araçları ve yerel LLM sohbet botu. Tamamı oyun süreci içinde canlı Lua enjeksiyonu ile çalışır: tıklama yok, makro yok, OCR yok.

<sub>Hayran projesidir, resmi bir bağlantısı yoktur. *Last Z: Survival Shooter* yayıncısının ticari markasıdır; burada oyun varlıkları kullanılmaz.</sub>

🌐 **Dil seçicili dokümantasyon sitesi**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Bir çevrimiçi oyunu otomatikleştirmek Hizmet Şartlarını (ToS) ihlal edebilir.
> Kullanım sorumluluğu size aittir — bu proje **tekrarlayan günlük tıklamaları azaltmak ve ittifak yöneticilerinin topluluğu yönetmesine yardımcı olmak** için yapılmıştır.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## Özellikler

| | |
|---|---|
| **`daily`** | Tam günlük rutin: teknoloji bağışı, ittifak yardımı, posta (18 grup), görevler, aktivite, hediyeler, VIP, savaş bileti, PVE, kaynak & yakıt toplama, radar etkinlikleri |
| **`watch`** | 7/24 daemon: her 45 sn yeni yardımlar · biten radarlar · posta · hediyeler · **hastane toplu iyileştirme** · **ödül pencerelerini kapatma** · **resmi haberler & hediye kodları** · **saldırı uyarısı** (Windows bildirimi + alarm sesi). Olay tabanlı kuyruklar (<1 sn) + 60 sn yedek kontrol |
| **`dashboard`** | Masaüstü paneli (`lastz-companion.exe`): **Status** (oyun, watch, ittifak, oyuncu, çevrimiçi, bugünkü VS), **Activity** (canlı çevrimiçi), **Reports** (Güç, Öldürme, Haftalık/Günlük Katkı, HQ, Rütbe & VS — **ISO hafta seçici**, arama, farm filtresi ve `lastz.db` üzerinden **CSV dışa aktarma**), **Logs** ve üstte **hızlı dil seçici `🌐 EN / ES / Auto`** |
| **`chatbot`** | İttifak sohbetini + R4/R5 yönetici odasını izler; oyun sorularını yerel LLM (`LM Studio`, `game_knowledge.md`) ile yanıtlar. Günlük **VS brifingi** otomatik yayınlanır |
| **`rank`** | 4 ittifak sıralama sekmesi (güç, öldürme, günlük/haftalık katkı) + üye listesi — **OCR olmadan kesin sunucu verisi**, her ~30 dk SQLite (`lastz.db`) içine kaydedilir |
| **`do`** | **Doğal dil → oyun içi Lua.** LLM belgelenmiş API'yi (`bot/game_api.md`) okuyup kodu üretir ve çalıştırır |
| **`presencia`** | Çevrimiçi gözlemci: kim ne zaman çevrimiçi → ittifak saat dilimi ve aktivite haritası |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion özeti">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="lastz-companion paneli">
</p>

## Hızlı Başlangıç

### 1. Windows Kurulum Dosyası (önerilen — Python gerekmez)
1. En son sürümden [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (veya taşınabilir `lastz-companion.zip`) dosyasını indirin.
2. Kurun ve oyun (`Survival.exe`) açıkken **lastz-companion** uygulamasını başlatın.
3. Üstteki **`🌐 EN / ES / Auto`** ile dili tek tıkla değiştirin veya alttaki **Settings** düğmesinden sohbet botu, LLM, `heal_speedup` ve `donate_gold_cap` (F2P güvenliği için varsayılan **`0`** elmas/gün) ayarlarını yapın.

> **Antivirüs/SmartScreen**: süreç enjeksiyonu (Frida) sezgisel uyarı verebilir. Tüm kod açık kaynak ve denetlenebilirdir. Ayrıntılar [Wiki SSS](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ) sayfasında.

### 2. Kaynak Koddan (Geliştiriciler)
[`install.bat`](install.bat) dosyasına çift tıklayın — Python'u (gerekirse `winget` ile) ve `frida`'yı kurar:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # tam günlük rutin
python -u lastz_agent.py watch        # otonom daemon
python -u dashboard.py                # görsel panel
```

## Tam Dokümantasyon ve Wiki

- [Wiki (rehberler & SSS)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.tr)
- Teknik referans: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## Geliştirici ve Lisans

Açık kaynaklı topluluk projesi. Lisans: **MIT**.
