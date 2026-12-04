# TabQuest Patrol: reference

Back to the [README](../README.md). How the app works: requirements, routes, agent tools, verdicts, notifications, storage, the cron and platforms.

## Requirements

- Kiro Crew gateway 0.13.0 or later (manifest `minKiroCrewVersion`). Tested on 0.14.0 and 0.14.1.
- `node` on the PATH, for the TabQuest CLI only. The app's backend runs in the gateway's own Python.
- A built TabQuest checkout (see `TABQUEST_HOME`).

The app makes no network requests. The CLI's browser makes the page requests.

## TABQUEST_HOME

`TABQUEST_HOME` points at a built TabQuest checkout (`pnpm build` in it). The app runs `node <TABQUEST_HOME>/packages/cli/dist/bin.js explore <task.json> --base <url> --out <trace.json>`. You can set it in three ways. A value saved from the UI or the route wins over the environment variable.

- The Patrol log setup panel. It shows while the value is unset or the CLI is not found.
- The route: `POST /api/apps/tabquest-patrol/state` with `{"tabquestHome": "/path/to/tabquest"}`.
- The environment of the gateway process:
  - macOS and Linux: `export TABQUEST_HOME=/path/to/tabquest`
  - Windows (PowerShell): `$env:TABQUEST_HOME = "C:\path\to\tabquest"`, or `setx TABQUEST_HOME "C:\path\to\tabquest"` for new sessions.

CLI exit codes, as TabQuest defines them: 0 nothing blocking, 1 trap or blocked, 2 usage error or crash, 3 truncated without a trap or blocked Finding. Patrol reads the trace for 0, 1 and 3, and records 2 and any other code as a Patrol error.

## Routes

All under `/api/apps/tabquest-patrol/`. They need the dashboard's signed-in session.

| Route | Purpose |
| --- | --- |
| `GET targets` | List Targets with latest status and `taskLabel`. |
| `POST targets` | Add a Target: `url` plus exactly one of `taskPath` or `goalText`. |
| `DELETE targets?targetId=` | Remove a Target and its traces. |
| `POST run` | Run the CLI for one Target (`targetId`) or for all of them. Each result carries `notification`: the type (`none`, `regression` or `inconclusive`), the alert count and how many alerts were delivered. |
| `GET report[?targetId=]` | Verdict, diff and counts (`new`, `fixed`, `unchanged`, `unseen`) per Target, with its `taskLabel` and `history`: every stored run, newest first, with its change against the previous usable run (v1.12). |
| `POST codegen` | Generate a Playwright regression spec from the latest trace. |
| `POST draft-fix` | Takes `targetId` and `findingKey` (a `key` from the report diff). Returns a Markdown fix draft for a trap or blocked Finding of the latest usable run, plus the codegen spec path relative to the app storage directory and, up to 64 KiB, the spec's text (`regressionTest.source`) to save into the TabQuest checkout's `tests/generated/`. Also returns `issue` (v1.13): a `title` and a Markdown `body` with steps to reproduce, expected and actual results and the WCAG criterion, to copy into a tracker. Refuses an inconclusive run. |
| `GET state` / `POST state` | Target count, TABQUEST_HOME source and whether the CLI was found; set TABQUEST_HOME. |

## Agent tools

Kiro Crew gives an agent session no dashboard credential, and it lists a manifest `agentTools` block only for first-party apps. So Patrol ships its own stdio MCP server (`mcpServers.patrol` in `app.json`: `python3 backend/mcp_launch.py`). Crew registers it as `tabquest-patrol:patrol` inside the `patrol` agent. Each tool calls the same handler function as its route, on the same app data directory:

| Tool | Same handler as | Runs without a prompt |
| --- | --- | --- |
| `patrol_state` | `GET state` | yes |
| `patrol_targets` | `GET targets` | yes |
| `patrol_add_target` | `POST targets` | no: it asks each time, because it can point the browser at any URL |
| `patrol_run` | `POST run`, for one `targetId` | yes |
| `patrol_report` | `GET report` | yes |
| `patrol_draft_fix` | `POST draft-fix` | yes |

Removing a Target (its Remove button) and setting `TABQUEST_HOME` (the setup panel, shown while it is unset or the CLI is missing) are left to the Patrol log page. The agent's tools are `@tabquest-patrol:patrol`, `fs_read` and `thinking`; it has no shell.

**Notifications from an agent run.** The MCP server runs in its own process and cannot reach the gateway's `notify`. `patrol_run` writes each notification to an outbox in the app's data directory and reports `queued`. A task the app starts in the gateway (the Relay) delivers them every 5 seconds with the same `state.notify` call the `run` route makes, oldest first, and keeps the rest when one fails. The first v1.3 design had the agent send them with `kirocrew-core` `send_notification`. That worked from a terminal chat, but in a cron run Crew refused it with `forbidden for app tokens`.

