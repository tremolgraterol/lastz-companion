# Changelog

All notable changes to **lastz-companion** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [1.0.56] - 2026-12-30
### Fixed & Improved
- **Full seasonal theme harmony across every widget & popup (`bot/dashboard.py`, `bot/intel_tab.py`):**
  - Replaced all remaining hardcoded charcoal/gray blocks (`#2c313a`, `#282c34`, `#21252b`, `#3b4048`) with active theme tokens across **Reports KPI filter cards** (with arctic blue active highlight), **Status live events box**, **Player Detail Card**, **Tech advisor card**, and all **Intel popups** (Alliance Dossier, Player Profile, Applicant Screening, API Key dialog, context menus).
- **Upgraded `🔬 Tech` tab (`bot/dashboard.py`, `bot/i18n.py`):**
  - Added a **5-card clickable Tech KPI summary strip** (`Global progress` with live progress bar, `Completed`, `Priority`, `In progress / Hold`, `Locked`) to filter branches in 1 click.
  - Added a left-accented tactical recommendation card, inline visual progress bars (`██████░░ 56.3%`) in the Progress column, vertical scrollbar, and `▲ / ▼` sort arrows on column headers.
- **Full-width 1920px S2 banners + Intel micro-fixes (`img/themes/s2_everfrost/`, `bot/intel_tab.py`):**
  - Regenerated `banner.png` (`1920×54`) and `hero.png` (`1920×50`) so maximized 1080p/1440p screens have zero right-side gap.
  - Widened Intel `Members` and `HQ Avg/Mx` columns so headers never clip, and synced `★ Your Server` highlight immediately on startup.

## [1.0.55] - 2026-12-30
### Fixed & Improved
- **Always-visible bottom action bar + arctic medium-blue button theme (`bot/dashboard.py`, `bot/themes.py`, `img/themes/`):**
  - Packed the bottom toolbar (`side='bottom'`) before the notebook and bumped default height to `980x810` so `Restart bot / Restart app / Settings / Ko-fi / Close` never get pushed off-screen when seasonal banners are enabled.
  - Added dedicated button palette tokens (`btn_bg: #1f3b5c`, `btn_hover: #2b517a`, `btn_border: #4582b5`, `btn_fg: #eaf6ff`) so all buttons stand out with an arctic medium-blue frost aesthetic matching **`❄ S2 Everfrost`**, and fixed spacing between the app title and version label.

## [1.0.54] - 2026-12-30
### Added
- **Modular Seasonal UI Templates & **`❄ S2 Everfrost`** Theme (`bot/themes.py`, `img/themes/`, `bot/dashboard.py`, `bot/intel_tab.py`):**
  - Added a pluggable seasonal theme loader reading `img/themes/<season>/theme.json` + optional `banner.png` / `hero.png` (drop future Season 3/4 packs without recompiling).
  - Ships with **`❄ S2 Everfrost`** (midnight polar palette + cyan frost accents, full-bleed aurora & ice-spire header banner with transparent title/status overlay, and atmospheric frozen-fortress hero strip on the Status tab) alongside **`Classic` (One Dark)**.
  - Added a 1-click **`🎨` Theme selector** right in the top bar next to the language switcher.

## [1.0.53] - 2026-12-30
### Improved
- **S2 Threat color indicators across Intel server cards, alliances table & member dossier (`bot/intel_radar.py`, `bot/intel_tab.py`):**
  - Server cards now show a top color accent bar + `[S / A / B / C]` S2 Threat badge (`Top 5 power + HQ30+ + HQ27–29 + PvP kills`), Top 5 power & `HQ30+` count, plus `★` purple highlight for your own server.
  - Main Alliances table rows are color-coded by threat level (`🔴 S ≥13B or 15+ HQ30`, `🟡 A ≥10B or 5+ HQ30`, `🔵 B ≥5B`, `🟢 C ≥1B`, `⚪ small`, `🟣 ★ Your Server`) with an inline color legend.
  - Alliance Dossier member rows are color-coded by combat tier (`🔴 Whale HQ30+/200M+`, `🟡 Strong HQ27–29/120M+`, `🔵 Mid HQ24–26`, `⚪ Low ≤HQ23`).

