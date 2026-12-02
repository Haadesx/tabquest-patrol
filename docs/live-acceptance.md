# Live acceptance

- Date: 2026-12-02 08:17 UTC
- OS: Windows-10-10.0.22631-SP0
- TabQuest commit: 3ed108b4b3b433905b74d8cf36c6deb89c21c2c8
- Base URL: https://haadesx.github.io/Kiroween26/fixtures/
- Driven through the backend's own route functions (`run_targets`, `report`, `state_read`, `targets_list`), with the real TabQuest CLI. Nothing is simulated.
- This is a bounded keyboard audit, not a WCAG compliance check.
- cursed-checkout-fixed and haunted-settings: the Verdict is completed. A working modal is not a problem, so precedence ranks completed above intentional-loop. Their Findings still include an `intentional-loop` Finding, which the UI shows as an "intentional loop (escapable modal)" note.

| Task | Exit code | Verdict status | Finding kinds | Expected | Match |
| --- | --- | --- | --- | --- | --- |
| cursed-checkout | 1 | trap | trap, blocked | trap | yes |
| cursed-checkout-fixed | 0 | completed | intentional-loop, completed | completed | yes |
| haunted-settings | 0 | completed | intentional-loop, completed | completed | yes |

## Successive Runs of one Target (cursed-checkout, then cursed-checkout-fixed)

- Run 1: exit 1, status trap, baseline True
- Run 2: exit 0, status completed, baseline False, diff counts new=2 fixed=2 unchanged=0
- Second report marked baseline: no

## Trace files beside the store

- r-93c6d586b9a0: present
- r-0229e380a1b4: present
- r-f2bcbd0159ec: present
- r-0ac11dc9745e: present
- r-86b3f07fe305: present

## UI data (one room per Target)

`state` and `report` output at the end of the run; the room status equals the recorded Verdict status.

| Target URL | Room status |
| --- | --- |
| https://haadesx.github.io/Kiroween26/fixtures/ (target t-48464f0eb681) | trap |
| https://haadesx.github.io/Kiroween26/fixtures/ (target t-e6fada258063) | completed |
| https://haadesx.github.io/Kiroween26/fixtures/ (target t-4a2000ab0014) | completed |
| https://haadesx.github.io/Kiroween26/fixtures/ (target t-1140dda986bd) | completed |

```json
{
  "targetCount": 4,
  "tabquestHomeSource": "environment",
  "cliFound": true,
  "latestRunAt": "2026-12-02T08:16:16.437271Z"
}
```

Report JSON is saved under `docs/evidence/`.
