<p align="right"><a href="../README.md">← Back to README</a> · <b>English</b> · <a href="CLI_AND_AUTOMATION.es.md">Español</a></p>

# CLI Commands & Automation Routines

All CLI commands run from `bot/` while `Survival.exe` is open:

```bash
python -u lastz_agent.py daily             # full daily routine (9 steps)
python -u lastz_agent.py watch [--auto|--nochat] [sec]
python -u lastz_agent.py status            # donations / mail / pending overview
python -u lastz_agent.py donate | helpall | mail | radar | gift | heal
python -u lastz_agent.py rank              # export the 4 alliance ranking tabs
python -u lastz_agent.py exloc [N]         # refresh live alliance/location of former members
python -u lastz_agent.py tech              # private research advisor (reads your 21 branches)
python -u lastz_agent.py presencia         # presence observer report
python -u lastz_agent.py chat [r4r5] [n]   # read alliance or R4/R5 chat
python -u lastz_agent.py say [r4r5] <txt>  # send message to chat
python -u lastz_agent.py news [--msg]      # official news & gift codes feed
python -u lastz_agent.py do "<task>"       # LLM generates + executes Lua
python -u lastz_agent.py exec "<lua>"      # arbitrary Lua (power users)
python -u lastz_agent.py send <MsgDefines> # arbitrary network message
```

---

## `do` — Natural Language to Lua

```bash
python -u lastz_agent.py do "list the 5 highest-power alliance members"
python -u lastz_agent.py do "claim everything pending from radar"
python -u lastz_agent.py do "who is online in my alliance right now"
python -u lastz_agent.py do "how much help do I have left to give today"
```

The local LLM loads the verified internal API surface ([`bot/game_api.md`](../bot/game_api.md): `DataCenter` managers, `MsgDefines`, enums, patterns), generates Lua, and runs it in-game.

---

## `heal` — Event-Driven Hospital Auto-Heal

Keeps the hospital busy 24/7 in natural batches (~2h queue) without opening the UI. Driven by **event hooks** on the game's queue push handlers (sub-second reaction) plus a 60s fallback sweep:

```text
queue ends?   → queue.finish        (collect healed troops)
heal == 0?    → hospital.cure {arr} (next batch: 100/32/42 per army ≈ 2h queue)
new queue     → SendCallHelp        (requests alliance help to speed it)
```

- `arr` is an **`armyId → count` map**, not an array (captured live from `SFSNetwork.SendMessage`).
- Optional healing speed-ups (`heal_speedup`), VS-day speed-ups (`vs_day_speedups`: Wed science / Fri growth), and diamond donation caps (`donate_gold_cap`, **`0` by default** for F2P safety) are all configurable in **Settings**.
- Full protocol details in [`bot/game_api.md`](../bot/game_api.md) §6.

---

## `rank` — Exact Server Metrics Without OCR

```bash
python -u lastz_agent.py rank           # ~5s, game on any screen
python -u ../ranking/informe_domingo.py # scoring + summary + image
```

Exports `poder`, `matanzas`, `diario`, `semanal`, and `miembros_todos` directly from server state (CJK & special-character names come out exact). During 24/7 `watch`, rankings are automatically snapshotted every ~30 min into `ranking/lastz.db`.

---

## `presencia` — Presence Observer

`watch` records connect/disconnect events into `ranking/lastz.db` (and CSV). The report computes hourly histograms, day×slot activity matrices, overlap with your own online hours, and minutes/sessions per member — ideal for scheduling rallies across timezones.

---

## `tech` — Private Research Advisor (21 Branches)

Reads your real 21 research branches (`LUA_SCIENCE_DUMP`) privately — **never posted to chat**. Displays a 5-card clickable KPI strip (`Global progress`, `Completed`, `Priority`, `In progress / Hold`, `Locked`), daily VS badge recommendation, inline progress bars, and StressWar Planner link in the **`🔬 Tech`** dashboard tab.
