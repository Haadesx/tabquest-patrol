---
inclusion: always
---

# Structure

```
app.json                      manifest (repo root)
agents/patrol.json            patrol agent; calls the app routes
skills/keyboard-trap-triage/  SKILL.md
backend/app_hooks.py          in-gateway hooks: register_routes, on_startup, on_shutdown
backend/patrol_core.py        pure logic, no gateway imports (verdict, diff, identity, validation)
backend/storage.py            store and trace file I/O, atomic writes
backend/tests/                pytest and Hypothesis tests
ui/                           React dashboard page "Patrol log" (Vite, externals)
LICENSE                       MIT
README.md                     install, TABQUEST_HOME setup, Windows note, "How Kiro built this"
.kiro/specs/                  specs
.refs/                        Kiro Crew docs (read-only references)
```

- Routes live under `/api/apps/tabquest-patrol/`: `targets` (list, add, remove), `run`, `report`, `codegen`, `state`.
- The cron `nightly-patrol` is declared in `app.json` with `"enabled": false` and `"silent": true`. Its message calls `GET .../state` first.
- `backend/patrol_core.py` does no I/O and imports nothing from the gateway or from `app_hooks.py`.
- The store is one JSON file in the app storage directory. Traces are separate files beside it.
