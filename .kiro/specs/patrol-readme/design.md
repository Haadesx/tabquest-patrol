# Design Document

## Overview

The README is rewritten; doc tests guard it. No runtime code changes.

## README structure

1. Title, one-paragraph summary, the bounded-audit disclaimer (kept).
2. Screenshot (Evidence_Image) with its origin.
3. Features (the cron line says paused and unverified).
4. **Try it (judge walkthrough)**: numbered steps. Each step says what was run, by whom, on which Crew version and OS. Steps nobody ran are marked "(unverified)".
5. What is verified and what is not: a table.
6. TABQUEST_HOME, Routes, Verdicts, Notifications, Storage, Legend: kept, updated for v1.2 (`taskLabel`, `unseen`, exit 3).
7. Nightly patrol: paused, never observed running, how to resume (unverified).
8. Platforms, Live acceptance, Development (now naming CI), How Kiro built this (adds the v1.2 and CI work).

## Evidence images

| File | Origin |
| --- | --- |
| `docs/evidence/crew-0141-patrol-enabled.jpg` | Hades (`@Haadesx`), Crew 0.14.1 desktop app, Patrol with #1's fix, captured Dec 2-3 2026; copied from `Haadesx/Kiroween26` `docs/kiro-evidence/g55-crew-patrol-enabled.jpg` |
| `docs/evidence/crew-0141-patrol-log.jpg` | Hades, as above; `g55-crew-patrol-log.jpg`. It shows a single trap Target |
| `docs/evidence/crew-0140-patrol-log-v12.png` | mate-kiro, an isolated Crew 0.14.0 gateway on Windows, headless Chromium at 1400x900, Patrol `kiro/judge-fixes` at ee3d617 (#8), five Targets on the fixtures URL |
| `docs/evidence/crew-0141-patrol-log-v1133.png` | mate-kiro, an isolated Crew 0.14.1 gateway on Windows, headless Chromium at 1400x900, Patrol `kiro/short-labels` at cd051ad (#59), three Targets; the README hero from #60. The v1.2 capture above stays in the repository and in the walkthrough's Captures table |
| `docs/evidence/crew-0141-draft-fix-v1133.png` | mate-kiro, as above but at 9963c84 (the modal centred); the Draft fix dialog, the README's second image |

## Doc tests (`backend/tests/test_readme.py`)

- `test_routes_table_matches_registered_routes`: parse the rows of the "Routes" table whose first cell is `` `METHOD path...` ``, take the method and the path up to `?` or `[`, and compare the set with `{(r.method, r.path) for r in routes.build_routes()}` with the leading `/` removed.
- `test_paused_cron_is_described_as_paused`: for each cron in `app.json` whose `enabled` is false, the README section headed "Nightly patrol" says the cron "ships paused" (bold allowed) and contains "never" (never observed). Since #40: instead of "never", the section links the scheduled-run record under `docs/evidence/`, names the test time, and says that 03:00 was not watched. The whole README contains no phrase from a small deny list that implies the cron runs: "runs nightly", "nightly patrols run", "patrols nightly", "nightly keyboard-trap patrols".
- `test_local_links_exist`: every Markdown link or image target that is not a URL (`http`, `https`, `mailto`, or `#anchor`) resolves to an existing file under the repository root.
- `test_markdown_has_no_control_characters`: `control_characters(text)` returns `(line, column, codepoint)` for each C0 character other than tab, LF and CR. The test runs it over every `*.md` file under the repository root (skipping `node_modules`, `.git`, `.venv`, `.hypothesis` and `.pytest_cache`) and fails with the file, line and code point of each hit.
- `test_control_characters_finds_every_insertion` (Hypothesis, 200 examples): the scanner itself is checked, because a scanner that finds nothing would pass the file test.
- `test_quick_start_is_near_the_top` (Requirement 5.1, 5.2): the section order is image, "Quick start", "Features"; the section has 3 to 5 lines that start with a step number `1.` to `5.` at column 0, numbered from 1 without gaps, and a link to the walkthrough (`#try-it-a-judges-walkthrough` until #30, `docs/WALKTHROUGH.md` since).
- `test_quick_start_commands_are_in_the_walkthrough` (Requirement 5.3): `code_lines(section)` returns the stripped non-empty lines inside fenced code blocks; each quick-start line is in the set of walkthrough lines.
- `test_code_lines_reads_exactly_the_fenced_lines` (Hypothesis, 200 examples): the extractor is checked on generated Markdown, for the same reason as the scanner.
- `test_kiro_section_links_every_artifact` (Requirement 6.1, 6.2): the "How Kiro built this" section links `.kiro/steering/`, `.kiro/hooks/`, `agents/patrol.json`, `skills/keyboard-trap-triage/SKILL.md`, `docs/KIRO_LOG.md` and `.kiro/specs/<name>/` for every directory under `.kiro/specs/` (listed from disk, so a new spec fails the test until it is linked).
- `test_development_lists_every_doc_test` (Requirement 6.3): the bullet list after "checks this README against the code" in "Development" has one bullet per `test_` function in this file.

- `test_steering_layout_matches_the_repo` (Requirement 7.1, 7.2): the first token of each line of the first code block in `structure.md` is a path; each exists, or is in `.gitignore` and its line says "local". The set of `backend/*.py` modules other than `__init__.py` is a subset of the listed paths.
- `test_steering_routes_match_registered_routes` (Requirement 7.3): the backticked names in the "Routes live under" line equal the set of registered route paths.
- `test_steering_describes_the_current_agent` (Requirement 7.4, 7.5): the `agents/patrol.json` line mentions MCP; no steering sentence that names the agent or the cron says it "calls the app routes", and no steering file contains "GET .../state" (the UI does call the routes, so the phrase alone is allowed); while every cron is disabled, `product.md` does not say "schedules".

The quick start sits right under the screenshot as a short numbered list. Step 2 holds the three gateway commands (install, trust on Windows, enable) because the trust step is the one a judge is most likely to miss; the macOS and Linux quoting stays in walkthrough step 3, which the quick start points to.

The first three are example tests over one document, not properties: a README is a single fixed input. The scanner is a function of any text, so it gets a property.

## Correctness properties

### Property 1: The routes table is the route set

The set of (method, path) pairs in the README routes table equals the set registered by `routes.build_routes()`.

**Validates: Requirements 4.1**

### Property 2: A paused cron is never described as running

For every cron with `enabled: false` in `app.json`, the README calls it paused, says what scheduled run was observed (since #40: one, at a test time, record linked), and uses no deny-listed running phrase.

**Validates: Requirements 1.1, 1.2, 4.2**

### Property 3: No dangling local links

Every local link and image target in the README exists.

**Validates: Requirements 3.1, 4.3**

### Property 4: The control-character scanner finds exactly the inserted characters

For any text made of printable characters, tab, LF and CR, `control_characters` returns nothing; after inserting one to three C0 characters other than tab, LF and CR together at any position, it returns exactly those hits, in order, at their line and columns, with their code points.

**Validates: Requirements 4.5**

### Property 5: The fenced-line extractor reads exactly the fenced lines

For any Markdown made of prose paragraphs and fenced code blocks (with or without a language tag), `code_lines` returns the stripped non-empty lines of the code blocks, in order, and no prose line.

**Validates: Requirements 5.3**

### Property 6: The quick start adds no command

Every line `code_lines` returns for the "Quick start" section is in `code_lines` of the walkthrough section.

**Validates: Requirements 5.3**

### Property 7: Every Kiro artifact kind is linked

The "How Kiro built this" section links each fixed artifact path and every spec directory found on disk, and each link exists (Property 3).

**Validates: Requirements 6.1, 6.2**

### Property 8: The steering layout is the repository layout

Every path the steering layout lists exists (or is gitignored and marked local), every backend module is listed, and the steering route list is the registered route set.

**Validates: Requirements 7.1, 7.2, 7.3**

## Testing strategy

Run the doc tests against the old README (from `main` at 4af0e57) to confirm at least one fails (Requirement 4.4), then against the new README. Run the control-character test against f98f866's README (it must fail on line 25), then against the fixed one.

## README for judges (Requirement 8, issue #30)

The README keeps only what a judge needs first. Everything else moves, unchanged in substance, into four pages under `docs/`. The doc tests read each section from the file that now holds it, through one helper `doc_section(file, title)`, so no check is dropped: the routes table and the paused-cron wording are checked in `docs/REFERENCE.md`, the Quick start commands against `docs/WALKTHROUGH.md`, the doc-test list in `docs/DEVELOPMENT.md`. The running-phrase check reads every Markdown page of the README and `docs/`.

The link check resolves each relative link from the folder of the file it appears in. A link from `docs/REFERENCE.md` to `evidence/x.png` is checked as `docs/evidence/x.png`.

### Property 9: Platform statements match CI

For the README and the `docs/` pages: each OS label in the `runs-on` matrices of `ci.yml` (`ubuntu-latest`, `windows-latest`, `macos-latest`) appears in the Platforms section, and no page contains "Windows is unverified" or "Windows is not verified".

**Validates: Requirement 8.7**


## KIRO_LOG times (Requirement 9, review of #35)

`backend/tests/test_kiro_log.py` parses each row of `docs/KIRO_LOG.md`: the time cell, the session names in the surface cell and the short SHAs in the commit cell. It reads each listed commit's author time with `git log -1 --format=%at` and the commit that last wrote each row with `git blame --line-porcelain`. Times are converted to ET as UTC-5: every row is in December 2026, when New York is on EST (the test asserts the dates are inside that period, so a summer row cannot be checked against the wrong offset). Minutes are compared; seconds are dropped, as in the log.

The pure check `row_problems(start, end, label, commit_times, written_at)` returns the list of broken rules, so the git reading and the rules are tested apart.

Session bounds come from `~/.kiro/sessions/<workspace>/<session>/` (creation time and last write) on the machine that ran the session. CI cannot read them, so the tests check only what git proves; the session times were checked by hand when the rows were corrected (#35).

Known limit: Requirement 9.5 compares a row with the commit that last wrote it. A later edit of the row moves that time forward, so the rule stops a row dated in the future of its first writing only until the row is edited again; an uncommitted edit is compared with the current time. Mutant L3 of the #35 review (an old row's end moved forward in the working tree) survives for this reason.

### Property 10: The KIRO_LOG row check accepts exactly the honest rows

For any start and end minute, label and non-empty list of commit minutes and written-at minute: `row_problems` is empty if and only if every commit minute is at or after the start, the end is at or before the written-at minute, the end is not before the start, and, for a commit-times label, the start and end equal the earliest and latest commit minute.

**Validates: Requirements 9.3, 9.4, 9.5**


## Stated versions and counts (Requirement 10, issue #44)

`backend/tests/doc_counts.py` holds pure functions over text: `count_requirements(texts)`, `count_properties(texts)` (distinct numbers per design, summed), `count_log_rows(text)` and `stated_counts(text)`, which reads the numbers from the Devpost sentences ("N specs with M EARS requirements and P numbered correctness properties", "F Hypothesis property test files", "R rows in the Kiro session log", "1.0 to X.Y"). `backend/tests/test_doc_counts.py` reads the files and compares. A statement that `stated_counts` cannot find is reported as missing (Requirement 10.4), never skipped. Only headings count: a requirement or property named in prose, a deeper heading (`#####`) or a line indented as a quote or code is not a heading.

### Property 11: The counters count exactly the headings and rows

For any list of spec texts built from requirement headings, property headings at level 3 or 4 (a number may repeat inside one design), and decoy lines (prose naming "Requirement N" or "Property N", `##### Property N:`, indented headings, `### Requirements`): `count_requirements` returns the number of requirement headings and `count_properties` the number of distinct property numbers per text, summed. For any KIRO_LOG text built from header lines, a separator row and dated and undated rows, `count_log_rows` returns the number of dated rows. For any numbers written into the Devpost sentences, `stated_counts` returns those numbers.

**Validates: Requirements 10.2, 10.3, 10.4**
