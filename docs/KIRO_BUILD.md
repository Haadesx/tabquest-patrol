# How Kiro built TabQuest Patrol, version by version

Back to the [README](../README.md#how-kiro-built-this). Each version was specified first in [`.kiro/specs/tabquest-patrol/`](../.kiro/specs/tabquest-patrol/); the sessions and commits are in [`KIRO_LOG.md`](KIRO_LOG.md).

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
