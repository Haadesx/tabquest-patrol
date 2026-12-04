# TabQuest Patrol: a judge's walkthrough

Back to the [README](../README.md). Every step says who ran it and where.

## Try it: a judge's walkthrough

Every step below says who ran it and where. Steps marked **(unverified)** have not been run by anyone on this team.

The verified run was mate-kiro's, on Dec 3 2026: Windows (build 22631), Kiro Crew 0.14.0, a gateway with its own `KIROCREW_HOME`, Node 22+, and a TabQuest checkout at `Haadesx/Kiroween26` `dev` 9145b7f. Hades separately installed and enabled the app in the Crew 0.14.1 desktop app on macOS; the captures by Hades in the [Captures](#captures) table are from that install.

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

   "Goal text" instead has Patrol write the task from the text the page must show, for example `Order placed`. Give the URL of the page where the flow happens: Patrol's task starts at that URL. On the fixtures index a goal-text Target came back inconclusive (exit 3), because from an index the explorer also follows the link to every other fixture page and stops at its 90 s limit (reproduced on Dec 3 with TabQuest 37007ca: 25 states, 2990 key presses, truncated). With `https://haadesx.github.io/Kiroween26/fixtures/cursed-checkout/` and `Order placed` the same run gave a verdict in 28 s: the trap in "Join the Coven" and a blocked goal, as with the task file. One earlier run hit Patrol's own 180 s limit; that has not happened again and its cause is not known. Since v1.10 the form shows this advice in goal mode. The form calls the `targets` route; plain `curl` to the routes returns **403** `Token required`, because requests need the dashboard's signed-in session.
8. **Patrol** (verified): press "Patrol all targets", or a Target's own "Patrol <task> on <url>" button. Real timings on the verified machine with the three fixture tasks:
   - `cursed-checkout`: 34 s, `trap` (exit 1), with a `trap` in dialog "Join the Coven" and a `blocked` Finding;
   - `haunted-settings`: about 8 s, `completed` (exit 0);
   - `cursed-checkout-fixed`: `completed` (exit 0), within 85 s.

   The first run of each Target is a baseline.

9. **Read the result.** Open a room with Enter, close it with Escape. The diff below the table lists `new`, `fixed`, `unchanged` and, after a truncated run, `unseen` Findings. `Draft fix` opens the fix suggestion (opened keyboard-only on Crew 0.14.0, Windows, in a signed-in headless Chromium, for a trap and a blocked Finding: Enter opens it with focus on Close, Escape closes it and focus goes back to the button).

10. **Ask the agent** (verified on Crew 0.14.0, Windows, v1.3). From a terminal: `kirocrew chat --agent tabquest-patrol--patrol -m "<request>"`. Verified with the `nightly-patrol` message as the request: the agent called `patrol_state`, `patrol_targets`, `patrol_run` for each Target and `patrol_report`, with no approval prompt, and reported each verdict. Adding a Target through the agent (`patrol_add_target`) asks for approval each time; that path was not run, because a non-interactive chat cannot approve.

## Quick start runs

The README's Quick start, as it was run. Verified by mate-kiro on Windows on Dec 3 2026, from a gateway with its own `KIROCREW_HOME`. Steps 2 and 3 with v1.9 at 19:00-19:05 ET, on Kiro Crew 0.14.1: the setup panel's command, run as shown in PowerShell, set up TabQuest from nothing in 21 s, and a patrol with that checkout found the same trap. Earlier the same day Patrol was installed from the GitHub URL at `main` 80d0fc7 on a brand-new `KIROCREW_HOME`, on Kiro Crew 0.14.0. Re-run end to end on Dec 4 at 00:46-00:56 ET on a brand-new `KIROCREW_HOME` (Kiro Crew 0.14.1, `main` 94df7ca): steps 1 to 5 as written, with the setup command run into an empty folder (21 s).

Step 5: on the Dec 3 machine the run took 34 s and the room became a chained door: a keyboard trap in the dialog "Join the Coven". Open the room with Enter; Escape closes it. On the Dec 4 fresh install the *first* patrol ended Inconclusive at the task's 90 s limit (696 key presses; cause not found, and in two re-tests the first run was normal: #56) and the next two found the trap in 27-29 s; if yours is Inconclusive, press "Patrol all targets" again. Its Run history keeps both runs: [capture](evidence/crew-0141-fresh-install-history.png).

