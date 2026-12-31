<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <b>Indonesia</b> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Kopilot untuk Last Z: Survival Shooter** — bot rutinitas harian, manajemen aliansi, penasihat riset pribadi, modul Intel server terisolasi, dan chatbot LLM lokal. Semuanya berjalan melalui injeksi Lua langsung di dalam proses game: tanpa klik, tanpa makro, tanpa OCR.

<sub>Proyek penggemar, tidak berafiliasi. *Last Z: Survival Shooter* adalah merek dagang penerbitnya; tidak ada aset game yang digunakan di sini.</sub>

🌐 **Situs dokumentasi dengan pemilih bahasa**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Mengotomatiskan game online dapat melanggar Ketentuan Layanan (ToS).
> Gunakan atas risiko sendiri — proyek ini dibuat untuk **mengurangi klik harian yang berulang dan membantu perwira aliansi (R4/R5) mengelola komunitas mereka**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Fitur Utama

| | |
|---|---|
| **`daily`** | Rutinitas harian lengkap: donasi teknologi, bantuan sekutu, surat (18 grup), misi harian, aktivitas, hadiah aliansi, VIP, battle pass, PVE, panen sumber daya & bahan bakar, event radar |
| **`watch`** | Daemon 24/7: tiap 45d bantuan baru · radar selesai · surat · hadiah · **penyembuhan rumah sakit per batch (~2j)** · **tutup popup hadiah otomatis** · **berita resmi & kode hadiah** · **peringatan serangan masuk** (notifikasi Windows + suara alarm). Antrean berbasis event (<1d) + cadangan 60d |
| **`dashboard`** | Panel desktop (`lastz-companion.exe`, pin opsional `📌` & **pemilih tema musiman `🎨 ❄ S2 Everfrost` / `Classic`**): **Status** (KPI aliansi `#peringkat/N`, bar **Duel VS Hari Ini** + Top 5, kartu **Kesehatan Aliansi** + log live), **Activity** (kehadiran online Hari Ini/Minggu/Total), **Reports** (filter KPI dapat diklik termasuk **Mantan Anggota**, `Score 0–100`, `ΔPower`, `ΔKills`, `Contrib.`, `VS`, **Kartu Detail Pemain** via klik ganda & **Ekspor CSV**), **Tech** (penasihat pribadi 21 cabang riset dengan **5 kartu KPI** & bar progres — tidak pernah dikirim ke chat), **Intel** (scouting rival + penyaringan pelamar), **Logs**, **About** & **Settings** |
| **`🛰 Intel`** | **Modul intelijen 100% terisolasi** menggunakan [Last Z Radar API v1 resmi](https://api.lastzradar.com/) (tanpa Frida, tanpa koneksi chat, cache SQLite terpisah `intel_cache.db`, tetap berjalan saat game ditutup): **Tier Ancaman S2 (`S / A / B / C` + `★ Server Anda`)**, cache dingin 30 hari & tombol **`⚡ Competitive`** (hemat ~82% kuota), dossier aliansi (distribusi HQ, tipe pasukan, 4 squad, koordinat Hive, peta live) & **Penyaringan Pelamar 3 Sumber (`🧾 Applies`, 100% baca-saja)** termasuk mode **`⚡ Cache only (0 req)`** |
| **`chatbot`** | Memantau chat aliansi + ruang perwira R4/R5; menjawab pertanyaan game dengan LLM lokal (`LM Studio`, `game_knowledge.md`, multibahasa tanpa `?`). **Pengingat VS harian** otomatis + laporan chat langsung (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <nama>`, `!cmds`) |
| **`rank`** | Ke-4 tab peringkat aliansi (power, kills, kontribusi harian/mingguan) + daftar anggota — **data server akurat tanpa OCR**, disimpan otomatis tiap ~30 menit ke SQLite (`ranking/lastz.db`) dengan **backup mingguan otomatis** (`ranking/backups/`) |
| **`do`** | **Bahasa alami → Lua di dalam game.** LLM membaca API terdokumentasi (`bot/game_api.md`), membuat kode, dan menjalankannya |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Ringkasan lastz-companion">
</p>

### Dashboard Desktop (Tema `❄ S2 Everfrost` & `Classic`)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="Dashboard lastz-companion — Status">
</p>

| Reports (Filter KPI · Score · Delta · VS) | Penasihat Tech (21 cabang · Filter KPI) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (Tier S2 · Scouting · Pelamar)** | **Activity (Kehadiran Live · Jam Online)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>Semua tangkapan layar menggunakan data demo anonim. Beralih antara tema <b>❄ S2 Everfrost</b> dan <b>Classic</b> langsung dari bilah atas — cukup tambahkan folder baru di <code>img/themes/</code> untuk musim mendatang.</sub>

## Mulai Cepat

### 1. Installer Windows (direkomendasikan — tanpa Python)
1. Unduh [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (atau ZIP portabel `lastz-companion.zip`) dari Release terbaru.
2. Instal dan jalankan **lastz-companion** saat game (`Survival.exe`) terbuka. File `config.json` dan `ranking/lastz.db` tetap aman saat pembaruan.
3. Atur bahasa (**`🌐 EN / ES / Auto`**) dan tema (**`🎨 S2 Everfrost / Classic`**) di bilah atas. Buka **Settings** untuk mode chatbot, LLM, `heal_speedup`, `donate_gold_cap` (default **`0`** berlian/hari untuk F2P), **API Key Last Z Radar** (disimpan hanya di `config.local.json`), serta **Backup & Pulihkan SQLite**.

> **Antivirus/SmartScreen**: Rilis resmi **ditandatangani Authenticode melalui SignPath**, namun injeksi Frida terkadang memicu peringatan heuristik saat pertama kali dijalankan. Semua kode bersifat open-source dan dapat diaudit. Detail di [FAQ Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Dari Kode Sumber (Pengembang)
Klik ganda [`install.bat`](install.bat) — otomatis menginstal Python (jika belum ada via `winget`) dan `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # rutinitas harian lengkap
python -u lastz_agent.py watch        # daemon otomatis 24/7
python -u dashboard.py                # panel desktop visual
```

## Metodologi Score (0–100) & Ringkasan Intel

- **Score Adil (`0–100`):** `Score = (Output × 0.85) + (Aktivitas Efektif × 0.15)` — persentil akun utama (farm dikecualikan: VS mingguan 25, Kontrib mingguan 22, `ΔKills` 15, `ΔPower` 10, Kontrib harian 8, VS 4 minggu 5) dengan **perlindungan perang**; online AFK tanpa output bernilai `0` poin.
- **Last Z Radar Intel (`🛰 Intel`):** Buat API key gratis di `https://api.lastzradar.com/` (`1.000 req/hari` gratis) dan simpan di **🛰 Intel → 🔑 Key**. **`⚡ Competitive`** menghemat ~82% kuota; **`🧾 Applies`** memeriksa pelamar secara baca-saja dari Game + Radar + `lastz.db`.

## Dokumentasi Lengkap & Wiki

- [Wiki (panduan & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.id)
- Referensi teknis lengkap: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## Penulis & Lisensi

Proyek komunitas open-source. Lisensi: **GPL-3.0**.
