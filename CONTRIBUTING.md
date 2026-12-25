# Contributing to lastz-companion

Thank you for considering contributing to **lastz-companion**! Every bug report,
translation fix, documentation improvement, and pull request is welcome.

## Architecture Overview

Domain modules under `bot/` form an acyclic dependency graph so core logic can
be tested in CI without Frida, Tkinter, or the game running:

- `bot/config.py` — paths, `config.json` / `config.local.json`, language helpers
- `bot/lua_scripts.py` — pure Lua payloads injected in-game
- `bot/transport.py` — Frida IPC bridge & Windows toast alerts
- `bot/chatbot.py` — section RAG (`_kb_select`), multilingual detection, local LLM wrapper
- `bot/alliance_data.py` — VS daily briefings, official news feed, presence summary
- `bot/reports.py` — unified 0–100 Score tracking, alliance KPIs, chat report triggers, private Tech Advisor
- `bot/db.py` — local SQLite (`ranking/lastz.db`, WAL mode)
- `bot/dashboard.py` — Tkinter desktop UI
- `bot/i18n.py` — UI translations (`es` / `en`)

## Before Opening a Pull Request

1. **Run the unit test suite** (zero `ResourceWarning`s allowed):
   ```bash
   python -X utf8 -W error::ResourceWarning -m unittest discover -s tests -v
   ```
2. **Run the Tkinter GUI smoke check** if you modified `bot/dashboard.py` or `bot/i18n.py`:
   ```bash
   python -X utf8 -c "import sys; sys.path.insert(0,'bot'); import dashboard; a=dashboard.App(); a.update_idletasks(); a.destroy(); print('TK_SMOKE_OK')"
   ```
3. **Update documentation** (`bot/game_api.md`, `README.md`, `README.es.md`, and `CHANGELOG.md`) when adding commands, config keys, or changing scoring/UI behavior.
4. **Privacy & OPSEC:** Never commit personal account names, server IDs, alliance rosters, `config.local.json`, `excepciones.csv`, SQLite databases, or un-anonymized screenshots.
5. **Scope & Fair Play:** Do not submit features designed to bypass anti-cheat / anti-bot protections or create abusive PvP/war automation.

## Commit & Release Style

- Keep commits focused and descriptive (`feat:`, `fix:`, `docs:`, `chore:`).
- Bump `VERSION` and add a concise entry in `CHANGELOG.md` when preparing a release tag (`v1.0.x`).
