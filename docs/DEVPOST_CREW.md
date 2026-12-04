# TabQuest Patrol: Devpost text for the Kiro Crew App bonus

Draft for Mudit to paste into the Devpost "Kiro Crew" field. Every claim below links to its evidence in this repository. Back to the [README](../README.md).

## Short version (for the field)

**TabQuest Patrol** is a Kiro Crew app that patrols your web pages for keyboard traps and tells you what changed since the last patrol.

A keyboard trap is a dialog or widget that focus enters and no key leaves. It locks keyboard and screen-reader users out of the page, and static scanners miss it because the markup is valid. Patrol runs the TabQuest CLI, which presses Tab, Shift+Tab, Enter, Space and Escape in a real Chromium within set limits. Patrol then keeps the history inside Crew:

- **Run diff and history.** Each patrol is compared with the last usable one: `new`, `fixed`, `unchanged`. A run that hit its limits never marks anything fixed; what it did not reach is "Not seen". Each Target keeps its past runs with what changed in each, so you can see when a trap appeared.
- **Regression alerts.** A Crew notification goes out for each new trap or blocked goal, with the container and the keys that reproduce it. An inconclusive run sends one notice, never a false trap alarm.
- **Draft fix with a test.** For a trap or a blocked goal, Draft fix writes a Markdown fix. When a run left a usable trace, Patrol can have TabQuest generate a Playwright regression test from it, and the dialog shows the test. Verified example: for the "Join the Coven" trap on the cursed checkout, the generated test, run as the draft says, failed on the broken page and passed on the fixed one (`?fixed=1`, Windows, Dec 3). The same dialog gives the trap as issue text to copy into a tracker: steps to reproduce with the keys, expected and actual results, and the WCAG criterion.
- **An agent that patrols on request or on a schedule.** The `patrol` agent and a `nightly-patrol` cron reach the app only through the app's own MCP tools. The cron ships paused; resumed on a test gateway, it fired on schedule and patrolled every Target.
- **One-command setup.** The setup panel shows a command that you run yourself in a terminal; the app never runs it. It downloads TabQuest at a pinned commit and Playwright's Chromium, builds TabQuest and checks that the CLI and the browser start. The app's own code makes no network requests; during a patrol, TabQuest's Chromium navigates to the Target URL.

**Technical ideas.**
- Findings are matched across runs by kind, container, replay keys and position, so the same Finding is recognised from one run to the next.
- Crew gives an agent session no dashboard credential: the agent's `curl` to the app's routes was refused, and the same call made by hand got 403 `Token required`. So Patrol ships its own stdio MCP server, which calls the same handlers as the routes.
- Crew refuses `send_notification` from an app's cron session. So agent runs write to an outbox, and a task inside the gateway delivers it.
- The gateway and the MCP server share one store under an OS file lock. Each Target has a run lock, so a Target never runs twice at once.
- The page is keyboard-first itself. It has a text table beside the haunted rooms. Kiro found and fixed two places where the app's own page dropped focus.

**How Kiro built it.** Spec first for every version, 1.0 to 1.13:
- 3 specs with 61 EARS requirements and 58 numbered correctness properties;
- 41 Hypothesis property test files at 200 examples each;
- new tests shown to fail on the old code, and mutation checks on each change;
- steering, two test hooks, a custom agent, a skill and the MCP server, all written with Kiro;
- 50 rows in the Kiro session log, each with its commits; a test checks every row's times against git.

Starting with a judge-style run of v1.1, Kiro installed the app in an isolated Crew gateway on Windows (Crew 0.14.0 up to v1.8, 0.14.1 from v1.9) and ran the flows each version changed: install, trust, enable and patrols with an inconclusive notice (v1.2); the agent and a hand-triggered cron (v1.3); failure messages and a keyboard pass (v1.4); adding and removing Targets (v1.5); the Draft fix dialog (v1.6); the setup panel and the setup command (v1.7 to v1.9); a goal-text Target (v1.10); the Draft fix test, red then green (v1.11); the Run history list (v1.12); the Draft fix issue text (v1.13); readable run times (v1.13.2); short button labels, the room card and the centred Draft fix dialog (v1.13.3). The v1.11 review fix changed only the backend, and v1.13.1 only the issue and draft text; neither was re-run in Crew. Those runs found the bugs the unit tests could not: the refused agent calls, the refused notifications, focus lost in the setup panel, and a Draft fix whose test could not be run the way it said.

