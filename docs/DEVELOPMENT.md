# TabQuest Patrol: development

Back to the [README](../README.md).

## Development

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest backend/tests -q
cd ui && npm ci && npm run typecheck && npm run lint && npm test && npm run build
```

With `PATROL_CI=1`, the backend suite fails on any skip other than the opt-in live test and the missing `kirocrew_client` SDK. CI sets it, so a runner without `node` cannot pass by skipping the route tests. `backend/tests/test_readme.py` checks the README and the `docs/` pages against the code:
- the routes table in `docs/REFERENCE.md` equals the registered routes;
- the paused cron is described as paused, with the record of its one observed scheduled run linked and 03:00 named as not watched;
- every local link in the README and the `docs/` pages exists, resolved from the file's own folder;
- the Agent tools table in `docs/REFERENCE.md` equals the MCP server's tools and the agent's auto-approved list;
- no Markdown file in the repository holds a control character other than tab and line ends;
- the control-character scanner finds every inserted character (Hypothesis);
- the Quick start sits between the screenshot and Features, with 3 to 5 steps;
- every command in the Quick start appears in `docs/WALKTHROUGH.md`;
- the fenced-code extractor reads exactly the code lines (Hypothesis);
- "How Kiro built this" links every Kiro artifact and every spec directory;
- this list has one line per doc test;
- every path in `.kiro/steering/structure.md` exists and every backend module is listed;
- the steering route list equals the registered routes;
- the steering describes the agent's MCP tools, never the HTTP routes, and does not call the paused cron a schedule;
- "How Kiro built this" names the spec's last requirement;
- the walkthrough names the setup script's pinned commit and tag, and the Quick start names the one-command setup;
- the README is at most 150 lines, says who Patrol is for, and has its sections in order;
- the README links every `docs/` page;
- "How Kiro built this" names the MCP server's paths and "Limits" states the audit, cron and platform limits;
- the Platforms section names every OS in the CI matrix, and no README or `docs/` page calls Windows unverified.

`backend/tests/test_kiro_log.py` checks every row of `docs/KIRO_LOG.md` against git: no listed commit before the row's start, a `(commit times)` row spans exactly its commits, and no row ends later than the commit that wrote it. It needs the full history (`fetch-depth: 0` in CI).

`backend/tests/test_doc_counts.py` checks the numbers the README and the Devpost text state: the README's current version equals `app.json`, and the version range and the spec, requirement, property, property-file and KIRO_LOG row counts in `docs/DEVPOST_CREW.md` equal the repository. Hypothesis checks the counters.