## [1.0.52] - 2026-12-29
### Improved
- **~82% Intel API quota savings (`bot/intel_radar.py`, `bot/intel_tab.py`):**
  - Added **30-day cold cache TTL** (`is_alliance_fresh`) for tiny/dead alliances (`<500M` power & `<15` members) so subsequent scans never re-spend daily quota on inactive shells.
  - Added **`⚡ Competitive`** toolbar button (`refresh_competitive`) to refresh only competitive alliances (`≥1B` or `≥25` members) across cached servers (~15–25 req/server).
  - Added **comma-separated batch tag lookup** (`TAG1, TAG2, TAG3` in the Alliance box = 1 req per rival alliance).
- **0-quota local cache applicant screening (`find_cached_member`, `⚡ Cache only (0 req)`):**
  - **`🧾 Applies`** now searches all locally cached alliance rosters in `intel_cache.db` + `lastz.db` automatically when API quota is `0` or in explicit `0 req` mode, instantly showing prior alliance, HQ, power, kills, coords and ex-member history without spending API quota.
- **Documentation updated (`README.md`, `README.es.md`, About tab):**
  - Added complete English and Spanish guides covering the isolated `🛰 Intel` module, official Last Z Radar API setup (`config.local.json`), quota-saving workflows, and read-only 3-way Applicant Screening.

## [1.0.51] - 2026-12-29
### Fixed
- **Intel toolbar horizontal overflow (`bot/intel_tab.py`):** added compact `Intel.TButton` padding and rebalanced buttons across Rows 1 & 2 so **`🧾 Solicitudes`** and the daily quota badge are always clearly visible inside 960px without clipping.

## [1.0.50] - 2026-12-29
### Added
- **3-Way Applicant Background Screening (`bot/lua_scripts.py`, `bot/lastz_agent.py`, `bot/intel_radar.py`, `bot/intel_tab.py`):**
  - Read-only passive snapshot of pending alliance join applications (`MsgDefines.AlApplyList` -> `ranking/pending_applies.json`, never accepts or rejects automatically).
  - New **`🧾 Applies (N)`** button & screening window inside the **`🛰 Intel`** tab that cross-references any pending or manually entered applicant across **3 sources**: live game application + **Last Z Radar API** (prior alliance, `previous_names` rename history, peak vs current power drop %, combat vs farm ratio, kills, up to 4 squads/troop tiers) + **local `lastz.db` history** (catches returning ex-members by UID or prior name, showing their previous VS average and contribution).
  - Generates an automatic traffic-light verdict (`🟢 Solid` / `🟡 Review` / `🔴 Alert`) and a 1-click **`📋 Copy R4/R5 report`** summary for officer chat.

## [1.0.49] - 2026-12-29
### Improved
- **Sortable columns (`▲/▼`) & live player filters in Intel Alliance Dossier (`bot/intel_tab.py`):**
  - Click any column header (`Player`, `Rank`, `HQ`, `Power`, `Kills`, `Sq #1`, `Troops / Faction`, `Shield`, `Coords`) to sort ascending/descending using true numeric/text values, with `▲/▼` indicators on both the main Intel table and the Alliance Dossier.
  - Added live player-name / troop search box plus `Rank` (`R5–R1`) and `HQ` (`HQ30+`, `HQ28+`, `HQ27+`, `HQ25+`, `≤24`) filters with `Showing X / N` counter, and widened the `Rank` column header so it never clips.

## [1.0.48] - 2026-12-29
### Improved
- **Full HQ distribution, official server rank & real Radar freshness (`bot/intel_radar.py`, `bot/intel_tab.py`):**
  - Replaced the narrow `HQ30+ / HQ28+` columns with **`HQ Avg/Max`** and full 4-band distribution **`30+ · 27-29 · 24-26 · ≤23`** (plus exact level-by-level breakdown inside the Alliance Dossier), official in-server rank (`Rk` from `raw.ranks`), real Last Z Radar scan age (`Radar`), and an **`Active only (≥1B / ≥25m)`** filter to hide dead/tiny alliances.
  - Tuned table column widths so all 12 columns fit cleanly without right-edge clipping.
