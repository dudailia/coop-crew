---
description: Health check for coop-crew. Tools, logins, schedules, disk, kill switch, last run.
disable-model-invocation: true
allowed-tools: Bash(sh tools/py -I tools/crew_doctor.py:*)
---
!`sh tools/py -I tools/crew_doctor.py || true`

Summarize the health check above for the student in a few lines: anything marked FAIL first, with the exact fix, then
the notes (WARN). Do not change anything.
