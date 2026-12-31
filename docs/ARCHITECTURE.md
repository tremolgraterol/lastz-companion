<p align="right"><a href="../README.md">← Back to README</a> · <b>English</b> · <a href="ARCHITECTURE.es.md">Español</a></p>

# Software Architecture — lastz-companion

`lastz-companion` uses a **modular Python architecture with an acyclic dependency graph** — domain modules (`reports.py`, `alliance_data.py`, `chatbot.py`, `db.py`, `intel_radar.py`, `themes.py`) can be imported and unit-tested offline without `frida`, and the **`🛰 Intel`** module is **100% isolated** from the game process.

---

## High-Level System Diagram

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

---

## 5-Layer Runtime Model (24/7 Operation)

```text
┌─────────────────────────────────────────────────────────────┐
│ 1. WINDOWS STARTUP  (user session, NOT a service)           │
│    LastZAutoBot Run key → pythonw -u bot\auto_bot.py        │
│    shell:startup\lastz_auto_bot.bat → wscript auto_bot.vbs  │
│    Both fire at every sign-in; the lockfile                 │
│    (%TEMP%\lastz_auto_bot.lock) keeps only one instance.    │
├─────────────────────────────────────────────────────────────┤
│ 2. WATCHDOG  (auto_bot.py — always running)                 │
│    Every 10s checks for Survival.exe:                       │
│      game opens  → spawns watch with your chat_mode         │
│      game closes → kills watch, keeps monitoring            │
│    log: %TEMP%\lastz_auto_bot.log                           │
├─────────────────────────────────────────────────────────────┤
│ 3. WORKER  (lastz_agent.py watch 45 --auto)                 │
│    claims 45s · chats 15s · event-driven queues · hospital  │
│    · closes reward modals · official news ~8m · SQLite sync │
├─────────────────────────────────────────────────────────────┤
│ 4. VISUAL PANEL  (dashboard.py — single-EXE or python)      │
│    Status · Activity · Reports · Tech · Intel · Logs · About│
│    seasonal themes (S2 Everfrost / Classic) + live KPIs     │
├─────────────────────────────────────────────────────────────┤
│ 5. AUTO-UPDATE  (source installs: git pull --ff-only /5min) │
│    or signed Windows installer upgrade preserving user data │
└─────────────────────────────────────────────────────────────┘
```

> **Why user-session startup instead of a Windows Service or Scheduled Task?**
> Services and `schtasks` run in *Session 0* — no desktop, a different `%TEMP%`, and no access to `Survival.exe` without elevated privileges. The `HKCU\...\Run` key + `shell:startup` (via `wscript auto_bot.vbs` detach) run inside **your user session** with no Admin required.
>
> **What persists:** only the watchdog process (`pythonw` / `lastz-companion.exe`). In-game Lua hooks live exclusively in `Survival.exe` memory and vanish when the game closes — every new game launch installs them cleanly.

---

## Internal Frida / Lua Transport

```text
Python (bot/transport.py + lastz_agent.py)
   │  writes %TEMP%\lastz_bot_cmd_v10.lua  (Lua payload + nonce)
   ▼
Lua listener on UpdateBeat  (Unity main thread, every ~0.5s)
   │  File.Exists / ReadAllText / Delete → load() → executes
   ▼
print('LZB|' .. nonce .. '|' .. result) → Debug.Log → Frida hook → Python
```

- **Frida + `frida-il2cpp-bridge`** (`bot/agent/index.ts` → `agent.js`) is only used to install the `UpdateBeat` listener (`GameEntry.Lua.Env.DoString`) and intercept `UnityEngine.Debug.Log`.
- **Relogin resilience:** when the game resets its Lua VM, `transport.py` detects the timeout and automatically reattaches & reinstalls the listener.
- **Nonce isolation:** every command carries a unique nonce so stale responses are discarded.
- **8192-byte safety cap:** `agent/index.ts` drops `Debug.Log` payloads over 8192 bytes to keep the native string hook fast and safe — large readers like `chat_new()` chunk payloads (25 messages / 5500 chars) under that ceiling.
- **Unity AOT constraints:** `Il2Cpp.mainThread.schedule` delivers only the first callback per attach; `File.WriteAllText` is stripped (never call it); `loadstring` does not exist (use `load`).

