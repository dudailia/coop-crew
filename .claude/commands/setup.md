---
description: Set up coop-crew for you, starting from your CV as a PDF (about 10 minutes), then a dry run. /setup --full runs the whole interview instead.
argument-hint: "[--full]"
disable-model-invocation: true
allowed-tools: Bash(sh tools/py -I tools/crew_doctor.py:*)
---
!`sh tools/py -I tools/crew_doctor.py --install || true`

Run the **onboarder** subagent to set up the student's profile. The student typed: `/setup $ARGUMENTS`.
- If that contains `--full`, pass it: "Run the full /setup interview, one group at a time, and finish with
  setup_finish.py --show, the two student-only switches, and the dry run."
- Otherwise pass it: "Run the quick /setup from the student's CV (four rounds), and finish with setup_finish.py --show,
  the two student-only switches, and the dry run. Switch to the full interview if the student has no CV or asks."

The health check above is for context: if anything is marked FAIL, tell the student the fix first.

The onboarder asks one round (or group) at a time and stops after each: show the student its questions as they are, and send
their answers back to the same onboarder (resume it) until it reports the dry run.

When the onboarder is done, tell the student, in a few lines:
- the profile summary it showed, and that they can reply with any correction (send corrections to the onboarder; a
  reply like "confirmed" needs nothing more, so just acknowledge it);
- their profile is in `profile/` (private, never committed);
- the dry run result (submits 0, sends 0). Its packs in `logs/dry-run/` are practice copies on sample roles: they
  cannot be approved, and `/approve` only ever acts on packs in TODAY.html after `/run`;
- the next step: `/run` for a first real cycle, then `/today`.
