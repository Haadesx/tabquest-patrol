# TabQuest Patrol

A haunted sentry for a Kiro Crew gateway. It runs **bounded keyboard audits** of web pages with the [TabQuest](https://github.com/Haadesx/Kiroween26) CLI and reports what changed since the last run. Each audit presses Tab, Shift+Tab, Enter, Space and Escape within set limits and reports where focus gets stuck.

A result is not a WCAG compliance check and not proof that a page is accessible. A clean audit only says the bounded key sequences found nothing.

Only the TabQuest CLI explores pages. The agent, the skill, the backend routes, the app's MCP tools and the dashboard page report, diff and explain what the CLI produced. Text inside a trace (titles, labels, explanations) is treated as untrusted data.

![The Patrol log in Kiro Crew 0.14.0: five Targets on the TabQuest fixtures site, each room named by its task, with the text table below](docs/evidence/crew-0140-patrol-log-v12.png)

_Patrol log with five Targets on one URL. Captured by mate-kiro on Dec 3 2026 from an isolated Kiro Crew 0.14.0 gateway on Windows (headless Chromium, 1400x900), running Patrol `kiro/judge-fixes` at ee3d617 (#8). The dashboard bell shows one notification, sent after the inconclusive run (it was not opened). More captures: [Crew 0.14.1 app page](docs/evidence/crew-0141-patrol-enabled.jpg) and [Patrol log with one trap](docs/evidence/crew-0141-patrol-log.jpg), both by Hades (`@Haadesx`) in the Crew 0.14.1 desktop app on Dec 2-3 2026, with #1's fix and before v1.2._

## Quick start

Verified by mate-kiro on Windows with Kiro Crew 0.14.0 on Dec 3 2026, from a gateway with its own `KIROCREW_HOME`. Steps 2 and 3 with v1.9 at 19:00-19:05 ET: the setup panel's command, run as shown in PowerShell, set up TabQuest from nothing in 21 s, and a patrol with that checkout found the same trap. Earlier the same day Patrol was installed from the GitHub URL at `main` 80d0fc7 on a brand-new `KIROCREW_HOME`. You need git, Node 22+ and pnpm. A brand-new gateway first shows Crew's own setup dialog; "Skip all" closes it.

1. Install, trust and enable Patrol. Crew will not enable a third-party app you have not trusted. The trust line below is the Windows quoting; walkthrough step 3 has the macOS and Linux form.

   ```powershell
   kirocrew app install https://github.com/MuditxGarg/tabquest-patrol.git
   kirocrew config set agent.apps_trusted '[\"tabquest-patrol\"]'
   kirocrew app enable tabquest-patrol
   ```

2. Open the Patrol log (the ghost icon in the dashboard sidebar). Its setup panel shows a "One-command setup" line for your machine. Run it in a terminal: it downloads TabQuest, which does the exploring, at a pinned commit, builds it, installs Playwright's Chromium and prints `TABQUEST_HOME = <path>`. You run it; Patrol does not.
3. Paste that path into the setup panel and press Save TABQUEST_HOME.
4. In the Add a Target form at the bottom, enter `https://haadesx.github.io/Kiroween26/fixtures/`, choose "Task file path", enter `<tabquest>/tasks/cursed-checkout.task.json` (`<tabquest>` is the path from step 2) and press Add Target.
5. Press "Patrol all targets". On the verified machine the run took 34 s and the room became a chained door: a keyboard trap in the dialog "Join the Coven". Open the room with Enter; Escape closes it.

Who ran each step, and what is still unverified (for example, the App Store trust prompt): [the full walkthrough](#try-it-a-judges-walkthrough).

## Features

- **Patrols** run the TabQuest CLI for each Target, store the trace, and summarise it into a verdict. The Patrol log shows each verdict as a haunted room, with a text table beside it.
- **Run diff**: each run is compared with the previous usable run into `new`, `fixed` and `unchanged` Findings. The first run is a baseline. A truncated run fixes nothing: earlier Findings it did not reach are `unseen`, shown under "Not seen (truncated run)".
- **Regression notifications** (v1.1): after a run, a Crew notification goes out for each `new` trap or blocked Finding. It names the Target URL, the Finding kind, the container, the CLI's explanation and the replay keys. A baseline run, an unchanged rerun, and `intentional-loop`, `completed` or `focus-lost` Findings send nothing. A truncated run sends one inconclusive notice, never a trap alert.
- **Draft fix** (v1.1): each trap or blocked Finding has a `Draft fix` button. It opens a Markdown fix suggestion built from the Finding:
  - Escape closes and focus returns to the opener;
  - a real `<button aria-label="Close">`;
  - the native `dialog.showModal()`;
  - no `<div onclick>` actions.

  The draft says whether the trace reached a close control and names the Playwright regression test that TabQuest codegen generated. The dialog itself follows those patterns.
- **Manage Targets on the page** (v1.5): an Add a Target form (URL plus goal text or a task file path) and a Remove button with a confirmation per Target. While a patrol runs, its buttons stay focused and report `aria-disabled` instead of dropping focus to the page.
- **Task labels** (v1.2): every room, button, table row and diff heading names the Target's task, so Targets on one URL can be told apart.
- **Agent tools** (v1.3): the `patrol` agent reaches the app through the app's own MCP server, `tabquest-patrol:patrol`, and never through `curl`. An agent session holds no dashboard credential, so a plain HTTP call from it gets 403. See [Agent tools](#agent-tools).
- **A `nightly-patrol` cron**, which ships **paused**. Triggered by hand on a test gateway it ran end to end; it has never been observed running on its schedule (see [Nightly patrol](#nightly-patrol)).

## Why

Keyboard traps pass static scans. A modal whose close button is a `<div>` has valid markup and no key leaves it. Finding it takes real key presses, so the app drives the TabQuest CLI and tells you what changed since the last run.

## Try it: a judge's walkthrough

Every step below says who ran it and where. Steps marked **(unverified)** have not been run by anyone on this team.

The verified run was mate-kiro's, on Dec 3 2026: Windows (build 22631), Kiro Crew 0.14.0, a gateway with its own `KIROCREW_HOME`, Node 22+, and a TabQuest checkout at `Haadesx/Kiroween26` `dev` 9145b7f. Hades separately installed and enabled the app in the Crew 0.14.1 desktop app on macOS; the screenshots linked above are from that install.

1. **Build TabQuest** (verified). The quick way is the script shipped with Patrol, `scripts/setup_tabquest.py` (v1.9). Once Patrol is installed (steps 2 to 5), the setup panel shows the exact command for your machine, using the gateway's own Python. It needs git, Node 22+ and pnpm. It clones `Haadesx/Kiroween26` at 37007ca (tag `v1.0-submission`), runs `pnpm install --frozen-lockfile` and `pnpm build`, installs Playwright's Chromium, checks that the CLI runs and that Chromium launches, and prints the `TABQUEST_HOME` value. A second run on the same folder reuses its checkout. A folder that is neither empty nor its own checkout is refused and left unchanged.

   Verified on Windows: a run from an empty folder (21 s), a second run on it (10 s), refusals of a non-empty folder and of a TabQuest checkout at another commit, and the setup panel's command run exactly as shown. Chromium was already in Playwright's cache on that machine, so the browser download on a clean machine is **unverified**, and so are runs of the script on macOS and Linux.

   By hand instead (the same steps):

   ```powershell
   git clone https://github.com/Haadesx/Kiroween26 tabquest
   cd tabquest
   git switch dev
   pnpm install --frozen-lockfile
   pnpm build
   pnpm --filter @tabquest/explorer exec playwright install chromium
   ```

2. **Install Patrol** from GitHub (verified, about 10 s):

   ```powershell
   kirocrew app install https://github.com/MuditxGarg/tabquest-patrol.git
   ```

3. **Trust it.** Crew refuses to enable a third-party app until you trust it. A plain `kirocrew app enable` printed `blocked by execution policy: third-party app execution is disabled`.
   - **Dashboard:** open the App Store and accept the trust prompt for TabQuest Patrol. Crew's own message names this path; this team has not clicked it on 0.14.0 **(unverified)**.
   - **CLI** (verified): trust this app alone. `kirocrew` runs through `cmd.exe` on Windows, which strips plain JSON quotes, so escape them:

     ```powershell
     kirocrew config set agent.apps_trusted '[\"tabquest-patrol\"]'
     ```

     On macOS or Linux: `kirocrew config set agent.apps_trusted '["tabquest-patrol"]'`. If you already trust other apps, list them too, because this replaces the list.

4. **Enable it** (verified). If the gateway is running, it loads the backend within a few seconds. Otherwise the app loads at the next gateway start.

   ```powershell
   kirocrew app enable tabquest-patrol
   ```

5. **Open the Patrol log**: the ghost icon in the dashboard sidebar, or `/apps/tabquest-patrol` (verified). The page is served from the committed `ui/dist/index.mjs`. After the CLI install there was no `ui/node_modules`, so the manifest's `onInstall` build (`cd ui && npm install && npm run build`) did not run in this flow. Whether it runs on other install paths is **unverified**.

6. **Point it at TabQuest.** While `TABQUEST_HOME` is unset or the CLI is missing, the Patrol log shows a setup panel with the one-command setup line from step 1 in a read-only field (Tab reaches it and selects the whole command). Paste the checkout path into the field below it. The page itself sends `POST state` with `{"tabquestHome": "<path>"}`. Typing the path and pressing Enter was verified keyboard-only on Crew 0.14.0, Windows, in a signed-in headless Chromium (v1.7): focus moves to the "Patrol log" heading and the page announces "TABQUEST_HOME saved. The TabQuest CLI was found." A folder without a built CLI keeps the panel and the focus, and the page announces the problem.

7. **Add Targets** with the "Add a Target" form at the bottom of the Patrol log (v1.5, verified keyboard-only in a signed-in headless Chromium on Crew 0.14.0, Windows). Enter the page URL, pick "Task file path" and enter a task file on the gateway machine, for example `C:/path/to/tabquest/tasks/cursed-checkout.task.json`, then press Add Target. An empty field, a refused URL, or a task file that is missing, is not JSON or is not a valid task is named in the form, and the field gets focus. Each Target has a "Remove <Target>" button that asks first (Remove or Keep; Escape keeps).

   "Goal text" instead has Patrol write the task from the text the page must show, for example `Order placed`. A goal-text Target on the fixtures index took 91 s and came back inconclusive (exit 3) on one run, and hit Patrol's 180 s limit on another. The provided task files are the quick path. The form calls the `targets` route; plain `curl` to the routes returns **403** `Token required`, because requests need the dashboard's signed-in session.
8. **Patrol** (verified): press "Patrol all targets", or a Target's own "Patrol <task> on <url>" button. Real timings on the verified machine with the three fixture tasks:
   - `cursed-checkout`: 34 s, `trap` (exit 1), with a `trap` in dialog "Join the Coven" and a `blocked` Finding;
   - `haunted-settings`: about 8 s, `completed` (exit 0);
   - `cursed-checkout-fixed`: `completed` (exit 0), within 85 s.

   The first run of each Target is a baseline.

9. **Read the result.** Open a room with Enter, close it with Escape. The diff below the table lists `new`, `fixed`, `unchanged` and, after a truncated run, `unseen` Findings. `Draft fix` opens the fix suggestion (opened keyboard-only on Crew 0.14.0, Windows, in a signed-in headless Chromium, for a trap and a blocked Finding: Enter opens it with focus on Close, Escape closes it and focus goes back to the button).

10. **Ask the agent** (verified on Crew 0.14.0, Windows, v1.3). From a terminal: `kirocrew chat --agent tabquest-patrol--patrol -m "<request>"`. Verified with the `nightly-patrol` message as the request: the agent called `patrol_state`, `patrol_targets`, `patrol_run` for each Target and `patrol_report`, with no approval prompt, and reported each verdict. Adding a Target through the agent (`patrol_add_target`) asks for approval each time; that path was not run, because a non-interactive chat cannot approve.

## What is verified and what is not

| Claim | Status |
| --- | --- |
| Backend tests, UI tests, typecheck, lint and build pass on Ubuntu, Windows and macOS | Verified by CI (`.github/workflows/ci.yml`, #5) on every pull request |
| The committed `ui/dist` equals a fresh build | Verified by CI on Ubuntu |
| Install from GitHub, trust, enable, page loads, routes answer | Verified on Crew 0.14.0, Windows (this walkthrough); page load also seen by Hades on Crew 0.14.1, macOS |
| Real TabQuest CLI runs: trap, completed, inconclusive (exit 3) verdicts | Verified on the Windows machine above and in `docs/live-acceptance.md` |
| Inconclusive notification delivered through the gateway | Verified once: `notification.delivered` was 1 and the dashboard bell showed one notification |
| Regression (trap) notification delivered through the gateway | Verified for an agent or cron run (v1.3): the bell got "New keyboard trap at https://haadesx.github.io/Kiroween26/fixtures/" with the container and replay keys, sent by the Relay. For a run started on the Patrol log page, route tests only |
| Add and remove a Target with the page's form and Remove button | Verified keyboard-only on Crew 0.14.0, Windows (v1.5, headless Chromium): required-field and refused-URL messages with focus on the field, add, run (focus stayed on the run button), Remove with Keep, Escape and confirm. A missing, non-JSON and schema-invalid task file each showed the route's message with focus on the field (v1.6 check) |
| Draft fix dialog | Verified keyboard-only on Crew 0.14.0, Windows (v1.6, headless Chromium) after a live patrol of the fixtures: the trap and the blocked drafts opened with Enter, focus on Close, Escape closed the dialog and focus returned to the Draft fix button. The codegen spec path in the draft was not run with Playwright |
| One-command TabQuest setup (`scripts/setup_tabquest.py`, v1.9) | Verified on Windows: empty folder to a working CLI and a Chromium launch in 21 s, a second run that reused the checkout, two refusals that changed nothing, and the setup panel's command run exactly as shown, then a patrol with that checkout (trap in "Join the Coven"). Chromium download on a clean machine, macOS and Linux: unverified |
| Dashboard App Store install and trust prompt on 0.14.0, REST `POST /api/apps/install` | Unverified |
| The `patrol` agent (v1.3) | Verified on Crew 0.14.0, Windows: a non-interactive `kirocrew chat` ran three Targets through `patrol_run` and read `patrol_report`. Before v1.3 its `curl` call was refused (`needs approval`, and 403 `Token required` when run by hand) |
| The `nightly-patrol` cron (v1.3) | Triggered by hand with `kirocrew cron trigger` on a test gateway: it ran three Targets in 99.8 s and the Relay delivered two notifications. It ships paused |
| Nightly patrols on the schedule | Never observed: the cron ships paused, and nobody has watched it fire at 03:00 |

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
| `GET report[?targetId=]` | Verdict, diff and counts (`new`, `fixed`, `unchanged`, `unseen`) per Target, with its `taskLabel`. |
| `POST codegen` | Generate a Playwright regression spec from the latest trace. |
| `POST draft-fix` | Takes `targetId` and `findingKey` (a `key` from the report diff). Returns a Markdown fix draft for a trap or blocked Finding of the latest usable run, plus the codegen spec path relative to the app storage directory. Refuses an inconclusive run. |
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

The cron `nightly-patrol` (`0 3 * * *`, silent) ships **paused**, and nobody has resumed it and watched it fire at 03:00, so this app has never been seen patrolling on its schedule. Disabling and re-enabling the app resets it to paused.

Its message tells the `patrol` agent to call `patrol_state`, run every Target with `patrol_run` and report new traps from `patrol_report`. The app delivers the notifications, so the agent sends none. What was run (mate-kiro, Dec 3 2026, Crew 0.14.0 on Windows, a test gateway with its own `KIROCREW_HOME` and `KIRO_HOME`): `kirocrew cron trigger` on the paused job, twice.
- With the first v1.3 build, the run finished, but the agent's `send_notification` call was refused (`forbidden for app tokens`).
- With the Outbox and Relay, the run took 99.8 s for three Targets and two notifications reached the bell: a new trap in "Join the Coven" with replay keys Shift+Tab, Enter, and a blocked goal.

A trigger by hand is not the schedule. Resuming the job and seeing it fire at 03:00 is still **unverified**.

## Platforms

macOS, Linux and Windows are supported by design. CI runs the backend and UI suites and the build on `ubuntu-latest`, `windows-latest` and `macos-latest`. A live run with the real CLI and a browser has been checked only on Windows (this walkthrough and `docs/live-acceptance.md`). Installing in Crew has been checked on Windows (0.14.0) and macOS (0.14.1, by Hades).

## Live acceptance

`scripts/live_acceptance.py` is opt-in: it needs `PATROL_E2E=1` and `TABQUEST_HOME`. It drives the backend's own route functions against the Kiroween fixture site and records the result in `docs/live-acceptance.md`, with reports in `docs/evidence/`. The last recorded verdicts were:
- `cursed-checkout`: `trap`;
- `haunted-settings`: `completed`;
- `cursed-checkout-fixed`: `completed`.

Both `completed` tasks also carry an `intentional-loop` Finding (a correct modal), which the UI shows as a warded-circle note.

## Development

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest backend/tests -q
cd ui && npm ci && npm run typecheck && npm run lint && npm test && npm run build
```

With `PATROL_CI=1`, the backend suite fails on any skip other than the opt-in live test and the missing `kirocrew_client` SDK. CI sets it, so a runner without `node` cannot pass by skipping the route tests. `backend/tests/test_readme.py` checks this README against the code:
- the routes table equals the registered routes;
- the paused cron is described as paused and never observed;
- every local link exists;
- the Agent tools table equals the MCP server's tools and the agent's auto-approved list;
- no Markdown file in the repository holds a control character other than tab and line ends;
- the control-character scanner finds every inserted character (Hypothesis);
- the Quick start sits between the screenshot and Features, with 3 to 5 steps;
- every command in the Quick start appears in the walkthrough;
- the fenced-code extractor reads exactly the code lines (Hypothesis);
- "How Kiro built this" links every Kiro artifact and every spec directory;
- this list has one line per doc test;
- every path in `.kiro/steering/structure.md` exists and every backend module is listed;
- the steering route list equals the registered routes;
- the steering describes the agent's MCP tools, never the HTTP routes, and does not call the paused cron a schedule;
- "How Kiro built this" names the spec's last requirement;
- the walkthrough names the setup script's pinned commit and tag, and the Quick start names the one-command setup.

## How Kiro built this

The app was specified and built with Kiro. The Kiro artifacts, with their paths:

- Steering: [`.kiro/steering/`](.kiro/steering/) (product, tech and structure rules).
- Specs, each with requirements, design (correctness properties) and tasks:
  - [`.kiro/specs/tabquest-patrol/`](.kiro/specs/tabquest-patrol/): the app, Requirements 1 to 40;
  - [`.kiro/specs/patrol-ci/`](.kiro/specs/patrol-ci/): CI on pull requests;
  - [`.kiro/specs/patrol-readme/`](.kiro/specs/patrol-readme/): this README and its doc tests.
- Hooks: [`.kiro/hooks/`](.kiro/hooks/) (the test suites on save, below).
- The Crew agent and skill that Kiro wrote for the app: [`agents/patrol.json`](agents/patrol.json) and [`skills/keyboard-trap-triage/SKILL.md`](skills/keyboard-trap-triage/SKILL.md).
- Session log: [`docs/KIRO_LOG.md`](docs/KIRO_LOG.md) lists each Kiro session, what it produced, who ran it and the commits.

**Kiro hooks.** Two agent hooks in `.kiro/hooks/` run the test suites on save:
- `backend-tests.json` runs `node scripts/test-backend.mjs` when a file under `backend/` is saved. The script runs `pytest backend/tests -q -x` with the first Python it finds: `.venv/Scripts/python.exe`, then `.venv/bin/python.exe`, then `.venv/bin/python`, then `python3` or `python` on the PATH.
- `ui-tests.json` runs `npm --prefix ui test --silent` when a file under `ui/src/` is saved.

Each hook has a 300-second timeout. Their matchers accept both `\` and `/` separators, so they work with Windows absolute paths. The backend hook first called `.venv/bin/python.exe` directly. On Windows, hook commands run through cmd.exe, which cannot run that path and failed with `'.venv' is not recognized as an internal or external command`. The Node script avoids cmd.exe's path rules because it does not use a shell.

**v1.1, spec first.** For GitHub issue Haadesx/Kiroween26#120, Kiro first appended a v1.1 section to the spec: Requirements 15 to 18 in EARS form, design Properties 18 to 21, and tasks 18 to 22. It then implemented them. Kiro read the Crew SDK and manifest docs, found that they document no in-gateway notification call, and took `state.notify` from the installed `issue-radar` app rather than inventing an API. Hypothesis checks the following with 200 examples each:
- a baseline never notifies;
- the alerts are exactly the new trap and blocked Findings;
- an unchanged rerun is silent;
- a truncated run never alerts.

**CI and v1.2, from a judge-style run.** Kiro added CI (#5, spec `.kiro/specs/patrol-ci/`). It then installed `main` into an isolated Crew 0.14.0 gateway and ran it as a judge would (#7, #8), which found these problems:
- the real CLI's exit 3 was recorded as a Patrol error, so the inconclusive notice could never fire;
- Targets on one URL could not be told apart;
- a truncated run reported earlier Findings as fixed;
- Property 1 could not catch a wrong precedence order.

Each was specified first (Requirements 19 to 22, Properties 22 to 25), fixed, mutation-checked and re-run live. Kiro also wrote this README against that run (#9, spec `.kiro/specs/patrol-readme/`).

**v1.3, the agent without curl (#11).** Kiro reproduced the agent's failure on a test gateway, read Crew's own source to find the supported path (`apps/app_agent_tools.py`, `apps/bridges_mcp.py`), and checked a prototype before writing the spec: Requirements 23 to 27 and Properties 26 to 31. The live runs changed the spec once: the first design had the agent send notifications with `send_notification`, and the cron run was refused it (`forbidden for app tokens`), which led to the Outbox and the Relay.

Hypothesis found one bug in the MCP server: a raw U+0085 in a reply, which a reader can take for a line end. 21 mutants of the new code were each caught by a test.

**v1.5, from a harsh-judge pass (#16).** Kiro noticed that the page could neither add nor remove a Target, and that this README said removal was on the page. It specified the form and the Remove confirmation first (Requirements 31 to 33, Property 34), built them, and drove them keyboard-only on the test gateway. That live run found two older bugs, each specified before its fix: a busy run button dropped focus to the page body for the whole 25 s patrol (Requirement 34), and the page background stopped at the first screen inside Crew's scrolling column (Requirement 35). Of 27 mutants of the v1.5 code, 26 were caught; the survivor is equivalent (it swaps two functions that behave the same at that call).

**v1.6, Draft fix checked in Crew (#22).** The Draft fix dialog had only been tested in jsdom. Kiro opened it on the test gateway after a live patrol, keyboard-only. The trap draft read well; the blocked draft, which has no container and no replay keys, said "Replay the keys none recorded" and spoke of "the container" in two places. Kiro specified the wording first (Requirement 36, Property 35), and Property 35 failed on the old code before the fix. It then re-opened the dialog in Crew. 11 mutants of the change were each caught by a test.

**v1.7, the setup panel keeps focus (#24).** Kiro re-ran the Quick start on a brand-new gateway, installing from the GitHub URL. Saving the path in the setup panel worked, but the panel disappeared with the focused control in it, and focus fell to the page body: the `focus-lost` Finding this app reports on other pages. Kiro specified the behaviour first (Requirement 37), wrote UI tests (3 of 4 failed on the old code), fixed it and re-checked it in Crew. 8 mutants of the change were each caught by a test.

**v1.8, a setup message for every shell (#26).** The same Quick start re-run showed that the setup panel's "CLI not built" message gave the POSIX command `cd $TABQUEST_HOME && pnpm build`, which goes to the wrong folder in PowerShell. Kiro specified shell-neutral wording first (Requirement 38, Property 36); the unit test and the property failed on the old text. The message now names the two commands from Quick start step 1. Kiro checked it in the setup panel on the test gateway. 7 mutants of the change were each caught by a test.

**v1.9, one-command setup (#28).** Setting up TabQuest was the slowest part of trying Patrol, and its Chromium step had never been checked. Kiro specified a user-run setup script first (Requirements 39 and 40, Properties 37 and 38). The script clones TabQuest at a pinned commit, builds it, installs Chromium, checks the CLI and a browser launch, and never changes a folder it did not create. The setup panel shows the command for the gateway's OS. Property 37 checks that a refused folder stays byte-for-byte the same. Property 38 checks that the shown command reads back into its parts in PowerShell and in a POSIX shell. Of 22 mutants, 20 were caught at first; the two survivors showed test gaps, which Kiro closed. The script was then run on Windows from an empty folder, run again, and run from the setup panel's exact command before a live patrol.

## Licence

MIT. See `LICENSE`.
