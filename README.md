<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><b>English</b> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Your copilot for Last Z: Survival Shooter** — a routine bot, alliance
management suite, private research advisor, isolated server Intel module, and
local-LLM chatbot. Driven by live Lua instrumentation inside the game process:
no clicks, no macros, no OCR.

<sub>Fan project, not affiliated. *Last Z: Survival Shooter* is a trademark
of its publisher; no game assets are used here.</sub>

🌐 **Docs site with language switcher**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/) ·
💬 **[Community & Support (Discussions)](https://github.com/tremolgraterol/lastz-companion/discussions)**

> Automating an online game may violate its Terms of Service.
> Use at your own risk — this project is built to **reduce repetitive daily
> clicks and help alliance officers (R4/R5) manage their community**.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Frida](https://img.shields.io/badge/Frida-instrumentation-E95420)
![LLM](https://img.shields.io/badge/LLM-local%20(LM%20Studio)-6B4FBB)
![License](https://img.shields.io/badge/License-GPLv3-blue)
[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

---

## What it does

| Module | Summary |
|---|---|
| **`daily` & `watch`** | 24/7 autonomous routine: tech donations (`donate_gold_cap=0` F2P safe), ally help, 18-group mail, quests, gifts, VIP, battle pass, PVE, resources, radar claims, **event-driven hospital batch healing**, reward modal cleanup, official news & gift codes, and incoming attack Windows alerts |
| **`dashboard`** | Native desktop app (`lastz-companion.exe`) with **`🎨` seasonal themes (`❄ S2 Everfrost` / `Classic`)**: **Status** (KPIs `#rank/N`, live **VS Duel** bar + Top 5, clickable Alliance Health), **Activity** (live presence & hours), **Reports** (clickable KPI filters incl. **Former** members, `Score 0–100`, deltas, interactive **Player Detail Card**, ISO weeks & CSV export), **Tech** (private 21-branch advisor with **5 clickable KPI cards** & progress bars), **Intel**, **Logs**, **About** & **Settings** (automatic weekly SQLite backups & restore) |
| **`🛰 Intel`** | **100% isolated scouting module** (zero Frida, zero chat link, separate `intel_cache.db`, works with game closed) powered by the official **Last Z Radar API v1**: **S2 Threat Tiers (`S/A/B/C` + `★ Your Srv`)**, ~82% quota savings (`30d` cold cache + `⚡ Competitive` + batch tags), full Alliance Dossiers (HQ bands, 4 squads, troops, Hive coords, HTML/CSV export) & read-only **3-Way Applicant Screening (`🧾 Applies`)** |
| **`chatbot`** | Multilingual local-LLM (`LM Studio`) + editable KB (`game_knowledge.md`), automatic daily VS reminders, and live R4/R5 chat report commands (`!duel`, `!vs`, `!report`, `!top`, `!nooutput`, `!loss`, `!inactive`, `!player`, `!cmds`) |
| **`rank` & `do`** | Exact server-side alliance rankings (no OCR, perfect CJK names) snapshotted every ~30m to SQLite, plus **natural language → Lua** (`do`) powered by [`bot/game_api.md`](bot/game_api.md) |

<p align="center">
  <img src="img/info.jpeg" width="760" alt="lastz-companion overview">
</p>

### Desktop Dashboard (`❄ S2 Everfrost` & `Classic` themes)

<p align="center">
  <img src="img/dashboard-status.png" width="840" alt="lastz-companion — Status">
</p>

| Reports (KPI filters · Score · Deltas · VS) | Tech Advisor (21 branches · KPI filters) |
| :---: | :---: |
| ![Reports](img/dashboard-reports.png) | ![Tech](img/dashboard-tech.png) |
| **Intel (S2 Threat Tiers · Rival Scouting · Applies)** | **Activity (Live Presence · Today / Week / Total)** |
| ![Intel](img/dashboard-intel.png) | ![Activity](img/dashboard-activity.png) |

<sub>All screenshots use anonymized demo data. Switch between <b>❄ S2 Everfrost</b> and <b>Classic</b> themes directly from the header bar — drop new folders under <code>img/themes/</code> for future seasons.</sub>

---

## Quick start

### 1. Windows Installer (recommended — zero prerequisites)
Download [`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest) (or portable `lastz-companion.zip`) from the latest Release. Bundles Python, Frida, SQLite, and the game agent — **no Python, Node, or Git needed**. Installs per-user (no Admin), preserves `config.json` and `ranking/lastz.db` on upgrade, and supports **`🌐 EN / ES / Auto`** + **`🎨 S2 Everfrost / Classic`** directly from the header bar.

> **Clean PC notes:**
> - **LM Studio is optional:** all automation, alerts, reports, Intel, and quick KB replies work out of the box without it.
> - **Same privilege level:** run `Survival.exe` and `lastz-companion.exe` under the same user level.
> - **Antivirus/SmartScreen:** official Release binaries are **Authenticode-signed and malware-scanned via SignPath**, though Frida instrumentation may trigger a first-run heuristic prompt. All code is open and auditable — see the [Wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

### 2. From source (developers)
Double-click [`install.bat`](install.bat) (auto-installs Python via `winget` if missing + `frida`), or manually:

```bash
pip install frida
cd bot
python -u lastz_agent.py daily        # full daily routine
python -u lastz_agent.py watch        # 24/7 autonomous daemon
python -u dashboard.py                # visual desktop panel
```

---

## Documentation

Technical documentation is organized by topic under **`docs/`** (also browsable on the [Docs site](https://tremolgraterol.github.io/lastz-companion/) and [Wiki](https://github.com/tremolgraterol/lastz-companion/wiki)):

| Guide | What's inside |
|---|---|
| **[Architecture & Internals](docs/ARCHITECTURE.md)** | Interactive **Mermaid architecture diagram**, 5-layer 24/7 runtime model, Frida/Lua transport, repository layout, modular seasonal themes & automatic SQLite backups |
| **[Intel & Applicant Screening](docs/INTEL.md)** | Isolated `🛰 Intel` module, free Last Z Radar API v1 setup, S2 Threat Tiers (`S/A/B/C`), ~82% quota-saving workflows, Alliance Dossiers & read-only 3-Way Applicant Screening |
| **[Chatbot & Scoring (0–100)](docs/CHATBOT_AND_SCORING.md)** | Local LLM + RAG chatbot, all `!duel` / `!report` / `!vs` chat commands, exact `0–100` Score formula, war protection & former-member tracking |
| **[CLI & Automation Reference](docs/CLI_AND_AUTOMATION.md)** | Complete CLI reference (`daily`, `watch`, `do`, `heal`, `rank`, `presencia`, `exloc`, `tech`), natural-language `do` examples & event-driven hospital auto-heal |
| **[Internal Game API](bot/game_api.md)** | Verified `DataCenter` managers, `SFSNetwork`/`MsgDefines` schemas, enums & contributor pitfalls |
| **[Changelog](CHANGELOG.md)** | Full release history |

---

## Support the project & Custom Alliance Themes

**lastz-companion** is and will remain **100% free and open-source (GPL-3.0)**.
If it saves you and your R4/R5 team hours every week, you can support ongoing
development via **[Ko-fi](https://ko-fi.com/tr3w0l)**, **[PayPal](https://paypal.me/jagmediaserv)**,
or **[Binance Pay](https://app.binance.com/uni-qr/FNRs2Xz9)** (ID: `229027053`, 0% fee):

- **Goals:** Windows installer signing & CI maintenance, new seasonal UI packs (Season 3 / Season 4), additional UI languages, and richer R4/R5 analytics.
- **Supporter perks (optional, zero paywalls):** priority feature requests & early beta builds, **custom alliance theme packs** (`img/themes/` with your alliance's colors & banner), and 1-on-1 setup help for R4/R5 officers.

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

<details>
<summary>📱 Scan Binance Pay QR (ID: <code>229027053</code>)</summary>
<p align="center">
  <a href="https://app.binance.com/uni-qr/FNRs2Xz9"><img src="img/binance-pay-qr.jpeg?v=2" width="220" alt="Binance Pay QR — ID 229027053"></a>
</p>
</details>

## Game links

- **Official site:** https://last-z.com/#/es/home
- **PC installer:** https://bucket.last-z.com/LastZ_Setup_70.exe
- **Reference guides & calculators:** https://lastz.gg · https://lastzguides.com · **StressWar Planner:** https://lastz.stresswar.com · **Last Z Radar API:** https://api.lastzradar.com

## Author & License

Open-source community project — **GPL-3.0 License**. Use it, adapt it, share it.
