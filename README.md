<p align="center">
  <img src="img/banner.jpeg" width="900" alt="lastz-companion">
</p>

<p class="readme-langs" align="center"><b>English</b> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.fr.md">Français</a> · <a href="README.id.md">Indonesia</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.zh-CN.md">简体中文</a></p>

# lastz-companion

**Your copilot for Last Z: Survival Shooter** — a routine bot, alliance
management tools and an LLM-powered chatbot. All driven by live Lua injection
inside the game process: no clicks, no macros, no OCR.

<sub>Fan project, not affiliated. *Last Z: Survival Shooter* is a trademark
of its publisher; no game assets are used here.</sub>

🌐 **Docs site with language switcher**:
[tremolgraterol.github.io/lastz-companion](https://tremolgraterol.github.io/lastz-companion/)

> Automating an online game may violate its Terms of Service.
> Use at your own risk — this project is built to **reduce repetitive daily
> clicks and help alliance officers manage their community**.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Frida](https://img.shields.io/badge/Frida-instrumentation-E95420)
![LLM](https://img.shields.io/badge/LLM-local%20(LM%20Studio)-6B4FBB)
![License](https://img.shields.io/badge/License-MIT-green)
[![Release](https://img.shields.io/github/v/release/tremolgraterol/lastz-companion?color=blue)](https://github.com/tremolgraterol/lastz-companion/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/tremolgraterol/lastz-companion/total?color=brightgreen)](https://github.com/tremolgraterol/lastz-companion/releases/latest)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)



---

## What it does

| | |
|---|---|
| **`daily`** | Full daily routine: tech donations, ally help, mail (18 groups), quests, activities, gifts, VIP, battle pass, PVE, base resource collection, radar events |
| **`watch`** | 24/7 daemon: every 45s new help requests · finished radars · mail · gifts · **hospital batch heal** · **closes reward modals** (generic pattern over open windows — `UICommonRewardPopUp` & friends) · **official news** (posts new items to chat — gift codes included). Queues react **on events** (push-handler hooks, <1s); 60s fallback sweep |
| **`auto_bot`** | Watches for `Survival.exe` → starts/stops the daemon by itself. Windows autostart via Run key + `shell:startup` `.bat` (→ `wscript` + `auto_bot.vbs`) — **user-session** persistence, deliberately no service / scheduled task |
| **`chatbot`** | Reads alliance chat + R4/R5 officers room; answers game questions with a local LLM fed by a distilled knowledge base (`game_knowledge.md`). Daily **VS briefing** posted to alliance chat automatically. Officers (R4/R5) can trigger live chat reports with `!report`, `!top`, `!vs`, `!nooutput`, `!loss`, `!inactive`, `!player <name>` and `!cmds` |
| **`do`** | **Natural language → Lua in the game.** The LLM reads the documented internal API (`game_api.md`), generates the code and executes it |
| **`rank`** | All 4 alliance ranking tabs (power, kills, daily/weekly contribution) + roster — **exact server data, no screenshots, no OCR**. Also captured automatically every ~30 min into SQLite (`lastz.db`) for the **Reports** tab |
| **`dashboard`** | Live desktop panel (`lastz-companion.exe`, normal window with optional `📌` pin & 1-click **`🎨` seasonal theme switcher**): **Status** (seasonal hero banner, compact alliance KPI cards with `#rank / N`, live **Today's VS Duel** tug-of-war bar + Top 5, clickable **Alliance Health** tiles + live recent watch events), **Activity** (searchable/sortable live presence with Today/Week/Total hours & sessions + Player Card), **Reports** (unified general tracking with always-visible **`Alliance`** column, themed clickable KPI filter bar incl. **`Former`** members, `Score 0–100`, `Hours`, `Power (+Δ)`, `Kills (+Δ)`, `Contrib.`, `VS wk`, `Off`, **interactive Player Detail Card** on double-click/`Enter` with timeline & 1-click Copy / right-click / `Ctrl+C`, search by name or alliance tag, **ISO week selector** & **Export CSV**), **Tech** (private research advisor reading your real 21 branches with a **5-card clickable KPI filter strip**, global progress bar, daily VS badge recommendation card & inline visual progress bars — never sent to chat), **Intel** (100% isolated rival/server scouting with **S2 Threat Tiers `S/A/B/C`** & 3-way **Applicant Screening** powered by the official Last Z Radar API v1), **Logs**, **About**, and graphical **Settings** (`auto / es / en` language, seasonal themes, automatic SQLite backups & restore) |
| **`presencia`** | Presence observer: who connects and when → timezone map of your alliance, who overlaps with you online, activity by day |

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

## Quick start

**Windows Installer (recommended — zero prerequisites)**: download
[`lastz-companion-setup.exe`](https://github.com/tremolgraterol/lastz-companion/releases/latest)
(or the portable `lastz-companion.zip`) from the latest Release. It
bundles Python, Frida, SQLite and the game agent — **no Python, Node or
Git needed**. Installs per-user (no Admin required), offers optional
**Start with Windows**, closes running instances automatically on
upgrade, and preserves both your `config.json` and `ranking/lastz.db`.
Use **`🌐 EN / ES / Auto`** in the header or **Settings** on the bottom
bar to configure language, chatbot mode, and options.

> **Clean PC notes**:
> - **LM Studio is optional**: all automation, alerts, reports and quick
>   KB replies work out of the box without it; install LM Studio only if
>   you want free-form local AI chat (`qwen/qwen3.5-9b`).
> - **Same privilege level**: run `Survival.exe` and `lastz-companion.exe`
>   under the same user level (if the game runs as Administrator, Frida
>   cannot attach from a non-elevated process).
> - **Antivirus/SmartScreen**: official GitHub Release binaries
>   (`lastz-companion.exe` and `lastz-companion-setup.exe`) are
>   **Authenticode-signed and malware-scanned via SignPath**, though a
>   brand-new release or Frida injection heuristics may still show a
>   first-run SmartScreen/Defender notice. Click *More info → Run anyway*
>   (and add the install folder to exclusions if blocked). All code is
>   open and auditable — see the
>   [wiki FAQ](https://github.com/tremolgraterol/lastz-companion/wiki/FAQ).

**From source (developers / one-click)**: double-click [`install.bat`](install.bat) — it
auto-installs Python if missing (via `winget`, zero interaction),
installs `frida`, optionally adds the bot to Windows startup and tests
the live connection. No technical knowledge needed — if anything fails,
the installer tells you exactly what to do.

```bash
# or manually:
pip install frida
# the game must be RUNNING

cd bot
python -u lastz_agent.py daily        # full routine (9 steps)
python -u lastz_agent.py watch        # autonomous daemon
python -u auto_bot.py                 # or: starts watch when the game is detected
```

## Running it 24/7 (how the system works)

The system has **3 layers** — understand what each does and you'll never
need to touch it again:

```
┌─────────────────────────────────────────────────────────────┐
│ 1. WINDOWS STARTUP  (user session, NOT a service)           │
│    LastZAutoBot Run key → pythonw -u bot\auto_bot.py        │
│    shell:startup\lastz_auto_bot.bat → wscript auto_bot.vbs  │
│    Both fire at every sign-in; the lockfile                 │
│    (%TEMP%\lastz_auto_bot.lock) keeps only one.             │
├─────────────────────────────────────────────────────────────┤
│ 2. WATCHDOG  (auto_bot.py — always running)                 │
│    every 10s looks for Survival.exe:                        │
│      game opens  → spawns the watch with your chat_mode     │
│      game closes → kills the watch, keeps watching          │
│    log: %TEMP%\lastz_auto_bot.log                           │
├─────────────────────────────────────────────────────────────┤
│ 3. WORKER  (lastz_agent.py watch 45 --auto)                 │
│    claims 45s · chats 15s · event-driven queues · hospital  │
│    · closes popups · official news ~8min                    │
├─────────────────────────────────────────────────────────────┤
│ 4. VISUAL PANEL  (dashboard.py — double-click)              │
│    tabs: Status · Activity · Reports · Tech · Intel · Logs  │
│    seasonal themes (S2 Everfrost / Classic) + live KPIs +   │
│    VS Duel + 21-branch Tech advisor + isolated Intel tab    │
├─────────────────────────────────────────────────────────────┤
│ 5. AUTO-UPDATE  (auto_bot runs git pull --ff-only /5min)    │
│    repo pushes new code → watch & dashboard restart alone   │
└─────────────────────────────────────────────────────────────┘
```

**Install**: `install.bat` (double-click) — auto-installs Python if
missing, installs `frida`, asks about Windows autostart (both paths).

**Configure**: `bot\config_gui.bat` (double-click) — chatbot mode
(`auto` answers on its own / `suggest` proposes / `off` no chats),
LLM on/off, daily VS briefing, cooldown. `auto_bot` re-reads
`chat_mode` every time it spawns the watch.

**Check it's alive**: `python -u lastz_agent.py status` with the game
open. Or look at `%TEMP%\lastz_auto_bot.log` — it should say
`Survival.exe detectado -> arrancando watch`.

**See it with your eyes**: open **lastz-companion** (or double-click
`bot\dashboard.bat`) — a window with live status, the activity feed
(claims, chat, incoming-attack alerts), your daily VS score, and the
**Reports** tab with Power, Kills, Weekly/Daily Contribution, HQ, Rank
and VS per player — including an **ISO week selector** (`2026-W52`, ...)
and one-click **Export CSV** backed by `ranking/lastz.db`.

**If it doesn't auto-start** (booted the PC and no bot): double-click
`bot\auto_bot.bat` — runs under your session and survives anything.

> ℹ️ **Why not a service or scheduled task** (deliberate): services and
> `schtasks` run in *session 0* — no desktop, a different `%TEMP%`, and no
> access to the game window, so they couldn't inject into `Survival.exe`.
> `schtasks` also needs admin. The HKCU Run key + Startup folder run inside
> **your** session, with no admin and no window. The Startup entry uses
> `.bat → wscript auto_bot.vbs` because that detach is the only launch that
> survives the console that spawned it closing. Every boot is logged to
> `%TEMP%\lastz_autostart.log`.
>
> ℹ️ What persists is only the **watchdog process** (pythonw). The hook
> inside the game (the Lua listener + sniffers) does **not** persist: it
> lives in `Survival.exe` memory and dies with it — every time the game
> opens, the watch reinstalls it fresh in the new session.

**After code updates**: just restart the watch — kill its process and
`auto_bot` respawns it with the new code in ~10s (`game_knowledge.md`
doesn't even need that: it reloads on every LLM call).

## Commands

```bash
python -u lastz_agent.py daily             # full daily routine
python -u lastz_agent.py watch [--auto|--nochat] [sec]
python -u lastz_agent.py status            # donations / mail / pending
python -u lastz_agent.py donate | helpall | mail | radar | gift | heal
python -u lastz_agent.py rank              # export the 4 tabs to ranking/historial/
python -u lastz_agent.py exloc [N]         # refresh live alliance/location of former members (by UID)
python -u lastz_agent.py tech              # private research advisor (reads your 21 branches)
python -u lastz_agent.py presencia         # presence report
python -u lastz_agent.py chat [r4r5] [n]   # read chat
python -u lastz_agent.py say [r4r5] <txt>  # write to chat
python -u lastz_agent.py news [--msg]      # official news feed
python -u lastz_agent.py do "<task>"       # LLM generates + runs Lua
python -u lastz_agent.py exec "<lua>"      # arbitrary Lua (power users)
python -u lastz_agent.py send <MsgDefines> # arbitrary network message
```

### `do` — examples

```bash
do "list the 5 highest-power alliance members"
do "claim everything pending from radar"
do "who is online in my alliance right now"
do "how much help do I have left to give today"
```

The LLM knows the verified internal surface of the game (`game_api.md`:
managers, `MsgDefines`, enums, patterns). Every new feature documented there
becomes reachable in natural language.

### `presencia` — presence observer

`watch` logs every connect/disconnect to `ranking/presencia_log.csv`.
The report shows: hourly histogram, day×slot matrix, who overlaps with you
online, and minutes/sessions per member. Perfect for scheduling rallies and
learning where your alliance lives, timezone-wise.

### `rank` — metrics without OCR

```bash
python -u lastz_agent.py rank          # ~5s, game on any screen
python -u ../ranking/informe_domingo.py # scoring + correo.txt + informe.png
```

Generates `poder/matanzas/diario/semanal.csv` + `miembros_todos.csv` with exact
values (CJK names the OCR used to fail come out perfectly).

### `heal` — hospital auto-heal

Keeps the hospital busy 24/7 in batches, no UI involved. The cycle is
driven by **event hooks** on the game's push handlers (sub-second reaction
when a queue finishes or a new one appears), with a 60s fallback sweep:

```
queue ends?   → queue.finish        (collect healed troops)
heal == 0?    → hospital.cure {arr} (next batch: 100/32/42 per army ≈ 2h queue)
new queue     → SendCallHelp        (requests alliance help to speed it)
```

The real `hospital.cure` schema was captured by sniffing
`SFSNetwork.SendMessage` during a manual UI click — `arr` is an
**armyId → count map**, not an object array (the pitfall that blocked ~15
blind guesses). Batches ride the ~2h queue with alliance help; optional
healing speed-ups (`heal_speedup`), VS-day speed-ups (`vs_day_speedups`:
Wed science / Fri growth) and diamond tech donations (`donate_gold_cap`,
**`0` by default** for F2P safety) can all be configured in **Settings**.
Details + pitfalls in [`bot/game_api.md`](bot/game_api.md) §6.

## How it works inside

```
Python (bot/transport.py + lastz_agent.py)
   │  writes %TEMP%\lastz_bot_cmd_v10.lua  (command + nonce)
   ▼
Lua listener on UpdateBeat  (main thread, every ~0.5s)
   │  File.Exists/ReadAllText/Delete → load() → executes
   ▼
print('LZB|'..nonce..'|'..result) → Debug.Log → Frida hook → Python
```

- **Frida + frida-il2cpp-bridge** is only used to install the listener
  (`Lua.Env.DoString`) and capture output (`UnityEngine.Debug.Log`).
- The game resets its Lua env on relogins → automatic reattach + reinstall.
- Every command carries a **nonce**: stale results from other processes get discarded.
- `Debug.Log` output is capped at **8192 bytes** in `agent/index.ts` (to keep the
  native string hook fast and safe) — large readers like `chat_new()` chunk and
  cap payloads (25 messages / 5500 chars) under that limit.
- `mainThread.schedule` delivers a single callback per attach; `File.WriteAllText`
  is stripped; `loadstring` doesn't exist (use `load`).

**Internal API documentation**: [`bot/game_api.md`](bot/game_api.md) —
`DataCenter` managers, verified `SFSNetwork`/`MsgDefines` messages, enums
(radar states, V4 mail groups), real UI-button flows and known pitfalls.
It's the same document the LLM loads for `do`, and the contributor reference.

## Layout

Modular Python architecture with an acyclic dependency graph (domain modules
can be tested and reused offline without `frida`, and the **`🛰 Intel`** module
is 100% isolated from the game process):

```mermaid
flowchart TD

subgraph group_ui["Desktop UI & Configuration"]
  node_app["Companion Launcher<br/>bot/app.py"]
  node_dashboard["Desktop Dashboard<br/>bot/dashboard.py"]
  node_themes["Seasonal Themes<br/>bot/themes.py"]
  node_config_gui["Settings UI<br/>bot/config_gui.py"]
  node_config["Config & Local Secrets<br/>bot/config.py"]
end

subgraph group_automation["Live Automation Core (Frida / Lua)"]
  node_autobot["Process Watchdog<br/>bot/auto_bot.py"]
  node_agent_py["CLI & 24/7 Watch<br/>bot/lastz_agent.py"]
  node_lua["In-Game Lua Scripts<br/>bot/lua_scripts.py"]
  node_transport["Frida Transport<br/>bot/transport.py"]
  node_frida_js["Frida IL2CPP Agent<br/>bot/agent/agent.js"]
end

subgraph group_analytics["Analytics, SQLite & Local AI"]
  node_reports["Score 0-100 & Tech Advisor<br/>bot/reports.py"]
  node_ally_data["VS Tips & Presence<br/>bot/alliance_data.py"]
  node_db["Local SQLite + Backups<br/>bot/db.py (lastz.db)"]
  node_chatbot["RAG Chatbot & KB<br/>bot/chatbot.py"]
end

subgraph group_intel["Isolated Intel Module (Zero Frida)"]
  node_intel_tab["Intel Tab & Applies UI<br/>bot/intel_tab.py"]
  node_intel_api["Last Z Radar Client & Cache<br/>bot/intel_radar.py (intel_cache.db)"]
end

node_player(("Player / R4-R5"))
node_game{{"Last Z (Survival.exe)"}}
node_llm{{"Local LLM (LM Studio)"}}
node_radar_api{{"Last Z Radar API v1"}}

node_player -->|"launches"| node_app
node_app -->|"opens GUI"| node_dashboard
node_app -->|"spawns watchdog"| node_autobot
node_autobot -->|"monitors game"| node_agent_py
node_dashboard -->|"applies palette"| node_themes
node_dashboard -->|"opens"| node_config_gui
node_dashboard -->|"reads live data"| node_reports
node_dashboard -->|"hosts isolated tab"| node_intel_tab

node_agent_py -->|"runs routines"| node_lua
node_agent_py -->|"executes via"| node_transport
node_transport -->|"hooks Lua & Debug.Log"| node_frida_js
node_frida_js <-->|"live game state"| node_game
node_agent_py -->|"persists snapshots"| node_db
node_agent_py -->|"handles chat"| node_chatbot

node_reports -->|"queries"| node_db
node_reports -->|"uses"| node_ally_data
node_chatbot -->|"reads KB & config"| node_config
node_chatbot -->|"local inference"| node_llm

node_intel_tab -->|"queries / exports"| node_intel_api
node_intel_api <-->|"HTTPS BYOK"| node_radar_api
node_intel_api -.->|"read-only ex-member check"| node_db

click node_app "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/app.py"
click node_dashboard "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/dashboard.py"
click node_themes "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/themes.py"
click node_config_gui "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/config_gui.py"
click node_config "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/config.py"
click node_autobot "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/auto_bot.py"
click node_agent_py "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/lastz_agent.py"
click node_lua "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/lua_scripts.py"
click node_transport "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/transport.py"
click node_frida_js "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/agent/agent.js"
click node_reports "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/reports.py"
click node_ally_data "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/alliance_data.py"
click node_db "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/db.py"
click node_chatbot "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/chatbot.py"
click node_intel_tab "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/intel_tab.py"
click node_intel_api "https://github.com/tremolgraterol/lastz-companion/blob/main/bot/intel_radar.py"

classDef toneBlue fill:#dbeafe,stroke:#2563eb,stroke-width:1.5px,color:#172554
classDef toneMint fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d
classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f
classDef toneTeal fill:#ccfbf1,stroke:#0f766e,stroke-width:1.5px,color:#134e4a
classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
class node_app,node_dashboard,node_themes,node_config_gui,node_config toneMint
class node_autobot,node_agent_py,node_lua,node_transport,node_frida_js toneBlue
class node_reports,node_ally_data,node_db,node_chatbot toneAmber
class node_intel_tab,node_intel_api toneTeal
class node_player,node_game,node_llm,node_radar_api toneIndigo
```

```
bot/
  app.py            single-EXE launcher (dashboard + watchdog + --watch/--config)
  lastz_agent.py    CLI entrypoint + 24/7 watch orchestrator
  config.py         paths, config.json + config.local.json loader, safe_print
  lua_scripts.py    in-game Lua snippets (hooks, claims, hospital, radar, chat, rank)
  transport.py      Frida attach/reattach, UpdateBeat listener & exec() transport
  chatbot.py        KB/RAG section retriever, domain gate, multilingual LLM & filters
  alliance_data.py  VS_TIPS, presence analysis, rank/VS/activity exports
  reports.py        general tracking report, baremo scoring & R4/R5 chat triggers
  db.py             SQLite storage (ranking/lastz.db): presence, VS, rankings, Ko-fi
  dashboard.py      live Tkinter desktop panel (Status · Activity · Reports · Tech · Intel · Logs · About)
  themes.py         modular seasonal theme loader (img/themes/<season>/theme.json + banner/hero)
  intel_radar.py    isolated Last Z Radar official API v1 client, SQLite cache & applicant screening
  intel_tab.py      isolated Intel tab UI (S2 Threat Tiers, server/alliance dossiers, squads, Hive/map coords, applies)
  config_gui.py     graphical settings window (chatbot, LLM, Intel key, themes, SQLite backup & restore)
  i18n.py           UI translations (auto / en / es)
  kofi.py           Ko-fi webhook & supporter notifications
  auto_bot.*        process watchdog / Windows-startup autostart
  agent/            Frida agent (index.ts + compiled agent.js)
  game_api.md       verified internal API (LLM skill + docs)
  game_knowledge.md game knowledge for the chatbot (editable, no code)
  config.json       settings: LLM, model, chat mode, VS briefing, cooldown
img/themes/         pluggable seasonal UI packs (s2_everfrost, classic, future S3/S4)
ranking/            weekly officer scoring, reports, SQLite DB, backups/ & CSV history
tests/              automated unit tests (run cleanly without frida)
tools/              loose utilities
```

## Seasonal Themes & Automatic Database Backups

- **Pluggable Seasonal Themes (`bot/themes.py`, `img/themes/`):**
  - Switch between **`❄ S2 Everfrost`** (midnight polar navy, cyan frost accents, 1920px aurora header & frozen-fortress hero banner, arctic blue buttons) and **`Classic`** (One Dark) directly from the **`🎨`** selector in the header bar or **Settings**.
  - Future seasons (S3, S4, special events) only require dropping a new folder under `img/themes/<season>/` containing `theme.json` plus optional `banner.png` / `hero.png` — zero recompilation needed.
- **Automatic SQLite Backups & Restore (`ranking/backups/`):**
  - Every new ISO week (or once per 7 days), the watch automatically snapshots `ranking/lastz.db` into `ranking/backups/` (keeping the latest snapshots rotated safely).
  - Manual **Backup now** and **Restore backup** controls live safely inside **Settings** (never exposed as one-click buttons on the main screen to avoid accidental restores).

## Intel & Applicant Screening (Last Z Radar API)

The **`🛰 Intel`** tab is a **100% isolated scouting module** (`bot/intel_radar.py` +
`bot/intel_tab.py`) built strictly on top of the official public
[Last Z Radar API (`api.lastzradar.com/v1`)](https://api.lastzradar.com/) —
**zero Frida injection, zero chatbot/chat link, works even with the game closed**,
and stores everything in its own SQLite cache (`ranking/intel_cache.db`, separate
from `lastz.db`).

- **Setup (free)**: log in with a free Patreon account at
  `https://api.lastzradar.com/` to generate an API key (`1,000 req/day` Free;
  `2,000 req/day` + full state/season maps on PRO) and paste it under
  **🛰 Intel → 🔑 Key** (or **Settings → Intel**). The key is saved **exclusively
  in local gitignored `config.local.json`** (never in `config.json`).
- **Quota-efficient scouting (~82% saved)**:
  - **30-day cold cache TTL**: tiny/dead alliances (`<500M` power & `<15` members)
    are frozen for 30 days after initial discovery so daily refreshes never waste
    requests on inactive shells.
  - **`⚡ Competitive` button**: refreshes only competitive alliances (`≥1B` power
    or `≥25` members) across your target servers (~15–25 req/server instead of ~130).
  - **Batch tag lookup**: enter comma-separated tags in the Alliance box
    (`TAG1, TAG2, TAG3`) to scout specific rivals at **1 req per alliance**.
- **Alliance Dossier & Commander Intel**:
  - Full 4-band HQ breakdown (`30+ · 27-29 · 24-26 · ≤23`), official in-server
    rank (`Rk`), real Last Z Radar freshness, sortable columns (`▲/▼`), live
    player/rank/HQ filters, troop tiers & hero factions (up to 4 squads), median
    **Hive coordinates (`X:Y`)**, right-click in-game coord copy & direct Live
    Map / SvS / States / Compare web links, plus **HTML & CSV** executive reports.
- **3-Way Applicant Screening (`🧾 Applies`)**:
  - Passively snapshots pending in-game join applications (`al.applylist` →
    `ranking/pending_applies.json`, **100% read-only — never accepts or rejects**).
  - Cross-references any pending or manually entered applicant across **Game +
    Last Z Radar API + local `lastz.db` history** (matching UID, current name and
    all `previous_names` to catch returning ex-members, recent renames, power
    drops, combat-vs-farm ratio and Squad #1 troops).
  - Includes a **`⚡ Cache only (0 req)`** mode that searches all locally cached
    alliance rosters + `lastz.db` even when daily API quota is `0`, an automatic
    traffic-light verdict (`🟢 Solid / 🟡 Review / 🔴 Alert`), and 1-click
    **`📋 Copy R4/R5 report`**.

## Chatbot

- **Knowledge**: [`bot/game_knowledge.md`](bot/game_knowledge.md) — everything
  the bot knows about the game (HQ, research, heroes, Alliance Duel day-by-day,
  arena, Furylord, SVS, radar, bounty, F2P, plus **StressWar Planner** links and
  Alliance Recognition base durations), distilled from community guides.
  **Edit the file, don't touch code** — it reloads on every LLM call, no restart
  needed.
- **Section RAG & domain gate**: `_kb_select()` feeds only the relevant sections
  of `game_knowledge.md` to the local model, and `_kb_has_topic()` filters out
  off-topic or social chatter before invoking the LLM.
- **Multilingual without `?`**: detects questions across English, Spanish,
  French, Portuguese, German and more — even when players omit the question mark
  (e.g., *"quelqu'un sait..."*, *"anyone know..."*, *"alguien sabe..."*).
- **Neutral by design**: the LLM may only answer from that document. Off-game
  topics, politics, anything not covered → silence (`NO_RESPONDER`).
- **Context-aware**: the last 12 messages per room are fed to the model, so
  replies follow the live conversation and it won't repeat what another
  member already answered.
- **VS daily reminders**: in `--auto` mode, up to **3 reminders per day**
  (`00:00`, `08:00`, `16:00` game time, deduplicated per slot) post today's
  Duel strategy to the Alliance Announcement board and alliance chat — fixed
  text (`VS_TIPS` in `bot/alliance_data.py`), no LLM.
- **On-demand chat reports (explicit `!` + natural questions)**: trigger
  compact alliance reports right in the alliance or R4/R5 chat — no screenshots
  needed, no LLM required. Explicit `!` commands work from your own account too
  (without triggering self-reply loops), and other members can also ask in
  natural language (e.g., *"So, if I want today's duel rankings?"*):
  - `!duel [N]` / `!vs today [N]` / `!vs hoy [N]` — **today's Duel ranking**
    (team vs rival score + top players; public in auto mode)
  - `!vs [N]` — weekly VS ranking
  - `!report` / `!reporte` — executive summary (R4/R5 only)
  - `!top [N]` — top players by activity-weighted Score (R4/R5 only)
  - `!nooutput` / `!sinaporte` — logged in with little or no measurable output (R4/R5 only)
  - `!loss` / `!bajas` — power drops, war/kills vs drop (R4/R5 only)
  - `!inactive` / `!inactivos` — ≥3 days offline (or ≥2d with 0h & <10% output; R4/R5 only)
  - `!player <name>` / `!jugador <name>` — individual status & metrics (falls back to former members with live destination `→ [TAG]`; R4/R5 only)
  - `!method` / `!metodo` / `!formula` — exact 0–100 Score formula (R4/R5 only)
  - `!cmds` / `!comandos` — quick command list (R4/R5 only)
- Only answers **questions** (or officer `!` commands), 120s cooldown per room
  in auto, replies ≤350 chars, player tone, never outs itself.
- Modes: `suggest` (proposes a reply), `--auto` (answers on its own),
  `--nochat` (daemon without chats). `auto_bot` reads `chat_mode` from
  `config.json` / `config.local.json` at every launch.
- Local LLM via `lms chat` (LM Studio, `qwen/qwen3.5-9b`) — **no tokens, no
  API keys, no cost**; a small rule base (KB) answers the most common
  patterns without the model.
- **Settings UI**: `bot/config_gui.bat` (or **Settings** in the dashboard) edits
  `config.json` — enable/disable the LLM, model, lms.exe path, chat mode, VS
  briefing, cooldown, rooms — plus a button to download the model and test the LLM.

## Scoring Methodology (0–100)

> Full specification with variable-by-variable justification: **[Wiki — Scoring and Reports](https://github.com/tremolgraterol/lastz-companion/wiki/Scoring-and-Reports)** ([Español](https://github.com/tremolgraterol/lastz-companion/wiki/Ranking-y-baremo))

- **Preamble:** Raw Combat Power (CP) and AFK online hours do not measure real alliance contribution. The tracking model answers one transparent question: *"You logged in—what did you actually produce?"*
- **Objectives:** Fair percentile scoring across F2P and whales (farms excluded from the curve), full formula transparency for R4/R5 and members, rewarding output over idle time, and protecting war fighters and newcomers.
- **Scope & limits:** Uses live `uid`-keyed game data (VS, contribution, period `ΔPower`/`ΔKills`, presence) in SQLite (`ranking/lastz.db`). It is strictly a **decision-support diagnostic** for R4/R5 officers—never an automatic kicker, since leadership, diplomacy, and excused absences require human judgment.
- **Formula (`bot/reports.py`):**
  ```text
  Score (0–100) = (Output × 0.85) + (Effective Activity × 0.15)
  ```
  - **Output (85%):** Percentiles among main accounts — Weekly VS (**25**), Weekly Contrib (**22**), Period `ΔKills` (**15**), Period `ΔPower` (**10**), Daily Contrib (**8**), 4-Week VS (**5**). Values `≤ 0` get `0`. **War Protection:** power drops with combat/VS/contrib count as neutral (`50%`), never punished; on peaceful days with 0 kills, combat weight redistributes automatically.
  - **Effective Activity (15%):** `Raw Presence × (Output / 100)` — being online with 0 output adds **0 pts**.
  - **Automatic Status (priority order):** `Farm` → `New` (no baseline yet) → `Inactive` (`≥3d` off, or `≥2d` with 0h & `<10%` output) → `No output` (connected, `<25%` output & low VS/contrib) → `Elite` (`≥75`) → `Efficient` (`≥55` & `≤3h`) → `Active` (`≥50`) → `Mid` (`<50`).
- **Former-Member Tracking & Player Detail Card (`v1.0.25–v1.0.28`):**
  - Players who leave or transfer out are preserved in SQLite (`db.former_members`) without distorting active alliance percentiles, accessible via the clickable **`Former`** KPI pill, the **`Search`** box, or `!player <name>`.
  - **Live current alliance lookup:** for former members with a real numeric `uid`, the watch gently queries `get.new.user.info` (at most **1** stale UID per ~45s cycle, cached 12h in `former_locations`, or batch-refreshed via `exloc [N]`) to show their current alliance `[TAG]`, server, HQ, power, renames, or `No alliance` / `Banned` status.
  - **Always-visible `Alliance` column & Player Card:** sort or search Reports directly by alliance tag/name; double-click or press `Enter` on any active or former player (in **Reports** or **Activity**) to open the **Player Detail Card** (6 KPIs, live destination banner, daily metrics & VS Duel timeline) with 1-click **Copy Name / Summary / History**, right-click menu, and `Ctrl+C` support for Unicode/CJK names.

## Contributing

1. Explore the game with `exec` (probe managers, read extracted `luac`).
2. Verify the flow live and document it in `bot/game_api.md`.
3. If stable, expose it as a `LUA_*` command + `daily`/`watch` step.

Known gaps: arena (5 wins), bounty, idle rewards.

## Support the project & Custom Alliance Themes

**lastz-companion** is and will remain **100% free and open-source (MIT)**.
If it saves you and your R4/R5 team hours every week, you can support ongoing
development via **[Ko-fi](https://ko-fi.com/tr3w0l)**, **[PayPal](https://paypal.me/jagmediaserv)**,
or **Binance Pay** (ID: `229027053`, 0% fee):

- **Goals:** Windows installer signing & CI maintenance, new seasonal UI packs
  (Season 3 / Season 4), additional UI languages, and richer R4/R5 analytics.
- **Supporter perks (optional, zero paywalls):** priority feature requests &
  early beta builds, **custom alliance theme packs** (`img/themes/` with your
  alliance's colors & banner), and 1-on-1 setup help for R4/R5 officers (local
  LLM, weekly reports, or S2 Intel scouting).

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/tr3w0l)
[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/jagmediaserv)
[![Binance Pay](https://img.shields.io/badge/Binance_Pay-ID%20229027053-F0B90B?style=for-the-badge&logo=binance&logoColor=black)](https://app.binance.com/uni-qr/FNRs2Xz9)

<details>
<summary>📱 Scan Binance Pay QR (ID: <code>229027053</code>)</summary>
<p align="center">
  <a href="https://app.binance.com/uni-qr/FNRs2Xz9"><img src="img/binance-pay-qr.jpeg" width="240" alt="Binance Pay QR — ID 229027053"></a>
</p>
</details>

## Game links

- **Official site**: https://last-z.com/#/es/home
- **PC installer download**: https://bucket.last-z.com/LastZ_Setup_70.exe
- **Reference guides**: https://lastzguides.com
- **StressWar Planner (research, buildings, tank & power simulator)**: https://lastz.stresswar.com

## Author

Open-source community project (**MIT**).
The bot was born to keep the alliance active and connected.

## License

MIT — use it, adapt it, share it.
