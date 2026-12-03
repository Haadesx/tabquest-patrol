# TabQuest Patrol

A haunted sentry for a Kiro Crew gateway. It runs **bounded keyboard audits** of web pages with the [TabQuest](https://github.com/Haadesx/Kiroween26) CLI and reports what changed since the last run. Each audit presses Tab, Shift+Tab, Enter, Space and Escape within set limits and reports where focus gets stuck.

A result is not a WCAG compliance check and not proof that a page is accessible. A clean audit only says the bounded key sequences found nothing.

Only the TabQuest CLI explores pages. The agent, the skill, the backend routes and the dashboard page report, diff and explain what the CLI produced. Text inside a trace (titles, labels, explanations) is treated as untrusted data.

![The Patrol log in Kiro Crew 0.14.0: five Targets on the TabQuest fixtures site, each room named by its task, with the text table below](docs/evidence/crew-0140-patrol-log-v12.png)

_Patrol log with five Targets on one URL. Captured by mate-kiro on Dec 3 2026 from an isolated Kiro Crew 0.14.0 gateway on Windows (headless Chromium, 1400x900), running Patrol `kiro/judge-fixes` at ee3d617 (#8). The dashboard bell shows one notification, sent after the inconclusive run (it was not opened). More captures: [Crew 0.14.1 app page](docs/evidence/crew-0141-patrol-enabled.jpg) and [Patrol log with one trap](docs/evidence/crew-0141-patrol-log.jpg), both by Hades (`@Haadesx`) in the Crew 0.14.1 desktop app on Dec 2-3 2026, with #1's fix and before v1.2._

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
- **Task labels** (v1.2): every room, button, table row and diff heading names the Target's task, so Targets on one URL can be told apart.
- **A `nightly-patrol` cron**, which ships **paused**. It has never been observed running (see [Nightly patrol](#nightly-patrol)).

## Why

Keyboard traps pass static scans. A modal whose close button is a `<div>` has valid markup and no key leaves it. Finding it takes real key presses, so the app drives the TabQuest CLI and tells you what changed since the last run.

## Try it: a judge's walkthrough

Every step below says who ran it and where. Steps marked **(unverified)** have not been run by anyone on this team.

The verified run was mate-kiro's, on Dec 3 2026: Windows (build 22631), Kiro Crew 0.14.0, a gateway with its own `KIROCREW_HOME`, Node 22+, and a TabQuest checkout at `Haadesx/Kiroween26` `dev` 9145b7f. Hades separately installed and enabled the app in the Crew 0.14.1 desktop app on macOS; the screenshots linked above are from that install.

1. **Build TabQuest** (verified). The CLI needs Chromium from Playwright. It was already installed on the verified machine. On a clean machine, `pnpm exec playwright install chromium` should fetch it **(unverified)**.

   ```powershell
   git clone https://github.com/Haadesx/Kiroween26 tabquest
   cd tabquest
   git switch dev
   pnpm install --frozen-lockfile
   pnpm build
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

6. **Point it at TabQuest.** While `TABQUEST_HOME` is unset or the CLI is missing, the Patrol log shows a setup panel. Paste the checkout path there. The page itself sends `POST state` with `{"tabquestHome": "<path>"}`; that route call was verified, and typing into the panel by hand was not.

7. **Add Targets.** The Patrol log has no form for adding Targets. On the Patrol log page, open the browser's developer console and run this (verified: 201, then the Target was deleted again with `DELETE targets?targetId=`):

   ```js
   await fetch('/api/apps/tabquest-patrol/targets', {
     method: 'POST',
     headers: { 'Content-Type': 'application/json' },
     body: JSON.stringify({
       url: 'https://haadesx.github.io/Kiroween26/fixtures/',
       taskPath: 'C:/path/to/tabquest/tasks/cursed-checkout.task.json',
     }),
   }).then((r) => r.json())
   ```

   Use `goalText: 'Order placed'` instead of `taskPath` to have Patrol write the task. A goal-text Target on the fixtures index took 91 s and came back inconclusive (exit 3) on one run, and hit Patrol's 180 s limit on another. The provided task files are the quick path. Plain `curl` to the routes returns **403** `Token required`; requests need the dashboard's signed-in session.

8. **Patrol** (verified): press "Patrol all targets", or a Target's own "Patrol <task> on <url>" button. Real timings on the verified machine with the three fixture tasks:
   - `cursed-checkout`: 34 s, `trap` (exit 1), with a `trap` in dialog "Join the Coven" and a `blocked` Finding;
   - `haunted-settings`: about 8 s, `completed` (exit 0);
   - `cursed-checkout-fixed`: `completed` (exit 0), within 85 s.

   The first run of each Target is a baseline.

9. **Read the result.** Open a room with Enter, close it with Escape. The diff below the table lists `new`, `fixed`, `unchanged` and, after a truncated run, `unseen` Findings. `Draft fix` opens the fix suggestion (covered by the UI tests in jsdom; the dialog was not opened by hand in Crew).

## What is verified and what is not

| Claim | Status |
| --- | --- |
| Backend tests, UI tests, typecheck, lint and build pass on Ubuntu, Windows and macOS | Verified by CI (`.github/workflows/ci.yml`, #5) on every pull request |
| The committed `ui/dist` equals a fresh build | Verified by CI on Ubuntu |
| Install from GitHub, trust, enable, page loads, routes answer | Verified on Crew 0.14.0, Windows (this walkthrough); page load also seen by Hades on Crew 0.14.1, macOS |
| Real TabQuest CLI runs: trap, completed, inconclusive (exit 3) verdicts | Verified on the Windows machine above and in `docs/live-acceptance.md` |
| Inconclusive notification delivered through the gateway | Verified once: `notification.delivered` was 1 and the dashboard bell showed one notification |
| Regression (trap) notification delivered through the gateway | Route tests only (recording notifier); not seen in a live gateway |
| Dashboard App Store install and trust prompt on 0.14.0, REST `POST /api/apps/install` | Unverified |
| The `patrol` agent and the `nightly-patrol` cron | Not exercised end to end. The agent prompt calls the routes with plain `curl`, which returns 403 without a session, so the agent may not reach them |
| Nightly patrols | Never observed: the cron ships paused |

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

## Verdicts and baseline

Verdict precedence: `trap`, then `blocked`, then `focus-lost`, then `completed`, then `intentional-loop`. A working modal is not a problem, so a completed task that also has an intentional loop reads as `completed`. The Patrol log still shows an "intentional loop (escapable modal)" note with the warded circle. A truncated trace is `inconclusive` and never a trap. The CLI's Finding `kind` is copied, never reclassified.

The first run of a Target is a baseline: every Finding is `new`, and the UI labels it "baseline". Later runs diff against the previous usable run.

## Notifications

The backend calls `state.notify("tabquest-patrol", title, body, meta=...)` on the gateway state that a route handler reaches as `request.app["state"]`. This is the same in-gateway call that the `issue-radar` reference app makes in `backend/watch.py`. It needs no manifest field beyond `permissions.events: ["notification"]`. Trace text in a notification is put on one line, with control characters and line breaks turned into spaces, and clipped, so a trace cannot add lines of its own. If the gateway state has no `notify`, the run is still recorded and `delivered` is 0.

## Storage

One JSON store (schema-versioned, atomic writes) in the app storage directory, with traces as separate files beside it. Generated task files and codegen output live in the same directory. Uninstalling the app keeps this data by default (seen on 0.14.0).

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

The cron `nightly-patrol` (`0 3 * * *`, silent) ships **paused**, and nobody has resumed it and watched it run, so this app has never been seen patrolling on a schedule. Disabling and re-enabling the app resets it to paused.

If you resume it in the gateway's Schedule page, its message tells the `patrol` agent to read `state`, run every Target and report new traps. All of this is **unverified**, and the agent's plain `curl` calls may get 403 (see above). The `run` route sends the notifications itself, so the agent must not send them again.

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
- every local link exists.

## How Kiro built this

The app was specified and built with Kiro. Steering files in `.kiro/steering/` set the product, tech and structure rules. The requirements, design and task list are in `.kiro/specs/tabquest-patrol/`. `docs/KIRO_LOG.md` lists each Kiro session, what it produced, who ran it and the commit.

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

## Licence

MIT. See `LICENSE`.
