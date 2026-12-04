# Requirements Document

## Introduction

The README is the first thing a Kiroween judge reads for the Kiro Crew App bonus. It must make no claim that has not been checked, and its install steps must work when copied. Issue MuditxGarg/tabquest-patrol#9 lists what was wrong after a judge-style install of `main` into an isolated Kiro Crew 0.14.0 gateway (#7).

## Glossary

- **README**: `README.md` at the repository root.
- **Verified_Step**: an install or usage step that a named person ran, on a stated Crew version and OS, with the result recorded in this repository or its pull requests.
- **Evidence_Image**: an image under `docs/evidence/` with its origin (who, when, which Crew version and which Patrol commit) stated beside it.
- **Doc_Tests**: `backend/tests/test_readme.py`.

## Requirements

### Requirement 1: No unverified claims

**User Story:** As a judge, I want every claim in the README to be true or labelled unverified, so that I can trust what I read.

#### Acceptance Criteria

1. THE README SHALL NOT state or imply that patrols run nightly or on a schedule by default. It SHALL say that the `nightly-patrol` cron ships paused, and SHALL state exactly what was observed of it running on a schedule: since #40, one scheduled run on the test gateway at a test time (19:52 ET, Dec 3 2026, started at 20:31 after Crew's jitter), with its record in `docs/evidence/`; a run at 03:00 has not been watched.
2. WHEN `app.json` sets the `nightly-patrol` cron `enabled` to `false`, THE README SHALL contain the word "paused" in the section that describes the cron.
3. THE README SHALL label as unverified every install path that nobody has run: the REST `curl` install, the dashboard "Install from local path" on Crew 0.14.0, and the `onInstall` build step.
4. THE README SHALL state what CI (#5) proves on Ubuntu, Windows and macOS (backend tests, UI tests, typecheck, lint and build), and SHALL say that the live TabQuest CLI run was checked only on the Windows development machine.
5. THE README SHALL state how far the patrol agent and the cron were exercised (since v1.3, #12: the agent in a non-interactive chat and the cron by a hand trigger, never on its schedule), and that an unauthenticated request to the routes returns 403 in Crew 0.14.0.

### Requirement 2: A walkthrough a judge can follow

**User Story:** As a judge, I want numbered steps from nothing to a patrolled Target, so that I can see the app work in a few minutes.

#### Acceptance Criteria

1. THE README SHALL give, in order: building a TabQuest checkout, installing the app with `kirocrew app install <git URL>`, trusting it, enabling it, opening the Patrol log, setting TABQUEST_HOME, adding Targets, running a patrol and reading the result.
2. Each step SHALL be a Verified_Step, or SHALL be marked unverified.
3. THE README SHALL give the trust step for both the dashboard and the CLI, including the PowerShell quoting that `kirocrew config set` needs on Windows.
4. THE README SHALL give a working way to add a Target from the signed-in dashboard. Since v1.5 (#16, #17) this is the Patrol log's Add a Target form; before v1.5 the page had no form and the README said so.

### Requirement 3: Screenshots

**User Story:** As a judge, I want to see the app before I install it.

#### Acceptance Criteria

1. THE README SHALL show at least one Evidence_Image of the app running in Kiro Crew.
2. Each Evidence_Image SHALL name who captured it, the Crew version, and the Patrol commit or branch it shows.

### Requirement 4: Doc tests

**User Story:** As a maintainer, I want the README checked by CI, so that it does not drift from the code.

#### Acceptance Criteria

1. THE Doc_Tests SHALL check that the README routes table lists exactly the routes that `routes.build_routes()` registers, as method and path pairs.
2. THE Doc_Tests SHALL check Requirement 1.2 against `app.json`.
3. THE Doc_Tests SHALL check that every relative link and image path in the README exists in the repository.
4. THE Doc_Tests SHALL fail on the README as it was on `main` at 4af0e57 for at least one of 4.1 to 4.3, or for the nightly wording of Requirement 1.1.
5. THE Doc_Tests SHALL check that no Markdown file in the repository contains a C0 control character other than tab, line feed and carriage return, and SHALL name the file, line and character of each one found. (A PowerShell backtick before `a` writes U+0007; f98f866 put one in the README, and GitHub showed "report ria-disabled".)

### Requirement 5: A quick start near the top (issue #18)

**User Story:** As a judge with one minute, I want the shortest path to a patrolled Target right under the screenshot, so that I do not have to read the full walkthrough first.

#### Acceptance Criteria

1. THE README SHALL have a section headed "Quick start" after the first Evidence_Image and before the "Features" section.
2. THE Quick start SHALL have between 3 and 5 numbered steps, and SHALL end with a pointer to the walkthrough for each step's details and verified status.
3. Every non-empty line inside a code block of the Quick start SHALL appear verbatim in the "Try it" walkthrough, so the quick start adds no command that the walkthrough does not mark as verified or unverified.
4. THE Quick start SHALL say which platform and Crew version its path was verified on.

### Requirement 6: Kiro artifacts with paths

**User Story:** As a judge scoring Kiro use, I want each kind of Kiro artifact named with its path, so that I can open each one.

#### Acceptance Criteria

1. THE "How Kiro built this" section SHALL link the steering directory, each spec directory, the hooks directory, the custom agent file, the skill file and `docs/KIRO_LOG.md`.
2. WHEN a spec directory is added under `.kiro/specs/`, THE Doc_Tests SHALL fail until the section links it.
3. THE "Development" section SHALL list every check that `backend/tests/test_readme.py` makes.

### Requirement 7: Steering matches the code (issue #20)

**User Story:** As a Kiro session working on this repo, I want the always-included steering to describe the code as it is, so that I am not steered back to designs that were removed.

#### Acceptance Criteria

1. Every path in the layout block of `.kiro/steering/structure.md` SHALL exist in the repository, except paths that `.gitignore` names and the block marks as local.
2. THE layout block SHALL list every module under `backend/` other than `__init__.py`.
3. THE route list in `structure.md` SHALL name exactly the route paths that `routes.build_routes()` registers.
4. THE steering SHALL describe the patrol agent as using the app's MCP tools and SHALL NOT say that the agent or the cron calls the HTTP routes.
5. THE steering SHALL NOT say that the app schedules audits while the only cron in `app.json` ships with `enabled: false`.

### Requirement 8: A README for judges, details in docs/ (issue #30)

**User Story:** As a judge with five minutes, I want the README to tell me what Patrol is, for whom, why it matters, how to install it and how Kiro built it, with honest limits, so that I can score it without reading reference material first.

#### Acceptance Criteria

1. THE README SHALL contain, in this order: a statement of what Patrol is and who it is for, why it matters, an Evidence_Image, the "Quick start" (Requirement 5), "Features", "How Kiro built this" (Requirement 6) and "Limits".
2. THE README SHALL be at most 150 lines.
3. THE walkthrough with the verified/unverified table SHALL be in `docs/WALKTHROUGH.md`; the routes, agent tools, verdicts, notifications, storage, legend, cron, platform and live-acceptance sections SHALL be in `docs/REFERENCE.md`; the version-by-version Kiro history SHALL be in `docs/KIRO_BUILD.md`; the development commands and the list of doc tests SHALL be in `docs/DEVELOPMENT.md`. Requirements 1, 2, 4.1-4.2, 5.3 and 6.3 apply to the file that holds the section.
4. THE README SHALL link each of those four files, and every relative link in them SHALL resolve from the file's own folder.
5. THE "How Kiro built this" section SHALL name the app's MCP server with its paths (`app.json` `mcpServers`, `backend/mcp_server.py`) besides the artifacts of Requirement 6.1.
6. THE "Limits" section SHALL state that a result is a bounded keyboard audit and not a compliance check, that the cron ships paused, and which platforms the live runs covered.
7. Every OS in the CI matrices of `.github/workflows/ci.yml` SHALL be named in the "Platforms" section, and no Markdown file SHALL say that Windows is unverified while Windows is in those matrices.

### Requirement 9: KIRO_LOG times agree with git (review of #35)

**User Story:** As a judge, I want each KIRO_LOG time to be a real time, so that the log is evidence and not an estimate.

Background: the rows for #30, #32 and #34 were written from memory; the #34 row said 20:10-20:35 while its commits were made 19:25-19:30, and the row was written before 20:10.

#### Acceptance Criteria

1. Each KIRO_LOG row SHALL begin with a time cell `YYYY-MM-DD HH:MM-HH:MM` or `YYYY-MM-DD HH:MM` (a hyphen or an en dash between the times), optionally followed by `(commit times)` or `(commit time)`, with the end not before the start.
2. WHEN a row names Kiro sessions, its range SHALL lie inside the recorded bounds of those sessions (the session folder's creation to its last write). WHEN a row's range was not read from the clock or from a session record, THE row SHALL use the author times of its first and last listed commit and SHALL be labelled `(commit times)`, or `(commit time)` for one commit.
3. THE Doc_Tests SHALL fail WHEN a listed commit's author time (ET) is before the row's start, because a commit cannot hold work of a session that had not started.
4. THE Doc_Tests SHALL fail WHEN a row labelled `(commit times)` or `(commit time)` does not span exactly the earliest to the latest author time of its listed commits.
5. THE Doc_Tests SHALL fail WHEN a row's end is later than the author time of the commit that last wrote that row (`git blame`), so that no row is dated in the future of when it was written.
6. THE Doc_Tests SHALL fail, and not skip, WHEN a listed commit is not in the checked-out history. CI SHALL check out the full history.
7. THE KIRO_LOG SHALL say, in one line under its header, which rows were corrected after review and from what source.

### Requirement 10: Stated versions and counts match the repository (issue #44)

**User Story:** As a judge, I want every version and count that the README and the Devpost text state to be the real one, so that a number in the submission is evidence and not a leftover.

Background: on the stack tip of v1.12.0 the README still said "current version 1.9.0"; the Devpost counts had been edited by hand three times in one evening, with no test.

#### Acceptance Criteria

1. THE README SHALL state the current version as `(current version X.Y.Z)`, and THE Doc_Tests SHALL fail WHEN X.Y.Z differs from `app.json` `version`.
2. THE Devpost text (`docs/DEVPOST_CREW.md`) SHALL state the version range as `1.0 to X.Y`, and THE Doc_Tests SHALL fail WHEN X.Y differs from the major and minor parts of `app.json` `version`.
3. THE Devpost text SHALL state the number of specs, of EARS requirements, of numbered correctness properties, of Hypothesis property test files and of KIRO_LOG rows, and THE Doc_Tests SHALL fail WHEN any of them differs from the repository, counted as:
   - specs: the folders under `.kiro/specs/` that hold a `requirements.md`;
   - requirements: the lines `### Requirement N:` in those `requirements.md` files;
   - properties: the distinct numbers N of the headings `### Property N:` or `#### Property N:` in each spec's `design.md`, summed over the specs;
   - property test files: the files `backend/tests/properties/test_property_*.py`;
   - KIRO_LOG rows: the table rows of `docs/KIRO_LOG.md` whose first cell begins with a date `YYYY-MM-DD`.
4. THE Doc_Tests SHALL fail WHEN one of those statements is missing from the Devpost text, so that a reworded sentence cannot escape the check.
