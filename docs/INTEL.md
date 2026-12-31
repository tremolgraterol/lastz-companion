<p align="right"><a href="../README.md">← Back to README</a> · <b>English</b> · <a href="INTEL.es.md">Español</a></p>

# Intel & 3-Way Applicant Screening (`🛰 Intel`)

The **`🛰 Intel`** tab (`bot/intel_radar.py` + `bot/intel_tab.py`) is a **100% isolated scouting module** powered exclusively by the official public [Last Z Radar API (`api.lastzradar.com/v1`)](https://api.lastzradar.com/).

- **Zero Frida injection & zero chat/chatbot link** — works even with the game completely closed.
- **Separate SQLite cache** (`ranking/intel_cache.db`), completely independent from `ranking/lastz.db`.
- **BYOK (Bring Your Own Key):** every user provides their own personal API key stored exclusively in local gitignored `config.local.json`.

<p align="center">
  <img src="../img/dashboard-intel.png" width="840" alt="Intel tab — S2 Threat Tiers, Alliances & Applies">
</p>

---

## 1. Setup (Free)

1. Sign in with a free Patreon account at **[api.lastzradar.com](https://api.lastzradar.com/)** and generate an API key:
   - **Free tier:** `1,000 req/day` (resets `00:00 UTC`).
   - **PRO tier:** `2,000 req/day` + faster scan refresh & full state/season maps.
2. Open **lastz-companion → `🛰 Intel` → `🔑 Key`** (or **Settings → Intel**) and paste your key (`lz_...`).
3. Click **Test quota** → **Save**. The key is saved **only** to local `config.local.json` (never committed or written to `config.json`).

---

## 2. S2 Threat Tier Indicators (`S / A / B / C` + `★ Your Server`)

- **Server Strip Cards:** each scanned server displays a colored top bar, **`[S / A / B / C]`** S2 threat tier (weighted by Top-5 power, `HQ30+`, `HQ27–29`, and PvP kills), Top-5 power, `HQ30+` count, and a **`★` purple highlight** for your own server.
  - Right-click any server card to scan only that server or open its live State / SvS / Map page.
- **Main Alliances Table:** color-coded inline by threat tier with a built-in legend:
  - 🔴 **S:** `≥ 13B` power or `≥ 15` HQ30
  - 🟡 **A:** `≥ 10B` power or `≥ 5` HQ30
  - 🔵 **B:** `≥ 5B` power
  - 🟢 **C:** `≥ 1B` power
  - 🟣 **`★ Your Srv`:** highlights alliances on your home server
- **Alliance Dossier Member Rows:** color-coded by combat tier (🔴 Whale `HQ30+/200M+`, 🟡 Strong `HQ27–29/120M+`, 🔵 Mid `HQ24–26`, ⚪ Low `≤HQ23`).

---

## 3. Quota-Saving Workflows (~82% Fewer Requests)

| Feature | How it saves quota |
|---|---|
| **30-day cold cache TTL** | Tiny/inactive shells (`< 500M` power & `< 15` members) are frozen in `intel_cache.db` for 30 days after initial discovery so daily refreshes never re-query dead alliances. |
| **`⚡ Competitive` button** | Refreshes **only** competitive alliances (`≥ 1B` power or `≥ 25` members) across your cached servers (~15–25 req/server instead of ~130). |
| **Batch tag lookup** | Type comma-separated tags in the Alliance box (`TAG1, TAG2, TAG3`) to refresh only specific rival alliances at **1 req per alliance**. |
| **`Active only (≥1B / ≥25m)` toggle** | Hides small/dead alliances locally in the table without spending any API calls. |
| **`⚡ Cache only (0 req)` screening** | Searches all locally cached alliance rosters + `lastz.db` with **0 API requests** (also runs automatically when daily quota hits `0`). |

---

## 4. Alliance Dossier, Commander Intel & Exports

Double-click any alliance row to open its full **Alliance Dossier**:
- **Full 4-band HQ distribution** (`30+ · 27-29 · 24-26 · ≤23`), `HQ Avg / Max`, official server rank (`Rk`), and real Last Z Radar scan age.
- **Clickable column sorting (`▲ / ▼`)** and live filters by player name, rank (`R5–R1`), and minimum HQ.
- **Commander squads & troops:** enrich Top 5 / Top 10 whales (or double-click any player) to inspect power breakdown (`Army / Heroes / Vehicle / Tech / Buildings`), **Troop Tier & Type**, **Hero Factions** (up to 4 squads), shield status, visiting status, and `previous_names`.
- **Hive & Coordinates:** computes median alliance Hive coordinates (`X:Y`), right-click to copy game-ready coordinates (`S:104 X:320 Y:410`) or open direct **Live Map / SvS / States / Compare** web links.
- **HTML & CSV Exports:** one-click executive **HTML report** and **CSV** exports straight from the local SQLite cache (`0` extra API requests).

---

## 5. 3-Way Applicant Screening (`🧾 Applies`)

- **100% Read-Only:** the watch passively snapshots pending join applications (`al.applylist` → `ranking/pending_applies.json`). **It never accepts or rejects any applicant automatically.**
- **3-Source Cross-Reference:** clicking **`🧾 Applies`** (or entering any player name/UID manually) cross-checks:
  1. **In-Game application** (current HQ, power, UID),
  2. **Last Z Radar API** (or local cache in `0 req` mode: prior alliance, `previous_names`, peak vs. current power, kills/losses, Squad #1 troops & faction),
  3. **Local `ranking/lastz.db` history** (matches UID, current name, and all `previous_names` to detect returning ex-members, past VS average, and max contribution).
- **Automatic Traffic-Light Verdict (`🟢 Solid / 🟡 Review / 🔴 Alert`)** + one-click **`📋 Copy R4/R5 report`** formatted for officer chat.