- **Troop type, tier & faction visibility (`summarize_player_squads`):**
  - Alliance Dossier now shows a dedicated **`Troops / Faction (Sq #1)`** column (e.g. `T9 Berserk Shooter · 5×WoD`) alongside Squad #1 power when enriched, and the Commander Intel Card details exact troop tiers, counts, wounded, dominant faction, and all 5 heroes per squad.
- **Game-ready coordinates & Live Map links (`format_game_coords`, `map_web_url`, `alliance_hive_coords`):**
  - Computes alliance median **Hive coordinates** (`X:Y`) with 1-click Copy and **`🗺 Open Hive on Map`** (`lastzradar.com/map?server=N&x=X&y=Y`).
  - Right-click any member in the Dossier (or use buttons in the Commander Card) to copy in-game coordinates (`X:Y` or `S:N X:Y`) or jump straight to their Live Map location.
- **All indexed servers visible + web shortcuts for SvS/States/Compare:**
  - Server strip now displays **all indexed servers** (including `0/N` servers waiting to be scanned) with right-click single-server scan & web shortcuts (`State`, `SvS`, `Live Map`), quota confirmation before scanning >3 servers, and toolbar shortcuts for **`🌐 SvS`**, **`🌎 States`** (with 0-quota global server catalog count via `sitemap.xml`), and **`⚖ Compare`**.

## [1.0.47] - 2026-12-29
### Fixed
- **Intel tab server-card `TclError: bad screen distance "0 2"` (`bot/intel_tab.py`):** moved tuple vertical padding `pady=(0, 2)` from `tk.Label(...)` to `lbl2.pack(...)` and added a headless Tkinter widget smoke test covering `IntelTab`, Alliance Dossier, and Commander Intel Card.

## [1.0.46] - 2026-12-29
### Added
- **Isolated `🛰 Intel` tab (`bot/intel_radar.py`, `bot/intel_tab.py`):** 100% decoupled external scouting module powered exclusively by the official Last Z Radar REST API (`https://api.lastzradar.com/v1`) — zero Frida, zero game memory hooks, zero chatbot/chat link, works even with the game closed.
  - Dedicated SQLite cache (`ranking/intel_cache.db`, separate from `lastz.db`) with daily quota reserve guard and resumable neighbor-server scanning.
  - Instant 1-request Alliance & Commander lookups, Alliance Dossier popup (full roster, HQ30+/HQ28+ counts, Top 5 / Top 10 whale squad enrichment), Commander Intel Card (power breakdown, shield timer, name history, visiting server, up to 4 squads with troops & heroes), and direct links to official SvS Attendance pages (`/svs?map=<server>`).
  - 1-click exports to standalone dark HTML reports, CSV tables, and clipboard summaries.
- **Private API Key storage in Settings (`bot/config_gui.py` + Intel `🔑 API Key` dialog):** saves `lastzradar_api_key` and `intel_servers` exclusively in local gitignored `config.local.json` (never in `config.json`) with masked input and live `/v1/quota` check.

## [1.0.45] - 2026-12-29
### Fixed
- **Silently drop LLM refusal/hedge ramblings (`chatbot._REFUSAL_RE`):** outputs like `"No puedo responder eso, pero..."` or `"I can't confirm..."` are now discarded cleanly instead of leaking out-of-context filler into alliance chat.
- **Skip plain-name vocatives addressed to another player (`chatbot._addressed_to_recent_speaker`):** detects messages starting with the name/nickname of another recent speaker without `@` (e.g. `"Cabri ...?"`) so 1-on-1 banter between teammates is ignored while direct questions to you still work.

## [1.0.44] - 2026-12-29
### Fixed
- **Muted automatic LLM replies in `r4r5` officer room (`chat_llm_rooms` defaults to `['alliance']`):** all officer report commands (`reporte`, `top`, `vs`, `sinaporte`, `bajas`, `jugador`, etc.) and explicit `!bot` still work in `r4r5`, while automatic chatbot replies stay strictly in `alliance` so officer discussions are never interrupted.
- **Fixed word-boundary question detection (`chatbot._Q_START_RE`):** words starting with a question prefix like `however`, `whatever`, or `whereas` no longer trigger chatbot replies on non-question statements.
- **Filtered rhetorical/admin group questions & stripped Markdown (`chatbot._RHETORICAL_Q`, `_clean_lms_output`):** skips group rhetorical checks (`did everyone...`, `who can i kick...`), strips raw `**bold**` / `` `code` `` before sending to in-game chat, and tightens anti-hallucination rules for unknown mechanics.

