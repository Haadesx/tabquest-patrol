---
inclusion: always
---

# Tech

- Platforms: Windows, macOS and Linux. CI runs the test suites on all three. A live install and CLI run has been checked on Windows (Crew 0.14.0, then 0.14.1) and an install on macOS (Crew 0.14.1); say in the README exactly what was run where.
- Backend language: Python, running in-gateway through `backend.hooks` (`routes`, `on_startup`, `on_shutdown`). Routes are served under `/api/apps/tabquest-patrol/`.
- Pure logic (trace summarising, run diff, finding identity, store validation) lives in `backend/patrol_core.py` with no gateway imports. It is tested with plain `pytest`, and property tests use Hypothesis with at least 200 examples each.
- The TabQuest CLI runs through `subprocess` with an argument list, a timeout and never `shell=True`: `node <TABQUEST_HOME>/packages/cli/dist/bin.js explore <task.json> --base <url> --out <trace.json>`.
- `TABQUEST_HOME` points at a built TabQuest checkout. It comes from app state (settable through a route and the UI) and falls back to the environment variable. The manifest declares `"dependencies": {"optionalCommands": ["node"]}`.
- Storage: the app storage directory, obtained the way the issue-radar reference app does. Writes are atomic (temp file plus `os.replace`). The store carries a JSON schema version.
- Dashboard UI: TypeScript with `strict` enabled and no `any`. React, built with Vite as an ES library. `react`, `react-dom`, `react/jsx-runtime`, `lucide-react` and `@kirocrew/app-sdk` are externals. The UI calls the app routes through the gateway proxy.
- Follow `.refs/manifest.md`, `.refs/sdk.md` and `.refs/build-first-app.md`. Where they are silent, follow the installed reference apps (`issue-radar`, `ops-mission-control`, `auto-improvement`). Do not invent `app.json` fields.
- The repository ships a `LICENSE` (MIT) and a `README.md`.
