# Requirements Document

## Introduction

TabQuest Patrol has a backend pytest suite (Hypothesis, 200 examples per property), a UI test suite (Vitest), a typecheck, a lint and a committed dashboard bundle `ui/dist/index.mjs`, but no continuous integration. A pull request can break any of them unnoticed, and the README's platform claims have no automated run behind them. This spec adds one GitHub Actions workflow and a guard that stops the backend suite from passing vacuously by skipping tests. Tracking issue: MuditxGarg/tabquest-patrol#3.

## Glossary

- **CI_Workflow**: The GitHub Actions workflow `.github/workflows/ci.yml`.
- **Backend_Job**: The CI_Workflow job that runs the backend pytest suite.
- **UI_Job**: The CI_Workflow job that runs the UI checks and build.
- **CI_OS_Set**: The runner images `ubuntu-latest`, `windows-latest` and `macos-latest`.
- **Committed_Bundle**: The file `ui/dist/index.mjs` as committed, which the manifest's `ui.entry` serves.
- **Skip_Guard**: The pytest plugin code in `backend/tests/conftest.py` that is active only when the environment variable `PATROL_CI` is `1`.
- **Allowed_Skip**: A skipped test whose skip reason starts with one of the reasons listed in `backend/tests/skip_guard.py` `ALLOWED_SKIP_PREFIXES`: the opt-in live fixture test and the `kirocrew_client` manifest validation.

## Requirements

### Requirement 1: Workflow triggers and permissions

**User Story:** As the maintainer, I want every pull request checked automatically, so that a broken change is visible before I merge it.

#### Acceptance Criteria

1. WHEN a pull request is opened, synchronised or reopened, THE CI_Workflow SHALL run.
2. WHEN a commit is pushed to `main`, THE CI_Workflow SHALL run.
3. THE CI_Workflow SHALL request only the `contents: read` token permission.
4. WHEN a newer run starts for the same pull request or branch, THE CI_Workflow SHALL cancel the older run still in progress.

### Requirement 2: Backend suite

**User Story:** As the maintainer, I want the backend tests run on every supported OS, so that the "macOS, Linux and Windows" claim is backed by a run.

#### Acceptance Criteria

1. THE Backend_Job SHALL run on each image of the CI_OS_Set with Python 3.12, the Python bundled with Kiro Crew 0.14.
2. THE Backend_Job SHALL install `requirements-dev.txt` and run `python -m pytest backend/tests` from the repository root with `PATROL_CI=1`.
3. THE Backend_Job SHALL provide `node` on the PATH, because the route and CLI-runner tests run the fake TabQuest CLI with node.
4. WHEN any test fails, THE Backend_Job SHALL fail.
5. WHILE `PATROL_CI` is `1`, WHEN a test is skipped and its skip reason is not an Allowed_Skip, THE Skip_Guard SHALL make the pytest session exit with a non-zero status and print each unexpected skip reason.
6. WHILE `PATROL_CI` is not `1`, THE Skip_Guard SHALL NOT change the pytest exit status, so local runs without node keep skipping as before.
7. THE Backend_Job SHALL NOT run the opt-in live fixture tests, and the pull request description SHALL say so.

### Requirement 3: UI checks and bundle freshness

**User Story:** As the maintainer, I want the dashboard checked and the committed bundle proven current, so that the page the gateway serves is the page the source describes.

#### Acceptance Criteria

1. THE UI_Job SHALL run on each image of the CI_OS_Set with Node 22 and run, in `ui/`, `npm ci`, `npm run typecheck`, `npm run lint`, `npm test` and `npm run build`.
2. WHEN any of these commands exits non-zero, THE UI_Job SHALL fail.
3. WHEN the build on `ubuntu-latest` produces a `ui/dist/` that differs from the committed `ui/dist/`, including new untracked files, THE UI_Job SHALL fail and print the difference.

### Requirement 4: Evidence

**User Story:** As a judge, I want proof that the checks catch breakage, so that a green badge means something.

#### Acceptance Criteria

1. THE pull request adding the CI_Workflow SHALL link a passing run of the CI_Workflow on GitHub.
2. THE pull request SHALL link a failing run of the CI_Workflow on a throwaway pull request whose commit deliberately breaks the backend and changes the UI source without rebuilding the bundle; that pull request is closed and its branch deleted afterwards.
