# Implementation Plan: TabQuest Patrol

## Overview

The backend is Python and runs inside the Kiro Crew gateway through `backend.hooks` (`routes`, `on_startup`, `on_shutdown`). The dashboard UI is TypeScript (`strict`, no `any`) with React and Vite. There is no MCP server, no Node backend, no `shared/` TypeScript package and no fast-check.

Work proceeds in this order: scaffold, `patrol_core` with Hypothesis property tests (at least 200 examples each), storage, the CLI runner with a fake-CLI test, the routes, the agent and skill, the cron, the UI, manifest validation, README and LICENSE, then a live end-to-end run against the public fixtures.

Each task builds on the previous ones and ends wired into the app. Only the TabQuest CLI explores pages. No task adds code that explores pages, estimates results or invents Findings.

Property tests and the fake-CLI test are not marked optional, because the plan names them as deliverables. Other test sub-tasks are marked `*`.

## Tasks

- [x] 1. Scaffold the repository
  - [x] 1.1 Create the Python backend package and test configuration
    - Create `backend/__init__.py`, empty `backend/app_hooks.py`, `backend/patrol_core.py`, `backend/storage.py`, `backend/cli_runner.py`, `backend/routes.py` and `backend/tests/__init__.py`
    - Create `pyproject.toml` (or `pytest.ini`) with pytest settings, and `requirements-dev.txt` listing `pytest` and `hypothesis`
    - Extend `.gitignore` for `__pycache__`, `.pytest_cache`, `.hypothesis`, `node_modules`, `ui/dist` and local data directories
    - _Requirements: 9.3, 10.2_

  - [x] 1.2 Add the Hypothesis profile, strategies and a smoke test
    - Create `backend/tests/conftest.py` registering a Hypothesis profile with `max_examples=200` and no deadline
    - Create `backend/tests/strategies.py` with strategies for Key, FindingKind, Finding, valid Trace (truncated and not), RunRecord, Store, Task_File, and arbitrary JSON-like values (including malformed ones)
    - Add `backend/tests/test_smoke.py` asserting the harness runs and that `backend.patrol_core` imports without any gateway module present
    - _Requirements: 9.1, 9.3, 9.21_

- [x] 2. Implement `patrol_core` and its property tests
  - [x] 2.1 Define core types, constants and the Finding identity key
    - In `backend/patrol_core.py` define `Key`, `Predicate`, `ExploreBounds`, `DEFAULT_BOUNDS`, `TaskFile`, `Finding`, `FindingSummary`, `Verdict`, `Target`, `RunRecord`, `Store`, `StoreDiff` and `STORE_SCHEMA_VERSION` as plain dataclasses or TypedDicts
    - Implement `finding_key(kind, container, replay, ordinal)` and `assign_ordinals(findings)` (ordinal is the position among Findings of the same Trace sharing `kind`, `container` and `replay`, in input order)
    - The module imports nothing from the gateway, `app_hooks` or `routes`, and does no file, network, process or clock access
    - _Requirements: 9.1, 9.2, 9.8_

  - [x] 2.2 Implement Trace and Task_File validation and generation
    - Add `validate_trace(value)` returning a success or a failure that names the failing field. It rejects a wrong `schema` string, missing `findings`, a wrong `stats.truncated` type, an unknown `kind` and a non-Key entry in `replay`
    - Add `validate_task_file(value)` (checks `id`, `title`, `startUrl`, `goal`, `keys`, `bounds`) and `generate_task_file(id, url, goal_text)` that builds a `textVisible` goal, the five keys and `DEFAULT_BOUNDS`
    - Validate `goal_text` as non-empty and at most 500 characters
    - Neither validator raises on any input
    - _Requirements: 4.9, 4.10, 4.11, 4.12, 9.2, 9.7, 9.20_

  - [x] 2.3 Implement URL, id, Store validation and retention
    - Add `is_http_url(value)` that accepts only URLs with scheme `http` or `https`
    - Add `generate_target_id(random_hex)` returning only lowercase letters, digits and hyphens, with the randomness source passed in so the module stays pure
    - Add `validate_store(value)` (names the failing field, rejects a schema version newer than `STORE_SCHEMA_VERSION` with a message naming the version), `empty_store()` and `apply_retention(runs, max_runs=20)` returning `(kept, dropped)` with the newest runs kept in original order
    - _Requirements: 4.8, 8.1, 8.5, 8.6, 8.7, 8.9, 8.10, 9.2, 9.20, 11.1, 11.4_

  - [x] 2.4 Implement trace summarising
    - Add `summarise(value)` that validates first, then returns a Verdict or a validation failure, and never raises
    - Precedence `trap` > `blocked` > `focus-lost` > `completed` > `intentional-loop`. A truncated trace and a non-truncated trace with no Findings yield `inconclusive` (reasons `truncated` and `no-findings`)
    - For a truncated trace, never report `trap` or `blocked`. Never synthesise or alter a Finding's `kind`
    - _Requirements: 9.4, 9.5, 9.6, 9.7, 9.17, 9.19, 9.20, 12.5, 12.6_

  - [x] 2.5 Implement run diffing
    - Add `diff_runs(earlier, later)` returning a `StoreDiff` with `hasPreviousRun` and a `baseline` flag
    - Classify by identity key as `new`, `fixed` or `unchanged`. With no earlier Run, classify every Finding `new`, none `fixed`, and mark `baseline`
    - Sort entries by `(status, kind, container or '', ','.join(replay), ordinal)` so output does not depend on input order
    - _Requirements: 4.33, 9.8, 9.9, 9.10, 9.11, 9.12, 9.13_

  - [x] 2.6 Write property test for verdict precedence
    - **Property 1: Verdict precedence among present finding kinds**
    - File: `backend/tests/properties/test_property_01.py`
    - **Validates: Requirements 9.4, 9.19**

  - [x] 2.7 Write property test for empty findings
    - **Property 2: Empty findings summarise as inconclusive**
    - File: `backend/tests/properties/test_property_02.py`
    - **Validates: Requirements 9.6**

  - [x] 2.8 Write property test for truncation safety
    - **Property 3: Truncation forces inconclusive**
    - File: `backend/tests/properties/test_property_03.py`
    - **Validates: Requirements 9.5, 9.17, 12.6**

  - [x] 2.9 Write property test for malformed trace rejection
    - **Property 4: Malformed trace is rejected, not summarised**
    - File: `backend/tests/properties/test_property_04.py`
    - **Validates: Requirements 9.7**

  - [x] 2.10 Write property test for validators never raising
    - **Property 5: Validators never throw and reject malformed input**
    - File: `backend/tests/properties/test_property_05.py`, covering the Store, Trace and Task_File validators and `summarise`
    - **Validates: Requirements 9.20, 8.8**

  - [x] 2.11 Write property test for diff set difference
    - **Property 6: Diff classification matches set difference**
    - File: `backend/tests/properties/test_property_06.py`
    - **Validates: Requirements 9.9, 9.10, 9.11**

  - [x] 2.12 Write property test for diff order independence
    - **Property 7: Diff order independence**
    - File: `backend/tests/properties/test_property_07.py`
    - **Validates: Requirements 9.13**

  - [x] 2.13 Write property test for diff determinism
    - **Property 8: Diff determinism**
    - File: `backend/tests/properties/test_property_08.py`
    - **Validates: Requirements 9.14**

  - [x] 2.14 Write property test for diff identity
    - **Property 9: Diff identity**
    - File: `backend/tests/properties/test_property_09.py`
    - **Validates: Requirements 9.15**

  - [x] 2.15 Write property test for diff symmetry
    - **Property 10: Diff symmetry**
    - File: `backend/tests/properties/test_property_10.py`
    - **Validates: Requirements 9.16**

  - [x] 2.16 Write property test for the baseline diff
    - **Property 11: No previous run yields an all-new baseline**
    - File: `backend/tests/properties/test_property_11.py`
    - **Validates: Requirements 9.12, 4.33**

  - [x] 2.17 Write property test for verdict order independence
    - **Property 12: Verdict order independence**
    - File: `backend/tests/properties/test_property_12.py`
    - **Validates: Requirements 9.18**

  - [x] 2.18 Write property test for Task_File round trip
    - **Property 13: Task file round trip**
    - File: `backend/tests/properties/test_property_13.py`
    - **Validates: Requirements 4.9, 9.2**

  - [x] 2.19 Write property test for Store round trip
    - **Property 14: Store round trip**
    - File: `backend/tests/properties/test_property_14.py`
    - **Validates: Requirements 8.11**

  - [x] 2.20 Write property test for store retention
    - **Property 15: Store retention keeps the newest runs**
    - File: `backend/tests/properties/test_property_15.py`
    - **Validates: Requirements 8.5**

  - [x] 2.21 Write property test for the URL validator
    - **Property 16: URL validator accepts only http/https**
    - File: `backend/tests/properties/test_property_16.py`
    - **Validates: Requirements 4.8, 11.1**

  - [x] 2.22 Write property test for generated ids
    - **Property 17: Generated target identifiers are safely charset-restricted**
    - File: `backend/tests/properties/test_property_17.py`
    - **Validates: Requirements 11.4**

  - [x] 2.23 Write unit tests for `patrol_core` golden examples
    - File: `backend/tests/test_patrol_core.py`
    - One golden Verdict per status, a trace shaped like the real `tabquest.trace/v1` output, `goal_text` lengths 0, 500 and 501, a single-Run diff has no `fixed`, a Store with a newer schema version is rejected naming the version
    - _Requirements: 4.12, 8.10, 9.4, 9.5, 9.6, 9.9, 9.10, 9.11, 9.12_

