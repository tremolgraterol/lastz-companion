<p align="right"><a href="../README.md">← Back to README</a> · <b>English</b> · <a href="CHATBOT_AND_SCORING.es.md">Español</a></p>

# Chatbot & Alliance Scoring Methodology (0–100)

---

## 1. Local AI Chatbot (`bot/chatbot.py`)

- **Editable Knowledge Base:** [`bot/game_knowledge.md`](../bot/game_knowledge.md) holds everything the bot knows about *Last Z* (HQ, research, heroes, Alliance Duel day-by-day, arena, Furylord, SvS, radar, bounty, F2P, Season 2 Everfrost, plus StressWar Planner links). **Edit the markdown file without touching code** — it reloads on every LLM call.
- **Section RAG & Domain Gate:** `_kb_select()` extracts only the top matching sections within the prompt budget, and `_kb_has_topic()` filters out social chatter or off-topic messages before invoking the model.
- **Multilingual without `?`:** detects questions across English, Spanish, French, Portuguese, German, Dutch, Chinese, Serbian, Hungarian and more — even when players omit `?` (e.g., *"anyone know..."*, *"alguien sabe..."*, *"quelqu'un sait..."*).
- **Strict Grounding & Context:** only answers from `game_knowledge.md` + the last 12 room messages. Off-game topics, politics, or unknown schedules → silence (`NO_RESPONDER`). Replies stay `≤ 350` chars, player tone, 120s cooldown per room in `--auto` mode.
- **Local LLM (Free, Zero API Keys):** uses `lms chat` via **LM Studio** (`qwen/qwen3.5-9b`, optional — quick KB answers and `!` reports work even without LM Studio installed).
- **Daily VS Reminders:** in `--auto` mode, posts up to **3 deduplicated reminders/day** (`00:00`, `08:00`, `16:00` game time) to the Alliance Announcement board and alliance chat using fixed verified text (`VS_TIPS` in `bot/alliance_data.py`, no LLM).
- **Modes:** `suggest` (proposes replies in logs/dashboard), `--auto` (replies automatically), `--nochat` (daemon without chat).

### On-Demand Chat Reports (`!` Commands + Natural Questions)

Trigger compact, live alliance reports directly in alliance or R4/R5 chat — no screenshots and no LLM needed. Explicit `!` commands work from your own account too (without self-reply loops), and other players can also ask naturally (e.g., *"how is today's duel going?"*):

| Command (EN / ES) | Scope | Output |
|---|---|---|
| `!duel [N]` / `!vs today [N]` / `!vs hoy [N]` | Alliance / R4-R5 | Today's VS Duel score (team vs. rival) + Top players |
| `!vs [N]` | Alliance / R4-R5 | Weekly VS ranking |
| `!report` / `!reporte` | R4/R5 only | Executive alliance health summary |
| `!top [N]` | R4/R5 only | Top players by weighted 0–100 Score |
| `!nooutput` / `!sinaporte` | R4/R5 only | Members online with little or no measurable output |
| `!loss` / `!bajas` | R4/R5 only | Power drops (war/kills vs. unexplained drop) |
| `!inactive` / `!inactivos` | R4/R5 only | `≥ 3d` offline (or `≥ 2d` with `0h` & `< 10%` output) |
| `!player <name>` / `!jugador <name>` | R4/R5 only | Individual status & metrics (falls back to former members with live `→ [TAG]`) |
| `!method` / `!metodo` / `!formula` | R4/R5 only | Exact 0–100 Score formula |
| `!cmds` / `!comandos` | R4/R5 only | Quick command list |

---

## 2. Scoring Methodology (`0–100`, `bot/reports.py`)

> Full variable-by-variable specification: **[Wiki — Scoring and Reports](https://github.com/tremolgraterol/lastz-companion/wiki/Scoring-and-Reports)** ([Español](https://github.com/tremolgraterol/lastz-companion/wiki/Ranking-y-baremo))

- **Core Principle:** raw Combat Power (CP) and AFK online hours do not measure real alliance contribution. The model answers one transparent question: *"You logged in — what did you actually produce?"*
- **Design Goals:** fair percentile comparison across F2P and whales (farms excluded from the curve), full transparency for R4/R5 and members, rewarding output over idle time, and protecting war fighters and newcomers.
- **Decision-Support Only:** operates on live `uid`-keyed data in `ranking/lastz.db`. Strictly a **diagnostic tool for R4/R5 officers** — never an automatic kicker.

### Formula

```text
Score (0–100) = (Output × 0.85) + (Effective Activity × 0.15)
```

- **Output (`85%`):** Percentiles among main accounts (values `≤ 0` receive `0`):
  - Weekly VS: **`25`**
  - Weekly Contribution: **`22`**
  - Period `ΔKills`: **`15`**
  - Period `ΔPower`: **`10`**
  - Daily Contribution: **`8`**
  - 4-Week VS: **`5`**
  - **War Protection:** power drops accompanied by combat (`ΔKills`), VS, or active contribution are scored as neutral (`50%`) — never punished. On peaceful days with `0` alliance kills, combat weight redistributes automatically.
- **Effective Activity (`15%`):** `Raw Presence × (Output / 100)` — being online AFK with `0` output adds **`0` pts**.

### Automatic Status Priority

`Farm` → `New` (no baseline yet) → `Inactive` (`≥3d` off, or `≥2d` with `0h` & `<10%` output) → `No output` (connected, `<25%` output & low VS/contrib) → `Elite` (`≥75`) → `Efficient` (`≥55` & `≤3h`) → `Active` (`≥50`) → `Mid` (`<50`).

---

## 3. Former-Member Tracking & Player Detail Card

- **Preserved History:** players who leave or transfer out remain in SQLite (`db.former_members`) without skewing active percentiles. Browse them via the **`Former`** KPI card, the **`Search`** box, or `!player <name>`.
- **Live Current Location Lookup:** for former members with a numeric `uid`, the watch gently queries `get.new.user.info` (at most **1** stale UID per ~45s cycle, cached 12h in `former_locations`, or batch-refreshed via `exloc [N]`) to display their current alliance `[TAG]`, server, HQ, power, renames, or `No alliance` / `Banned` status.
- **Interactive Player Detail Card:** double-click or press `Enter` on any active or former player in **Reports** or **Activity** to open 6 KPI tiles, live destination banner, daily metrics & VS Duel timeline, and 1-click **Copy Name / Summary / History** (plus right-click menu & `Ctrl+C` for CJK/Unicode names).
