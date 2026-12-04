---
description: Close items by number or id (the numbers in /today and TODAY.html) without submitting or sending them.
argument-hint: <number or id> [...]
disable-model-invocation: true
allowed-tools: Bash(sh tools/py -I tools/skip.py:*)
---
!`sh tools/py -I tools/skip.py '$ARGUMENTS' || true`

The student's command ran tools/skip.py itself (lines above) and rebuilt TODAY.html. Tell the student which items were
skipped and which were not, and why. Nothing was submitted or sent. Never run skip.py yourself (the guard blocks it); if
there are no result lines above, tell the student to type the command again.