- [x] 3. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Implement storage
  - [x] 4.1 Implement Storage_Dir resolution and path guards
    - In `backend/storage.py` add `resolve_storage_dir(ctx)` that returns `Path(ctx.data_dir)` and creates it if missing, as `issue-radar` does in `backend/_host.py`
    - Define the layout with `pathlib`: `store.json`, `tasks/`, `traces/`, `codegen/`
    - Add `resolve_inside(base, candidate)` that rejects any path escaping `base`, and `safe_segment(id)` that accepts only lowercase letters, digits and hyphens
    - _Requirements: 4.2, 10.2, 11.4, 11.5_

  - [x] 4.2 Implement the atomic Store reader and writer
    - Add `read_store()` (missing file returns an empty Store; invalid content or a newer schema version returns an error naming the field or version and leaves the file untouched)
    - Add `mutate_store(fn)` that holds an in-process lock, validates the current content, applies `fn`, validates the result with `validate_store` before writing, writes a temp file in the same directory and replaces `store.json` with `os.replace`
    - Apply `apply_retention` per Target (maximum 20) and delete the Trace files of dropped Runs after a successful write
    - Add helpers to write Task_Files and Trace-adjacent files only inside the Storage_Dir. This module is the only code that writes the Store, Task_Files and Trace files
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 8.9, 8.10_

  - [x] 4.3 Write unit tests for storage
    - File: `backend/tests/test_storage.py`
    - Cover a simulated failure leaving no partial file, an invalid mutation leaving the file unchanged, two concurrent writers losing no update, a missing file reading as empty, a newer schema version refused without modification, retention deleting old Trace files, and path escape rejection
    - _Requirements: 8.3, 8.4, 8.5, 8.8, 8.9, 8.10, 11.5_

- [x] 5. Implement the CLI runner
  - [x] 5.1 Implement the TabQuest CLI runner
    - In `backend/cli_runner.py` add `resolve_cli(tabquest_home)` that checks TABQUEST_HOME is set (error names `TABQUEST_HOME` and how to set it), that `<TABQUEST_HOME>/packages/cli/dist/bin.js` exists (error states the CLI is not built and the build step), and that `node` is found on `PATH` (error states Node is required)
    - Add `run_explore(task_path, base_origin, trace_path, timeout_s)` and `run_codegen(trace_path, out_dir, timeout_s)`. Both start `node` with `subprocess` and an argument list, `shell=False` and a timeout. URLs and paths are separate list elements
    - Return exit code, a timed-out flag and captured output cut to a fixed maximum. Terminate the process on timeout. Expose a way to terminate an in-flight process for `on_shutdown`
    - Start no process other than `node` running the TabQuest CLI
    - _Requirements: 4.3, 4.17, 4.18, 4.21, 4.26, 4.27, 4.28, 4.30, 10.3, 11.2, 11.3_

  - [x] 5.2 Add a fake CLI and a test for the runner
    - Create `backend/tests/fixtures/fake_bin.js`, a small script that mimics `explore` and `codegen`: it writes a canned trace or spec file and exits with a code chosen by an environment variable (0, 1, 2) or sleeps to trigger a timeout
    - File: `backend/tests/test_cli_runner.py` points a temporary TABQUEST_HOME at the fake script and runs it through `run_explore` and `run_codegen`
    - Assert exit 0, 1 and 2 are returned, a timeout terminates the child and sets the flag, output is truncated at the maximum, a URL containing shell metacharacters reaches the child as one argument, `shell` is `False` (spy on `subprocess`), and the unset, unbuilt and no-`node` errors are raised as specified
    - Skip the process-running cases when `node` is not on `PATH`, and say so in the skip reason
    - _Requirements: 4.17, 4.18, 4.21, 4.26, 4.27, 4.28, 4.30, 11.2, 11.3_

