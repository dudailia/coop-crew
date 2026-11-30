# What changed for workshop attendees (v1.2)

coop-crew v1.2 makes the first run shorter. The crew, its rules and its safety are unchanged: nothing is submitted or
sent until the student approves that exact item. Use this page to update the workshop write-up.

## The changes

| Before (v1.1) | Now (v1.2) |
|---|---|
| Install: `git clone ... && cd coop-crew && ./install.sh && claude` | One line, pinned to the release: `curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/bootstrap.sh \| bash`. It checks git, Python 3.9+, Node.js 18+ and Claude Code, prints the fix for anything missing (it installs no system software itself), installs into `~/coop-crew`, runs the health check and prints what to type next. Safe to run twice. The `git clone` route still works |
| | Or ask Claude: start `claude` and paste one sentence (below); Claude Code checks the computer, runs the same script and explains each step ([SETUP-WITH-CLAUDE.md](../../SETUP-WITH-CLAUDE.md)) |
| A full clone of the repository (22 MB of history) | Only the release (about 10 MB) |
| `/setup`: a 30-minute interview | `/setup` starts from the CV as a PDF, shows what it filled, and asks only what a CV cannot say: about 10 minutes. `/setup --full` keeps the whole interview |
| | `/tour`: a 3-minute plain-English tour (the agents, what a run does, the morning page, approving, the safety guard, prepare mode, `/stop`) |
| Nine commands | Ten: `/tour` added. The README, BEFORE-THE-TALK.md and slides 10 to 12 lead with the one line |

## Lines for the write-up

The install, as one line (macOS, Linux, or Windows inside WSL):

```
curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/bootstrap.sh | bash
```

The sentence to paste into Claude Code:

```
Set up coop-crew for me by following https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/SETUP-WITH-CLAUDE.md
```

or, in one line from a terminal: `claude "Set up coop-crew for me by following https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/SETUP-WITH-CLAUDE.md"`
(`claude "<prompt>"` starts an interactive session with that first prompt, per the Claude Code CLI reference).

Corrected lines (replacing the ones the fact-check marked wrong):

> - scout-web: finds roles on company job boards and in YC and VC portfolios. NUworks job-alert emails (and postings you
>   save into `data/nuworks-import/`) are read by the inbox agent. scout-nuworks is an optional NUworks browser reader,
>   off by default.
> - applicant, outreach: the applicant prepares each form and submits only the ids you approve. Outreach drafts emails
>   and LinkedIn notes; approved emails are sent by `tools/send_due.py` in their send window.
> - inbox, tracker: the inbox agent reads your mail without changing it (replies, deadlines, interview invites, NUworks
>   alerts). The tracker keeps TODAY.html, MORNING.md and tracker.html up to date.
> - Commands: add `/tour`, a 3-minute tour of the crew. `/setup` takes about 10 minutes from your CV (`/setup --full`
>   for the whole interview).
> - Requirements: macOS 13+, Ubuntu 22.04+, or Windows 10/11 through WSL (Ubuntu). Windows is supported but has not
>   been tested on a real Windows PC yet. You also need git, Python 3.9+ and Node.js 18+ (22+ for the form filler); the
>   one-line install checks them. Claude Code needs a paid Claude plan; coop-crew is tested on Pro and Max. The free
>   plan doesn't include Claude Code.
> - Install: install Claude Code (`curl -fsSL https://claude.ai/install.sh | bash`), run `claude` and sign in. Then
>   paste the one line above. It downloads about 290 MB (10 MB of coop-crew, the rest mostly the browser engine that
>   makes resume PDFs) and uses about 700 MB of disk, so do it the day before. On home Wi-Fi it took under a minute.
> - The offline demo needs no Claude account: after the one line, `cd ~/coop-crew && python3 -I tools/demo.py run
>   --offline`, then open the `demo/TODAY.html` it prints. It shows the morning page, a review pack and the one-page
>   resume for a made-up student, using saved job boards and fixed rules in place of the agents.
> - In a 20-minute hands-on segment, students who installed the day before can run `/tour`, `/crew-doctor` and `/demo
>   --offline`, and finish the 10-minute `/setup` from their CV. Installing in the room is the slow part: about 290 MB
>   per laptop over shared Wi-Fi.

## What attendees should bring

- A laptop with the one line already run (BEFORE-THE-TALK.md), and Claude Code signed in on a paid plan.
- Their CV as a PDF, for `/setup`.
- On Windows: WSL with Ubuntu 22.04 or newer, and the install run inside it.