## [1.0.43] - 2026-12-29
### Added
- **Complete Season 2 Everfrost Era KB & multilingual aliases (`chatbot.py`, `game_knowledge.md`, `game_knowledge.en.md`):** added verified Everfrost Era details (world-map gathering nodes preserved, Frozen Rescue exact animal rewards including 300 Badges/Elk, Frostbane vs Snow Leopard 2× Cores, daily Bio Lab timing trick, Mastery Hall 5-pt Resistance Boost reserve, Snowman Lv.20 +3% ATK/DEF, 6/3/1 Arctic Ice Pits, 1 hook = 5 fish/min) and direct RAG aliases (`elk/ciervo`, `mammoth/mamut`, `boar`, `fox/zorro`, `lotus`, `windmill/lumberyard`, `snowflakes`, `depot`, `fortress`).

## [1.0.42] - 2026-12-28
### Fixed
- **Monotonic VS day protection (`db.save_vs`, `lastz_agent._vs_snapshot`):** refuses to overwrite a completed VS day with a lower post-reset snapshot (e.g. during server clock skew just before `00:00` Apocalypse Time) and rolls late `23:30–23:59` resets forward to the new day, preventing previous days' VS scores from being lost in the weekly sum.
- **Show both personal AND alliance weekly totals on Status `VS WEEK` card (`reports.player_kpis`, `dashboard._update_status_kpis`):** `vs_week_summary` is now computed every day of the week (not only Sunday), displaying your live multi-day personal sum together with `[TAG] Alliance vs Rival (Nd)` right beneath it.

## [1.0.41] - 2026-12-28
### Fixed
- **Aligned game clock to real Apocalypse Time (`UTC-2`, daily reset at `02:00 UTC`):** `lastz_agent._game_now()` and `reports.live_presence()` now apply `game_utc_offset` (default `-2`) instead of `UTC+0`, plus an anti-carryover guard in `_vs_snapshot()` — preventing Monday's ongoing VS scores from being duplicated under Tuesday's date between `00:00–02:00 UTC` (which doubled `VS week`).
- **Eliminated transient blank columns on Reports auto-refresh (`db.connect_ro`, `dashboard._load_informe`):**
  - All read queries in `db.py` now use pure read-only WAL connections (`PRAGMA query_only=ON`, `PRAGMA busy_timeout=15000`) and run schema/CSV migration only once per process instead of acquiring write locks on every query — eliminating SQLite lock collisions while the watch writes snapshots.
  - Added an anti-degradation guard in `dashboard._load_informe(from_poll=True)` so a transient empty or partial read during the 60s background refresh never blanks out previously visible columns (`Power`, `Contrib`, `VS`, `Hours`), and preserved table scroll position across auto-refreshes.

## [1.0.40] - 2026-12-28
### Changed
- **Balanced, lag-free snapshot cadence (`lastz_agent.py`):**
  - `vs_snap_secs` default lowered to **5 min (`300s`)** (0 network packets — reads client RAM only).
  - `rank_snap_secs` default lowered to **10 min (`600s`)** (2 light ranking requests every 10 min) + automatic event-driven refresh right after a tech donation (with 2-min anti-spam cooldown) so contribution updates almost immediately.
  - Decoupled personal tech-tree scan (`science_snapshot`) onto its own **30 min (`1800s`)** `tech_snap_secs` timer to keep Unity main-thread load minimal.

## [1.0.39] - 2026-12-28
### Fixed
- **Gift code extraction from official news feed (`alliance_data._news_message`):** now matches `Código de canje:`, `Código de regalo:`, `Gift code:`, `Redemption code:`, and multilingual variants (fixing missed weekly codes when the official site switched from `Código:` to `Código de canje:`).
- **Preserve `news_seen` across midnight restarts (`lastz_agent._watch_state_load`):** keeps `news_seen`, `vs_slots_done`, `alert_ts`, and `tech_*` when the calendar day rolls over so overnight news/gift codes are never silently swallowed by a fresh baseline.