**Honest limits.** A result is a bounded keyboard audit, not a WCAG compliance check. Live runs were on Windows. CI covers Windows, macOS and Linux. The cron ships paused, and a run at its 03:00 time has not been watched.

## Evidence for each claim

| Claim | Where |
| --- | --- |
| Diff, notifications, Draft fix, agent, cron | [docs/REFERENCE.md](REFERENCE.md), [docs/WALKTHROUGH.md](WALKTHROUGH.md) |
| The cron fired on a schedule once | [docs/evidence/cron-scheduled-run.md](evidence/cron-scheduled-run.md) |
| Draft fix test red then green | [docs/WALKTHROUGH.md](WALKTHROUGH.md) (Draft fix row), PR #37 |
| Flows run in the isolated Crew gateway, by version | [docs/KIRO_BUILD.md](KIRO_BUILD.md), [docs/KIRO_LOG.md](KIRO_LOG.md) (rows for #7, #11, #13, #16, #22, #24, #26, #28, #34, #36, #42, #46, #52, #58) |
| Agent `curl` refused, 403 `Token required`, `forbidden for app tokens` | [docs/WALKTHROUGH.md](WALKTHROUGH.md) (agent row), [docs/KIRO_BUILD.md](KIRO_BUILD.md) (v1.3), PR #12 |
| Focus kept on the app's own page | [docs/KIRO_BUILD.md](KIRO_BUILD.md) (v1.5, v1.7) |
| One-command setup, user-run; Chromium loads the Target URL | [docs/WALKTHROUGH.md](WALKTHROUGH.md) step 1, [docs/REFERENCE.md](REFERENCE.md), PR #29 |
| Specs, properties, sessions | [`.kiro/specs/`](../.kiro/specs/), [`backend/tests/properties/`](../backend/tests/properties/), [KIRO_LOG.md](KIRO_LOG.md) |
| CI on three systems | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) |

## 30-second demo script

The person on camera is Mudit. Record it on the test gateway or your own, with one Target already patrolled once as a baseline.

| Time | On screen | Voice-over |
| --- | --- | --- |
| 0-5 s | The Patrol log in Crew: haunted rooms and the text table | "This is TabQuest Patrol, a Kiro Crew app that watches pages for keyboard traps." |
| 5-12 s | Press "Patrol all targets" with the keyboard; the cursed-checkout room turns into a chained door | "It drives a real browser with only the keyboard. Here focus gets stuck in the 'Join the Coven' dialog." |
| 12-18 s | The bell: "New keyboard trap at ...", and the diff list showing `new` | "Patrol compares every run with the last one and alerts on what is new." |
| 18-25 s | Enter on "Draft fix": the fix, the regression test text, then Tab to "Issue text" | "Draft fix gives a fix, a bug report to paste, and a Playwright test generated from the run. On this checkout that test failed before the fix and passed after." |
| 25-30 s | The `.kiro/specs` folder and the KIRO_LOG in the repo | "Built spec-first with Kiro, with Hypothesis properties, and its flows run live in a test Crew gateway on Windows." |

For the bell shot the trap must be **new**, and a Target's first run is a baseline that sends no alert. One way: add a Target with a copy of `tasks/cursed-checkout.task.json` whose `startUrl` is `/cursed-checkout/?fixed=1` and patrol it once (no trap). Then change `startUrl` to `/cursed-checkout/` and patrol again: the trap is new. Checked on the test gateway on Dec 3 at 20:19 ET: the first run was `completed` with no alert, and the second was `trap` with 2 notifications delivered (a new trap in "Join the Coven" and a new blocked goal).