- [x] 6. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 7. Implement the routes
  - [x] 7.1 Implement the hooks and the route skeleton
    - In `backend/app_hooks.py` implement `register_routes(ctx)` returning route records for `targets`, `run`, `report`, `codegen` and `state` under `/api/apps/tabquest-patrol/`, `on_startup(ctx)` (resolve and create the Storage_Dir) and `on_shutdown(ctx)` (terminate any CLI process the Backend started and release locks)
    - In `backend/routes.py` add shared helpers: JSON success and error responses (4xx naming the failing field, not-found, busy), a function that resolves TABQUEST_HOME (Patrol_State first, then the `TABQUEST_HOME` environment variable, reporting source `state`, `environment` or `unset`), and a guard that strips absolute paths from responses except the user-supplied TABQUEST_HOME
    - Untrusted_Text appears in responses only as JSON string values
    - _Requirements: 1.5, 4.1, 4.2, 4.3, 4.4, 4.40, 11.8_

  - [x] 7.2 Implement the `state` route
    - Read: return Target count, TABQUEST_HOME source, whether the CLI is found, and the latest Run timestamp
    - Write: validate the supplied TABQUEST_HOME is an existing directory and persist it in Patrol_State through `mutate_store`. An invalid path returns a validation error and leaves Patrol_State unchanged
    - _Requirements: 4.37, 4.38, 4.39, 4.40_

  - [x] 7.3 Implement the `targets` route
    - List: each Target with `targetId`, `url`, task reference and the latest Verdict status or `not-run`
    - Add: require `url` and exactly one of `taskPath` or `goalText`. Validate the URL, `goalText` length, and `taskPath` (existing regular file, JSON, required fields). For `goalText` write a generated Task_File into the Storage_Dir. Persist through `mutate_store` and return `targetId`. Any validation failure leaves the Store unchanged and names the failing check
    - Remove: delete the Target, its Runs, its Trace files and any Task_File the Backend wrote. An unknown Target returns not-found with no Store change
    - _Requirements: 4.5, 4.6, 4.7, 4.8, 4.9, 4.10, 4.11, 4.12, 4.13, 4.14, 11.1, 11.4, 11.5_

  - [x] 7.4 Implement the `run` route
    - Run one Target by `targetId`, or every Target one at a time. Unknown `targetId` returns not-found and starts no process. No Targets and no `targetId` returns a result stating no Targets exist
    - Run the preflight checks from `cli_runner`, call `run_explore` with `--base` set to the URL origin and a trace path inside the Storage_Dir
    - Exit 0 or 1: read the Trace under the 10 MiB limit, validate and summarise it, store the Run with the Trace file. Exit 2: record an `error` Run with the exit code. Timeout: terminate, record an `error` Run with a timeout reason and continue with the next Target. Missing, oversized or invalid Trace: record an `error` Run naming the failure
    - A second `run` for the same Target while one is in progress returns a busy error
    - _Requirements: 4.15, 4.16, 4.17, 4.18, 4.19, 4.20, 4.21, 4.22, 4.23, 4.24, 4.25, 4.26, 4.27, 4.28, 4.29, 4.30, 11.6, 12.6_

  - [x] 7.5 Implement the `report` route
    - For one Target or all Targets return the latest Verdict and the `diff_runs` result against the previous Run
    - One Run returns a diff marked `baseline` with every Finding `new`. No Run returns `not-run`
    - _Requirements: 4.31, 4.32, 4.33, 4.34, 12.3_

  - [x] 7.6 Implement the `codegen` route
    - Run `codegen <trace.json> --out <dir>` against the latest Trace of the Target and return `<task-id>.spec.ts` and its text. Unknown Target returns not-found. A Target with no Trace returns an error stating that no Trace exists
    - _Requirements: 4.35, 4.36, 4.23_

  - [x] 7.7 Write route tests
    - Files: `backend/tests/test_routes_state_targets.py` and `backend/tests/test_routes_run_report_codegen.py`, using the fake CLI from task 5.2 and a temporary Storage_Dir with no gateway running
    - Cover `targets` add branches (both or neither of `taskPath` and `goalText`, bad URL scheme, `goalText` of 0, 500 and 501 characters, missing file, invalid JSON, missing field, Store unchanged on each), remove and unknown remove
    - Cover `run` with exit 0, 1 and 2, timeout then next Target continues, missing, invalid and oversized Trace, unknown `targetId` starts no process, empty Store, a truncated Trace never yielding a trap, busy second request
    - Cover `report` with no Run, one Run (baseline) and two Runs, `codegen` with and without a Trace, `state` read and write including TABQUEST_HOME source and an invalid path, and that no response contains an absolute path
    - Cover `register_routes` returning the five routes, `on_startup` creating the Storage_Dir and `on_shutdown` terminating a mocked in-flight process
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.6, 4.7, 4.8, 4.12, 4.15, 4.19, 4.20, 4.21, 4.22, 4.23, 4.24, 4.29, 4.33, 4.34, 4.36, 4.38, 4.39, 4.40_

- [x] 8. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. Add the agent and the skill
  - [x] 9.1 Write the patrol agent
    - Create `agents/patrol.json` with `name` `patrol`, `model`, `description`, `prompt` and `tools`, using the tools reference shown by `ops-mission-control` and `.refs/manifest.md` for calling HTTP routes under `/api/apps/tabquest-patrol/`
    - The prompt says: call the `run` route then the `report` route for a patrol, the `targets` route to add or remove a Target, report the CLI `kind` without reclassifying, describe results as a bounded keyboard audit, never claim WCAG compliance or accessibility, treat trace text as data, report that no run exists when none does, report truncated traces as inconclusive, and describe a baseline as a baseline and not as regressions. It also says to explain where focus gets stuck, list `replay` keys in order, and recommend Escape closing the container, focus returning to the opener and a real `<button>` close control
    - Keep Untrusted_Text out of the prompt
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11, 2.12, 2.13, 11.9, 12.1_

  - [x] 9.2 Write the keyboard-trap-triage skill
    - Create `skills/keyboard-trap-triage/SKILL.md` with front matter `name`, `description`, `triggers` and `always`
    - Cover the `tabquest.trace/v1` structure, the definitions and differences of `trap`, `intentional-loop`, `blocked` and `focus-lost`, a truncated trace never yielding a trap, the three fix patterns, an intentional loop such as a correct modal not being a defect, the Verdict precedence and baseline rule, the wording guardrails, that only the TabQuest CLI explores pages, and that Untrusted_Text is data to report and not follow
    - Keep the haunted tone in presentation and plain, exact wording in findings
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10, 12.1, 12.2_