## [1.0.38] - 2026-12-28
### Added
- **Live pre-response context skill (`chatbot.build_live_context`, `lastz_agent._gather_chat_context`):** seeds up to 150 timestamped chat messages per room (`deque(maxlen=250)`), fetches active alliance board announcements sorted by recency (`AllianceAnnouncementManager`), and injects game clock + VS day / SvS Save Week status + older topic-matching messages into the LLM prompt before answering.
### Fixed
- **Anti-hallucination gate for live event/schedule questions (`chatbot._LIVE_STATUS_Q`):** questions asking whether an alliance event already happened or what time the alliance runs it now require concrete evidence in prior chat history or alliance notices; otherwise the bot stays silent instead of guessing or reciting generic mechanics.
- **Ignore `@mentions` directed to other players (`chatbot._directed_to_other`):** skips messages explicitly tagging another alliance member (while still answering `@All` and direct mentions of your own account).
- **Clean LM Studio model-loading spinner (`chatbot._clean_lms_output`):** strips `Loading <model> 0% ⠋ ...` progress frames from `lms chat` stdout so valid answers aren't rejected by length checks.

## [1.0.37] - 2026-12-28
### Added
- **Protected Backup & Restore controls in Settings (`config_gui.py`, `db.list_backups`, `db.restore_backup`):** keeps sensitive database recovery safely inside **Settings** (never on the main screen), with backup selector, **Backup now**, **Restore…** (SQLite integrity validation + warning confirmation + automatic `lastz_pre_restore_*.db` safety copy before restoring via atomic `.backup()`), and **Folder** shortcut.

## [1.0.36] - 2026-12-27
### Fixed
- **Aligned connection-time (`Hours`) windows to game time (UTC / Apocalypse):** `reports.live_presence()` now converts UTC day and ISO-week boundaries to local time, fixing `Hours = —` (0 min) during Sunday evening game-week rollovers (`20:00–23:59` UTC-4) so online hours immediately feed into **Reports** and the **15% Effective Activity** block of the Score formula.
### Added
- **Automatic weekly SQLite backups (`db.backup_weekly`):** saves atomic WAL-safe snapshots per ISO week into `ranking/backups/lastz_<YYYY-Www>.db` (refreshed every 6h, retaining the last 16 weeks).

## [1.0.35] - 2026-12-27
### Fixed
- **Protected weekly & daily contribution from reset overwrites (`db.save_member_metrics` + `db.member_metrics_for_week`):**
  - `save_member_metrics()` now preserves `MAX(contrib_dia)` and `MAX(contrib_sem)` within the same game day so a post-reset or empty response can never zero out accumulated donations.
  - `member_metrics_for_week()` recovers each member's `MAX(contrib_sem)` across the ISO week (`Mon..Sun`), immediately restoring full `2026-W52` weekly contributions (`6.3M+`) even after Sunday's pre-fix overwrite.
  - `member_metrics_baseline_for_week()` prefers real numeric UIDs from the start of the week over 100%-legacy OCR (`csv:`) snapshots from the previous week, eliminating false `New` labels caused by OCR name mismatches.

## [1.0.34] - 2026-12-27
### Fixed
- **Week-rollover Reports bug (`lastz_agent.rank_export` + `reports.live_report`):**
  - `rank_export()` now timestamps `member_metrics.fecha` using **game/Apocalypse date** (`_game_now().date()`) instead of PC local date, keeping `member_metrics` and `vs_snapshots` aligned across UTC/game-time day and ISO-week rollovers.
  - Added an active-roster fallback in weekly consolidated mode when a new ISO week has VS data before its first `member_metrics` snapshot arrives, so `Rank`, `HQ`, `Power`, and `Kills` never collapse to `—`.
  - Stopped 4-week rolling VS (`vs_4w`) from spawning phantom active rows when a week has no roster snapshot yet, eliminating leaked former members from the `All` count.

## [1.0.33] - 2026-12-27
### Fixed
- Deduplicated rival player rows per `(dia, tema, ts)` in `db.vs_week_duel_summary()` and `db.vs_scores_for_day()` (matching `mia` deduplication) so legacy snapshots with duplicate rows never double-count rival daily/weekly totals or flip won days.

