<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <b>Indonesia</b> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Kopilot kamu untuk Last Z: Survival Shooter** — bot rutinitas, alat manajemen aliansi, dan chatbot LLM lokal. Semuanya berjalan lewat injeksi Lua langsung di proses game: tanpa klik, tanpa makro, tanpa OCR.

<sub>Proyek penggemar, tidak berafiliasi. *Last Z: Survival Shooter* adalah merek dagang penerbitnya; tidak ada aset game yang digunakan di sini.</sub>

🌐 **Situs dokumentasi dengan pemilih bahasa**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Mengotomatiskan game online dapat melanggar Ketentuan Layanan (ToS).
> Gunakan dengan risiko sendiri — proyek ini dibuat untuk **mengurangi klik harian yang berulang dan membantu pengurus aliansi mengelola komunitasnya**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## Fitur Utama

| | |
|---|---|
| **`daily`** | Rutinitas harian lengkap: donasi tech, bantu sekutu, surat (18 grup), misi, aktivitas, hadiah, VIP, battle pass, PVE, panen sumber daya & bahan bakar, event radar |
| **`watch`** | Daemon 24/7: tiap 45 detik bantu sekutu · klaim radar selesai · surat · hadiah · **penyembuhan rumah sakit bertahap** · **menutup popup hadiah** · **berita resmi & kode hadiah** · **peringatan serangan masuk** (notifikasi Windows + suara). Antrean berbasis event (<1 detik) + sapuan cadangan 60 detik |
| **`dashboard`** | Panel desktop (`lastz-companion.exe`): **Status** (game, watch, aliansi, pemain, online, VS hari ini), **Activity** (kehadiran langsung), **Reports** (Power, Kills, Kontribusi Mingguan/Harian, HQ, Rank & VS dengan **pemilih minggu ISO**, pencarian, filter farm & **Export CSV** dari `lastz.db`), **Logs**, dan **pemilih bahasa cepat `🌐 EN / ES / Auto`** |
| **`chatbot`** | Memantau chat aliansi + ruang perwira R4/R5; menjawab pertanyaan game dengan LLM lokal (`LM Studio`, `game_knowledge.md`). **Briefing VS harian** otomatis |
| **`rank`** | 4 tabel peringkat aliansi (power, kills, kontribusi harian/mingguan) + daftar anggota — **data server akurat tanpa OCR**, tersimpan otomatis tiap ~30 menit ke SQLite (`lastz.db`) |
| **`do`** | **Bahasa alami → Lua di dalam game.** LLM membaca API terdokumentasi (`bot/game_api.md`), membuat kode dan menjalankannya |
| **`presencia`** | Pengamat kehadiran: siapa online dan kapan → peta zona waktu dan aktivitas aliansi |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="Ringkasan lastz-companion">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="Dashboard lastz-companion">
</p>

## Mulai Cepat

### 1. Installer Windows (direkomendasikan — tanpa Python)
1. Unduh [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (atau ZIP portabel `lastz-companion.zip`) dari Release terbaru.
2. Instal lalu buka **lastz-companion** saat game (`Survival.exe`) sedang berjalan.
3. Ubah bahasa lewat dropdown **`🌐 EN / ES / Auto`** di bagian atas, atau klik **Settings** di bawah (mode chatbot, LLM, `heal_speedup`, `donate_gold_cap` default **`0`** berlian/hari agar aman bagi F2P).

> **Antivirus/SmartScreen**: injeksi proses (Frida) terkadang memicu peringatan heuristik. Seluruh kode sumber terbuka dan dapat diaudit. Detail di [FAQ Wiki](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Dari Kode Sumber (Developer)
Klik ganda [`install.bat`](install.bat) — otomatis memasang Python (via `winget` jika belum ada) dan `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # rutinitas harian
python -u lastz_agent.py watch        # daemon otomatis
python -u dashboard.py                # panel visual
```

## Dokumentasi Lengkap & Wiki

- [Wiki (panduan & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.id)
- Referensi teknis: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## Penulis & Lisensi

Proyek komunitas sumber terbuka. Lisensi: **MIT**.
