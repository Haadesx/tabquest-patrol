# The `nightly-patrol` cron firing on a schedule (one observed run)

Recorded by mate-kiro on Dec 3 2026 (US Eastern) on an isolated Kiro Crew 0.14.0 gateway on Windows (port 5599, its own `KIROCREW_HOME` and `KIRO_HOME`; not anyone's real gateway). Patrol `kiro/goal-hint`/`kiro/draft-run` (v1.11.0) was installed. Issue #40.

## What was done

| Time (ET) | Step |
| --- | --- |
| 19:49 | `kirocrew cron update d8518782 --cron "52 19 * * *"` (three minutes ahead) and `kirocrew cron resume d8518782` |
| 19:52 | The occurrence fired: a `cron-running` record appeared in phase `jitter` |
| 19:52-20:31 | Jitter. For a daily schedule Crew waits a random 0 to 59 minutes before the run (`_JITTER_DAILY_MAX = 59 * 60` in `kiro_crew/cron_service/schedule.py`). Here it waited about 39 minutes |
| 20:31 | Phase `running`: the `patrol` agent ran the cron message |
| 20:33 | Done. `kirocrew cron history d8518782` printed `2026-12-03 19:52:00  success  152.0s` |
| 20:34 | Restored the default: `kirocrew cron update d8518782 --cron "0 3 * * *"`, `kirocrew cron pause d8518782`; `kirocrew cron list` shows it paused, "At 3:00 AM EST" |

## What the run did

The history record has `"trigger": "scheduled"` and `"status": "success"`, with a `duration_ms` of 152014. That matches the running phase (20:31 to 20:33). Its `started_at` is the 19:52 occurrence and its `finished_at` is 20:33:25.

Patrol's store shows a new run for each of the 7 Targets on the gateway, started between 20:31:13 and 20:32:52, one at a time, all through `patrol_run`:
- 5 had verdicts: 4 `trap` (one is the demo Target from #38) and 1 `completed`.
- 2 ended in `error` with exit 2. One Target points at `https://127.0.0.1:9/`, which Chromium refuses (`ERR_UNSAFE_PORT`). The other uses a task file that had been deleted.

Nothing was new compared with the previous runs, so no regression notification was sent. That is correct: the app only notifies new traps and blocked goals.

The agent's report, from the run's `trace` field (quoted as data):

> Running one at a time.Two Targets had runs that ended in an error. Each message is as the tool returned it.
>
> | Target | Result |
> |---|---|
> | `t-d8a893b9a076` (`https://127.0.0.1:9/`) | status `error`, exit code 2: "the TabQuest CLI exited with code 2: tabquest: explore failed: page.goto: net::ERR_UNSAFE_PORT at https://127.0.0.1:9/haunted-settings/" |
> | `t-d5cb597124b2` (`zz-draftfix`) | status `error`, exit code 2: "the TabQuest CLI exited with code 2: tabquest: cannot read <path>" |
>
> The `zz-draftfix` diff is a baseline. It compares against an earlier run, `r-a60bcabe3145`, so every Finding in it is new only because nothing came before it. This is not an alarm.
>
> The other five Targets are bounded keyboard audits (Tab, Shift+Tab, Enter, Space, Escape). They showed no new trap or blocked Findings.

One sentence of that report contradicts itself. It calls the `zz-draftfix` diff a baseline and then says the diff compares against an earlier run. The agent wrote that sentence; the tool data was correct.

## What this does not show

- A run at **03:00**, the shipped schedule, has not been watched.
- The cron still **ships paused**. A user must resume it, and disabling and re-enabling the app pauses it again.
- One run on one Windows gateway. No run on macOS or Linux.
