<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <b>Deutsch</b> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Dein Copilot für Last Z: Survival Shooter** — Routine-Bot, Allianz-Management-Tools, privater Forschungsberater, isoliertes Server-Intel und ein lokaler LLM-Chatbot. Alles per Live-Lua-Injektion direkt im Spielprozess: ohne Klicks, ohne Makros, ohne OCR.

<sub>Fan-Projekt, nicht affiliiert. *Last Z: Survival Shooter* ist eine Marke des jeweiligen Herausgebers; es werden keine Spiel-Assets verwendet.</sub>

🌐 **Dokumentationsseite mit Sprachauswahl**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Das Automatisieren eines Online-Spiels kann gegen dessen Nutzungsbedingungen (ToS) verstoßen.
> Nutzung auf eigene Gefahr — dieses Projekt dient dazu, **repetitive tägliche Klicks zu reduzieren und Allianz-Offizieren (R4/R5) bei der Verwaltung ihrer Gemeinschaft zu helfen**.

[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest) [![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## Funktionen

| | |
|---|---|
| **`daily`** | Komplette Tagesroutine: Tech-Spenden, Allianzhilfe, Post (18 Gruppen), Quests, Aktivität, Geschenke, VIP, Battle Pass, PVE, Ressourcen & Treibstoff, Radar-Ereignisse |
| **`watch`** | 24/7-Daemon: alle 45s neue Hilfen · fertige Radare · Post · Geschenke · **Krankenhaus-Stapelheilung (~2h)** · **schließt Belohnungs-Popups** · **offizielle News & Geschenkcodes** · **Angriffswarnungen** (Windows-Benachrichtigung + Alarmton). Warteschlangen reagieren ereignisgesteuert (<1s) + 60s-Fallback |
| **`dashboard`** | Desktop-Panel (`lastz-companion.exe`, mit `📌`-Pin und **`🎨` Saison-Themes `❄ S2 Everfrost` / `Classic`**): **Status** (Allianz-KPIs `#Rang/N`, Live-**VS-Duell-Balken** + Top 5, klickbare **Allianz-Gesundheit** + Live-Events), **Activity** (Live-Präsenz mit Heute/Woche/Gesamt-Stunden), **Reports** (klickbare KPI-Filter inkl. **Ehemalige**, `Score 0–100`, `ΔPower`, `ΔKills`, `Contrib.`, `VS`, interaktive **Spieler-Detailkarte** per Doppelklick & **CSV-Export**), **Tech** (privater Berater für alle 21 Zweige mit **5 klickbaren KPI-Karten** & Fortschrittsbalken — niemals im Chat), **Intel** (isoliertes Scouting + Bewerber-Check), **Logs**, **About** & grafische **Settings** |
| **`🛰 Intel`** | **100 % isoliertes Scouting-Modul** über die offizielle [Last Z Radar API v1](https://api.lastzradar.com/) (kein Frida, keine Chat-Verbindung, eigener SQLite-Cache `intel_cache.db`, funktioniert auch bei geschlossenem Spiel): **S2-Bedrohungsstufen (`S / A / B / C` + `★ Dein Server`)**, 30-Tage-Cold-Cache & **`⚡ Competitive`** (~82 % Kontingent-Ersparnis), Allianz-Dossiers (HQ-Verteilung, Truppentypen, 4 Trupps, Hive-Koordinaten, Live-Map) & **3-Quellen-Bewerber-Screening (`🧾 Applies`, 100 % schreibgeschützt)** inkl. **`⚡ Cache only (0 req)`** |
| **`chatbot`** | Überwacht Allianz-Chat + R4/R5-Offiziersraum; beantwortet Spielfragen per lokalem LLM (`LM Studio`, `game_knowledge.md`, mehrsprachig auch ohne `?`). Automatische **tägliche VS-Erinnerungen** + Live-Chat-Berichte (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player <Name>`, `!cmds`) |
| **`rank`** | Alle 4 Allianz-Ranglisten (Macht, Kills, tägliche/wöchentliche Spenden) + Mitgliederliste — **exakte Serverdaten ohne OCR**, automatisch alle ~30 Min. in SQLite (`ranking/lastz.db`) mit **automatischem wöchentlichem Backup** (`ranking/backups/`) |
| **`do`** | **Natürliche Sprache → Lua im Spiel.** Das LLM liest die dokumentierte API (`bot/game_api.md`), erzeugt den Code und führt ihn aus |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion Übersicht">
</p>

### Desktop-Dashboard (`❄ S2 Everfrost` & `Classic` Themes)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="lastz-companion — Status">
</p>

| Reports (KPI-Filter · Score · Deltas · VS) | Tech-Berater (21 Zweige · KPI-Filter) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (S2-Stufen · Rivalen-Scouting · Bewerber)** | **Activity (Live-Präsenz · Stunden)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>Alle Screenshots verwenden anonymisierte Demodaten. Wechsel zwischen <b>❄ S2 Everfrost</b> und <b>Classic</b> direkt in der Kopfleiste — neue Saison-Pakete einfach in <code>img/themes/</code> ablegen.</sub>

## Schnellstart

### 1. Windows-Installer (empfohlen — kein Python nötig)
1. Lade [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (oder das portable `lastz-companion.zip`) aus dem neuesten Release herunter.
2. Installiere und starte **lastz-companion** bei geöffnetem Spiel (`Survival.exe`). `config.json` und `ranking/lastz.db` bleiben bei Updates erhalten.
3. Stelle Sprache (**`🌐 EN / ES / Auto`**) und Theme (**`🎨 S2 Everfrost / Classic`**) in der Kopfleiste ein. In **Settings** findest du Chatbot-Modus, LLM, `heal_speedup`, `donate_gold_cap` (standardmäßig **`0`** Diamanten/Tag für F2P), die private **Last Z Radar API Key** (nur lokal in `config.local.json`) sowie **Datenbank-Backup & Wiederherstellung**.

> **Antivirus/SmartScreen**: Offizielle Releases sind **Authenticode-signiert via SignPath**, dennoch kann Frida-Injektion beim ersten Start eine Heuristik-Meldung auslösen. Der gesamte Code ist Open Source und prüfbar. Details in der [Wiki-FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. Aus dem Quellcode (Entwickler)
Doppelklick auf [`install.bat`](install.bat) — installiert Python (falls nötig via `winget`) und `frida`:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # komplette Tagesroutine
python -u lastz_agent.py watch        # autonomer 24/7-Daemon
python -u dashboard.py                # visuelles Desktop-Panel
```

## Score-Methodik (0–100) & Intel-Kurzüberblick

- **Fairer Score (`0–100`):** `Score = (Output × 0.85) + (Effektive Aktivität × 0.15)` — Perzentile ohne Farm-Accounts (VS Woche 25, Spenden Woche 22, `ΔKills` 15, `ΔPower` 10, Spenden Tag 8, VS 4 Wochen 5) mit **Kriegsschutz** bei Machtverlust im Kampf; AFK-Onlinezeit ohne Output ergibt `0` Punkte.
- **Last Z Radar Intel (`🛰 Intel`):** Kostenlosen API-Key unter `https://api.lastzradar.com/` erzeugen und in **🛰 Intel → 🔑 Key** speichern (`1.000 Req/Tag` gratis). **`⚡ Competitive`** spart ~82 % Kontingent; **`🧾 Applies`** prüft Bewerber rein lesend gegen Spiel + Radar + `lastz.db`.

## Vollständige Dokumentation & Wiki

- [Wiki (alle Themen & FAQ)](https://github.com/tremolgraterol/lastz-companion/wiki/Home.de)
- Vollständige technische Referenz: [README.md](README.md) (EN) · [README.es.md](README.es.md) (ES) · [Architecture](docs/ARCHITECTURE.md) · [Intel](docs/INTEL.md) · [Chatbot & Score](docs/CHATBOT_AND_SCORING.md) · [CLI](docs/CLI_AND_AUTOMATION.md) · [`bot/game_api.md`](bot/game_api.md)

## Autor & Lizenz

Open-Source-Community-Projekt. Lizenz: **GPL-3.0**.
