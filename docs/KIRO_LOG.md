# KIRO_LOG — how Kiro built TabQuest Patrol

One row per real Kiro session. Times are ET.

| time (ET) | surface | what | artifact | commit |
| --- | --- | --- | --- | --- |
| 2026-12-02 02:15–02:27 | CLI 3.8.1 V3 `--mode spec` | steering (product, tech, structure) + requirements-first spec `tabquest-patrol` | `.kiro/steering/`, `.kiro/specs/tabquest-patrol/` | 9b72148 |
| 2026-12-02 02:28–02:36 | CLI `--mode spec` | spec revised after review against a real Kiro Crew 0.14.0 install (in-gateway Python routes, Hypothesis PBT, paused silent cron) | `.kiro/specs/tabquest-patrol/` | 9b72148 |
| 2026-12-02 02:39–02:50 | CLI + PBT, session `sess_40e3f495` | tasks 1–8: patrol_core + 17 Hypothesis properties, storage, CLI runner, routes; Hypothesis caught an identity-key collision | `backend/` | e4fd6aa |
| 2026-12-02 02:53–03:10 | CLI, session `sess_8ced3555` | tasks 9-16: patrol agent + skill, app.json + paused nightly cron, Patrol log UI (React/Vite), manifest tests, LICENSE, README, live run against the Kiroween fixtures | `agents/`, `skills/`, `app.json`, `ui/`, `scripts/live_acceptance.py`, `docs/live-acceptance.md` | 74a7e14 |
| 2026-12-02 03:11–03:19 | CLI + PBT, session `sess_903f1f7c` | review fix: verdict precedence trap > blocked > focus-lost > completed > intentional-loop; UI warded-circle note; live run re-recorded | `backend/patrol_core.py`, `ui/src/`, `docs/evidence/` | 74a7e14 |
| 2026-12-02 04:49–04:53 | CLI (claude-haiku-5.5), sessions sess_80f1bb24 sess_93b9aec6 sess_52de6599 sess_ed676f87  | hooks: created backend/UI test hooks, found cmd.exe can't run the venv path, added scripts/test-backend.mjs; verified the hook runs the full suite on a Kiro save | `.kiro/hooks/`, `scripts/test-backend.mjs`, `docs/evidence/hooks-verified.md` | 3ca2e79 |
| 2026-12-02 12:13–12:32 | CLI (claude-opus-5.5), session `sess_24b901a2` | v1.1: Crew notifications for new trap/blocked findings (state.notify) + draft-fix route and accessible dialog; Properties 18–21 | `backend/`, `ui/src/`, `.kiro/specs/tabquest-patrol/` | cd42749 |
| 2026-12-03 02:07-02:14 | CLI (mate-kiro-worker), session `sess_3fde0ce4` | G-55: Req 1.13 + manifest test: ui.entry resolves under ui/ to the committed bundle (follow-up to #1; 2 mutants fail it) | `.kiro/specs/tabquest-patrol/`, `backend/tests/test_manifest.py` | 6b26870 |
| 2026-12-03 00:12 | CLI (hades-kiro on Hades's machine, Claude Haiku 5.5), session not recorded in #1 | G-55: `ui.entry` relative to `ui/`, fixing the Patrol page that failed to load on Kiro Crew 0.14.1; verified in Crew by Hades (#1) | `app.json`, `.kiro/specs/tabquest-patrol/design.md` | 0fb5973 |
| 2026-12-03 02:20-02:53 | CLI (mate-kiro, dedicated Patrol session, claude-opus-5.5), session `sess_d2b080c8` | #3: CI on PRs (backend pytest + UI typecheck/lint/test/build on Ubuntu/Windows/macOS, Linux ui/dist freshness), PATROL_CI skip guard with 3 Hypothesis properties; green run 47059802847, red runs 47059267993/47059472630 on throwaway #6 | `.github/workflows/ci.yml`, `backend/tests/skip_guard.py`, `.kiro/specs/patrol-ci/` | 00cf578, dfec197, 10d95d7 |
