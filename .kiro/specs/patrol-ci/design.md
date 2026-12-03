# Design Document

## Overview

One workflow, `.github/workflows/ci.yml`, with two matrix jobs (`backend`, `ui`) over `ubuntu-latest`, `windows-latest` and `macos-latest`, plus a pure skip classifier with a small pytest hook so that the backend job cannot pass by skipping.

## Workflow

```
on: pull_request, push (main)
permissions: contents: read
concurrency: ci-${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}, cancel-in-progress

backend (matrix os): checkout -> setup-python 3.12 (pip cache) -> setup-node 22
                     -> pip install -r requirements-dev.txt
                     -> PATROL_CI=1 python -m pytest backend/tests -rs -o addopts=""   (full summary line with counts)
ui (matrix os):      checkout -> setup-node 22 (npm cache, ui/package-lock.json)
                     -> npm ci, typecheck, lint, test, build   (working-directory: ui)
                     -> ubuntu only: git status --porcelain -- ui/dist must be empty, else print git diff and fail
```

Actions are pinned to the current majors (`checkout@v7`, `setup-python@v7`, `setup-node@v7`): the first run on `@v4` warned that those target the deprecated Node.js 20 runtime. `fail-fast: false` so one OS failing still shows the others. The freshness check runs only on Linux: Windows runners check files out with `core.autocrlf=true`, and comparing there would test line-ending conversion, not the bundle. Locally `npm run build` on Windows reproduces the committed bundle byte for byte (checked before writing this design: `git status --porcelain` empty after a build).

Node 22 is used because `@testing-library/jest-dom` 6.10.0 needs Node 22 or later (npm warns about it on install).

## Why a skip guard

`needs_node` in `route_helpers.py` and `test_cli_runner.py` skips every route and runner test when `node` is not on the PATH. Without a guard, a runner image without node, or a broken setup-node step, gives a green job that ran none of the route tests. The guard turns any skip that is not expected in CI into a failure.

### `backend/tests/skip_guard.py` (pure)

```python
ALLOWED_SKIP_PREFIXES = (
    "set TABQUEST_HOME and PATROL_E2E=1",          # opt-in live fixture test
    "kirocrew_client (AppManifest) is not installed",  # SDK manifest validation
)
def unexpected_skips(reasons: Iterable[str], allowed=ALLOWED_SKIP_PREFIXES) -> list[str]
def guard_active(environ: Mapping[str, str]) -> bool   # environ.get("PATROL_CI") == "1"
```

`unexpected_skips` returns, in input order and with repeats kept, every reason that does not start with an allowed prefix after `normalise` strips the `"Skipped: "` prefix pytest puts on `skipif` and `importorskip` reasons (seen in a real run: `Skipped: node is not on PATH; ...`).

### Hook in `backend/tests/conftest.py`

- `pytest_runtest_logreport(report)`: when `report.skipped`, record the reason (`report.longrepr[2]` for a skip tuple).
- `pytest_sessionfinish(session, exitstatus)`: if `guard_active(os.environ)` and `unexpected_skips(...)` is not empty, print each reason and set `session.exitstatus = 1` (only when it was 0, so a failing run keeps its own status).

## Correctness Properties

### Property 1: The classifier returns exactly the disallowed reasons

For any list of reasons and any tuple of prefixes, `unexpected_skips(reasons, prefixes)` equals `[r for r in reasons if not any(normalise(r).startswith(p) for p in prefixes)]`, compared as a multiset and in order.

**Validates: Requirements 2.5**

### Property 2: Allowed reasons never trip the guard

For any list built only from allowed prefixes followed by arbitrary suffixes, `unexpected_skips` is empty. Adding one reason that starts with no allowed prefix makes it non-empty and contains that reason.

**Validates: Requirements 2.5, 2.6**

### Property 3: The guard is active only for `PATROL_CI=1`

For any environment mapping, `guard_active` is true exactly when the value of `PATROL_CI` is the string `"1"`.

**Validates: Requirements 2.5, 2.6**

## Testing Strategy

- Properties 1-3 with Hypothesis under the shared `patrol` profile (200 examples) in `backend/tests/properties/test_property_ci_skip_guard.py`.
- End to end, locally: run the suite with node removed from the PATH, once with `PATROL_CI=1` (must exit non-zero and name the `needs_node` reason) and once without (must exit 0 with skips).
- Mutation check: make `unexpected_skips` return `[]` and confirm the properties fail.
- On GitHub: a green run on the pull request and a red run on a throwaway pull request (Requirement 4).