Full verified internal API reference (`DataCenter` managers, `SFSNetwork`/`MsgDefines`, enums, UI button flows, and pitfalls): **[`bot/game_api.md`](../bot/game_api.md)**.

---

## Repository Layout

```text
bot/
  app.py            single-EXE launcher (dashboard + watchdog + --watch/--config)
  lastz_agent.py    CLI entrypoint + 24/7 watch orchestrator
  config.py         paths, config.json + config.local.json loader, safe_print
  lua_scripts.py    in-game Lua snippets (hooks, claims, hospital, radar, chat, rank)
  transport.py      Frida attach/reattach, UpdateBeat listener & exec() transport
  chatbot.py        KB/RAG section retriever, domain gate, multilingual LLM & filters
  alliance_data.py  VS_TIPS, presence analysis, rank/VS/activity exports
  reports.py        general tracking report, Score 0–100, Tech advisor & R4/R5 triggers
  db.py             SQLite storage (ranking/lastz.db, WAL read-only mode & backups)
  dashboard.py      live Tkinter desktop panel (7 tabs + Player Detail Card)
  themes.py         modular seasonal theme loader (img/themes/<season>/)
  intel_radar.py    isolated Last Z Radar API v1 client, SQLite cache & applicant screening
  intel_tab.py      isolated Intel tab UI (S2 Tiers, dossiers, squads, Hive, applies)
  config_gui.py     graphical Settings window (LLM, chatbot, Intel key, themes, backups)
  i18n.py           UI translations (auto / en / es)
  kofi.py           Ko-fi webhook & supporter notifications
  auto_bot.*        process watchdog & Windows user-session autostart
  agent/            Frida agent source (index.ts) + compiled bundle (agent.js)
  game_api.md       verified internal API (contributor & `do` LLM skill reference)
  game_knowledge.md distilled game knowledge base for chatbot (editable, hot-reloaded)
  config.json       base configuration (private overrides live in gitignored config.local.json)
docs/               modular architecture, Intel, chatbot/scoring & CLI documentation
img/themes/         pluggable seasonal UI packs (s2_everfrost, classic, future S3/S4)
ranking/            local SQLite DBs (lastz.db, intel_cache.db), backups/ & exports
tests/              automated unit & headless Tk smoke tests (run offline without frida)
```

---

## Seasonal Themes & Automatic Database Backups

- **Pluggable Seasonal Themes (`bot/themes.py`, `img/themes/`):**
  - Switch between **`❄ S2 Everfrost`** (midnight polar navy, cyan frost accents, 1920px aurora header & frozen-fortress hero banner, arctic blue buttons) and **`Classic`** (One Dark) from the **`🎨`** selector in the header bar or **Settings**.
  - Adding Season 3, Season 4, or a custom alliance theme requires only dropping a folder under `img/themes/<id>/` with `theme.json` and optional `banner.png` / `hero.png` — zero recompilation needed.
- **Automatic SQLite Backups & Restore (`ranking/backups/`):**
  - Every new ISO week (or every 7 days), the watch automatically backs up `ranking/lastz.db` into `ranking/backups/` with safe rotation.
  - Manual **Backup now** and **Restore backup** actions live inside **Settings** (never on the main toolbar) to prevent accidental restores.
  - The dashboard reads SQLite via `db.connect_ro()` (`WAL` + `query_only=ON`) to avoid lock contention while the watch writes snapshots.

---

## Contributing & Testing

```bash
python -u -m unittest tests/test_core.py -v   # runs cleanly without frida
```

1. Explore verified game managers with `exec` and document new flows in [`bot/game_api.md`](../bot/game_api.md).
2. Expose stable routines in `bot/lua_scripts.py` + `lastz_agent.py`.
3. Keep `bot/intel_radar.py` and `bot/intel_tab.py` strictly decoupled from Frida and chat.

Known gaps: arena (5 wins), bounty, idle rewards.