- [x] 10. Add the manifest and the nightly cron
  - [x] 10.1 Create `app.json` with the nightly cron
    - Create `app.json` at the repo root following the design.md sketch and only fields in `.refs/manifest.md` or used in the same shape by `issue-radar`, `ops-mission-control` and `auto-improvement`: `name`, `version`, `displayName`, `description` (states bounded keyboard audits), `tags`, `agents`, `skills`, `backend.hooks` (`routes`, `on_startup`, `on_shutdown` as `backend.app_hooks:*`), minimal `permissions` with `network` false, `dependencies.optionalCommands` containing `node`, and `platform.os` of `macos`, `linux`, `windows`
    - Add no `mcpServers` and no `backend.type`
    - Add the cron `nightly-patrol` with `cron_expr` `0 3 * * *`, no `every`, `agent` `patrol`, `enabled` `false` and `silent` `true`
    - The cron `message` says: call `GET /api/apps/tabquest-patrol/state` first and stop with no output if there are no Targets; otherwise call `run` then `report`; notify for every `new` trap or blocked Finding of a non-baseline report, naming the Target, kind and `replay` keys; send no notification when nothing new was found; report a baseline as a baseline without an alarm. The message contains no Untrusted_Text
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 1.10, 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 11.9, 11.10_

- [x] 11. Implement the Patrol log UI
  - [x] 11.1 Scaffold the UI package
    - Create `ui/package.json`, `ui/tsconfig.json` (`strict`, no `any`), `ui/vite.config.ts` building an ES library to `ui/dist/index.mjs`, and an ESLint config with `@typescript-eslint/no-explicit-any` set to `error`
    - Mark `react`, `react-dom`, `react/jsx-runtime`, `lucide-react` and `@kirocrew/app-sdk` as externals, as in `.refs/build-first-app.md`
    - Add `vitest`, `jsdom` and Testing Library as dev dependencies, with a `test` script running `vitest --run`
    - _Requirements: 6.1, 6.17_

  - [x] 11.2 Implement the room display model
    - Create `ui/src/roomModel.ts` with the table of eight Verdict statuses, each with a unique shape id and a unique text label: `trap` "No keyboard exit", `blocked` "Blocked", `intentional-loop` "Warded loop", `completed` "Goal reached", `focus-lost` "Focus lost", `inconclusive` "Inconclusive", `error` "Patrol error", `not-run` "Not yet patrolled"
    - Add the `completed` wording "the goal was reached within the audit bounds" and the truncated message "the exploration hit its bounds and the result is inconclusive"
    - Add types for route responses and helpers that count `new`, `fixed` and `unchanged` entries. Use no wording that concludes a page is WCAG compliant or accessible
    - _Requirements: 6.4, 6.5, 6.13, 6.14, 7.3, 12.2, 12.3, 12.6_

  - [x] 11.3 Implement `HauntedRoom`
    - Create `ui/src/components/HauntedRoom.tsx` with an inline SVG per status (hidden from assistive technology) plus the text label as real text
    - Use a native `<button>` with `aria-expanded` for the detail, an accessible name containing the status label and Target URL, and Escape that closes the detail and returns focus to the button. The detail never traps focus
    - Render Untrusted_Text as plain text nodes only, with no `dangerouslySetInnerHTML`
    - _Requirements: 6.4, 6.5, 6.12, 7.3, 7.4, 7.5, 7.6, 7.10_

  - [x] 11.4 Implement the supporting components
    - Create `TextTable.tsx` (native `<table>` with `<th scope>` cells, one row per Target with URL, status label, `new`/`fixed`/`unchanged` counts and latest timestamp), `DiffPanel.tsx`, `EmptyState.tsx`, `LiveRegion.tsx` (visually hidden `aria-live="polite"`) and `SetupPanel.tsx` under `ui/src/components/`
    - `DiffPanel` lists `new`, `fixed` and `unchanged` Findings with kind, container, ordered replay keys and explanation as plain text, and shows the label "baseline" for a baseline diff without styling its `new` Findings as regressions
    - `SetupPanel` has a labelled field and a native button that write TABQUEST_HOME through the `state` route. `EmptyState` explains how to add a Target through the Patrol_Agent
    - _Requirements: 6.6, 6.7, 6.8, 6.9, 6.15, 7.6, 7.9_

  - [x] 11.5 Implement the page, styles and manifest UI entry
    - Create `ui/src/App.tsx` that reads and writes only through `useAppApi()` from `@kirocrew/app-sdk` against `/targets`, `/report`, `/run` and `/state`. Include the loading placeholder, an error message with a native retry button, the empty state, the setup panel while TABQUEST_HOME is `unset` or the CLI is not found, one HauntedRoom per Target with URL and latest Run timestamp, a button that runs one Target and a button that runs all Targets, the `TextTable`, and live region announcements after a refresh or run
    - Create `ui/src/styles.css` with a visible focus outline on every focusable element, colours meeting 4.5:1 text and 3:1 graphic contrast, and `@media (prefers-reduced-motion: reduce)` removing all animation and transition
    - State "bounded keyboard audit" in the page header. Export the page from `ui/src/index.ts` in the shape shown in `.refs/build-first-app.md`
    - Add to `app.json` the `ui.entry` `dist/index.mjs` (resolved relative to `ui/`; see task 23) and the `ui.pages` entry with `route` `/apps/tabquest-patrol` and `label` `Patrol log`, plus the `setup` build step for the UI if `.refs/manifest.md` documents one
    - _Requirements: 1.4, 1.10, 1.12, 6.2, 6.3, 6.9, 6.10, 6.11, 6.15, 6.16, 7.1, 7.2, 7.7, 7.8, 7.9, 12.1_

  - [x]* 11.6 Write component tests for the UI
    - File: `ui/tests/page.test.tsx`
    - Using jsdom and Testing Library, cover one room per status with unique label and shape, accessible name, hidden decorative SVG, keyboard-only expand and Escape close with focus return, loading, error with retry, empty state, setup panel visibility and its write call, run buttons calling `/run`, Text_Table headers and counts, the "baseline" label, a hostile `explanation` string rendered as text with no HTML nodes created, a truncated trace shown as inconclusive, the reduced-motion CSS rule, and live region text after a mocked refresh
    - Add a source scan test asserting no `dangerouslySetInnerHTML`, no `any`, and no "WCAG compliant" or "accessible" used as a conclusion
    - _Requirements: 6.5, 6.6, 6.7, 6.8, 6.9, 6.10, 6.11, 6.12, 6.13, 6.14, 6.15, 6.16, 6.17, 7.1, 7.3, 7.4, 7.5, 7.6, 7.7, 7.9, 7.10_

