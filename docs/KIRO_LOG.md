# KIRO_LOG — how Kiro built TabQuest Patrol

One row per real Kiro session. Times are ET.

| time (ET) | surface | what | artifact | commit |
| --- | --- | --- | --- | --- |
| 2026-12-02 02:15–02:27 | CLI 3.8.1 V3 `--mode spec` | steering (product, tech, structure) + requirements-first spec `tabquest-patrol` | `.kiro/steering/`, `.kiro/specs/tabquest-patrol/` | 9b72148 |
| 2026-12-02 02:28–02:36 | CLI `--mode spec` | spec revised after review against a real Kiro Crew 0.14.0 install (in-gateway Python routes, Hypothesis PBT, paused silent cron) | `.kiro/specs/tabquest-patrol/` | 9b72148 |
| 2026-12-02 02:39–02:50 | CLI + PBT, session `sess_40e3f495` | tasks 1–8: patrol_core + 17 Hypothesis properties, storage, CLI runner, routes; Hypothesis caught an identity-key collision | `backend/` | e4fd6aa |