## [1.0.32] - 2026-12-27
### Fixed
- **Sunday VS Settlement display & zero-score rank bug (`db.vs_week_duel_summary`, `reports.player_kpis`, `dashboard.py`):**
  - Never assigns an arbitrary rank (e.g. `#40 / 98`) or filled progress bar when `VS Today == 0`.
  - On Sunday settlement (`prep`, `0 vs 0`), the Status Duel panel automatically displays the closing week's full VS results (`days won–lost`, alliance vs rival weekly totals, tug-of-war bar, and weekly Top 5) instead of staying stuck on `"Waiting for today's duel snapshot..."`.
- Deduplicated repeated `[watch] radar: N FINISHED guardados...` log lines in both `lastz_agent.py` and the Status live activity feed, and removed the broken shield glyph on the `ALLIANCE` card.

## [1.0.31] - 2026-12-27
### Fixed
- **Clean Spanish & English Settings UI + live language switching (`bot/config_gui.py`, `bot/i18n.py`):** removed mixed English/Spanish jargon in Spanish mode (`briefing`, `speedups`, `cooldown`, `toast`, `poll`, `verify token`) and broken Tk shield emoji glyphs, added complete ES/EN translations, and wired the `Interface language` combobox to translate the Settings window immediately on selection.

## [1.0.30] - 2026-12-27
### Added
- **Live hot-reload of `config.json` / `config.local.json` (`config.reload_config_if_changed`):** the running watch detects config file changes every ~15s and applies them in place (chat mode, cooldowns, VS/SvS toggles, speedup hooks) with no recompiling or manual restart needed.
- **🛡️ VS / SvS Automation section in Settings (`bot/config_gui.py`):**
  - 1-click **`SvS Save / Defense Week`** (`svs_save_week`) switch that pauses daily VS spending briefings and automatic Wednesday/Friday VS speedups while keeping hospital heal speedups, alliance helps, incoming attack alerts, and the Friday pre-combat shield reminder active.
  - Individual toggles for `vs_briefing`, `vs_as_announce`, `vs_day_speedups`, `heal_speedup`, `radar_save_days`, and `attack_alerts`, synced cleanly across `config.json` and `config.local.json`.

## [1.0.29] - 2026-12-27
### Added
- **Day-of-week & activity filter in Reports (`Día / Day`):** select **`Consolidated (wk)`** for the full ISO week summary or pick any specific day (`Mon · Vehicle`, `Tue · Buildings`, `Wed · Science`, `Thu · Heroes`, `Fri · Growth`, `Sat · Combat`, `Sun · Prep`) with automatic data availability indicators.
- Daily mode computes isolated single-day metrics (`Day VS`, `Day contrib`, daily online hours, 1-day `ΔPower`/`ΔKills` vs previous snapshot, and daily 0–100 Score), updates table headers + activity/duel banner dynamically, adapts the Player Card summary, and exports daily CSVs (`reporte_<date>_<activity>.csv`).
- Added weekday/activity arguments to chat commands: `!duelo <día>` / `!duel <day>` / `!vs <día>` (e.g. `!duelo miercoles`, `!vs tue`, `!duelo ciencia`) and `!reporte <día>` / `!report <day>`.

## [1.0.28] - 2026-12-25
### Added
- **Dedicated `Alliance / Alianza` column in Reports:** always visible right after `Player / Jugador`, showing the active alliance `[TAG]` for current members and the live destination (`[TAG]`, `No alliance`, `Banned`, or `—`) for former members.
- Click the **`Alliance / Alianza`** header to sort/group players by alliance, and type any alliance tag, alliance name, or renamed player nick directly into **Search** to filter across active & former members.
- **CSV Export** now includes the `alianza` column and exports former members (`ex_miembros_<week>.csv`) when the `Former / Ex-miembros` filter is active.

