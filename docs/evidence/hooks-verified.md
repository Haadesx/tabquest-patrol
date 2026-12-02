# Kiro hooks: verified in real Kiro CLI sessions (Windows 11, kiro-cli 3.8.1 V3)

- **Matcher:** `PostFileSave` gives the matcher the absolute, backslash path. Both hooks use separator-agnostic matchers, such as `(^|[\/])backend[\/]`.
- **First run:** the backend hook fired on a Kiro save of `backend/patrol_core.py`, but its command `.venv/bin/python.exe -m pytest …` failed under `cmd.exe` with `'.venv' is not recognized as an internal or external command`.
- **Fix (Kiro):** the hook now runs `node scripts/test-backend.mjs`, which finds the venv Python on any OS.
- **Re-run:** Kiro saved `backend/patrol_core.py`, and the hook's exact command ran the full suite. Captured output (04:52:59 ET):

```
test-backend: using D:\Projects\TabQuest\tabquest-patrol\.venv\bin\python.exe
sss..................................s.................................. [ 62%]
...........................................                              [100%]
```

The probes used the hook's own matcher and command, with the output redirected to a file. They were removed afterwards.
