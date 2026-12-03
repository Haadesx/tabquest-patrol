# Implementation Plan

- [ ] 1. Skip guard
  - [ ] 1.1 Add `backend/tests/skip_guard.py` with `ALLOWED_SKIP_PREFIXES`, `unexpected_skips` and `guard_active`
    - _Requirements: 2.5, 2.6_
  - [ ] 1.2 Property tests for Properties 1-3 (Hypothesis, 200 examples)
    - **Property 1, 2, 3**
    - **Validates: Requirements 2.5, 2.6**
  - [ ] 1.3 Wire the guard into `backend/tests/conftest.py` (`pytest_runtest_logreport`, `pytest_sessionfinish`)
    - _Requirements: 2.5, 2.6_
  - [ ] 1.4 Local end-to-end check without node on the PATH, with and without `PATROL_CI=1`; mutation check of `unexpected_skips`
    - _Requirements: 2.5, 2.6_

- [ ] 2. Workflow
  - [ ] 2.1 Add `.github/workflows/ci.yml` with the backend and UI matrix jobs and the Linux bundle freshness check
    - _Requirements: 1.1-1.4, 2.1-2.4, 2.7, 3.1-3.3_

- [ ] 3. Evidence
  - [ ] 3.1 Push, open the pull request, confirm every job passes on GitHub
    - _Requirements: 4.1_
  - [ ] 3.2 Throwaway pull request with a broken backend and a stale bundle; confirm the backend and UI jobs fail; close it and delete the branch
    - _Requirements: 4.2_
  - [ ] 3.3 KIRO_LOG row