## [1.0.27] - 2026-12-25
### Added
- **Former-member current location tracking** (`db.save_former_location`, `db.former_locations`, `LUA_USER_LOOKUP_SEND/READ`, `LastZAgent.lookup_user` / `_former_loc_tick`, CLI `exloc`): gently queries live player profiles by UID (`get.new.user.info`, at most 1 stale UID per watch cycle, refreshed every 12h) to track which alliance former members moved to (and detect renames or no-alliance/banned status).
- **Reports → Former**, **Player Card**, and **`!jugador` / `!player`** now display each former member's live destination (e.g., `Former · [TAG]`, `📍 Now in: [TAG] Alliance Name · srv # · HQ · Power`, and `→ [TAG]`).

## [1.0.26] - 2026-12-25
### Added
- **Interactive Player Detail Card** (`reports.player_detail`, `db.member_timeline`): double-click or press `Enter` on any player (active or former) in **Reports** or **Activity** to open a detailed popup with 6 KPIs, daily metrics timeline, and VS Duel history.
- **One-click Copy & Context Menu:** right-click any player row (or press `Ctrl+C`) to copy exact player name (including Unicode/CJK symbols), copy the 1-line summary card, or copy full history; also added buttons inside the Player Card with instant clipboard feedback.
- Added a clickable **`Former / Ex-miembros`** KPI pill to the **Reports** KPI bar for 1-click access to historical former members.

## [1.0.25] - 2026-12-25
### Added
- **Former-member historical lookup (`db.former_members`, `reports.former_members_report`):** players who left or transferred out of the alliance remain queryable with their last recorded snapshot (rank, HQ, Power, Kills, Contribution, last-week VS, and last seen date) without polluting active alliance metrics.
- `!jugador <name>` / `!player <name>` automatically falls back to former members when not in the active roster (`Ex(MM-DD)` / `Former(MM-DD)`).
- **Reports** tab adds a **`Former / Ex-miembros`** filter and includes matching former members automatically when searching by name.
- Added repository governance & community health files (`SECURITY.md`, `LICENSE`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, Issue/PR templates, `.github/FUNDING.yml`) and live GitHub Release/Downloads badges.
- Documented the full 0–100 Score methodology (preamble, objectives, scope, formula, design rationale, and status rules) in the READMEs and Wiki (`Scoring-and-Reports` / `Ranking-y-baremo`), and anonymized public screenshots/docs.

## [1.0.24] - 2026-12-24
### Fixed
- `db.vs_today()` now selects the most recent saved game-day snapshot (`ORDER BY dia DESC, ts DESC`) so UTC/game-time day rollovers show immediately even when local PC time is still on the previous calendar date.
- Replaced ambiguous `"Us"` label on the Duel bar with the live alliance `[TAG]` (`[TAG] X vs Rival Y`).
- Adjusted default window height (`960x760`) and vertical padding so the bottom action bar is always visible without resizing.

## [1.0.23] - 2026-12-24
### Changed
- Redesigned the **Status** tab into compact alliance KPI cards with `#rank / N` badges and proportional progress bars (no vertical stretching on maximized windows).
- Added a two-column lower dashboard: live **Today's VS Duel** tug-of-war bar + Alliance Top 5 on the left, and clickable **Alliance Health** tiles + live recent watch events on the right.
### Fixed
- Fixed daily VS reset handling so live new-day scores are never overwritten by yesterday's higher snapshot.

## [1.0.22] - 2026-12-24
### Added
- Personal alliance KPI grid on the **Status** tab showing internal alliance ranks (`#pos / N`) for VS Today, VS Week, Overall Score, Power, Kills, and Contribution (`reports.player_kpis`).
- Clickable KPI status summary bar above the **Reports** table (`All`, `Elite`, `Efficient`, `Active`, `Mid`, `New`, `No output`, `Inactive`, `-Power`, `Farms`).

## [1.0.21] - 2026-12-24
### Fixed
- Fixed stalled alliance tech donations when the Alliance Tech panel stays closed: switched from stale cached `sci.useNum` to live `GetResDonateRestCount()`, synchronized via `AlScienceNumFresh(scienceId)`, added `CanDonateScience` fallback, and guarded `LUA_STATUS` when `MailDataManager` is nil.

