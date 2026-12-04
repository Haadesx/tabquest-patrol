# TabQuest Patrol

A Kiro Crew app that patrols your web pages for **keyboard traps** and tells you what changed since the last patrol.

**Who it is for:** teams that ship web UI with dialogs, menus and custom widgets and already run a Kiro Crew gateway, and accessibility testers who want a regression watch, not a one-off scan.

## Why it matters

A keyboard trap is a place where focus goes in and no key gets it out, usually a modal dialog. A keyboard or screen-reader user is stuck there (WCAG 2.1.2). Static scanners miss it: a dialog whose close button is a `<div>` has valid markup. Finding it takes real key presses.

Patrol runs the [TabQuest](https://github.com/Haadesx/Kiroween26) CLI, which presses Tab, Shift+Tab, Enter, Space and Escape in a real Chromium within set limits. Patrol keeps the history. Each run is compared with the last one, a new trap sends a Crew notification, and a trap or blocked goal gets a draft fix. When a run left a usable trace, Patrol can also generate a Playwright regression test from it. Patrol only reports, diffs and explains what the CLI found; text from a page is treated as untrusted data.

![The Patrol log in Kiro Crew 0.14.0: five Targets on the TabQuest fixtures site, each room named by its task, with the text table below](docs/evidence/crew-0140-patrol-log-v12.png)

_The Patrol log with five Targets on one URL: the chained door is a trap, the open doors reached their goal, the cracked mirror is a run that failed, the fog is an inconclusive run. Captured by mate-kiro on Dec 3 2026 in an isolated Kiro Crew 0.14.0 gateway on Windows (Patrol at ee3d617, #8). Run history, opened by keyboard (v1.12, same gateway, by then on Crew 0.14.1, Dec 3; the file name says 0140): [capture](docs/evidence/crew-0140-run-history-v112.png). Issue text in the Draft fix dialog (v1.13, same gateway on Crew 0.14.1, Dec 3, branch `kiro/issue-text`; the file name says 0140): [capture](docs/evidence/crew-0140-issue-text-v113.png). Readable run times and the run history opened by Enter (v1.13.2, same isolated gateway on the Kiro Crew 0.14.1 CLI, Dec 4, branch `kiro/readable-time`): [capture](docs/evidence/crew-0141-run-times-v1132.png). More: [Crew 0.14.1 app page](docs/evidence/crew-0141-patrol-enabled.jpg) and [Patrol log with one trap](docs/evidence/crew-0141-patrol-log.jpg), both by Hades (`@Haadesx`) in the Crew 0.14.1 desktop app on macOS._

## Quick start

Verified by mate-kiro on Windows on Dec 3 2026, from a gateway with its own `KIROCREW_HOME`. Steps 2 and 3 with v1.9 at 19:00-19:05 ET, on Kiro Crew 0.14.1: the setup panel's command, run as shown in PowerShell, set up TabQuest from nothing in 21 s, and a patrol with that checkout found the same trap. Earlier the same day Patrol was installed from the GitHub URL at `main` 80d0fc7 on a brand-new `KIROCREW_HOME`, on Kiro Crew 0.14.0. Re-run end to end on Dec 4 at 00:46-00:56 ET on a brand-new `KIROCREW_HOME` (Kiro Crew 0.14.1, `main` 94df7ca): steps 1 to 5 as written, with the setup command run into an empty folder (21 s). You need git, Node 22+ and pnpm. A brand-new gateway first shows Crew's own setup dialog; "Skip all" closes it.

1. Install, trust and enable Patrol. Crew will not enable a third-party app you have not trusted. The trust line below is the Windows quoting; the walkthrough has the macOS and Linux form.

   ```powershell
   kirocrew app install https://github.com/MuditxGarg/tabquest-patrol.git
   kirocrew config set agent.apps_trusted '[\"tabquest-patrol\"]'
   kirocrew app enable tabquest-patrol
   ```

2. Open the Patrol log (the ghost icon in the dashboard sidebar). Its setup panel shows a "One-command setup" line for your machine. Run it in a terminal: it downloads TabQuest, which does the exploring, at a pinned commit, builds it, installs Playwright's Chromium and prints `TABQUEST_HOME = <path>`. You run it; Patrol does not.
3. Paste that path into the setup panel and press Save TABQUEST_HOME.
4. In the Add a Target form at the bottom, enter `https://haadesx.github.io/Kiroween26/fixtures/`, choose "Task file path", enter `<tabquest>/tasks/cursed-checkout.task.json` (`<tabquest>` is the path from step 2) and press Add Target.
5. Press "Patrol all targets". On the verified machine the run took 34 s and the room became a chained door: a keyboard trap in the dialog "Join the Coven". Open the room with Enter; Escape closes it. On the Dec 4 fresh install the *first* patrol ended Inconclusive at the task's 90 s limit (696 key presses; cause not found, and in two re-tests the first run was normal: #56) and the next two found the trap in 27-29 s; if yours is Inconclusive, press "Patrol all targets" again. Its Run history keeps both runs: [capture](docs/evidence/crew-0141-fresh-install-history.png).

Who ran each step, and what is still unverified: [the full walkthrough](docs/WALKTHROUGH.md).

## Features

- **Patrols**: one TabQuest CLI run per Target, stored and summarised into a verdict, shown as a haunted room with a text table beside it.
- **Run diff and history**: `new`, `fixed` and `unchanged` Findings against the previous usable run, and each Target's past runs with what changed in each, so you can see when a trap appeared. A truncated run fixes nothing; what it did not reach is "Not seen".
- **Regression notifications**: a Crew notification for each new trap or blocked Finding, with the URL, the container and the keys that reproduce it. A truncated run sends one "inconclusive" notice, never a trap alert.
- **Draft fix**: a Markdown fix for each trap or blocked Finding (Escape closes, focus returns to the opener, a real close `<button>`, `dialog.showModal()`), with the same Finding as issue text to copy into a tracker (steps to reproduce, expected and actual, the WCAG criterion), naming the Playwright regression test that TabQuest generated.
- **Manage Targets on the page**, keyboard-only: an Add a Target form and a Remove button that asks first.
- **A patrol agent** that reaches the app only through the app's own MCP tools, and a `nightly-patrol` cron that ships **paused**.
- **One-command setup** of TabQuest from the setup panel.

Reference (routes, agent tools, verdicts, storage, the cron): [docs/REFERENCE.md](docs/REFERENCE.md).

## How Kiro built this

The app was specified and built with Kiro, spec first for every version. The Kiro artifacts, with their paths:

- Specs, each with EARS requirements, a design with numbered correctness properties, and tasks:
  - [`.kiro/specs/tabquest-patrol/`](.kiro/specs/tabquest-patrol/): the app, Requirements 1 to 46;
  - [`.kiro/specs/patrol-ci/`](.kiro/specs/patrol-ci/): CI on pull requests;
  - [`.kiro/specs/patrol-readme/`](.kiro/specs/patrol-readme/): this README, the `docs/` pages and their doc tests.
- Steering: [`.kiro/steering/`](.kiro/steering/) (product, tech and structure rules, checked against the code by doc tests).
- Hooks: [`.kiro/hooks/`](.kiro/hooks/) run the backend and UI test suites when a file is saved.
- Agent: [`agents/patrol.json`](agents/patrol.json), with no shell; its only tools are the app's MCP tools, `fs_read` and `thinking`.
- Skill: [`skills/keyboard-trap-triage/SKILL.md`](skills/keyboard-trap-triage/SKILL.md), how to read and explain a trace.
- MCP server: [`backend/mcp_server.py`](backend/mcp_server.py), declared in [`app.json`](app.json) under `mcpServers` and registered by Crew as `tabquest-patrol:patrol`. Kiro wrote it after a live test showed that an agent session has no dashboard credential: its `curl` to the routes was refused, and the same call made by hand got 403 `Token required`.
- Session log: [`docs/KIRO_LOG.md`](docs/KIRO_LOG.md) lists each Kiro session, what it produced, who ran it and the commits.

How the work went: every behaviour change starts as a requirement; logic is checked by Hypothesis properties with 200 examples each ([`backend/tests/properties/`](backend/tests/properties/)); new tests are shown to fail on the old code, and the code is mutated to show that the tests catch it. Starting with a judge-style run of v1.1, Kiro then ran the flows each version changed in an isolated Crew gateway on Windows ([docs/DEVPOST_CREW.md](docs/DEVPOST_CREW.md) lists them). Those live runs found the bugs that unit tests could not, for example:
- the CLI's "inconclusive" exit code was recorded as an error;
- the agent's HTTP calls were refused (403 `Token required` without a dashboard credential), so Kiro wrote the MCP server;
- Patrol's own setup panel dropped keyboard focus to the page body.

The version-by-version story: [docs/KIRO_BUILD.md](docs/KIRO_BUILD.md); what each version shipped: [CHANGELOG.md](CHANGELOG.md) (current version 1.13.2). Development commands and the doc tests: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Limits

- A result is a **bounded keyboard audit**, not a WCAG compliance check and not proof that a page is accessible. A clean run only says the bounded key sequences found nothing.
- The `nightly-patrol` cron ships **paused**. Resumed on a test gateway with a test time, it fired on schedule once and patrolled every Target ([record](docs/evidence/cron-scheduled-run.md)); a run at 03:00 has not been watched.
- Live runs with the real CLI and a browser were checked on Windows only. CI runs the test suites on Windows, macOS and Linux, and Hades installed the app on macOS (Crew 0.14.1).
- Not verified: the dashboard App Store trust prompt, Chromium's download on a clean machine, and the setup script on macOS and Linux.
- A "goal text" Target (Patrol writes the task from the text the page must show) needs the URL of the page where the flow happens. From a site index it explores every linked page and usually ends inconclusive; the form says so.
- The page does not run anything by itself: you start each patrol, or the agent does when you ask it.

## Licence

MIT. See `LICENSE`.