## What is verified and what is not

| Claim | Status |
| --- | --- |
| Backend tests, UI tests, typecheck, lint and build pass on Ubuntu, Windows and macOS | Verified by CI (`.github/workflows/ci.yml`, #5) on every pull request |
| The committed `ui/dist` equals a fresh build | Verified by CI on Ubuntu |
| Install from GitHub, trust, enable, page loads, routes answer | Verified on Crew 0.14.0, Windows (this walkthrough); page load also seen by Hades on Crew 0.14.1, macOS |
| Fresh install, Quick start steps 1 to 5 as written (Dec 4) | Verified on a brand-new `KIROCREW_HOME`, Crew 0.14.1, Windows, `main` 94df7ca (v1.12.0), keyboard-only in a signed-in headless Chromium: install, trust and enable in 46 s; setup command into an empty folder, exit 0 in 21 s; path saved (focus on the heading, "TABQUEST_HOME saved. The TabQuest CLI was found."); Target added with the form. The first patrol ended Inconclusive (truncated at 90 s after 696 presses); the next two found the trap in "Join the Coven" in 28.6 s and 27.2 s, and the second run reported 2 notifications delivered (the bell showed 2). The same CLI run directly took 27 s (840 presses). Why the first in-gateway run was slower is not known (#53). Chromium and the pnpm store were already cached on this machine |
| The slow first patrol of Dec 4, re-tested (#56) | Not reproduced, cause not found. On the same machine on Dec 4 (01:44-01:52 ET), the first run was normal in each case: right after a fresh `setup_tabquest.py` with the CLI run directly (29.7 s, then 26.8 s and 27.8 s), and on another brand-new `KIROCREW_HOME` with a second fresh setup and its first patrol (32.1 s, then 26.9 s; trap each time). The slow run's trace has the same 8 rooms as a normal run and did the same work about 3.3 times slower. CPU load was 0-5 % during the re-test runs, and the same task against a local copy of the fixtures took 23.2 s, so GitHub Pages adds only 3-6 s to a normal run. No automatic retry was added: it would double the wait on Targets that are inconclusive every time, such as a site index |
| Real TabQuest CLI runs: trap, completed, inconclusive (exit 3) verdicts | Verified on the Windows machine above and in `docs/live-acceptance.md` |
| Inconclusive notification delivered through the gateway | Verified once: `notification.delivered` was 1 and the dashboard bell showed one notification |
| Regression (trap) notification delivered through the gateway | Verified for an agent or cron run (v1.3): the bell got "New keyboard trap at https://haadesx.github.io/Kiroween26/fixtures/" with the container and replay keys, sent by the Relay. For a run started on the Patrol log page, route tests only |
| Add and remove a Target with the page's form and Remove button | Verified keyboard-only on Crew 0.14.0, Windows (v1.5, headless Chromium): required-field and refused-URL messages with focus on the field, add, run (focus stayed on the run button), Remove with Keep, Escape and confirm. A missing, non-JSON and schema-invalid task file each showed the route's message with focus on the field (v1.6 check) |
| Draft fix dialog | Verified keyboard-only on Crew 0.14.0, Windows (v1.6, headless Chromium) after a live patrol of the fixtures: the trap and the blocked drafts opened with Enter, focus on Close, Escape closed the dialog and focus returned to the Draft fix button. Since v1.11 the dialog also shows the regression test text. Following the draft word for word (save it as `tests/generated/<file>` in the TabQuest checkout, run `pnpm exec playwright test tests/generated`): 1 failed on the cursed page (Escape leaves "Join the Coven" open) and 1 passed with `TABQUEST_TASK_URL` set to `.../cursed-checkout/?fixed=1` (Windows, Dec 3) |
| One-command TabQuest setup (`scripts/setup_tabquest.py`, v1.9) | Verified on Windows: empty folder to a working CLI and a Chromium launch in 21 s, a second run that reused the checkout, two refusals that changed nothing, and the setup panel's command run exactly as shown, then a patrol with that checkout (trap in "Join the Coven"). Chromium download on a clean machine, macOS and Linux: unverified |
| Dashboard App Store install and trust prompt on 0.14.0, REST `POST /api/apps/install` | Unverified |
| The `patrol` agent (v1.3) | Verified on Crew 0.14.0, Windows: a non-interactive `kirocrew chat` ran three Targets through `patrol_run` and read `patrol_report`. Before v1.3 its `curl` call was refused (`needs approval`, and 403 `Token required` when run by hand) |
| The `nightly-patrol` cron (v1.3) | Triggered by hand with `kirocrew cron trigger` on a test gateway: it ran three Targets in 99.8 s and the Relay delivered two notifications. It ships paused |
| The cron on a schedule | Seen once on the test gateway at a test time: set to 19:52 ET, started at 20:31 after Crew's jitter, 7 Targets in 152 s, `success` ([record](evidence/cron-scheduled-run.md)). It ships paused; a run at 03:00 has not been watched |

## Captures

Every image under `docs/evidence/`, newest first, with who captured it, where and which Patrol it shows. "Isolated gateway" means a Kiro Crew gateway on Windows with its own `KIROCREW_HOME`, driven by a signed-in headless Chromium at 1400x900. Files named `0140` were captured after that gateway moved to Crew 0.14.1.

| Capture | What it shows | Origin |
| --- | --- | --- |
| [crew-0141-patrol-log-v1133.png](evidence/crew-0141-patrol-log-v1133.png) | The Patrol log on v1.13.3: two traps, a goal reached, readable run times, focus on a run button | mate-kiro, isolated gateway on Crew 0.14.1, Dec 4 2026 (02:16 ET), `kiro/short-labels` at cd051ad (#59); the README hero |
| [crew-0141-draft-fix-v1133.png](evidence/crew-0141-draft-fix-v1133.png) | The Draft fix dialog for the "Join the Coven" trap, opened with Enter, focus on Close | mate-kiro, same gateway, Dec 4 2026 (02:23 ET), kiro/short-labels at 9963c84, which centres the modal in Crew (#59) |
| [crew-0141-run-times-v1132.png](evidence/crew-0141-run-times-v1132.png) | Readable run times; a run history opened with Enter | mate-kiro, isolated gateway, Crew 0.14.1 CLI, Dec 4 2026, `kiro/readable-time` (v1.13.2) |
| [crew-0141-fresh-install-history.png](evidence/crew-0141-fresh-install-history.png) | The Run history after the Dec 4 fresh install: an Inconclusive first run, then the trap twice | mate-kiro, a brand-new isolated gateway, Crew 0.14.1, Dec 4 2026, `main` 94df7ca (#53) |
| [crew-0140-issue-text-v113.png](evidence/crew-0140-issue-text-v113.png) | Issue text in the Draft fix dialog | mate-kiro, isolated gateway on Crew 0.14.1, Dec 3 2026, `kiro/issue-text` (v1.13) |
| [crew-0140-run-history-v112.png](evidence/crew-0140-run-history-v112.png) | Run history, opened with the keyboard | mate-kiro, isolated gateway on Crew 0.14.1, Dec 3 2026 (v1.12) |
| [crew-0140-patrol-log-v12.png](evidence/crew-0140-patrol-log-v12.png) | The v1.2 Patrol log with five Targets on one URL: trap, goal reached, a failed run, an inconclusive run (the README hero up to v1.13.2) | mate-kiro, isolated gateway on Crew 0.14.0, Dec 3 2026, `kiro/judge-fixes` at ee3d617 (#8) |
| [crew-0141-patrol-enabled.jpg](evidence/crew-0141-patrol-enabled.jpg) | The Crew 0.14.1 app page with Patrol enabled | Hades (`@Haadesx`), Crew 0.14.1 desktop app on macOS, Patrol with #1's fix, Dec 2-3 2026 |
| [crew-0141-patrol-log.jpg](evidence/crew-0141-patrol-log.jpg) | A Patrol log with one trap Target | Hades, as above |