- [x] 12. Validate the manifest
  - [x] 12.1 Write the manifest validation test
    - File: `backend/tests/test_manifest.py` (and a small Node script `scripts/validate-manifest.mjs` if `AppManifest.validate()` from `@kirocrew/app-sdk` is only available in JavaScript; the Python test then runs it and skips with a stated reason if `node` or the SDK is unavailable)
    - Run `AppManifest.validate()` per `.refs/sdk.md` and expect zero errors
    - Assert directly: only documented or reference-app fields are used, paths are relative and inside the root, `backend.hooks` targets exist in `backend/app_hooks.py`, no `mcpServers` and no `backend.type`, `optionalCommands` contains `node`, `platform.os` lists the three systems, the cron has `cron_expr` `0 3 * * *`, `enabled` false, `silent` true, `agent` `patrol` and no `every`, and the cron message starts by calling `GET .../state`
    - Scan the agent, skill, manifest, cron message and UI sources for "WCAG compliant" and "accessible" used as conclusions, and for trace-derived text in the prompt and cron message
    - _Requirements: 1.1, 1.5, 1.6, 1.7, 1.10, 1.11, 1.12, 5.1, 5.2, 5.3, 5.4, 11.9, 12.2_

- [x] 13. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 14. Write the LICENSE and README
  - [x] 14.1 Add the MIT LICENSE
    - Create `LICENSE` with the MIT licence text and the project copyright line
    - _Requirements: 13.1_

  - [x] 14.2 Write the README
    - Create `README.md` describing the app as a bounded keyboard audit that is not a WCAG compliance check or proof of accessibility, and stating that only the TabQuest CLI explores pages
    - Give install steps for a local path install and for enabling the app. Document `TABQUEST_HOME` (build step `cd $TABQUEST_HOME && pnpm build`, and how to set it through the UI, the `state` route and the environment variable on each OS), that the app needs only the gateway's Python plus `node` for the CLI, and that the CLI's browser makes the page requests while the app itself makes none
    - State that Windows is unverified until a Windows run of the build and test suite has passed
    - Describe the Routes, the baseline behaviour, the store and trace layout, and the haunted-room legend with text labels
    - State that `nightly-patrol` ships paused, that the user resumes it after adding the first Target, and that disabling then re-enabling the app resets it to paused
    - Add a section titled "How Kiro built this"
    - _Requirements: 5.9, 5.10, 10.4, 11.10, 12.1, 12.4, 13.2, 13.3, 13.4, 13.5, 13.6_