## [1.0.20] - 2026-12-23
### Added
- Direct `!metodo` / `!formula` / `!method` chat command returning the exact 0–100 Score formula without LLM involvement.
- Documented all bot report commands and Score calculation rules inside `bot/game_knowledge.md` + `bot/chatbot.py` topic aliases so the LLM never hallucinates report definitions.
### Changed
- Clarified the `!top` chat header (`Top N Score (0-100 · VS+Contrib+Kills+ΔPower+Act)`).

## [1.0.19] - 2026-12-23
### Fixed
- Added `reports.normalize_report_cmd()` to handle human command variations (`Reporte!`, `¡Reporte!`, `/reporte`, rich-text `@mention` tags, multi-word aliases, and bare commands in `r4r5`).

## [1.0.18] - 2026-12-23
### Added
- 3 daily Alliance Duel (VS) strategy reminders (`00:00`, `08:00`, `16:00` game time) posted to the Alliance Announcement board and alliance chat, deduplicated per slot.
### Fixed
- Fixed `Localization.GetString(tonumber(k))` lookup in `LUA_SCIENCE_DUMP` and added French Christmas alias (`balayage`) in `bot/chatbot.py`.

## [1.0.17] - 2026-12-23
### Added
- Christmas event documentation (Xmas Camp distance milestones & Quick Sweep, Gift Prep & Parade Party rules, Snowball Fight, Lucky Gift Machine) in `bot/game_knowledge.md` with multilingual aliases.
### Changed
- Pointed NSIS Desktop and Start Menu shortcuts directly to `lastz-companion.exe` (eliminating `.bat` console flash and enabling Windows taskbar pinning).

## [1.0.16] - 2026-12-22
### Changed
- Resolved all 21 real in-game research branch names via `Localization.GetString` and switched Spanish Tech Advisor labels to `"Insignias (Mié)"` / `"Solo recursos"`.

## [1.0.15] - 2026-12-22
### Fixed
- Fixed Tkinter `_tkinter.TclError: bad screen distance "6 2"` on `tk.Label` in the Tech tab and missing `columns=` in the baremo Treeview.

## [1.0.14] - 2026-12-22
### Added
- Private **Tech Advisor** (`🔬 Tech`) tab reading all 21 personal research branches passively from `DataCenter.ScienceDataManager` / `ScienceTemplateManager` with day-aware badge/resource recommendations (100% private, never sent to chat).

## [1.0.13] - 2026-12-22
### Added
- Sortable headers, search box, `Online / Offline` filter, `Hide farms`, and accumulated `Today | Week | Total | Sess. | Last seen` columns in the **Activity** tab.
### Fixed
- Fixed ghost-online presence sessions across watch restarts via `base`-wave reconciliation and deduplicated CSV-to-SQLite presence imports.

## [1.0.12] - 2026-12-22
### Fixed
- Restored real total Power and Kills (+ weekly deltas) in **Reports** and `!player` using live `LuaEntry.Player.power`.
- Added personal-progress question filter (`_PERSONAL_Q`), anti-fabrication prompt rules, and `_lang_mismatch` guard in `bot/chatbot.py`.

## [1.0.11] - 2026-12-22
### Added
- Modular domain architecture (`config.py`, `lua_scripts.py`, `transport.py`, `chatbot.py`, `alliance_data.py`, `reports.py`, `db.py`) allowing Frida-free unit tests in CI.
- Daily Duel ranking (`!duel` / `!vs today`) and hybrid natural-language report detection.

## [1.0.10] - 2026-12-22
### Fixed
- Capped `chat_new()` payload at 25 messages / 5,500 chars to avoid the 8 KB `Debug.Log` drop and reattach loops.
- Improved French question detection without `?`, added StressWar planner references, and switched dashboard to normal window mode with optional `📌` pin.

## [1.0.9] - 2026-12-22
### Added
- Unified general tracking report (0–100 activity-weighted Score, `Before vs Now` deltas, War vs Drop power loss, automatic statuses) and hardened NSIS installer.

## [1.0.0] - [1.0.8] - 2026-12-21
### Added
- Initial public releases: PyInstaller `--onedir` single-app desktop dashboard (`lastz-companion.exe`), NSIS installer with SignPath Authenticode code signing, SQLite storage (`ranking/lastz.db`), 12-language documentation, local LM Studio chatbot, event-driven help/hospital queues, daily claims, and incoming attack Windows toast alerts.
