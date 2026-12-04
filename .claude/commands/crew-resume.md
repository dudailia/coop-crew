---
description: Kill switch OFF. Removes every stop file (STOP in this folder and ~/STOP-AGENTS). Jobs and schedules may run again.
disable-model-invocation: true
allowed-tools: Bash(sh tools/py -I tools/killswitch.py resume)
---
!`sh tools/py -I tools/killswitch.py resume`

The student's command ran the kill switch tool itself (line above). Tell the student exactly what it says: which stop
files it removed (STOP in this folder, ~/STOP-AGENTS), or that it was not on, or which file it could not remove. Nothing
restarts by itself except installed schedules at their next time; a new cycle starts with /run. Never turn the kill
switch off yourself (the guard blocks it); if there is no result line above, tell the student to type /crew-resume again.
