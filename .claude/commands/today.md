---
description: Open today's pages. TODAY.html (review packs, numbered), MORNING.md and needs-reply.html.
disable-model-invocation: true
allowed-tools: Bash(sh tools/py -I tools/today.py)
---
!`sh tools/py -I tools/today.py`

Show the student, in a short summary: the numbered items above (the same numbers as TODAY.html), what needs them first
from MORNING.md (questions, replies, deadlines), how many packs wait for review, and the commands: `/approve <numbers>`
for what is right (for example `/approve 3`, or several: `/approve 3 5`), `/skip <numbers>` for the rest. Full ids work
too. If the items listed are from the last /demo, say plainly that they are practice items that can't be approved.
The output above says which pages it opened in their browser.