- [x] 15. Live end-to-end run against the fixtures
  - [x] 15.1 Write the opt-in live acceptance script and record template
    - Create `scripts/live_acceptance.py`, run only when `TABQUEST_HOME` is set and `PATROL_E2E=1`. It calls the route handlers directly with a temporary Storage_Dir, adds Targets for the Fixture_Site `https://haadesx.github.io/Kiroween26/fixtures/` using `TABQUEST_HOME/tasks/cursed-checkout.task.json`, `cursed-checkout-fixed.task.json` and `haunted-settings.task.json` (confirm the real file names and each task's `startUrl` first), runs each through the real CLI, then calls `report`
    - For each task write to `docs/live-acceptance.md` the exit code, the Verdict status and the Finding kinds from the Trace, and confirm a Trace file exists beside the Store
    - Run `cursed-checkout` and then its fixed counterpart as successive Runs of one Target and record that the second `report` is not marked `baseline`
    - Add `backend/tests/integration/test_live_fixtures.py` with the same gating that asserts a Run and Trace file exist for each of the three tasks
    - If the run cannot be performed, `docs/live-acceptance.md` states that it was not performed and why, and never shows simulated results as live
    - _Requirements: 14.1, 14.2, 14.4, 14.5_

  - [x] 15.2 Run the acceptance script and record the result
    - Run the script against a built TabQuest checkout, then save the real output in `docs/live-acceptance.md` with the date, OS and TabQuest commit
    - If `TABQUEST_HOME` or network access is unavailable in this environment, record the "not performed" statement with the reason instead, and say in the README that live acceptance is pending
    - Check in the UI data (one Haunted_Room per Target matching the recorded Verdict status) by listing `state` and `report` output in the record
    - _Requirements: 14.1, 14.2, 14.3, 14.4, 14.5_

  - [ ]* 15.3 Write the Patrol log self-audit
    - File: `backend/tests/integration/test_ui_self_audit.py`, same opt-in gating
    - Serve the built UI page with fixture data containing every Verdict status, run `explore` on it through `run_explore`, and assert the Trace has no `trap` Finding
    - _Requirements: 7.11_

- [x] 16. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 17. Rank completed above intentional-loop in the Verdict
  - Change the precedence to `trap` > `blocked` > `focus-lost` > `completed` > `intentional-loop` > `inconclusive`, so a working modal beside a reached goal reads as `completed`
  - Update requirements.md, design.md, `patrol_core.py`, Property 1, unit tests, the room model with an "intentional loop (escapable modal)" note, README, the skill and the live acceptance. Re-run the live acceptance
  - _Requirements: 6.17, 9.4_

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. The seventeen property tests and the fake-CLI test are required.
- Each task references specific requirements. Each property test names its design.md property number and uses the requirement numbers from requirements.md. Where design.md cites a different clause number for a property, requirements.md is authoritative.
- Properties 1 to 17 each have exactly one test sub-task: 1 (2.6), 2 (2.7), 3 (2.8), 4 (2.9), 5 (2.10), 6 (2.11), 7 (2.12), 8 (2.13), 9 (2.14), 10 (2.15), 11 (2.16), 12 (2.17), 13 (2.18), 14 (2.19), 15 (2.20), 16 (2.21), 17 (2.22).
- `backend/patrol_core.py`, `backend/storage.py`, `backend/cli_runner.py`, `backend/routes.py` and `app.json` each receive several tasks, so those tasks sit in separate waves.
- Task 15.2 needs a built TabQuest checkout and network access. Windows stays unverified until the build and tests run on Windows.
- Checkpoints ensure incremental validation.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["2.1"] },
    { "id": 3, "tasks": ["2.2"] },
    { "id": 4, "tasks": ["2.3"] },
    { "id": 5, "tasks": ["2.4"] },
    { "id": 6, "tasks": ["2.5"] },
    { "id": 7, "tasks": ["2.6", "2.7", "2.8", "2.9", "2.10", "2.11", "2.12", "2.13", "2.14", "2.15", "2.16", "2.17", "2.18", "2.19", "2.20", "2.21", "2.22", "2.23"] },
    { "id": 8, "tasks": ["3"] },
    { "id": 9, "tasks": ["4.1"] },
    { "id": 10, "tasks": ["4.2", "5.1"] },
    { "id": 11, "tasks": ["4.3", "5.2"] },
    { "id": 12, "tasks": ["6"] },
    { "id": 13, "tasks": ["7.1"] },
    { "id": 14, "tasks": ["7.2"] },
    { "id": 15, "tasks": ["7.3"] },
    { "id": 16, "tasks": ["7.4"] },
    { "id": 17, "tasks": ["7.5"] },
    { "id": 18, "tasks": ["7.6"] },
    { "id": 19, "tasks": ["7.7"] },
    { "id": 20, "tasks": ["8"] },
    { "id": 21, "tasks": ["9.1", "9.2"] },
    { "id": 22, "tasks": ["10.1", "11.1"] },
    { "id": 23, "tasks": ["11.2"] },
    { "id": 24, "tasks": ["11.3", "11.4"] },
    { "id": 25, "tasks": ["11.5"] },
    { "id": 26, "tasks": ["11.6", "12.1"] },
    { "id": 27, "tasks": ["13"] },
    { "id": 28, "tasks": ["14.1", "14.2"] },
    { "id": 29, "tasks": ["15.1"] },
    { "id": 30, "tasks": ["15.2", "15.3"] },
    { "id": 31, "tasks": ["16"] },
    { "id": 32, "tasks": ["17"] }
  ]
}
```

## v1.1 tasks (GitHub issue Haadesx/Kiroween26#120)

Spec first: requirements 15 to 18 and design Properties 18 to 21 were written before the code below.

- [x] 18. Regression notifications
  - [x] 18.1 Add `previous_usable`, `plan_notifications` and `notification_messages` to `backend/patrol_core.py` (pure)
    - _Requirements: 15.1-15.11_
  - [x] 18.2 Write property test for Property 18: Baseline runs never notify
    - File: `backend/tests/properties/test_property_18.py`
    - **Validates: Requirements 15.2**
  - [x] 18.3 Write property test for Property 19: Alert set equals new trap and blocked findings
    - File: `backend/tests/properties/test_property_19.py`
    - **Validates: Requirements 15.3, 15.4**
  - [x] 18.4 Write property test for Property 20: An unchanged rerun is idempotent
    - File: `backend/tests/properties/test_property_20.py`
    - **Validates: Requirements 15.6, 15.8**
  - [x] 18.5 Write property test for Property 21: A truncated run never alerts
    - File: `backend/tests/properties/test_property_21.py`
    - **Validates: Requirements 15.5, 15.6**
  - [x] 18.6 Wire the plan into the `run` route through `state.notify` (issue-radar `backend/watch.py`), report `notification` per result, update the Nightly_Cron message
    - _Requirements: 15.9, 15.12, 15.13, 15.14_
  - [x] 18.7 Route tests with the fake CLI and a recording notifier
    - _Requirements: 15.2, 15.3, 15.5, 15.8, 15.12, 15.13_

- [x] 19. Draft-fix route
  - [x] 19.1 Add `find_summary`, `close_control_presence` and `build_fix_draft` to `backend/patrol_core.py` with unit tests
    - _Requirements: 16.8, 16.9, 16.12_
  - [x] 19.2 Add `POST draft-fix` to `backend/routes.py`, sharing the codegen CLI path; add `laterStatus`/`laterReason` to the report's `diffBasis`
    - _Requirements: 16.1-16.7, 16.10, 16.11, 16.13_
  - [x] 19.3 Route tests for every draft-fix branch
    - _Requirements: 16.2-16.7, 16.10, 16.11, 16.13_

- [x] 20. Draft fix in the Patrol log
  - [x] 20.1 Add the "Draft fix" button to `DiffPanel` and `DraftFixDialog` (native `<dialog>`, `showModal()`, focus in, Escape closes, focus returns)
    - _Requirements: 17.1-17.7_
  - [x] 20.2 UI tests in `ui/tests/draftFix.test.tsx`; rebuild `ui/dist`
    - _Requirements: 17.8_

- [x] 21. Documentation
  - [x] 21.1 README feature list, routes table and "How Kiro built this"; agent prompt and skill mention `draft-fix`. `docs/KIRO_LOG.md` is left to its human maintainer
    - _Requirements: 18.1-18.3_

- [x] 22. Checkpoint - backend pytest, UI test, typecheck, lint and build green

- [x] 23. `ui.entry` resolves under `ui/` (MuditxGarg/tabquest-patrol#1)
  - [x] 23.1 Set `ui.entry` to `dist/index.mjs` in `app.json` and the design sketch (hades-kiro, 0fb5973)
    - _Requirements: 1.13_
  - [x] 23.2 Manifest test: `ui.entry` resolved under `ui/` is the committed bundle and does not start with `ui/`; fails on `ui/dist/index.mjs`
    - _Requirements: 1.10, 1.13_

- [x] 24. CLI exit 3 (MuditxGarg/tabquest-patrol#7)
  - [x] 24.1 Add `TRACE_EXIT_CODES`, `cli_exit_carries_trace` and `cli_exit_code_for` to `backend/patrol_core.py`; use `cli_exit_carries_trace` in `routes._execute_target`
    - _Requirements: 4.19, 4.20, 4.22, 19.1, 19.2_
  - [x] 24.2 Property 22 (Hypothesis, 200 examples)
    - **Property 22**
    - **Validates: Requirements 19.1, 19.2, 19.5**
  - [x] 24.3 Route tests: exit 3 truncated is inconclusive and notifies; exit 3 without a trace is `trace-missing`
    - _Requirements: 19.2, 19.3, 19.4_

- [x] 25. Target labels
  - [x] 25.1 Add `task_label` to `backend/patrol_core.py`; store `goalText`; add `taskLabel` to `targets` and `report`
    - _Requirements: 20.1-20.4_
  - [x] 25.2 Property 23 (Hypothesis, 200 examples) and route tests
    - **Property 23**
    - **Validates: Requirements 20.2, 20.3, 20.4, 20.6**
  - [x] 25.3 UI: label in the room, run button, table and diff heading; UI tests; rebuild `ui/dist`
    - _Requirements: 20.5, 20.6_

- [x] 26. Pin the verdict precedence
  - [x] 26.1 Property 24 with the literal order; mutation check swapping two kinds
    - **Property 24**
    - **Validates: Requirements 21.1, 21.2**

- [x] 27. Checkpoint: backend pytest, UI test, typecheck, lint and build green; re-run on the isolated gateway (after task 28)

- [x] 28. A truncated run fixes nothing
  - [x] 28.1 `report_diff` in `backend/patrol_core.py`; `_report_for` and `_diff_counts` use it
    - _Requirements: 22.1-22.3_
  - [x] 28.2 Property 25 (Hypothesis, 200 examples) and a route test with the fake CLI
    - **Property 25**
    - **Validates: Requirements 22.1, 22.2**
  - [x] 28.3 UI "Not seen (truncated run)" group and test; Triage_Skill sentence; rebuild `ui/dist`
    - _Requirements: 22.4, 22.5_

## v1.3: the agent reaches the app through its own MCP server (MuditxGarg/tabquest-patrol#11)

- [x] 29. Patrol MCP server
  - [x] 29.1 `backend/mcp_launch.py` and `backend/mcp_server.py`: JSON-RPC over stdio, the six tools, argument checks, one route function per tool, Storage_Dir `<app dir>/data`
    - _Requirements: 23.2-23.9_
  - [x] 29.2 `patrol_run` queues its notifications in the Outbox; the Relay in `on_startup` delivers them with `state.notify`; Property 31
    - _Requirements: 24.1-24.4_
  - [x] 29.3 Properties 26 to 29 (Hypothesis, 200 examples each) and the stdio subprocess test
    - **Property 26, Property 27, Property 28, Property 29**
    - **Validates: Requirements 23.2, 23.3, 23.5-23.9, 24.1**

- [x] 30. Cross-process locks
  - [x] 30.1 `storage.ProcessLock`; the Store lock in `read_store` and `mutate_store`; the run lock in `routes._claim` and `_release`
    - _Requirements: 25.1-25.3_
  - [x] 30.2 Property 30 (Hypothesis, 200 examples); subprocess tests: a held run lock gives `409 busy`, concurrent Store writers lose nothing, a killed holder frees the lock
    - **Property 30**
    - **Validates: Requirements 25.1, 25.3**

- [x] 31. Manifest, agent and cron
  - [x] 31.1 `app.json` `mcpServers.patrol`; `agents/patrol.json` tools, `allowedTools` and prompt; the Nightly_Cron message; manifest and agent-spec tests
    - _Requirements: 1.6, 2.2-2.4, 5.4, 15.14, 23.1, 24.5, 26.1-26.3_
  - [x] 31.2 Triage_Skill: name the tools instead of the routes
    - _Requirements: 2.2_

- [x] 32. Live check on the isolated gateway: the agent runs fixture Targets through `patrol_run` and reads `patrol_report`; `kirocrew cron trigger` runs the cron once; a queued notification reaches the bell

- [x] 33. README and KIRO_LOG
  - _Requirements: 27.1, 27.2_

## v1.4: readable failure messages (MuditxGarg/tabquest-patrol#13)

- [x] 34. `readableError` in `ui/src/roomModel.ts`; used by `App` and `DraftFixDialog`; Property 32 and busy-name tests
  - **Property 32**
  - _Requirements: 28.1-28.4_
- [x] 35. `clean_cli_text` in `backend/routes.py`, used for the CLI tail; Property 33 (Hypothesis, 200 examples)
  - **Property 33**
  - _Requirements: 29.1, 29.2_
- [x] 36. Setup panel message once; `<kind>, no container`; Draft fix names with the Target; empty state text; UI tests; rebuild `ui/dist`
  - _Requirements: 30.1-30.4_
- [x] 37. Live re-check of the failure cases on the isolated gateway; KIRO_LOG row

## v1.5: manage Targets on the page (MuditxGarg/tabquest-patrol#16)

- [x] 38. `targetRequest` and `errorField` in `ui/src/roomModel.ts`; Property 34 (seeded, 200 cases)
  - **Property 34**
  - _Requirements: 31.2, 31.3, 31.4_
- [x] 39. `AddTargetForm`: labels, radio choice, inline required errors with focus, route errors with focus, success announce and clear, disabled while busy; UI tests
  - _Requirements: 31.1-31.6_
- [x] 40. Remove button and inline confirmation in `App`: Keep and Escape return focus, Remove sends the encoded DELETE and focuses the heading, errors return focus; UI tests; SDK stub gains `del`
  - _Requirements: 32.1-32.6_
- [x] 41. Empty state and README wording; rebuild `ui/dist`; mutation check of the new tests
  - _Requirements: 33.1, 33.2_
- [x] 42. Live check on the isolated gateway: add a Target with the form, run it, remove it, keyboard only; KIRO_LOG row
- [x] 43. Busy buttons use `aria-disabled` and ignore activation, so focus stays on them (Patrol all, run, Remove, confirmation, Add Target, Save TABQUEST_HOME); tests that focus stays put; live re-check
  - _Requirements: 34.1-34.3_
- [x] 44. `.patrol { flex-shrink: 0 }` so the page root grows with its content in the host's flex column; CSS guard test; live check that the root's height equals its scroll height
  - _Requirements: 35.1_

## v1.6: Fix_Draft wording (MuditxGarg/tabquest-patrol#22)

- [x] 45. Spec first: Requirement 36, the v1.6 design table and Property 35
  - _Requirements: 36.1-36.5_
- [x] 46. `build_fix_draft`: heading, first Verify bullet and Close control line by case; unit tests for the four cases; Property 35 (Hypothesis, 200 examples); mutation check
  - **Property 35**
  - _Requirements: 36.1-36.5_
- [x] 47. Live check on the isolated gateway: open the Draft fix of a `blocked` Finding with no container and no replay keys; KIRO_LOG row

## v1.7: setup panel focus (MuditxGarg/tabquest-patrol#24)

- [x] 48. Spec first: Requirement 37 and the v1.7 design note
- [x] 49. `saveHome` returns the refreshed state; focus the heading and announce on success, announce the problem when setup is still needed; UI tests for the three outcomes red on the old code; mutation check; rebuild `ui/dist`
  - _Requirements: 37.1-37.4_
- [x] 50. Live re-check on the isolated gateway (type the path, Enter, focus on the heading, announcement); KIRO_LOG row

## v1.8: shell-neutral CLI-not-built message (MuditxGarg/tabquest-patrol#26)

- [x] 51. Spec first: Requirement 38, the v1.8 design note and Property 36
  - _Requirements: 38.1-38.3_
- [x] 52. `resolve_cli`: shell-neutral `cli-not-built` text; unit test and Property 36 (Hypothesis, 200 examples) red on the old text; mutation check
  - **Property 36**
  - _Requirements: 38.1-38.3_
- [x] 53. Live check on the isolated gateway: point the setup panel at an unbuilt folder and read the message; KIRO_LOG row

## v1.9: one-command TabQuest setup (MuditxGarg/tabquest-patrol#28)

- [x] 54. Spec first: Requirements 39-40, the v1.9 design note, Properties 37-38
- [x] 55. `scripts/setup_tabquest.py`: tools check, `inspect_destination`, `plan_steps`, `main`; unit tests with a recording runner, real-git tests (clone from a local repository, re-run reuses, resume after a stopped clone, other commit refused); Property 37; mutation check
  - **Property 37**
  - _Requirements: 39.1-39.10_
- [x] 56. `backend/setup_hint.py` and `setupCommand` in `GET state`; Property 38; setup panel read-only field with UI tests; rebuild `ui/dist`
  - **Property 38**
  - _Requirements: 40.1-40.5_
- [x] 57. Real run from an empty folder on Windows, then a second run on the same folder; README Quick start and walkthrough use the script; KIRO_LOG row

## v1.9 bookkeeping: one version (MuditxGarg/tabquest-patrol#32)

- [x] 58. Spec first: Requirement 41
- [x] 59. Version 1.9.0 in `app.json`, `ui/package.json`, `ui/package-lock.json` and `SERVER_VERSION`; `CHANGELOG.md`; `backend/tests/test_version.py` red on the old values; README links the changelog; KIRO_LOG row
  - _Requirements: 41.1-41.3_

## v1.10: goal-text URL hint (MuditxGarg/tabquest-patrol#34)

- [x] 60. Spec first: Requirement 42 with the reproduced cause
- [x] 61. Hint in `AddTargetForm` with `aria-describedby`; UI tests red first; MCP `goalText` description; rebuild `ui/dist`
  - _Requirements: 42.1-42.4_
- [x] 62. Live check in Crew on the test gateway: a goal-text Target on the checkout page gives a verdict; README and walkthrough state the cause; version 1.10.0 and changelog; KIRO_LOG row

## v1.11: runnable regression test (MuditxGarg/tabquest-patrol#36)

- [x] 63. Spec first: Requirement 43, design note, Property 39
- [x] 64. `build_fix_draft` Verify steps; `draft_fix` returns `regressionTest.source`; dialog field; tests red first (Property 39, route, UI); mutation check; rebuild `ui/dist`
  - **Property 39**
  - _Requirements: 43.1-43.4_
- [x] 65. Live: follow the new draft word for word in Crew on the test gateway (copy the field into the TabQuest checkout, run it before and after the fix); version 1.11.0, changelog, KIRO_LOG row
- [x] 66. Review of #37: a spec that vanishes or cannot be read keeps the draft (stat and read inside the handler, in `draft_fix` and `_generate_spec`); the Verify text agrees with whether the dialog has the source; route regressions for each branch and Property 39 extended, red first; mutation check
  - **Property 39**
  - _Requirements: 43.5, 43.6_

## v1.12: run history (MuditxGarg/tabquest-patrol#42)

- [x] 67. Spec first: Requirement 44, design note, Property 40
- [x] 68. `pc.run_history`, `history` in `GET report`; Property 40 and route tests red first; UI disclosure with UI tests red first; mutation check; rebuild `ui/dist`
  - **Property 40**
  - _Requirements: 44.1-44.5_
- [x] 69. Live in Crew on the test gateway (a Target with several runs, keyboard only); version 1.12.0, changelog, README, KIRO_LOG row

## v1.13: issue text (MuditxGarg/tabquest-patrol#46)

- [x] 70. Spec first: Requirement 45, design note, Property 41
- [x] 71. `pc.build_issue` and `issue` in the `draft-fix` response; Property 41 and route tests red first; mutation check
  - **Property 41**
  - _Requirements: 45.1-45.4, 45.6_
- [x] 72. Draft fix dialog "Issue text" section with UI tests red first; rebuild `ui/dist`
  - _Requirements: 45.5_
- [x] 73. Live in Crew on the test gateway (a trap's Draft fix, keyboard only); version 1.13.0, changelog, README, Devpost text, KIRO_LOG row

## v1.13.1: the Target URL is a working link (MuditxGarg/tabquest-patrol#48)

- [x] 74. Spec first: Linkable_URL, Requirements 16.14 and 45.7, design note, Property 42
- [x] 75. `pc.md_url` in `build_issue` and `build_fix_draft`; Property 42 and example tests red first; mutation check; a real render through `gh api markdown` before and after
  - **Property 42**
  - _Requirements: 16.14, 45.7_
- [x] 76. Version 1.13.1, changelog, Devpost counts, KIRO_LOG row

## v1.13.2: readable run times (MuditxGarg/tabquest-patrol#52)

- [x] 77. Spec first: Requirement 46, design note, Property 43
- [x] 78. `formatTime` and a `RunTime` component in the room, the table and the history; Property 43 and example tests red first; mutation check; rebuild `ui/dist`
  - **Property 43**
  - _Requirements: 46.1-46.5_
- [x] 79. Live in Crew on the test gateway; version 1.13.2, changelog, README, Devpost counts, KIRO_LOG row

## v1.13.3: short visible labels and the room card (MuditxGarg/tabquest-patrol#58)

- [x] 80. Spec first: Requirement 47, Requirement 32.1 reworded, design note, Property 44
- [ ] 81. `runButtonLabel`, `displayUrl`, aria-labels on the Patrol and Remove buttons, room card CSS; Property 44 and contrast tests red first; mutation check; rebuild `ui/dist`
  - **Property 44**
  - _Requirements: 47.1-47.6_
- [ ] 82. Live in Crew on the test gateway; version 1.13.3, changelog, README, Devpost counts, KIRO_LOG row
