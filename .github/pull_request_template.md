## Summary
Briefly describe what this PR changes and why.

## Checklist
- [ ] Ran `python -X utf8 -W error::ResourceWarning -m unittest discover -s tests -v` (all pass, zero warnings)
- [ ] Ran GUI smoke test if `bot/dashboard.py` or `bot/i18n.py` changed
- [ ] Updated `CHANGELOG.md` / docs (`README*.md`, `bot/game_api.md`) where applicable
- [ ] Verified no private data (player nicks, server IDs, alliance rosters, `config.local.json`, `.db` files) is included
