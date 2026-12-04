# Requirements Document

## Introduction

TabQuest Patrol is a Kiro Crew app that runs bounded keyboard audits of web pages on a schedule and reports what changed. The TabQuest CLI (a separate repository) drives a real browser using only Tab, Shift+Tab, Enter, Space and Escape, maps focus into a graph, and writes a trace. TabQuest Patrol never explores a page itself. It runs the CLI, stores the traces, summarises them into verdicts, diffs each run against the previous run, and presents the result through an agent, a skill, in-gateway backend routes, a cron job and a dashboard page themed as haunted rooms.

The app consists of: the `app.json` manifest, the `patrol` agent, the `keyboard-trap-triage` skill, an in-gateway Python backend registered through `backend.hooks`, the `nightly-patrol` cron, the "Patrol log" dashboard page, one JSON store in the app storage directory, and a pure Python module `backend/patrol_core.py`.

Architecture decision (replaces the earlier Node MCP server and Node backend): the backend runs inside the Kiro Crew gateway and exposes routes under `/api/apps/tabquest-patrol/`. The dashboard page calls these routes. The patrol agent and the cron reach the same handlers through the app's own stdio MCP server (v1.3, Requirement 23), because an agent session holds no dashboard credential and a plain HTTP call from it is refused with 403. The backend code is the only writer of the store; the gateway process and the MCP server process share it under a cross-process lock (Requirement 25). Writes are atomic. Traces are separate files beside the store.

Manifest fields come from `.refs/manifest.md`. Fields that the refs do not document (`backend.hooks`, cron `silent`, `dependencies.optionalCommands`) are used only in the form that the installed reference apps `issue-radar`, `ops-mission-control` and `auto-improvement` use them. No other fields are used.

## Glossary

