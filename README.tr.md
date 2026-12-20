<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <b>Türkçe</b> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **Hayran projesi — Florere Game ile bağlantısı yoktur.** Last Z®
> sahiplerinin tescilli markasıdır. Bu repo oyun varlığı kullanmaz.

**Last Z: Survival Shooter için bot** — oyun istemcisiyle (Windows)
birlikte PC'de çalışır. Günlük rutini otomatikleştirir, ittifak sohbetinde
soruları yanıtlar ve resmi haberleri paylaşır — 7/24.

🌐 [English](README.md) · [Español](README.es.md) ·
[Português](README.pt.md) · [Tiếng Việt](README.vi.md) · **Türkçe** ·
[Bahasa Indonesia](README.id.md) · [Deutsch](README.de.md) ·
[Français](README.fr.md) · [Русский](README.ru.md) ·
[한국어](README.ko.md) · [](README.ja.md) · [](README.zh-CN.md)

## Ne yapar

| Komut | Açıklama |
|-------|----------|
| **`daily`** | Tam rutin: tech bağışı, ittifak yardımı, posta, görevler, VIP, savaş bileti, radar, kaynak + yakıt toplama |
| **`watch`** | Otonom daemon — oyun açıkken çalışır: üyelere yardım, ödülleri toplar, hastaneyi iyileştirir, popup kapatır |
| **Chatbot** | İttifak sohbetinde oyun sorularını yanıtlar (`auto` kendi cevaplar / `suggest` önerir / `off`) |
| **Haberler** | Resmi duyuruları ve hediye kodlarını ittifak panosuna ~8 dk'da bir yazar |
| **VS brifingi** | Günlük VS Duel hatırlatması panoda |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | Tekil komutlar |
| **`say`/`chat`** | İttifak sohbetini oku ve mesaj gönder |

## Kurulum (tek tık)

**Gereken**: Windows 10/11 + açık oyun istemcisi (Survival.exe).

1. ZIP'i indir: bu sayfadaki yeşil **Code → Download ZIP**, arşivi çıkar
2. `install.bat`'a **çift tıkla** — Python eksikse kendi kurar
   (`winget` ile, dokunmadan), bağımlılıkları kurar ve Windows ile
   başlatmayı sorar
3. Bitti — oyun açıkken dene:

```bash
cd bot
python -u lastz_agent.py daily    # tam rutin
python -u lastz_agent.py watch    # otonom daemon
python -u auto_bot.py             # ya da: oyunu izleyip watch'u kendisi açar
```

## 7/24 çalışma

```
Windows açılır → auto_bot.py her 10 sn'de Survival.exe arar
  oyun açılır  → watch başlar (claims 45sn + chat 15sn + kuyruklar + hastane)
  oyun kapanır → watch durur, izleme sürer
log: %TEMP%\lastz_auto_bot.log
```

Bot çalışmıyorsa: `bot\auto_bot.bat`'a çift tıkla.

## Tam dokümantasyon

Teknik detaylar (dahili oyun API'si, gelişmiş komutlar, sıralama
hattı): [README.md](README.md) (İngilizce) · [README.es.md](README.es.md)
(İspanyolca).

## Yazar

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — OMEGA ittifakı R4, bölge #789. Topluluktan, topluluk için.