**One run at a time.** The gateway and the MCP server share the store through an OS file lock, and each Target has a run lock, so a Target never runs in the dashboard and through the agent at once (the second gets `409 busy`).

## Verdicts and baseline

Verdict precedence: `trap`, then `blocked`, then `focus-lost`, then `completed`, then `intentional-loop`. A working modal is not a problem, so a completed task that also has an intentional loop reads as `completed`. The Patrol log still shows an "intentional loop (escapable modal)" note with the warded circle. A truncated trace is `inconclusive` and never a trap. The CLI's Finding `kind` is copied, never reclassified.

The first run of a Target is a baseline: every Finding is `new`, and the UI labels it "baseline". Later runs diff against the previous usable run.

## Notifications

The backend calls `state.notify("tabquest-patrol", title, body, meta=...)` on the gateway state that a route handler reaches as `request.app["state"]`. This is the same in-gateway call that the `issue-radar` reference app makes in `backend/watch.py`. It needs no manifest field beyond `permissions.events: ["notification"]`. Trace text in a notification is put on one line, with control characters and line breaks turned into spaces, and clipped, so a trace cannot add lines of its own. If the gateway state has no `notify`, the run is still recorded and `delivered` is 0.

## Storage

One JSON store (schema-versioned, atomic writes) in the app storage directory, with traces as separate files beside it. Generated task files, codegen output, the notification outbox and the lock files live in the same directory. Uninstalling the app keeps this data by default (seen on 0.14.0).

## Patrol log legend

| Room | Status | Meaning |
| --- | --- | --- |
| Chained door | No keyboard exit (`trap`) | Focus enters a container and no key leaves it. |
| Barred gate | Blocked (`blocked`) | The goal could not be reached with the keys. |
| Warded circle | Warded loop (`intentional-loop`) | Focus cycles but a key leaves. |
| Open door | Goal reached (`completed`) | The goal was reached within the audit bounds. |
| Unlit lantern | Focus lost (`focus-lost`) | Focus fell to nothing. |
| Fog | Inconclusive (`inconclusive`) | The exploration hit its bounds. |
| Cracked mirror | Patrol error (`error`) | The run failed before a verdict. |
| Empty room | Not yet patrolled (`not-run`) | No run exists. |

Every room has a text label and the page has a text table with the same data.

## Nightly patrol

The cron `nightly-patrol` (`0 3 * * *`, silent) ships **paused**. Disabling and re-enabling the app resets it to paused. On a schedule it has been seen once: on the test gateway it was set to 19:52 ET and resumed, it fired, and Crew's jitter for daily jobs (0 to 59 minutes) held it until 20:31. The agent then patrolled all 7 Targets in 152 s and the run ended `success`. Record: [evidence/cron-scheduled-run.md](evidence/cron-scheduled-run.md). A run at 03:00 has not been watched.

Its message tells the `patrol` agent to call `patrol_state`, run every Target with `patrol_run` and report new traps from `patrol_report`. The app delivers the notifications, so the agent sends none. What was run (mate-kiro, Dec 3 2026, Crew 0.14.0 on Windows, a test gateway with its own `KIROCREW_HOME` and `KIRO_HOME`): `kirocrew cron trigger` on the paused job, twice.
- With the first v1.3 build, the run finished, but the agent's `send_notification` call was refused (`forbidden for app tokens`).
- With the Outbox and Relay, the run took 99.8 s for three Targets and two notifications reached the bell: a new trap in "Join the Coven" with replay keys Shift+Tab, Enter, and a blocked goal.

Expect a scheduled run to start up to 59 minutes after its time: that is Crew's jitter, not the app.

## Platforms

macOS, Linux and Windows are supported by design. CI runs the backend and UI suites and the build on `ubuntu-latest`, `windows-latest` and `macos-latest`. A live run with the real CLI and a browser has been checked only on Windows (this walkthrough and `docs/live-acceptance.md`). Installing in Crew has been checked on Windows (0.14.0, and 0.14.1 from Dec 3 19:01 ET) and macOS (0.14.1, by Hades).

## Live acceptance

`scripts/live_acceptance.py` is opt-in: it needs `PATROL_E2E=1` and `TABQUEST_HOME`. It drives the backend's own route functions against the Kiroween fixture site and records the result in `docs/live-acceptance.md`, with reports in `docs/evidence/`. The last recorded verdicts were:
- `cursed-checkout`: `trap`;
- `haunted-settings`: `completed`;
- `cursed-checkout-fixed`: `completed`.

Both `completed` tasks also carry an `intentional-loop` Finding (a correct modal), which the UI shows as a warded-circle note.