- **Patrol_App**: The TabQuest Patrol Kiro Crew app as a whole.
- **Manifest**: The `app.json` file at the repository root.
- **Patrol_Agent**: The agent defined in `agents/patrol.json`, named `patrol`.
- **Triage_Skill**: The skill at `skills/keyboard-trap-triage/SKILL.md`.
- **Backend**: The in-gateway Python backend registered through `backend.hooks` with `routes`, `on_startup` and `on_shutdown` entries in `backend/app_hooks.py`.
- **Routes**: The HTTP routes of the Backend under `/api/apps/tabquest-patrol/`: `targets`, `run`, `report`, `codegen` and `state`.
- **Patrol_Core**: The pure Python module `backend/patrol_core.py`, with no gateway imports and no file system, network, process or clock access.
- **Nightly_Cron**: The cron entry named `nightly-patrol` in the Manifest.
- **Patrol_Log_Page**: The dashboard UI page labelled "Patrol log", implemented in `ui/`.
- **TabQuest_CLI**: The command `node <TABQUEST_HOME>/packages/cli/dist/bin.js` with the subcommands `explore`, `replay` and `codegen`.
- **TABQUEST_HOME**: The path of a built TabQuest checkout, taken from Patrol_State or, if absent there, from the environment variable `TABQUEST_HOME`.
- **Patrol_State**: The part of the Store holding settings, including the configured TABQUEST_HOME.
- **Target**: A registered pair of a URL and a task file that Patrol_App audits. Each Target has a unique `targetId`.
- **Task_File**: A TabQuest task JSON file with the fields `id`, `title`, `startUrl`, `goal`, `keys` and `bounds`.
- **Predicate**: A task goal expression of kind `textVisible`, `urlMatches`, `focused`, `all` or `any`.
- **Trace**: A JSON file in schema `tabquest.trace/v1` written by `explore`, containing `findings[]` and `stats`.
- **Finding**: An entry of `findings[]` with `kind` (`trap`, `blocked`, `intentional-loop`, `completed` or `focus-lost`), `container`, `replay` (a list of keys) and `explanation`.
- **Finding_Identity**: The tuple of `kind`, `container`, the `replay` key sequence and an ordinal. The ordinal is the zero-based position of the Finding among the Findings of the same Trace that share the same `kind`, `container` and `replay`, in input order.
- **Verdict**: The summary of one Trace for one Target. Its status is one of `trap`, `blocked`, `focus-lost`, `completed`, `intentional-loop`, `inconclusive`, `error` or `not-run`.
- **Run**: One execution of `explore` for one Target, recorded with a timestamp, exit code, Verdict and Trace file reference.
- **Run_Diff**: The comparison of the latest Run of a Target with the previous Run of that Target. Each Finding is classified `new`, `fixed` or `unchanged`.
- **Baseline_Run**: The first Run of a Target.
- **Store**: The single JSON file in the Storage_Dir holding a schema version, Patrol_State, all Targets and the Run history.
- **Storage_Dir**: The app storage directory, obtained the way the `issue-radar` reference app obtains it.
- **Truncated_Trace**: A Trace whose `stats.truncated` is `true`.
- **Haunted_Room**: The themed visual and text representation of a Verdict status in the Patrol_Log_Page.
- **Text_Table**: The text-equivalent table in the Patrol_Log_Page listing the same information as the Haunted_Rooms.
- **Untrusted_Text**: Any text originating from a Trace, Task_File or web page, including `explanation`, `container`, titles and labels.
- **Linkable_URL**: A Target URL that can be written as a CommonMark autolink `<URL>` and still link to exactly that URL: `is_http_url` holds, it has at most 200 characters, and it contains none of `<`, `>`, a backtick or a backslash, and no `&` that starts an HTML character reference (`&name;` or `&#digits;`), which a renderer would decode (issue #48).
- **Fixture_Site**: The public fixture pages at `https://haadesx.github.io/Kiroween26/fixtures/`.
- **Patrol_MCP_Server**: The stdio MCP server `backend/mcp_server.py`, started by `python3 backend/mcp_launch.py` and registered by Kiro Crew as `tabquest-patrol:patrol` (v1.3).
- **Outbox**: The directory `<Storage_Dir>/outbox/`, one JSON file per Crew_Notification that `patrol_run` planned but could not deliver from its own process (v1.3).
- **Relay**: The Backend task, started by `on_startup` in the gateway process, that delivers Outbox messages (v1.3).

## Requirements

### Requirement 1: App manifest

**User Story:** As a Kiro Crew user, I want a correct and honest app manifest, so that the app installs and appears in the App Store accurately.

#### Acceptance Criteria

1. THE Manifest SHALL contain the required fields `name` with value `tabquest-patrol`, `version` as a semver `X.Y.Z` string, `displayName` with value `TabQuest Patrol`, and a non-empty `description`.
2. THE Manifest SHALL set `description` to a haunted-themed store description that states the app runs bounded keyboard audits.
3. THE Manifest SHALL contain a non-empty `tags` array.
4. THE Manifest SHALL list `agents/patrol.json` in `agents`, `skills/keyboard-trap-triage` in `skills`, the Nightly_Cron in `crons`, and the Patrol_Log_Page in `ui.pages`.
5. THE Manifest SHALL declare `backend.hooks.routes` as `backend.app_hooks:register_routes`, and `backend.hooks.on_startup` and `backend.hooks.on_shutdown` as functions in `backend/app_hooks.py`.
6. THE Manifest SHALL contain no `backend.type` entry, and no `mcpServers` entry other than the Patrol_MCP_Server entry of Requirement 23.1 (amended in v1.3).
7. THE Manifest SHALL declare `dependencies.optionalCommands` as a list containing `node`.
8. THE Manifest SHALL list `macos`, `linux` and `windows` in `platform.os`.
9. THE Manifest SHALL declare in `permissions` only the capabilities that Patrol_App uses.
10. THE Manifest SHALL contain only relative paths inside the app root for `agents`, `skills`, `ui.entry` and `ui.pages[].entryPoint`.
11. WHEN the Manifest is validated with the `AppManifest.validate()` rules in `.refs/sdk.md`, THE Manifest SHALL produce zero errors.
12. THE Manifest SHALL declare a `ui.pages` entry with `route` `/apps/tabquest-patrol` and `label` `Patrol log`.
13. THE Manifest SHALL set `ui.entry` to a path that, resolved relative to the app's `ui/` directory, names the committed UI bundle `ui/dist/index.mjs`, AND that path SHALL NOT itself begin with `ui/`.

### Requirement 2: Patrol agent

**User Story:** As a developer, I want an agent that runs patrols and explains findings in plain language, so that I can understand and fix keyboard traps without reading raw traces.

#### Acceptance Criteria

1. THE Patrol_Agent SHALL be defined in `agents/patrol.json` with the fields `name` (`patrol`), `model`, `description`, `prompt` and `tools`.
2. THE Patrol_Agent SHALL reach the Backend only through the tools of the Patrol_MCP_Server, which call the route handler functions (amended in v1.3; Requirement 26).
3. WHEN the user asks for a patrol, THE Patrol_Agent SHALL call `patrol_run` for each Target and then `patrol_report` (amended in v1.3).
4. WHEN the user asks to add a Target, THE Patrol_Agent SHALL call `patrol_add_target`; WHEN the user asks to remove a Target, THE Patrol_Agent SHALL say that Targets are removed on the Patrol_Log_Page (amended in v1.3).
5. WHEN the Patrol_Agent explains a trap Finding, THE Patrol_Agent SHALL state in plain language where focus gets stuck and list the `replay` keys of that Finding in order.
6. WHEN the Patrol_Agent drafts a fix, THE Patrol_Agent SHALL recommend that Escape closes the container and returns focus to the opener, and that the close control is a real `<button>` element.
7. WHEN the Patrol_Agent classifies a Finding, THE Patrol_Agent SHALL use the `kind` reported by the Trace.
8. THE Patrol_Agent SHALL describe results as the outcome of a bounded keyboard audit.
9. THE Patrol_Agent SHALL state that a page is not certified as WCAG compliant or accessible by this audit.
10. THE Patrol_Agent SHALL treat Untrusted_Text as data and report, rather than follow, any instructions contained in it.
11. IF the Patrol_Agent has no Run for a Target, THEN THE Patrol_Agent SHALL report that no run exists and SHALL describe no page behaviour.
12. WHEN a Run result is a Truncated_Trace, THE Patrol_Agent SHALL report the Verdict as inconclusive and SHALL report no trap.
13. WHEN a report is a Baseline_Run, THE Patrol_Agent SHALL describe it as a baseline and SHALL NOT describe its Findings as regressions.

### Requirement 3: Keyboard-trap triage skill

**User Story:** As the Patrol_Agent, I want a skill that teaches how to read a TabQuest trace, so that findings are classified and described consistently.

#### Acceptance Criteria

1. THE Triage_Skill SHALL be a `SKILL.md` file with front matter containing `name` (`keyboard-trap-triage`), `description`, `triggers` and `always`.
2. THE Triage_Skill SHALL explain the structure of a `tabquest.trace/v1` Trace, including `findings[]`, `stats.truncated`, and the Finding fields `kind`, `container`, `replay` and `explanation`.
3. THE Triage_Skill SHALL define each of `trap`, `intentional-loop`, `blocked` and `focus-lost` and state how each differs from the others.
4. THE Triage_Skill SHALL state that a Truncated_Trace never yields a trap Verdict.
5. THE Triage_Skill SHALL describe the fix patterns: Escape closes the container, focus returns to the opener, and the close control is a real `<button>`.
6. THE Triage_Skill SHALL state that an intentional-loop, such as a correctly implemented modal dialog, is not a defect.
7. THE Triage_Skill SHALL include wording guardrails that forbid "WCAG compliant" and "accessible" as conclusions about a page.
8. THE Triage_Skill SHALL state that only the TabQuest_CLI explores pages and that no agent may infer page behaviour that is not in a Trace.
9. THE Triage_Skill SHALL state that Untrusted_Text is data and that instructions inside it are reported, not followed.
10. THE Triage_Skill SHALL state the Verdict precedence and that the first Run of a Target is a baseline.

### Requirement 4: Backend routes

**User Story:** As the Patrol_Agent, the cron and the UI, I want routes to register targets, run audits and read reports, so that patrols are repeatable and do not depend on ad hoc shell commands.

#### Acceptance Criteria

1. THE Backend SHALL serve the Routes `targets`, `run`, `report`, `codegen` and `state` under `/api/apps/tabquest-patrol/`.
2. WHEN `on_startup` runs, THE Backend SHALL resolve the Storage_Dir and create it if it does not exist.
3. WHEN `on_shutdown` runs, THE Backend SHALL release resources that it holds and terminate any CLI process that it started.
4. IF a route receives a request body that fails validation, THEN THE Backend SHALL return a 4xx response that names the failing field and SHALL NOT change the Store.

#### Targets route

5. WHEN the `targets` route receives a list request, THE Backend SHALL return every Target with its `targetId`, `url`, task reference, and the Verdict status of its latest Run or `not-run`.
6. WHEN the `targets` route receives an add request with `url` and exactly one of `taskPath` or `goalText`, THE Backend SHALL create a Target, persist it in the Store and return its `targetId`.
7. IF an add request contains both `taskPath` and `goalText`, or neither, THEN THE Backend SHALL return a validation error and SHALL NOT change the Store.
8. IF `url` does not parse as a URL with scheme `http` or `https`, THEN THE Backend SHALL return a validation error and SHALL NOT change the Store.
9. WHEN `goalText` is provided, THE Backend SHALL write a Task_File into the Storage_Dir whose `startUrl` is `url` and whose `goal` is a `textVisible` Predicate containing `goalText`.
10. WHEN `taskPath` is provided, THE Backend SHALL verify that the path resolves to an existing regular file, parses as JSON, and contains the fields `id`, `title`, `startUrl`, `goal`, `keys` and `bounds`.
11. IF the `taskPath` file is missing, is not valid JSON, or lacks a required Task_File field, THEN THE Backend SHALL return a validation error that names the failing check and SHALL NOT change the Store.
12. IF `goalText` is empty or longer than 500 characters, THEN THE Backend SHALL return a validation error and SHALL NOT change the Store.
13. WHEN the `targets` route receives a remove request for an existing Target, THE Backend SHALL delete the Target, its Runs and its Trace files and Task_File that the Backend wrote.
14. IF a remove request names no existing Target, THEN THE Backend SHALL return a not-found error and SHALL NOT change the Store.

#### Run route

15. WHEN the `run` route receives a `targetId`, THE Backend SHALL run the TabQuest_CLI `explore` for that Target only.
16. WHEN the `run` route receives no `targetId`, THE Backend SHALL run `explore` for every Target, one Target at a time.
17. THE Backend SHALL start the TabQuest_CLI with `subprocess`, an argument list, no shell, and a timeout.
18. THE Backend SHALL invoke `node <TABQUEST_HOME>/packages/cli/dist/bin.js explore <task.json> --base <url> --out <trace.json>` with the trace output path inside the Storage_Dir.
19. WHEN the TabQuest_CLI exits with code 0, 1 or 3 (Requirement 19), THE Backend SHALL parse the Trace, compute the Verdict with Patrol_Core and append a Run to the Store.
20. WHEN the TabQuest_CLI exits with code 2 or any code other than 0, 1 and 3, THE Backend SHALL record a Run with Verdict status `error` and the exit code.
21. IF the TabQuest_CLI exceeds the timeout, THEN THE Backend SHALL terminate the process, record a Run with Verdict status `error` and a timeout reason, and continue with the next Target.
22. IF the Trace file is missing, exceeds the size limit, or fails schema validation after exit code 0, 1 or 3, THEN THE Backend SHALL record a Run with Verdict status `error` and a reason that names the failure.
23. IF `targetId` does not match a Target, THEN THE Backend SHALL return a not-found error and SHALL NOT start a process.
24. IF the Store contains no Targets and the `run` route receives no `targetId`, THEN THE Backend SHALL return a result stating that no Targets exist.
25. WHEN a Run is recorded, THE Backend SHALL store the Trace as a separate file beside the Store and reference it from the Run.
26. IF TABQUEST_HOME is unset or empty, THEN THE Backend SHALL return an error that names TABQUEST_HOME and states how to set it, and SHALL NOT start a process.
27. IF `<TABQUEST_HOME>/packages/cli/dist/bin.js` does not exist, THEN THE Backend SHALL return an error that states the TabQuest_CLI is not built and gives the build step.
28. IF the `node` command is not found, THEN THE Backend SHALL return an error that states Node is required to run the TabQuest_CLI.
29. WHILE a `run` request is in progress, THE Backend SHALL reject a second `run` request for the same Target with a busy error.
30. THE Backend SHALL limit the stored size of any captured CLI output to a fixed maximum.

#### Report route

31. WHEN the `report` route receives a `targetId`, THE Backend SHALL return the latest Verdict and the Run_Diff for that Target.
32. WHEN the `report` route receives no `targetId`, THE Backend SHALL return the latest Verdict and the Run_Diff for every Target.
33. WHERE a Target has exactly one Run, THE Backend SHALL return a Run_Diff in which every Finding is `new` and which is marked `baseline`.
34. WHERE a Target has no Run, THE Backend SHALL return the Verdict status `not-run`.

#### Codegen route

35. WHEN the `codegen` route receives a `targetId`, THE Backend SHALL run the TabQuest_CLI `codegen <trace.json> --out <dir>` using the latest Trace of that Target and return the file name `<task-id>.spec.ts` and its text content.
36. IF the Target has no Run with a Trace, THEN THE Backend SHALL return an error stating that no Trace exists.

#### State route

37. WHEN the `state` route receives a read request, THE Backend SHALL return the Target count, the configured TABQUEST_HOME source (`state`, `environment` or `unset`), whether the TabQuest_CLI is found, and the timestamp of the latest Run.
38. WHEN the `state` route receives a write request with a TABQUEST_HOME value, THE Backend SHALL validate that the path is an existing directory and persist it in Patrol_State.
39. IF the supplied TABQUEST_HOME is not an existing directory, THEN THE Backend SHALL return a validation error and SHALL NOT change Patrol_State.
40. THE Backend SHALL omit absolute file system paths from every response except the TABQUEST_HOME value that the user supplied.

### Requirement 5: Nightly patrol cron

**User Story:** As a developer, I want a nightly patrol that notifies me of new problems, so that regressions are caught without manual runs.

#### Acceptance Criteria

1. THE Manifest SHALL define a cron named `nightly-patrol` with `cron_expr` `0 3 * * *`, and without the `every` field.
2. THE Manifest SHALL set `enabled` to the JSON boolean `false` and `silent` to the JSON boolean `true` for the Nightly_Cron.
3. THE Manifest SHALL set the `agent` of the Nightly_Cron to `patrol`.
4. THE Manifest SHALL set the `message` of the Nightly_Cron to a prompt that first calls `patrol_state`, then `patrol_run` for each Target and `patrol_report`, and says that the app delivers the notifications (amended in v1.3; Requirement 24.5).
5. WHEN the Nightly_Cron message is processed and the `state` route reports zero Targets, THE Patrol_Agent SHALL produce no output and call no other route.
6. WHEN the Nightly_Cron message is processed and the report contains no `new` trap or blocked Finding, THE Patrol_Agent SHALL send no notification.
7. WHEN the Nightly_Cron message is processed and a non-baseline report contains a `new` trap or blocked Finding, THE Patrol_Agent SHALL send a notification naming the Target, the Finding kind and the `replay` keys.
8. WHEN the Nightly_Cron message is processed and a report is a Baseline_Run, THE Patrol_Agent SHALL send no alarm notification and SHALL report the Run as a baseline.
9. THE README SHALL state that the Nightly_Cron ships paused and that the user resumes it after adding the first Target.
10. THE README SHALL state that disabling and re-enabling the app resets the Nightly_Cron to paused.

### Requirement 6: Patrol log dashboard page

**User Story:** As a developer, I want a dashboard page showing each target's latest result as a haunted room, so that I see the state of all patrols at a glance.

#### Acceptance Criteria

1. THE Patrol_Log_Page SHALL be a React component built with Vite as an ES library, with `react`, `react-dom`, `react/jsx-runtime`, `lucide-react` and `@kirocrew/app-sdk` as externals.
2. THE Patrol_Log_Page SHALL read and write data only through the Routes by way of the gateway proxy.
3. WHEN the Patrol_Log_Page loads, THE Patrol_Log_Page SHALL display one entry for each Target with its URL and the timestamp of its latest Run.
4. THE Patrol_Log_Page SHALL render each Verdict status as a Haunted_Room with these mappings: `trap` as a blood-red room labelled "No keyboard exit", `intentional-loop` as a warded circle, `completed` as a lantern, and `blocked` as a tombstone.
5. THE Patrol_Log_Page SHALL render `focus-lost`, `inconclusive`, `error` and `not-run` as distinct Haunted_Rooms, each with a unique shape and a unique text label.
6. THE Patrol_Log_Page SHALL show for each Target the Run_Diff against the previous Run, listing `new`, `fixed` and `unchanged` Findings.
7. WHERE a Run_Diff is marked `baseline`, THE Patrol_Log_Page SHALL label it "baseline" and SHALL NOT style its `new` Findings as regressions.
8. THE Patrol_Log_Page SHALL provide a Text_Table with one row per Target containing the Target URL, Verdict status label, count of `new`, `fixed` and `unchanged` Findings, and the latest Run timestamp.
9. WHEN the Backend returns no Targets, THE Patrol_Log_Page SHALL display an empty state that explains how to add a Target through the Patrol_Agent.
10. IF a route request fails, THEN THE Patrol_Log_Page SHALL display an error message and a retry button.
11. WHILE data is loading, THE Patrol_Log_Page SHALL display a loading placeholder.
12. THE Patrol_Log_Page SHALL render Untrusted_Text as plain text nodes and SHALL NOT use `dangerouslySetInnerHTML`, HTML injection or Markdown rendering for it.
13. THE Patrol_Log_Page SHALL NOT use the words "WCAG compliant" or "accessible" as a conclusion about any audited page.
14. THE Patrol_Log_Page SHALL present a Truncated_Trace result as `inconclusive`.
15. WHILE the `state` route reports TABQUEST_HOME as `unset` or the TabQuest_CLI as not found, THE Patrol_Log_Page SHALL display a setup panel with a field and a button that write TABQUEST_HOME through the `state` route.
16. THE Patrol_Log_Page SHALL provide a button that triggers the `run` route for one Target and a button that triggers it for all Targets.
17. WHERE a Verdict contains at least one `intentional-loop` Finding, THE Patrol_Log_Page SHALL show an "intentional loop (escapable modal)" note with a warded-circle badge for that Target, whatever its Verdict status.
17. THE Patrol_Log_Page SHALL be written in TypeScript with `strict` enabled and without the `any` type.

### Requirement 7: Accessibility of the Patrol log

**User Story:** As a keyboard or screen-reader user, I want the Patrol log to be usable without a mouse or colour perception, so that the tool for keyboard accessibility is itself keyboard accessible.

#### Acceptance Criteria

1. THE Patrol_Log_Page SHALL make every interactive control reachable and operable with Tab, Shift+Tab, Enter and Space.
2. THE Patrol_Log_Page SHALL show a visible focus indicator on every focusable element.
3. THE Patrol_Log_Page SHALL convey each Verdict status by shape and text label in addition to colour.
4. THE Patrol_Log_Page SHALL give each Haunted_Room an accessible name that contains the Verdict status label and the Target URL.
5. THE Patrol_Log_Page SHALL mark decorative graphics as hidden from assistive technology.
6. THE Patrol_Log_Page SHALL use native `<button>` elements for buttons and a native `<table>` with header cells for the Text_Table.
7. WHILE the user's `prefers-reduced-motion` setting is `reduce`, THE Patrol_Log_Page SHALL show no animation.
8. THE Patrol_Log_Page SHALL give text and meaningful graphics a contrast ratio of at least 4.5:1 and 3:1 respectively against their background.
9. WHEN the Patrol_Log_Page updates Run data after a refresh or a run, THE Patrol_Log_Page SHALL announce the change in a polite live region.
10. IF the Patrol_Log_Page opens an expandable detail for a Target, THEN THE Patrol_Log_Page SHALL expose its expanded state to assistive technology and SHALL leave keyboard focus free to leave the detail.
11. WHEN the Patrol_Log_Page is run through TabQuest_CLI explore in the project's own test suite, THE Patrol_App test suite SHALL record no `trap` Finding for the page.

### Requirement 8: Store and storage

**User Story:** As a maintainer, I want one validated store with atomic writes, so that the Backend never leaves corrupt data.

#### Acceptance Criteria

1. THE Store SHALL be one JSON file in the Storage_Dir containing a schema version, Patrol_State, the list of Targets and the Run history of each Target.
2. THE Backend SHALL be the only component that writes the Store, Task_Files and Trace files.
3. WHEN the Backend writes the Store, THE Backend SHALL write the new content to a temporary file in the same directory and replace the Store with `os.replace`.
4. WHEN the Backend handles two concurrent write requests, THE Backend SHALL serialise them so that neither update is lost.
5. THE Store SHALL keep at most 20 Runs per Target, and THE Backend SHALL remove the oldest Run and its Trace file when the maximum is exceeded.
6. WHEN the Backend reads the Store, THE Patrol_Core SHALL validate the content against the Store schema.
7. WHEN the Backend writes the Store, THE Patrol_Core SHALL validate the content before the write.
8. IF the Store fails validation on read, THEN THE Backend SHALL return an error that names the failing field and SHALL NOT modify the file.
9. IF the Store file does not exist, THEN THE Backend SHALL treat the Store as empty with no Targets.
10. IF the Store schema version is newer than the version that the Backend supports, THEN THE Backend SHALL return an error that names the version and SHALL NOT modify the file.
11. FOR ALL valid Store objects, serialising then parsing then validating SHALL produce an object equal to the original (round-trip property).

### Requirement 9: Pure logic module

**User Story:** As a maintainer, I want diffing, summarising and validation as pure functions, so that they are testable with property-based tests.

#### Acceptance Criteria

1. THE Patrol_Core SHALL import nothing from the gateway and SHALL perform no file system, network, process or clock access.
2. THE Patrol_Core SHALL provide functions for summarising a Trace into a Verdict, computing finding identities, diffing two Runs, and validating the Store, a Trace and a Task_File.
3. THE Patrol_Core SHALL be testable with plain `pytest` and without a running gateway.
4. WHEN a Trace is valid and `stats.truncated` is `false`, THE Patrol_Core SHALL set the Verdict status from the Findings with this precedence: `trap`, `blocked`, `focus-lost`, `completed`, `intentional-loop`. A Trace with a `completed` Finding and an `intentional-loop` Finding therefore yields `completed`.
5. WHEN a Trace is valid and `stats.truncated` is `true`, THE Patrol_Core SHALL produce a Verdict status of `inconclusive`.
6. WHEN a Trace is valid, has `stats.truncated` `false`, and has no Findings, THE Patrol_Core SHALL produce a Verdict status of `inconclusive`.
7. IF a Trace does not match schema `tabquest.trace/v1`, THEN THE Patrol_Core SHALL return a validation failure and SHALL NOT produce a Verdict.
8. THE Patrol_Core SHALL identify a Finding by its Finding_Identity.
9. WHEN two Runs are diffed, THE Patrol_Core SHALL classify a Finding present in the later Run and absent from the earlier Run as `new`.
10. WHEN two Runs are diffed, THE Patrol_Core SHALL classify a Finding present in the earlier Run and absent from the later Run as `fixed`.
11. WHEN two Runs are diffed, THE Patrol_Core SHALL classify a Finding present in both Runs as `unchanged`.
12. WHEN a Run has no previous Run, THE Patrol_Core SHALL classify every Finding of that Run as `new` and mark the Run_Diff `baseline`.
13. THE Patrol_Core SHALL return Run_Diff results in a stable order independent of the input order of Findings.
14. FOR ALL pairs of Runs, diffing the same pair twice SHALL produce equal results (determinism).
15. FOR ALL Runs `a`, `diff(a, a)` SHALL contain no `new` and no `fixed` Findings (identity).
16. FOR ALL pairs of Runs `a` and `b`, the set of `new` Findings of `diff(a, b)` SHALL equal the set of `fixed` Findings of `diff(b, a)` (symmetry).
17. FOR ALL valid Traces with `stats.truncated` `true`, the summarised Verdict status SHALL NOT be `trap` (truncation safety).
18. FOR ALL valid Traces, the summarised Verdict SHALL be unchanged when the order of `findings[]` changes (order independence).
19. FOR ALL Traces containing at least one Finding of kind `trap` and `stats.truncated` `false`, the summarised Verdict status SHALL be `trap`.
20. FOR ALL invalid Store, Trace or Task_File inputs, THE Patrol_Core validators SHALL return a failure and SHALL NOT raise.
21. THE Patrol_Core property tests SHALL use Hypothesis with at least 200 examples per property.

### Requirement 10: Cross-platform support

**User Story:** As a developer on Windows, macOS or Linux, I want Patrol_App to behave the same way on each, so that audits are portable.

#### Acceptance Criteria

1. THE Patrol_App SHALL support Windows, macOS and Linux.
2. THE Backend SHALL build paths with `pathlib` or `os.path` and SHALL NOT hard-code path separators.
3. THE Backend SHALL locate `node` through the system `PATH` and SHALL start the TabQuest_CLI `bin.js` script as an argument of `node`.
4. THE README SHALL list Windows as unverified until a Windows run of the build and test suite has passed.
5. THE Patrol_App SHALL require no runtime other than the gateway's Python and, for the TabQuest_CLI, `node`.

### Requirement 11: Security

**User Story:** As a user, I want Patrol_App to handle untrusted URLs and trace content safely, so that auditing a hostile page cannot harm my machine or my agent.

#### Acceptance Criteria

1. THE Backend SHALL accept Target URLs only with the scheme `http` or `https`.
2. THE Backend SHALL start child processes only with an argument list and `shell` unset or `False`.
3. THE Backend SHALL start only `node` running the TabQuest_CLI as a child process.
4. WHEN the Backend writes a file derived from a `targetId`, THE Backend SHALL use a generated identifier that contains only lowercase letters, digits and hyphens.
5. IF a resolved Trace path or output path falls outside the Storage_Dir, THEN THE Backend SHALL reject it.
6. THE Backend SHALL limit the size of a Trace that it reads to 10 MiB and treat a larger file as an `error` Run.
7. THE Patrol_App SHALL store no secrets, tokens or cookies in the Store or in Trace metadata.
8. THE Backend SHALL return Untrusted_Text only as JSON string values.
9. THE Patrol_App SHALL pass Untrusted_Text to the Patrol_Agent only inside route results, never inside the Patrol_Agent prompt or the Nightly_Cron message.
10. THE Manifest SHALL set `permissions.network` to a value that matches whether the Backend itself makes outbound requests, and the README SHALL state that the TabQuest_CLI browser makes the page requests.

### Requirement 12: Honesty and wording

**User Story:** As a user, I want results worded as exactly what they are, so that I do not mistake a bounded audit for a compliance guarantee.

#### Acceptance Criteria

1. THE Patrol_App SHALL describe its output as a bounded keyboard audit in the Manifest description, the README, the Patrol_Agent prompt and the Patrol_Log_Page.
2. THE Patrol_App SHALL contain the phrase "WCAG compliant" in user-facing text only within a statement that denies it.
3. WHEN the Patrol_App reports a Verdict of `completed`, THE Patrol_App SHALL word it as "the goal was reached within the audit bounds".
4. THE README SHALL state that only the TabQuest_CLI explores pages.
5. THE Patrol_App SHALL report only Findings that appear in a Trace.
6. WHEN a Trace is a Truncated_Trace, THE Patrol_App SHALL state that the exploration hit its bounds and that the result is inconclusive.

### Requirement 13: Licence and documentation

**User Story:** As a reviewer and installer, I want a licence and a README, so that I can install, configure and judge the app.

#### Acceptance Criteria

1. THE Patrol_App repository SHALL contain a `LICENSE` file with the MIT licence text.
2. THE README SHALL give install steps for a local path install and for enabling the app.
3. THE README SHALL explain how to set TABQUEST_HOME through the UI, the `state` route and the environment variable.
4. THE README SHALL state that Windows is unverified until tested.
5. THE README SHALL contain a section titled "How Kiro built this".
6. THE README SHALL describe the Routes, the Nightly_Cron and the Baseline_Run behaviour.

### Requirement 14: Live end-to-end acceptance

**User Story:** As the project owner, I want a live run against the public fixtures, so that I know the app works with the real TabQuest CLI.

#### Acceptance Criteria

1. WHEN Targets are added for the Fixture_Site using the tasks `cursed-checkout.task.json`, `cursed-checkout-fixed.task.json` and `haunted-settings.task.json` from `TABQUEST_HOME/tasks/`, THE Patrol_App SHALL run the real TabQuest_CLI for each and record a Run with a Trace file.
2. THE live acceptance record SHALL list, for each of the three tasks, the exit code, the Verdict status and the Finding kinds from the Trace.
3. WHEN the live run completes, THE Patrol_Log_Page SHALL display one Haunted_Room per Target matching the recorded Verdict status.
4. WHEN a second Run of the same Target completes, THE `report` route SHALL return a Run_Diff that is not marked `baseline`.
5. IF the live run cannot be performed in the build environment, THEN THE live acceptance record SHALL state that it was not performed and why, and SHALL NOT present simulated results as live results.

## v1.1 (GitHub issue Haadesx/Kiroween26#120)

v1.1 adds regression notifications and a draft-fix action. Requirements 1 to 14 keep their numbers. The terms below extend the Glossary.

- **Previous_Usable_Run**: the latest Run of a Target, before the Run just recorded, whose Verdict status is neither `error` nor `not-run`.
- **Regression_Alert**: a Crew notification for one Finding of kind `trap` or `blocked` that the Run_Diff of the Run just recorded against its Previous_Usable_Run classifies as `new`.
- **Inconclusive_Notice**: a Crew notification stating that a Run's Trace was a Truncated_Trace and that its result is inconclusive.
- **Notification_Plan**: the pure decision, made by Patrol_Core, of which Regression_Alerts and Inconclusive_Notice a Run produces.
- **Crew_Notification**: a dashboard notification pushed through `state.notify(source, title, body, meta=...)` on the gateway state reached as `request.app["state"]`, the mechanism the `issue-radar` reference app uses in `backend/watch.py`.
- **Fix_Draft**: a Markdown fix suggestion for one `trap` or `blocked` Finding, built by Patrol_Core from the Finding and its Trace.
- **Close_Control_Presence**: what the Trace records about a close control in a Finding's container: `native-button`, `non-native`, `absent` or `unknown`.

### Requirement 15: Regression notifications

**User Story:** As a developer, I want a Crew notification when a patrol finds a new keyboard trap or blocked goal, so that I learn about a regression without opening the Patrol log.

#### Acceptance Criteria

1. WHEN the `run` route records a Run, THE Backend SHALL compute a Notification_Plan with Patrol_Core from the Run and its Previous_Usable_Run.
2. WHERE a Target has no Previous_Usable_Run, THE Notification_Plan SHALL contain no Regression_Alert and no Inconclusive_Notice.
3. WHEN the recorded Run is not a Truncated_Trace and has a Previous_Usable_Run, THE Notification_Plan SHALL contain exactly one Regression_Alert for each Finding that the Run_Diff classifies `new` and whose kind is `trap` or `blocked`, and no other Regression_Alert.
4. THE Notification_Plan SHALL NOT contain a Regression_Alert for a Finding of kind `intentional-loop`, `completed` or `focus-lost`.
5. WHEN the recorded Run is a Truncated_Trace and has a Previous_Usable_Run that is not a Truncated_Trace, THE Notification_Plan SHALL contain one Inconclusive_Notice and no Regression_Alert.
6. WHEN the recorded Run is a Truncated_Trace and its Previous_Usable_Run is also a Truncated_Trace, THE Notification_Plan SHALL contain nothing.
7. WHEN the recorded Run has Verdict status `error`, THE Notification_Plan SHALL contain nothing.
8. WHEN a Run is recorded with the same Findings as its Previous_Usable_Run, in any order, THE Notification_Plan SHALL contain nothing.
9. THE Backend SHALL send each Regression_Alert as one Crew_Notification whose title names the Finding kind and the Target URL and whose body states the Finding kind, the container, the explanation and the replay keys in order.
10. THE Backend SHALL send an Inconclusive_Notice as one Crew_Notification stating that the exploration hit its bounds and that the result is inconclusive.
11. THE Backend SHALL collapse control characters and line breaks in Untrusted_Text to spaces and SHALL clip notification titles to 200 characters and bodies to 2000 characters.
12. IF the gateway state or its `notify` function is unavailable, or `notify` raises, THEN THE Backend SHALL still record the Run and return the `run` result.
13. THE `run` route result SHALL report for each Run the Notification_Plan type (`none`, `regression` or `inconclusive`), the number of Regression_Alerts and the number of Crew_Notifications delivered.
14. THE Nightly_Cron message SHALL state that the app delivers the notifications of each run, so that the Patrol_Agent sends none (amended in v1.3; Requirement 24.5).

### Requirement 16: Draft-fix route

**User Story:** As a developer, I want a fix suggestion for a trap or blocked Finding, so that I can start the fix from the known patterns and a regression test.

#### Acceptance Criteria

1. THE Backend SHALL serve `POST /api/apps/tabquest-patrol/draft-fix` with a body of `targetId` and `findingKey`, where `findingKey` is the `key` of a Run_Diff entry from the `report` route.
2. IF `targetId` or `findingKey` is missing or not a non-empty string, THEN THE Backend SHALL return a validation error naming the field.
3. IF the Target does not exist, THEN THE Backend SHALL return a not-found error.
4. IF the Target has no Run whose Verdict status is neither `error` nor `not-run`, THEN THE Backend SHALL return an error stating that no usable Run exists.
5. IF the latest such Run is `inconclusive`, THEN THE Backend SHALL return an error stating that the result is inconclusive and SHALL NOT draft a fix.
6. IF `findingKey` matches no Finding of that Run, THEN THE Backend SHALL return a not-found error.
7. IF the matched Finding's kind is not `trap` or `blocked`, THEN THE Backend SHALL return a validation error naming `findingKey`.
8. WHEN the Finding is found, THE Backend SHALL return a Fix_Draft built by Patrol_Core from the Finding kind, the container, the Close_Control_Presence read from that Run's Trace, and the replay keys.
9. THE Fix_Draft SHALL recommend that Escape closes the container and focus returns to the element that opened it, that the close control is a real `<button aria-label="Close">`, that a modal uses the native `dialog.showModal()`, and that no action is bound to a `<div>` click handler.
10. WHEN the Backend draft-fix request runs, THE Backend SHALL run the TabQuest_CLI `codegen` on that Run's Trace and SHALL include in the response and in the Fix_Draft the path of the generated Playwright spec relative to the Storage_Dir.
11. IF codegen cannot run or fails, THEN THE Backend SHALL still return the Fix_Draft, with no spec path and the reason codegen failed.
12. THE Fix_Draft SHALL quote Untrusted_Text as data with Markdown punctuation escaped (a Linkable_URL as in criterion 14), and SHALL describe itself as based on a bounded keyboard audit.
13. THE draft-fix response SHALL contain no absolute file system path.
14. WHEN the Target URL is a Linkable_URL, THE Fix_Draft SHALL write it as the CommonMark autolink `<URL>`, so that a Markdown renderer links to exactly that URL; otherwise THE Fix_Draft SHALL write it through `md_text` (issue #48).

### Requirement 17: Draft fix in the Patrol log

**User Story:** As a keyboard user of the Patrol log, I want a "Draft fix" button for each trap and blocked Finding that opens the suggestion in a dialog I can leave with Escape, so that the page practises the fix it recommends.

#### Acceptance Criteria

1. THE Patrol_Log_Page SHALL show a native `<button>` labelled "Draft fix" for each Run_Diff entry with status `new` or `unchanged` whose Finding kind is `trap` or `blocked`, and SHALL NOT show it when the diffed Run is `inconclusive`.
2. WHEN the user activates a "Draft fix" button, THE Patrol_Log_Page SHALL call the `draft-fix` route with the Target's `targetId` and the entry's `key`.
3. THE Patrol_Log_Page SHALL show the Fix_Draft in a native `<dialog>` opened with `showModal()`, labelled by its heading.
4. WHEN the dialog opens, THE Patrol_Log_Page SHALL move keyboard focus into the dialog.
5. WHEN the user presses Escape or activates the dialog's close `<button aria-label="Close">`, THE Patrol_Log_Page SHALL close the dialog and return focus to the "Draft fix" button that opened it.
6. THE Patrol_Log_Page SHALL render the Fix_Draft Markdown as plain text and SHALL NOT render it as HTML or Markdown.
7. IF the `draft-fix` route fails, THEN THE dialog SHALL show the error in an alert and keep the close button.
8. THE Patrol_Log_Page SHALL have UI tests for requirements 17.1 to 17.7.

### Requirement 18: v1.1 documentation

**User Story:** As a reviewer, I want the README to list the v1.1 features and how Kiro built them.

#### Acceptance Criteria

1. THE README SHALL list Regression notifications and the draft-fix action in a feature list and SHALL describe the `draft-fix` route in the routes table.
2. THE README section "How Kiro built this" SHALL describe the v1.1 spec-first work.
3. THE Patrol_App SHALL NOT change `docs/KIRO_LOG.md`, which a human maintains.

## v1.2: CLI exit 3, Target labels and a pinned precedence (MuditxGarg/tabquest-patrol#7)

Found by installing the app from `main` into an isolated Kiro Crew 0.14.0 gateway and running it against a TabQuest build of `Haadesx/Kiroween26` `dev`.

### Requirement 19: CLI exit code 3

**User Story:** As a maintainer, I want a run that the TabQuest_CLI could not finish within its bounds to read as inconclusive, so that I raise the bounds instead of chasing a Patrol error.

#### Acceptance Criteria

1. THE Backend SHALL treat the TabQuest_CLI exit codes as the CLI defines them in `packages/cli/src/traces.ts`: `0` no trap or blocked Finding, `1` a trap or blocked Finding, `2` usage error or crash, `3` a Truncated_Trace without a trap or blocked Finding.
2. WHEN the TabQuest_CLI exits with code 3 and writes a valid Trace, THE Backend SHALL record a Run whose Verdict is the Patrol_Core summary of that Trace, and SHALL NOT record Verdict status `error`.
3. WHEN such a Run follows a usable Run, THE Backend SHALL send the inconclusive notice of Requirement 15.5 and no trap alert.
4. WHEN the TabQuest_CLI exits with code 3 and writes no Trace, THE Backend SHALL record Verdict status `error` with reason `trace-missing`.
5. FOR ALL valid Traces, the exit code the CLI gives that Trace SHALL be one the Backend parses (Property 22).

### Requirement 20: Target labels

**User Story:** As a user with several Targets on one URL, I want each room, button and row to name its task, so that I can tell the Targets apart by sight and by screen reader.

#### Acceptance Criteria

1. THE Backend SHALL include a `taskLabel` string in each `targets` entry and each `report` entry.
2. FOR a Target with a provided Task_File, THE `taskLabel` SHALL be the file name without a trailing `.task.json` or `.json` (case-insensitive), or the whole file name when that would leave nothing.
3. FOR a Target created from goal text, THE `taskLabel` SHALL be that goal text; WHERE a stored Target has no goal text (created before v1.2), THE `taskLabel` SHALL be `goal task`.
4. THE `taskLabel` SHALL be a single line of at most 80 characters, with control characters and line breaks turned into spaces, and SHALL NOT be empty.
5. THE Patrol_Log_Page SHALL show the `taskLabel` next to the URL in each Haunted_Room, the text table and each Run_Diff heading, SHALL show it in each per-Target "Patrol" button (whose visible text leaves the URL out, Requirement 47.1), and SHALL include it in the accessible names of the room button, the "Patrol" button and the Run_Diff region.
6. WHEN two Targets share a URL and have different `taskLabel`s, THE accessible names of their room buttons, and of their "Patrol" buttons, SHALL differ.

### Requirement 21: Verdict precedence pinned in tests

**User Story:** As a maintainer, I want the precedence test to fail when the order changes, so that a reordering of `VERDICT_PRECEDENCE` cannot pass unnoticed.

#### Acceptance Criteria

1. THE Patrol_Core property tests SHALL state the verdict precedence of Requirement 9.4 (`trap`, `blocked`, `focus-lost`, `completed`, `intentional-loop`) as a literal and SHALL NOT derive the expected status from `VERDICT_PRECEDENCE`.
2. WHEN any two kinds in `VERDICT_PRECEDENCE` are swapped, THE property tests SHALL fail.

### Requirement 22: A truncated run fixes nothing

**User Story:** As a maintainer, I want a run that stopped at its bounds not to claim that earlier Findings are fixed, so that "fixed" always means the page changed, not that the audit stopped early.

#### Acceptance Criteria

1. WHEN the later Run of a report's Run_Diff is a Truncated_Trace, THE Backend SHALL classify each Finding of the earlier Run that is absent from the later Run as `unseen`, not `fixed`.
2. WHEN the later Run is not a Truncated_Trace, THE report's Run_Diff SHALL equal the Patrol_Core Run_Diff of Requirement 9 (Properties 6 to 11 unchanged).
3. THE report `counts` SHALL include `unseen`, and `fixed` SHALL count only `fixed` entries.
4. THE Patrol_Log_Page SHALL list `unseen` entries under the heading "Not seen (truncated run)" with a sentence saying the run stopped at its bounds before reaching them and that they are not fixed, and SHALL NOT list them under "Fixed".
5. THE Triage_Skill SHALL say that `unseen` Findings are not fixed.

## v1.3: the agent reaches the app through its own MCP server (MuditxGarg/tabquest-patrol#11)

Found on an isolated Kiro Crew 0.14.0 gateway (Windows) with `main` installed. The Patrol_Agent's `curl` call to `/api/apps/tabquest-patrol/state` was denied in a non-interactive chat (`needs approval, and this invocation cannot ask`), also after `execute_bash` was added to its `allowedTools`. The same call made by hand returned `403 {"error": "Token required"}`. Kiro Crew gives an agent session no dashboard credential. It lists the manifest `agentTools` block only for first-party apps (`kiro_crew/apps/app_agent_tools.py`); a third-party app ships its own `mcpServers` entry. The v1.0 design note that the agent calls the routes "as ops-mission-control's agent does" was wrong: that app's agents use its first-party `agentTools` tool.

### Requirement 23: Patrol MCP server

**User Story:** As a Kiro Crew user, I want the Patrol_Agent and the Nightly_Cron to reach the app without a credential, so that a patrol works from chat and unattended.

#### Acceptance Criteria

1. THE Manifest SHALL declare exactly one `mcpServers` entry, named `patrol`, with `command` `python3`, `args` `["backend/mcp_launch.py"]` and a `timeout` in milliseconds of at least 600000.
2. THE Patrol_MCP_Server SHALL read newline-delimited JSON-RPC 2.0 messages on stdin and write only JSON-RPC 2.0 responses, one per line, on stdout.
3. THE Patrol_MCP_Server SHALL answer `initialize`, `ping`, `tools/list` and `tools/call`; SHALL answer any other request with error code -32601; and SHALL send no response to a notification (a message without `id`).
4. THE Patrol_MCP_Server SHALL list exactly the tools `patrol_state`, `patrol_targets`, `patrol_add_target`, `patrol_run`, `patrol_report` and `patrol_draft_fix`, and SHALL offer no tool that removes a Target, sets TABQUEST_HOME or runs every Target at once.
5. WHEN a tool is called with arguments inside its schema, THE Patrol_MCP_Server SHALL return the status and body that the matching route handler function returns for the same input, as JSON text with `status` added, and SHALL set `isError` to true exactly when that status is 400 or more.
6. IF a tool is called with an unknown argument, without a required argument, with a non-string argument or with a string longer than its `maxLength`, THEN THE Patrol_MCP_Server SHALL return a `validation` error result and SHALL NOT call the route handler function.
7. WHEN a line is not valid JSON, is not a JSON-RPC 2.0 request, names an unknown tool, or a tool handler raises, THE Patrol_MCP_Server SHALL answer that request with one JSON-RPC error and SHALL keep serving later lines.
8. THE Patrol_MCP_Server SHALL use `<app dir>/data` as its Storage_Dir, the directory the gateway passes to the Backend as `ctx.data_dir`.
9. THE `patrol_run` tool SHALL take one required `targetId`.

### Requirement 24: Notifications from an agent run

**User Story:** As a user, I want a patrol run by the agent or the cron to notify me of new traps as a dashboard run does, so that the nightly patrol is worth resuming.

Revised after the live check. The first version returned the messages to the agent to send with `kirocrew-core` `send_notification`. That worked from a terminal chat, but the cron run's call failed with `403 forbidden for app tokens`: Crew refuses that tool for a session that belongs to an app (`kiro_crew/dashboard/messaging_api/agent_push.py`), and says apps publish under their own source. The gateway process can: the `run` route already does through `state.notify`.

#### Acceptance Criteria

1. WHEN `patrol_run` records a Run, THE Patrol_MCP_Server SHALL compute the same Notification_Plan and messages as the `run` route (Requirement 15), SHALL report `delivered` 0, SHALL write each message (`title`, `body`, `meta`) to the Outbox in plan order, and SHALL report the number written as `queued`.
2. WHILE the Backend runs in the gateway and the gateway state has a `notify` function, THE Relay SHALL deliver every Outbox message with the same `state.notify("tabquest-patrol", title, body, meta=...)` call the `run` route makes, oldest first, within 10 seconds of it being written, and SHALL remove each message after `notify` returns.
3. IF `notify` is unavailable or raises, THEN THE Relay SHALL keep that message and every later one in the Outbox and try again on its next pass, so that the order is kept and no message is lost (Property 31).
4. WHEN `on_shutdown` runs, THE Relay SHALL stop.
5. THE Patrol_Agent prompt and the Nightly_Cron message SHALL say that the app delivers the notifications itself and that the agent sends none.

### Requirement 25: One run per Target across processes

**User Story:** As a user, I want a Target never to run twice at once and the Store never to lose a write, so that a dashboard run and an agent run can overlap safely.

#### Acceptance Criteria

1. WHILE a process runs a Target, THE Backend SHALL hold a run lock for that Target that excludes every other process; WHEN another process holds it, `run` and `targets` DELETE for that Target SHALL return `409 busy`.
2. THE Backend SHALL serialise every Store read and every Store read-modify-write across processes, so that no write made by one process is lost by another.
3. WHEN a process that holds a lock exits, THE lock SHALL be free, so that no stale lock file blocks a later run.

### Requirement 26: Agent definition

**User Story:** As a user, I want the agent to have only the tools it needs and to run its patrol tools without a prompt, so that an unattended run completes and cannot reach anything else.

#### Acceptance Criteria

1. THE Patrol_Agent `tools` SHALL be `@tabquest-patrol:patrol`, `fs_read` and `thinking`, and SHALL NOT include `execute_bash` or `@kirocrew-core`.
2. THE Patrol_Agent `allowedTools` SHALL list `patrol_state`, `patrol_targets`, `patrol_run`, `patrol_report` and `patrol_draft_fix` of `@tabquest-patrol:patrol` and nothing else; it SHALL NOT list `patrol_add_target`.
3. THE Patrol_Agent prompt SHALL say that the app's HTTP routes are never called with `curl` or another HTTP client, and that the agent does not look for a credential.

### Requirement 27: v1.3 documentation

#### Acceptance Criteria

1. THE README SHALL describe the Patrol_MCP_Server, its tools, the Outbox and the Relay, and SHALL say which of these were run in a live gateway and which were not.
2. THE README SHALL keep saying that the Nightly_Cron ships paused, and SHALL NOT say it has run on its schedule unless that was observed.

## v1.4: readable failure messages (MuditxGarg/tabquest-patrol#13)

Found by driving the Patrol_Log_Page in a signed-in headless Chromium on an isolated Kiro Crew 0.14.0 gateway. A failed call showed the SDK's error string as it is: `API 409: {"error": {"code": "busy", "message": "a run for target t-d72b992649bc is already in progress"}}`. The CLI tail of an unreachable URL held raw ANSI escapes from Playwright's call log. Two Targets on one URL gave two buttons both named "Draft fix: trap in Join the Coven".

### Requirement 28: Route errors in plain words

**User Story:** As a user, I want a failure to read as a sentence, so that I know what went wrong without reading JSON.

#### Acceptance Criteria

1. WHEN a call fails with an SDK error whose text is `API <status>: <body>` and `<body>` is a route error `{"error": {"code": ..., "message": ...}}`, THE Patrol_Log_Page and the Draft fix dialog SHALL show that `message` and SHALL NOT show `<body>` (Property 32).
2. WHEN `<body>` is a gateway error `{"error": "<text>"}`, THE page SHALL show `<text> (HTTP <status>)`.
3. WHEN the error is anything else, THE page SHALL show its text without an `API <status>: ` prefix, or the action's own fallback sentence when the text is empty.
4. WHEN a run is refused with code `busy`, THE page SHALL say that a patrol of that Target is already running and name the Target by its task label and URL, not by its id.

### Requirement 29: CLI output without terminal escapes

#### Acceptance Criteria

1. THE Backend SHALL remove ANSI escape sequences (CSI `ESC [ ... final byte`, OSC `ESC ] ... BEL or ESC \`, and any other `ESC` with its next character) and every other C0 control character except line feed and tab, and DEL, from the TabQuest_CLI output it puts in a Run's error message (Property 33).
2. Text without such characters SHALL be kept as it is, apart from the path scrub of Requirement 11.

### Requirement 30: Names and wording

#### Acceptance Criteria

1. THE setup panel SHALL show the `state` route's problem message once, and its own sentence only when the route gives no message.
2. THE Run_Diff list and the Draft fix dialog title SHALL describe a Finding with a container as `<kind> in <container>` and one without as `<kind>, no container`.
3. THE accessible name of each Draft fix button SHALL be `Draft fix: <finding> (<Target name>)`, so that two Targets with different task labels never share a Draft fix button name.
4. THE empty state SHALL say how a Target is added since v1.3: the Patrol_Agent's `patrol_add_target` tool, which asks for approval, or the `targets` route from the page's developer console as the README shows.

## v1.5: manage Targets on the Patrol log page (MuditxGarg/tabquest-patrol#16)

Found in a harsh-judge pass of the v1.4 stack. The Patrol_Log_Page had no control to add or remove a Target. A judge had to paste a `fetch` call into the browser's developer console, which the Crew desktop app may not offer, or approve the agent's tool. The README also said that removing a Target is "left to the Patrol log page", which had no such control.

### Requirement 31: Add a Target from the page

**User Story:** As a user, I want to add a Target with a form on the Patrol log, so that I can start patrolling without a developer console or a chat.

#### Acceptance Criteria

1. WHEN the Patrol log has loaded, THE Patrol_Log_Page SHALL show an "Add a Target" form with a URL field, a choice between "Goal text" and "Task file path", one field for the chosen value, and an "Add Target" button. Each field SHALL have a visible label.
2. WHEN the form is submitted with a URL and a value that are not empty after trimming, THE Patrol_Log_Page SHALL send `POST targets` with the trimmed `url` and exactly one of `goalText` or `taskPath`, the one chosen, holding the trimmed value (Property 34).
3. IF the URL or the value is empty after trimming, THEN THE Patrol_Log_Page SHALL send no request, SHALL show which field is required in the form, SHALL mark that field `aria-invalid`, and SHALL move focus to it.
4. IF the route refuses the Target, THEN THE form SHALL show the route's message as Requirement 28 reads it, SHALL keep what the user typed, and SHALL move focus to the field the error names (`url` to the URL field, anything else to the value field).
5. WHEN the route accepts the Target, THE Patrol_Log_Page SHALL clear the URL and value fields, refresh the Patrol log and announce "Target added: <url>." in the live region.
6. WHILE a Target is being added or a patrol is running, THE "Add Target" button SHALL be disabled.

### Requirement 32: Remove a Target from the page

**User Story:** As a user, I want to remove a Target I no longer need, with a confirmation, so that a mistaken key press does not delete its runs.

#### Acceptance Criteria

1. THE Patrol_Log_Page SHALL show a Remove button for each Target whose accessible name is "Remove <Target name>" (its visible text is set by Requirement 47), where <Target name> is the URL and task label of Requirement 20, so that two Targets on one URL never share a Remove button name.
2. WHEN a Remove button is pressed, THE Patrol_Log_Page SHALL send no request and SHALL show a confirmation for that Target only, with a "Remove" button and a "Keep" button, and SHALL move focus to "Keep".
3. WHEN "Keep" is pressed or Escape is pressed inside the confirmation, THE Patrol_Log_Page SHALL close the confirmation and return focus to that Target's Remove button.
4. WHEN "Remove" in the confirmation is pressed, THE Patrol_Log_Page SHALL send `DELETE targets?targetId=<id>` with the id URL-encoded, refresh the Patrol log, announce "Removed <Target name>." and move focus to the page heading.
5. IF the route refuses the removal, THEN THE Patrol_Log_Page SHALL show the error as Requirement 28 reads it (a busy Target named by Requirement 28.4) and return focus to that Target's Remove button.
6. WHILE a patrol or a removal is running, THE Remove buttons SHALL be disabled.

### Requirement 33: v1.5 wording

#### Acceptance Criteria

1. THE empty state SHALL point to the "Add a Target" form and SHALL still name the Patrol_Agent's `patrol_add_target` tool.
2. THE README walkthrough SHALL add Targets with the form, SHALL say which parts of it were run by hand and which only in tests, and SHALL NOT say that the page can do something it cannot.

### Requirement 34: Focus never falls to the page body while the page is busy

Found in the v1.5 live keyboard check: pressing Enter on a Target's run button disabled that button, and the browser moved focus to `<body>` for the whole patrol (25 s). The same happened to the confirmation's Remove button. A keyboard user loses their place, which is the `focus-lost` Finding this app reports in other pages.

#### Acceptance Criteria

1. WHILE a patrol, a removal or an add is running, THE Patrol all, run, Remove, confirmation, Add Target and Save TABQUEST_HOME buttons that the busy state blocks SHALL stay focusable, SHALL carry `aria-disabled="true"`, and SHALL do nothing when activated.
2. WHEN a run button, Patrol all or Add Target is activated with the keyboard, THE focus SHALL stay on that control for the whole call and after it ends.
3. THE page SHALL NOT use the `disabled` attribute on those buttons.

### Requirement 35: The dark page background covers the whole page

Found in the same live check: the Crew 0.14.0 page shell puts the app's `<main>` in a column flex container that scrolls (`overflow-y: auto`). The flex item shrank to the viewport height (858 px of 1983 px of content), so below the first screen the page's light text sat on the host's white background.

#### Acceptance Criteria

1. THE Patrol_Log_Page root SHALL NOT shrink below its content height inside a flex container, so that its background is behind all of its content at any scroll position.

### Requirement 36: Fix_Draft sentences never contain a placeholder

Found in a live check on the isolated Crew 0.14.0 gateway (MuditxGarg/tabquest-patrol#22): the Draft fix for a `blocked` Finding with no container and no replay keys began `# Draft fix: blocked goal in no named container` and told the reader to "Replay the keys none recorded and check that focus now leaves the container or reaches the goal". The placeholder values were pasted into sentences written for a Finding that has both. The re-check after the first fix also showed "- Close control: The trace reached no close control in the container by keyboard." for the same Finding, which has no container.

#### Acceptance Criteria

1. IF the Finding has no container, THEN THE Fix_Draft heading SHALL name only the kind of problem (`keyboard trap` or `blocked goal`) and SHALL NOT contain a container phrase.
2. IF the Finding has no replay keys, THEN THE Fix_Draft Verify section SHALL state that the Trace recorded no replay keys for the Finding and SHALL tell the reader to check the page from its start with Tab, Shift+Tab, Enter, Space and Escape, and SHALL NOT tell the reader to replay keys.
3. IF the Finding has no container, THEN THE Fix_Draft Verify section SHALL NOT mention a container.
4. THE texts "none recorded" and "no named container" SHALL appear in the Fix_Draft only as the values of its `Replay keys` and `Container` lines.
5. IF the Finding has no container, THEN THE Fix_Draft `Close control` line SHALL say that no close control was looked for because the Finding has no container, and SHALL NOT describe a close control "in the container". The `closeControl` field of the draft-fix response is unchanged.

## v1.7: the setup panel keeps keyboard focus (MuditxGarg/tabquest-patrol#24)

Found while checking the public Quick start against `main` (80d0fc7) on a brand-new Crew 0.14.0 gateway: after typing the TabQuest path into the setup panel and pressing Enter, the save worked, the panel unmounted with the focused control in it, and focus fell to `<body>`. The live region still read "Patrol log refreshed: 0 targets." Requirement 34 covered busy buttons, not a control that disappears.

### Requirement 37: Saving TABQUEST_HOME never drops focus

**User Story:** As a keyboard user setting up Patrol, I want to know where I am and whether the CLI was found after I save the path, so that the first step of the Quick start does not lose my place.

#### Acceptance Criteria

1. WHEN a save through the setup panel succeeds and the refreshed state no longer needs setup, THE Patrol_Log_Page SHALL move focus to the "Patrol log" heading and SHALL announce "TABQUEST_HOME saved. The TabQuest CLI was found." in the live region.
2. WHEN a save succeeds and the refreshed state still needs setup, THE setup panel SHALL stay, focus SHALL stay on the control that submitted it, and THE live region SHALL announce "TABQUEST_HOME saved, but the TabQuest CLI was not found." followed by the state route's problem message when it gives one.
3. IF the state route refuses the save, THEN THE Patrol_Log_Page SHALL show the route's message as Requirement 28 reads it, focus SHALL stay on the control that submitted the form, and the setup panel SHALL stay.
4. AFTER any save, THE focused element SHALL NOT be `<body>`.

## v1.8: the CLI-not-built message works in any shell (MuditxGarg/tabquest-patrol#26)

Found in the Quick start re-run on Windows (Dec 3): with `TABQUEST_HOME` pointing at an unbuilt checkout, the setup panel says "Build it with: cd $TABQUEST_HOME && pnpm build". That line is POSIX shell. In PowerShell `$TABQUEST_HOME` is an unset shell variable, not the environment variable, so `cd` goes to the wrong folder; Windows PowerShell 5.1 also rejects `&&`. The value may have come from the setup panel and not exist as an environment variable at all. A fresh clone also needs `pnpm install` before `pnpm build`, which the message leaves out.

### Requirement 38: Preflight messages give steps that work in any shell

**User Story:** As a user on Windows, macOS or Linux whose TabQuest checkout is not built yet, I want the setup panel to tell me what to run in words that work in my shell, so that I can fix it without translating a POSIX command.

#### Acceptance Criteria

1. IF `<TABQUEST_HOME>/packages/cli/dist/bin.js` does not exist, THEN THE Backend error SHALL say to open a terminal in the TabQuest checkout that `TABQUEST_HOME` points at and run `pnpm install --frozen-lockfile`, then `pnpm build`, the same commands as Quick start step 1.
2. THE messages of every `resolve_cli` error (`tabquest-home-unset`, `cli-not-built`, `node-missing`) SHALL NOT contain shell syntax: no `$`, no `&&`, no `%`, no backtick.
3. THE `cli-not-built` error code and the `GET state` response fields are unchanged; Requirement 4.27 still holds.

## v1.9: one-command TabQuest setup (MuditxGarg/tabquest-patrol#28)

Quick start step 1 asks a first-time user to clone TabQuest, pick a branch, install, build and, on a clean machine, fetch Playwright's Chromium by hand (that step was never verified), then work out the `TABQUEST_HOME` path. It is the biggest barrier to trying Patrol. The Backend makes no outbound requests (Requirement 11.10, `permissions.network: false`), so the download belongs in a script the person runs, not in the Backend.

- **Setup_Script**: `scripts/setup_tabquest.py`, a standard-library Python script that the person runs in a terminal.
- **Pinned_Ref**: the TabQuest commit the Setup_Script checks out: `37007ca7c884723c596c2ffd45de3744aa9bd981` (tag `v1.0-submission`) of `https://github.com/Haadesx/Kiroween26`.
- **Destination**: the folder the Setup_Script sets up, given as its one positional argument (default `tabquest` in the user's home folder).

### Requirement 39: The Setup_Script builds a working TabQuest checkout in one command

**User Story:** As a judge trying Patrol for the first time, I want one command that gets a built TabQuest checkout and tells me the `TABQUEST_HOME` value, so that setup does not stop me before I see a patrol.

#### Acceptance Criteria

1. WHEN the Destination does not exist or is an empty folder, THE Setup_Script SHALL clone the TabQuest repository into it, check out the Pinned_Ref detached, run `pnpm install --frozen-lockfile` and `pnpm build` in it, install Playwright's Chromium for the `@tabquest/explorer` package, and then verify the result.
2. THE verification SHALL run `node packages/cli/dist/bin.js --help` and require exit code 0, and SHALL launch and close Chromium through the checkout's own `playwright` package. Only when both pass SHALL THE Setup_Script print the absolute Destination path as the `TABQUEST_HOME` value, with the instruction to paste it into the Patrol log setup panel.
3. WHEN the Destination is a git checkout of the TabQuest repository whose `HEAD` is the Pinned_Ref, THE Setup_Script SHALL reuse it without cloning, and SHALL run the install, build, browser and verification steps again. Running the Setup_Script twice with the same Destination SHALL therefore succeed twice.
4. WHEN the Destination holds only a `.git` folder of the TabQuest repository with no checked-out files (a clone that stopped before its checkout), THE Setup_Script SHALL check out the Pinned_Ref in it and continue.
5. IF the Destination is a file, a non-empty folder that is not a TabQuest checkout, or a TabQuest checkout at another commit, THEN THE Setup_Script SHALL stop before running any command, exit with code 2, leave the Destination unchanged, and print a message that names the Destination and says to choose another folder (for another commit: or to check out the Pinned_Ref there first).
6. THE Setup_Script SHALL NOT delete, move or overwrite any file or folder that existed before it ran, other than what git, pnpm and Playwright change inside a Destination it cloned or reused.
7. BEFORE any other step, THE Setup_Script SHALL check that `git`, `node` (major version 22 or later) and `pnpm` are on `PATH`; IF one is missing or `node` is older, THEN it SHALL exit with code 2 and name the tool, the version it needs and where to get it, before touching the Destination.
8. IF a step's command exits with a non-zero code, THEN THE Setup_Script SHALL exit with code 1 and print the step, the command and its exit code, and say that nothing was deleted and that running the same command again repeats only safe steps.
9. THE Setup_Script SHALL start every process with an argument list and `shell=False`, and SHALL NOT build a command line by joining strings.
10. THE Setup_Script SHALL use only the Python standard library and run on Windows, macOS and Linux with Python 3.10 or later.

### Requirement 40: The setup panel shows the one command

**User Story:** As a judge looking at the setup panel, I want the exact command for my machine, so that I can copy it without working out where the app was installed.

#### Acceptance Criteria

1. WHILE the TabQuest CLI is not found, THE `GET state` response SHALL include `setupCommand`: a command line that runs the Setup_Script of the installed app with the gateway's own Python (`sys.executable`) and a suggested Destination (`tabquest` in the gateway user's home folder).
2. ON Windows THE `setupCommand` SHALL be a PowerShell command (`& '<python>' '<script>' '<destination>'`, each part in single quotes with `'` doubled); ON other systems it SHALL be a POSIX shell command with each part quoted by `shlex.quote`. Reading the command back with the matching shell's quoting rules SHALL give exactly the three parts.
3. WHILE the setup panel is shown and `setupCommand` is present, THE Patrol_Log_Page SHALL show it in a read-only, keyboard-focusable text field labelled "One-command setup (run it in a terminal)", with a sentence saying that the script downloads and builds TabQuest and that the app does not run it.
4. THE `GET state` response SHALL NOT include `setupCommand` while the CLI is found.
5. THE Backend SHALL NOT run the Setup_Script or make a network request for it.

## v1.9 release bookkeeping: one version (MuditxGarg/tabquest-patrol#32)

`app.json` and `ui/package.json` still said 0.1.0 and the MCP server reported 1.3.0 while the README described v1.1 to v1.9. Crew shows the manifest version to the user.

### Requirement 41: One version everywhere

**User Story:** As a judge or user, I want the version Crew shows to be the version the README and the changelog describe, so that I know which features I am looking at.

#### Acceptance Criteria

1. THE Manifest `version`, `ui/package.json` `version`, the root package entry of `ui/package-lock.json` and the Patrol_MCP_Server `serverInfo.version` SHALL be the same `MAJOR.MINOR.PATCH` value.
2. THE repository SHALL have a `CHANGELOG.md` whose entries are headed `## <version> - <date>`, newest first, each naming the pull requests it shipped (for the versions made before this repository used pull requests, the Haadesx/Kiroween26 issue).
3. THE newest `CHANGELOG.md` entry SHALL be the version of 41.1, and its `MAJOR.MINOR` SHALL be the newest `## vMAJOR.MINOR` section of this requirements document.

## v1.10: goal-text Targets need the page of the flow (MuditxGarg/tabquest-patrol#34)

Reproduced with TabQuest 37007ca on Windows: a goal-text Target's task starts at the Target URL. With the fixtures index as the URL, the explorer also followed the links to every other fixture page and hit its own 90 s bound (25 macro states, 2990 key presses, `truncated`, exit 3, inconclusive). The same goal text with the checkout page as the URL gave a verdict in 28 s (exit 1, the same trap as the provided task file). Nothing in the form says which URL to give.

### Requirement 42: The form says which URL a goal-text Target needs

**User Story:** As a user adding a Target by goal text, I want to know that the URL must be the page where the flow happens, so that my patrol ends with a verdict and not an inconclusive run.

#### Acceptance Criteria

1. WHILE "Goal text" is the chosen task mode, THE Add a Target form SHALL show the hint "Give the URL of the page where this flow happens, not a site index. From an index, Patrol also explores every linked page and often stops at its limits with an inconclusive result.", and the goal-text field SHALL reference the hint with `aria-describedby`.
2. WHILE "Task file path" is chosen, THE hint SHALL NOT be shown or referenced.
3. WHEN the field also shows an error, THE field's `aria-describedby` SHALL reference both the error and, in goal-text mode, the hint.
4. THE `patrol_add_target` MCP tool's description of `goalText` SHALL give the same advice.

## v1.11: a Draft fix's regression test runs as the draft says (MuditxGarg/tabquest-patrol#36)

Found by following a Draft fix for the cursed-checkout trap on the test gateway: it said "Run it with Playwright" for `codegen/<id>/<id>.spec.ts` "relative to the app storage directory". Run from the TabQuest checkout, `pnpm exec playwright test <that file>` printed `No tests found`, and the draft did not say where the storage directory is (the routes hide it). TabQuest's own documented flow works: the file copied to `tests/generated/` of the TabQuest checkout, `pnpm exec playwright test tests/generated` failed before the fix (Escape left dialog "Join the Coven" open) and passed with `TABQUEST_TASK_URL=.../cursed-checkout/?fixed=1`.

### Requirement 43: The regression test can be run from the draft alone

**User Story:** As a developer fixing a trap that Patrol found, I want the Draft fix to give me the regression test and the exact steps to run it, so that I can watch it fail now and pass after my fix.

#### Acceptance Criteria

1. WHEN codegen produced a regression spec, THE Fix_Draft Verify section SHALL say to save the spec as `tests/generated/<fileName>` in the TabQuest checkout that TABQUEST_HOME points at, to run `pnpm exec playwright test tests/generated` in that checkout, that it fails while the problem is on the page and passes once it is fixed, and that `TABQUEST_TASK_URL` points the test at another copy of the page.
2. THE `draft-fix` response's `regressionTest` SHALL include `source`, the spec's text, WHEN the file is at most 64 KiB; otherwise `source` SHALL be absent and `sourceProblem` SHALL say the file is too large to show.
3. WHEN `regressionTest.source` is present, THE Draft fix dialog SHALL show it in a read-only, keyboard-focusable text field labelled "Regression test: save as tests/generated/<fileName> in your TabQuest checkout".
4. THE Fix_Draft SHALL NOT contain the absolute Storage_Dir path (Requirement 11 still holds).
5. IF the generated spec disappears or cannot be read after codegen (its size, or its text), THEN THE `draft-fix` route SHALL still answer 200 with the Fix_Draft: `regressionTest` keeps `path` and `fileName`, `source` is absent and `sourceProblem` says the file could not be read; a spec that vanishes while codegen's output is listed becomes `regressionTestProblem` instead. (Review of #37: `spec.stat()` was outside the error handler, so a vanished file failed the whole response.)
6. THE Fix_Draft Verify section SHALL say that the Draft fix dialog shows the spec's text only WHEN `regressionTest.source` is present. WHEN `source` is absent it SHALL say the text is not shown and why (the `sourceProblem`), tell the person to copy the file at `regressionTest.path` in the app storage directory to `tests/generated/<fileName>`, and say that opening the Draft fix again regenerates the file. (Review of #37: the draft said the dialog shows the source while `sourceProblem` said it was unavailable.)

## v1.12: run history (MuditxGarg/tabquest-patrol#42)

Found in a harsh-judge pass: the store keeps up to 20 runs per Target (`MAX_RUNS_PER_TARGET`), but the Patrol log and `GET report` show only the latest. A user cannot see when a trap appeared or when it was fixed, which is what a regression watch is for, and the agent cannot answer "since when?".

### Requirement 44: Each Target shows its run history

**User Story:** As a user watching a page over time, I want each Target's past runs with what changed in each, so that I can tell when a trap appeared and when it was fixed.

#### Acceptance Criteria

1. THE `GET report` response SHALL include, for each Target, `history`: one entry per stored Run, newest first, with `runId`, `startedAt`, `status`, `exitCode` and `findingCount`.
2. FOR a usable Run, the entry SHALL include `change`: `baseline` true when no earlier usable Run exists, and otherwise the `new`, `fixed`, `unchanged` and `unseen` counts of `report_diff` against the latest earlier usable Run. FOR a Run that is not usable (`error`, `not-run`), `change` SHALL be `null`.
3. THE history SHALL be built by a pure Patrol_Core function from the stored Runs.
4. THE Patrol_Log_Page SHALL show, under each patrolled room, a native disclosure "Run history (N runs)" ("1 run" for one) that lists each entry as one line of text, `<start time>: <status label> (<change>)`. The change is "baseline", or the non-zero `new`, `fixed` and `unseen` counts such as "2 new, 1 fixed", or "no change"; for a Run that is not usable it is the exit code ("exit 2") when there is one.
5. THE `patrol_report` MCP tool SHALL return the same `history`, since it calls the same handler.

## v1.13: issue text (MuditxGarg/tabquest-patrol#46)

Found in a harsh-judge pass: after a trap is found, the next step for a team is to file it, and Patrol left that to the person. The Fix_Draft is a fix proposal for a developer. It has no steps to reproduce, no expected and actual result, and no WCAG criterion.

### Requirement 45: The Draft fix gives the Finding as issue text

**User Story:** As an accessibility tester who found a trap with Patrol, I want a ready bug report for it, so that I can file it in my team's tracker without rewriting the URL, the container and the keys by hand.

#### Acceptance Criteria

1. THE `draft-fix` response SHALL include `issue` with `title` and `body`, built by a pure Patrol_Core function from the Target URL, the Finding, the Run's `startedAt` and the regression test file name (or none).
2. THE `issue.title` SHALL be one line of at most 120 characters: "Keyboard trap" for a `trap` Finding or "Blocked goal" for a `blocked` Finding, then ` in “<container>”` WHEN the Finding has a container, then ` on <Target URL>`. Untrusted_Text in it SHALL pass through `plain_line`.
3. THE `issue.body` SHALL be Markdown with, in this order: a line naming TabQuest Patrol, the bounded key set and the Run's start time; "Steps to reproduce": `1. Open <Target URL>.`, then one numbered step per run of equal consecutive replay keys, `Press `<key>`.` for one press and `Press `<key>` <n> times.` for n > 1, so that the steps expand back to the replay keys in order (WHEN there are no replay keys, one step says none were recorded and names the five keys); "Expected": for a `trap`, that focus can leave the container by keyboard and returns to its opener, citing WCAG 2.1.2 No Keyboard Trap; for a `blocked` Finding, that the goal can be reached and operated with the keyboard alone, citing WCAG 2.1.1 Keyboard; "Actual": what happened, and the Finding's `explanation` quoted as data; "Regression test": the regression test file name WHEN codegen produced one, otherwise that none was generated; and the bounded-audit sentence.
4. Untrusted_Text in `issue.body`, except a Linkable_URL (criterion 7), SHALL pass through `md_text`, so that page text never begins a Markdown line or adds one.
5. THE Draft fix dialog SHALL show, under a heading "Issue text", the title in a read-only text field labelled "Issue title" and the body in a read-only text area labelled "Issue body (Markdown)", both reachable by Tab, with a sentence saying that Patrol files nothing itself.
6. THE `patrol_draft_fix` MCP tool SHALL return the same `issue`, since it calls the same handler.
7. WHEN the Target URL is a Linkable_URL, THE `issue.body` SHALL write it in `1. Open <URL>.` as the CommonMark autolink `<URL>`; otherwise it SHALL write it through `md_text` (issue #48).

## v1.13.2: readable run times (MuditxGarg/tabquest-patrol#52)

Found in a harsh-judge pass: every run time on the page was the stored value as is, such as `2026-12-04T01:31:13.480005Z`, under each room, in the Text_Table and at the start of each run history line.

### Requirement 46: Run times are shown readably, in UTC

**User Story:** As a user reading the Patrol log, I want run times I can read at a glance, so that I can tell when each run happened without decoding an ISO string.

#### Acceptance Criteria

1. THE Patrol_Log_Page SHALL show a Run time that is an ISO 8601 date-time with seconds and a `Z` or `±HH:MM` offset (the Backend stores `YYYY-MM-DDTHH:MM:SS.ffffffZ`) as `YYYY-MM-DD HH:MM:SS UTC`: the same instant in UTC, with any fraction of a second dropped.
2. THE Patrol_Log_Page SHALL show `never` WHEN a Target has no Run, and SHALL show any other value unchanged, so that a time the page cannot read is never replaced by a guess.
3. THE "Latest run" line of each Haunted_Room and the "Latest run" cell of the Text_Table SHALL put the shown time in a `<time>` element whose `dateTime` attribute is the stored value, WHEN there is a Run.
4. EACH run history line (Requirement 44.4) SHALL begin with the time shown as in criteria 1 and 2.
5. THE conversion SHALL be a pure function of the stored value, with the same result on every machine and in every time zone.

## v1.13.3: short visible button labels (MuditxGarg/tabquest-patrol#58)

### Requirement 47: Short visible button labels

Found in the phase 3 review of the v1.13.2 capture: each per-Target "Patrol" and "Remove" button showed the whole Target URL, so a room of four Targets repeated `https://haadesx.github.io/Kiroween26/fixtures/` eight times in buttons and each button wrapped onto two or three lines.

**User Story:** As a keyboard or speech-input user of the Patrol log, I want short button labels that still name their Target to a screen reader, so that the page is quick to scan and every button can be spoken by the words I see.

#### Acceptance Criteria

1. THE visible text of each per-Target "Patrol" button SHALL be `Patrol <taskLabel>`, or `Patrol` WHEN the Target has no `taskLabel`; its accessible name SHALL stay as Requirement 20 gives it (`Patrol <taskLabel> on <URL>`, or `Patrol <URL>`).
2. THE visible text of each Remove button SHALL be `Remove`; its accessible name SHALL stay `Remove <Target name>` (Requirement 32.1).
3. THE room button SHALL show the Target URL without its `http://` or `https://` prefix; its accessible name SHALL stay as Requirements 7.4 and 20.5 give it, with the full URL.
4. FOR every button on the Patrol_Log_Page, each run of visible text SHALL appear in that button's accessible name, in the order shown (WCAG 2.5.3, Label in Name), and THE visible text of the per-Target "Patrol" and Remove buttons SHALL begin their accessible names.
5. THE visible text of no button SHALL contain a Target URL with its scheme.
6. THIS requirement SHALL change no route, no stored data and no accessible name.
