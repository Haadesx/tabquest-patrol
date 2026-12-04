# Changelog

TabQuest Patrol, a Kiro Crew app. Newest first. Each version was specified first in [`.kiro/specs/tabquest-patrol/`](.kiro/specs/tabquest-patrol/); the story behind each one is in [`docs/KIRO_BUILD.md`](docs/KIRO_BUILD.md). Dates are US Eastern.

## 1.13.3 - 2026-12-04

- Shorter buttons: each Target's run button reads "Patrol <task>" and its Remove button "Remove"; the room shows the URL without `https://`. Screen readers still hear the full URL and task in every name, and each name begins with the words on the button (WCAG 2.5.3). Each Target is now one card with its run and Remove buttons on one row; title, status, URL and run time have distinct sizes. No route or stored data changed (#58).

## 1.13.2 - 2026-12-04

- Run times are readable: `2026-12-04 01:31:13 UTC` instead of the stored `2026-12-04T01:31:13.480005Z`, under each room, in the text table and in the run history. The room and the table keep the stored value in a `<time>` element; a value Patrol cannot read is shown as it is (#52).

## 1.13.1 - 2026-12-04

- The Target URL in the issue text and the Draft fix is now a working link on GitHub. It was Markdown-escaped like page text, so a URL with `_` or `#` opened a different path (`a\_b` became `a%5C_b`). It is now written as `<url>`; a URL that cannot be written that way exactly is escaped as before (#48).

## 1.13.0 - 2026-12-03

- Issue text: the Draft fix dialog also gives the Finding as a bug report to copy into a tracker: a title, steps to reproduce with the replay keys (repeats folded, such as "Press `Tab` 3 times"), expected and actual results with the WCAG criterion (2.1.2 for a trap, 2.1.1 for a blocked goal), the run time and the regression test file. `POST draft-fix` and the agent's `patrol_draft_fix` return it as `issue`. Patrol still files nothing itself (#46).
- The README's current version and the counts in the Devpost text are checked against the repository by a test (#44).

## 1.12.0 - 2026-12-03

- Run history: each Target's stored runs (up to 20), newest first, with what changed in each against the previous usable run. Shown under each room on the Patrol log and returned by `GET report` and the agent's `patrol_report` (#42).
- The `nightly-patrol` cron was seen firing on a schedule once on a test gateway; the docs say so (#40). Devpost write-up (#38).

## 1.11.0 - 2026-12-03

- Draft fix: the regression test can be run from the draft alone. The dialog shows the spec's text, and the draft says to save it as `tests/generated/<file>` in the TabQuest checkout and run `pnpm exec playwright test tests/generated`. Before this, the draft said "run it with Playwright" from a storage folder it did not name, and that printed "No tests found" (#36).
- Draft fix: a regression spec that vanishes or cannot be read no longer breaks the draft, and the draft says the dialog shows the spec's text only when it does; otherwise it says why and where to copy the file from (review of #37).

## 1.10.0 - 2026-12-03

- Goal-text Targets: the Add a Target form and the agent's `patrol_add_target` tool say to give the URL of the page where the flow happens, not a site index. From the fixtures index a goal-text patrol explored every linked page and ended inconclusive at its 90 s limit; from the checkout page it gave a verdict in 28 s (#34).

## 1.9.0 - 2026-12-03

- One-command TabQuest setup: `scripts/setup_tabquest.py` clones TabQuest at a pinned commit, builds it, installs Chromium and prints `TABQUEST_HOME`; the setup panel shows the command for your machine (#28, #29).
- README rewritten as a front page for judges; walkthrough, reference, Kiro history and development moved to `docs/` (#30, #31).
- One version in the manifest, the UI package and the MCP server, and this changelog (#32).

## 1.8.0 - 2026-12-03

- The "CLI not built" message gives steps that work in any shell instead of a POSIX-only command (#26, #27).

## 1.7.0 - 2026-12-03

- Saving `TABQUEST_HOME` in the setup panel moves focus to the page heading and announces the result instead of dropping focus to the page body (#24, #25).

## 1.6.0 - 2026-12-03

- Draft fix wording for a Finding with no container or replay keys (#22, #23).

## 1.5.0 - 2026-12-03

- Add a Target form and a Remove button with confirmation on the Patrol log page; busy buttons keep focus; the page background fills the page (#16, #17).
- Steering matches the code, checked by doc tests (#20, #21). README Quick start under the screenshot (#18, #19).

## 1.4.0 - 2026-12-03

- Readable failure messages instead of raw API JSON, CLI errors without ANSI codes, Draft fix names that carry the Target (#13, #14).

## 1.3.0 - 2026-12-03

- The patrol agent and the cron reach the app through its own stdio MCP server instead of HTTP calls, which Crew refused with 403. Notifications from agent runs go through an outbox that the app delivers (#11, #12).

## 1.2.0 - 2026-12-03

- The CLI's exit 3 is "inconclusive", not an error; Targets are named by their task; a truncated run marks unreached Findings "Not seen" instead of fixed (#7, #8).
- CI on pull requests: backend and UI checks on Ubuntu, Windows and macOS (#3, #5). README walkthrough and verified/unverified table (#9, #10).
- Fixed: the Patrol page did not load on Crew 0.14, because `ui.entry` must be relative to `ui/` (#1 by Hades, regression test #2).

## 1.1.0 - 2026-12-02

- Crew notifications for new traps and blocked goals, and the Draft fix action (Haadesx/Kiroween26#120).

## 1.0.0 - 2026-12-02

- First version: patrols that run the TabQuest CLI per Target, run diffs, the haunted Patrol log with a text table, the patrol agent, the triage skill and a `nightly-patrol` cron that ships paused (Haadesx/Kiroween26#51).
