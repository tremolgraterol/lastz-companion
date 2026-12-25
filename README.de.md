<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <b>Deutsch</b> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Dein Copilot für Last Z: Survival Shooter** — Routine-Bot, Allianz-Management-Tools und lokaler LLM-Chatbot. Alles per Live-Lua-Injektion direkt im Spielprozess: keine Klicks, keine Makros, kein OCR.

<sub>Fan-Projekt, nicht affiliiert. *Last Z: Survival Shooter* ist eine Marke des Herausgebers; hier werden keine Spiel-Assets verwendet.</sub>

🌐 **Dokumentationsseite mit Sprachauswahl**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Das Automatisieren eines Online-Spiels kann gegen dessen Nutzungsbedingungen (ToS) verstoßen.
> Nutzung auf eigene Gefahr — dieses Projekt dient dazu, **wiederkehrende tägliche Klicks zu reduzieren und Allianz-Offizieren bei der Verwaltung ihrer Community zu helfen**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)

---

## Was es kann

| | |
|---|---|
| **`daily`** | Komplette Tagesroutine: Tech-Spenden, Allianzhilfe, Post (18 Gruppen), Quests, Aktivität, Geschenke, VIP, Battle Pass, PVE, Ressourcen & Treibstoff, Radar-Events |
| **`watch`** | 24/7-Daemon: alle 45s neue Hilfen · fertige Radare · Post · Geschenke · **Krankenhaus-Heilung in Stapeln** · **schließt Belohnungs-Popups** · **offizielle News & Gift-Codes** · **Angriffsalarm** (Windows-Benachrichtigung + Ton). Event-gesteuerte Warteschlangen (<1s) + 60s-Fallback |
| **`dashboard`** | Desktop-Panel (`lastz-companion.exe`): **Status** (Spiel, Watch, Allianz, Spieler, Online, VS heute), **Aktivität** (Live-Präsenz), **Berichte / Reports** (Macht, Kills, Wochen-/Tagesbeitrag, HQ, Rang & VS mit **ISO-Wochenauswahl**, Suche, Farm-Filter & **CSV-Export** aus `lastz.db`), **Logs** und **Schnell-Sprachumschalter `🌐 EN / ES / Auto`** |
| **`chatbot`** | Liest Allianz-Chat + R4/R5-Offiziersraum; beantwortet Spielfragen mit lokalem LLM (`LM Studio`, `game_knowledge.md`). Tägliches **VS-Briefing** automatisch im Chat |
| **`rank`** | Alle 4 Allianz-Ranglisten (Macht, Kills, Tages-/Wochenbeitrag) + Roster — **exakte Serverdaten, kein OCR**, automatisch alle ~30 Min in SQLite (`lastz.db`) gespeichert |
| **`do`** | **Natürliche Sprache → Lua im Spiel.** Das LLM nutzt die dokumentierte API (`bot/game_api.md`), generiert Code und führt ihn aus |
| **`presencia`** | Präsenz-Beobachter: wer wann online ist → Zeitzonen-Karte und Aktivitätsanalyse deiner Allianz |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion Übersicht">
</p>

<p align="center">
  <img src="img/dashboard-status.png" width="760" alt="lastz-companion Dashboard">
</p>

## Schnellstart

### 1. Windows-Installer (empfohlen — kein Python nötig)
1. Lade [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (oder die portable `lastz-companion.zip`) aus dem neuesten Release herunter.
2. Installieren und **lastz-companion** starten (das Spiel `Survival.exe` muss geöffnet sein).
3. Sprache direkt oben über **`🌐 EN / ES / Auto`** wechseln oder **Settings** unten öffnen (Chatbot-Modus, LLM, `heal_speedup`, `donate_gold_cap` standardmäßig **`0`** Diamanten/Tag für F2P-Sicherheit).

> **Antivirus/SmartScreen**: Prozess-Injektion (Frida) kann Heuristiken auslösen. Der gesamte Code ist Open Source und überprüfbar. Details im [Wiki-FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Aus dem Quellcode (Entwickler)
Doppelklick auf [`install.bat`](install.bat) — installiert Python (falls nötig via `winget`) und `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # Tagesroutine
python -u lastz_agent.py watch        # Autonomer Daemon
python -u dashboard.py                # Visuelles Panel
```

## Vollständige Dokumentation & Wiki

- [Wiki (alle Themen & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.de)
- Technische Referenz: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [`bot/game_api.md`](bot/game_api.md)

## Autor & Lizenz

Open-Source-Community-Projekt. Lizenz: **MIT**.
