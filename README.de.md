<p align="center"><img src="img/banner.jpeg" alt="lastz-companion" width="900"></p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <b>Deutsch</b> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

> **Fan-Projekt — keine Verbindung zu Florere Game.** Last Z® ist eine
> eingetragene Marke der Inhaber. Dieses Repo nutzt keine Spiel-Assets.

**Bot für Last Z: Survival Shooter** — läuft auf dem PC parallel zum
Spielclient (Windows). Automatisiert die Tagesroutine, beantwortet Fragen
im Allianz-Chat und postet offizielle News — 24/7.

🌐 [English](README.md) · [Español](README.es.md) ·
[Português](README.pt.md) · [Tiếng Việt](README.vi.md) ·
[Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · **Deutsch** ·
[Français](README.fr.md) · [Русский](README.ru.md) ·
[한국어](README.ko.md) · [](README.ja.md) · [](README.zh-CN.md)

## Funktionen

| Befehl | Beschreibung |
|--------|--------------|
| **`daily`** | Komplette Routine: Tech-Spenden, Allianzhilfe, Post, Quests, VIP, Battle Pass, Radar, Ressourcen + Treibstoff einsammeln |
| **`watch`** | Autonomer Daemon — läuft solange das Spiel offen ist: hilft Mitgliedern, sammelt Belohnungen, heilt Krankenhaus, schließt Popups |
| **Chatbot** | Beantwortet Spielfragen im Allianz-Chat (`auto` antwortet selbst / `suggest` schlägt vor / `off`) |
| **News** | Postet offizielle Ankündigungen + Gift-Codes aufs Allianz-Schwarze Brett ~alle 8 Min |
| **VS-Briefing** | Tägliche VS-Duel-Erinnerung im Ankündigungsboard |
| **`status`/`donate`/`helpall`/`mail`/`radar`/`heal`/`gift`** | Einzelbefehle |
| **`say`/`chat`** | Allianz-Chat lesen und Nachrichten senden |

## Installation (1 Klick)

**Voraussetzung**: Windows 10/11 + geöffneter Spielclient (Survival.exe).

1. ZIP laden: grüner Button **Code → Download ZIP** auf dieser Seite, entpacken
2. **Doppelklick** auf `install.bat` — installiert Python selbstständig
   falls es fehlt (per `winget`, ohne Eingriff), richtet Abhängigkeiten
   ein und fragt nach Windows-Autostart
3. Fertig — bei geöffnetem Spiel testen:

```bash
cd bot
python -u lastz_agent.py daily    # komplette Routine
python -u lastz_agent.py watch    # autonomer Daemon
python -u auto_bot.py             # oder: Spiel überwachen und watch starten
```

## 24/7-Betrieb

```
Windows startet → auto_bot.py sucht Survival.exe alle 10s
  Spiel auf   → watch startet (Claims 45s + Chat 15s + Queues + Krankenhaus)
  Spiel zu    → watch gestoppt, Überwachung läuft weiter
log: %TEMP%\lastz_auto_bot.log
```

Falls der Bot nicht läuft: Doppelklick auf `bot\auto_bot.bat`.

## Vollständige Doku

Technische Details (interne Spiel-API, erweiterte Befehle,
Ranking-Pipeline): [README.md](README.md) (Englisch) ·
[README.es.md](README.es.md) (Spanisch).

## Autor

<p align="left"><img src="img/perfil.png" alt="Tr3w0L" width="160"></p>

**Tr3w0L** — R4 der Allianz OMEGA, Zone #789. Von der Community, für die
Community.
