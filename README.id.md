<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <b>Indonesia</b> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **Proyek fan — tidak berafiliasi dengan Florere Game.** Last Z® adalah
> merek dagang pemiliknya. Repo ini tidak memakai aset game.

**Bot untuk Last Z: Survival Shooter** berjalan di PC bersama client game
(Windows). Mengotomatisasi rutinitas harian, menjawab pertanyaan di chat
aliansi, dan memposting berita resmi — 24/7.

🌐 [English](README.md) · [Español](README.es.md) ·
[Português](README.pt.md) · [Tiếng Việt](README.vi.md) ·
[Türkçe](README.tr.md) · **Bahasa Indonesia** · [Deutsch](README.de.md) ·
[Français](README.fr.md) · [Русский](README.ru.md) ·
[한국어](README.ko.md) · [](README.ja.md) · [](README.zh-CN.md)

## Fitur

| Perintah | Deskripsi |
|----------|-----------|
| **`daily`** | Rutinitas lengkap: donasi tech, bantu aliansi, mail, quest, VIP, battle pass, radar, kumpulkan sumber daya + bahan bakar |
| **`watch`** | Daemon otonom — berjalan selama game terbuka: bantu anggota, klaim hadiah, sembuhkan rumah sakit, tutup popup |
| **Chatbot** | Menjawab pertanyaan game di chat aliansi (`auto` menjawab sendiri / `suggest` menyarankan / `off`) |
| **Berita** | Memposting pengumuman resmi + gift code ke papan aliansi ~tiap 8 menit |
| **Briefing VS** | Pengingat harian VS Duel di papan pengumuman |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | Perintah satuan |
| **`say`/`chat`** | Baca dan kirim pesan chat aliansi |

## Instalasi (1 klik)

**Syarat**: Windows 10/11 + client game (Survival.exe) sedang terbuka.

1. Unduh ZIP: tombol hijau **Code → Download ZIP** di halaman ini, lalu ekstrak
2. **Klik dua kali** `install.bat` — Python terinstal otomatis jika belum
   ada (via `winget`, tanpa sentuhan), dependensi dipasang, lalu ditanya
   soal autostart Windows
3. Selesai — dengan game terbuka, coba:

```bash
cd bot
python -u lastz_agent.py daily    # rutinitas lengkap
python -u lastz_agent.py watch    # daemon otonom
python -u auto_bot.py             # atau: pantau game lalu jalankan watch
```

## Berjalan 24/7

```
Windows nyala → auto_bot.py memantau Survival.exe tiap 10 detik
  game buka  → watch jalan (klaim 45d + chat 15d + antrian + rumah sakit)
  game tutup → watch berhenti, pemantauan lanjut
log: %TEMP%\lastz_auto_bot.log
```

Kalau bot tidak jalan: klik dua kali `bot\auto_bot.bat`.

## Dokumentasi lengkap

Detail teknis (API internal game, perintah lanjutan, pipeline ranking):
[README.md](README.md) (Inggris) · [README.es.md](README.es.md)
(Spanyol).

## Pembuat

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — R4 aliansi OMEGA, zona #789. Dari komunitas, untuk komunitas.
