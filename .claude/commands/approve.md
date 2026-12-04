---
description: Approve items by number or id (the numbers in /today and TODAY.html). The applicant then submits those forms; approved emails go out in their send window.
argument-hint: <number or id> [...]
disable-model-invocation: true
allowed-tools: Bash(sh tools/py -I tools/approve.py:*)
---
!`sh tools/py -I tools/approve.py '$ARGUMENTS' || true`

The lines above are the approvals the student's command recorded itself: Claude Code ran tools/approve.py before this
message reached you. A line saying "approved" was recorded; a line saying "NOT approved" was not (a demo item, an item
not ready, or a number that is not in their pipeline). You never approve: never run approve.py or write APPROVE.txt
yourself (the guard blocks both). If there are no result lines above, the command did not run: tell the student to type
it again, or to run `! sh tools/py -I tools/approve.py <numbers>` themselves.

- For each item recorded as an approved application whose next step says the applicant submits it: delegate to the
  **applicant** with exactly those ids (the id is the first word of its line): `sh tools/py -I tools/applicant.py submit <ids>`.
  No other ids.
- Approved emails need nothing now: `tools/send_due.py` drafts or sends them in their window (the schedule or the next
  /run). Approved LinkedIn notes and NUworks roles are the student's to send or apply.
- Then run `sh tools/py -I tools/build_today.py` and report each result line to the student. If a role was submitted, ask
  whether they made heavy edits, and set clean_pass with
  `sh tools/py -I tools/pipeline.py set <id> clean_pass=yes|no --why "<their answer>"`.
