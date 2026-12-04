# Changelog

What changed in each release. Dates are when the release was published.

## v1.2 (30 November 2026)

A smoother first run for the workshop. The crew, its rules and its safety are unchanged: nothing is submitted or sent
until the student approves that exact item.

- **One-line install**, pinned to the release: `curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/bootstrap.sh | bash`.
  `bootstrap.sh` checks git, Python 3.9+, Node.js 18+ (22+ for the form filler) and Claude Code, and prints the fix for
  anything missing for macOS, Linux or WSL (it installs no system software itself). It downloads only the release (about
  10 MB, with one retry) into `~/coop-crew` or updates the copy there, runs `./install.sh` and the health check, and
  prints what to type next, including the folder trust prompt. Running it again changes nothing that is right; it never
  touches a folder that is not coop-crew, files you changed, or commits of your own. `--check` only checks.
- **"Just ask Claude"**: `SETUP-WITH-CLAUDE.md` is a guide Claude Code follows when a student pastes one sentence; it
  checks the computer, reads and runs the bootstrap, and explains each step. `claude "<sentence>"` starts it in one line.
- **`/setup` starts from the CV**: it reads the PDF, shows what it filled (contact details, program, every fact line),
  and asks only what a CV cannot say: co-op dates, sourcing mode, work authorization, targets, then rules with defaults.
  About 10 minutes; `/setup --full` keeps the whole interview. A CV path dragged into the terminal (spaces escaped)
  now works.
- **`/tour`**: a 3-minute plain-English tour of the agents, a run, the morning page, approving, the guard, prepare mode
  and `/stop`.
- The offline demo's summary counts every kept role ("3 kept, 2 dropped. Of the kept: 1 ready for review, ...").
- The README quickstart, GUIDE.md, BEFORE-THE-TALK.md and slides 10 to 12 lead with the one line;
  `docs/talk/WORKSHOP-WRITEUP-CHANGES.md` lists what changed for attendees.

**Fixes (4 December 2026; the v1.2 tag now points at them, found on a fresh v1.2 install):**

- **`/approve`, `/skip` and `/crew-resume` work.** Their tool now runs as part of the command the student types (each
  command's `allowed-tools` line), before the model sees anything. Before, in auto mode, Claude Code handed that line to
  the model, and the guard rightly blocked the model from approving, skipping or resuming, so the commands never worked.
  Every command with an inline line (`/today`, `/stop`, `/demo`, `/setup`, `/crew-doctor`, `/run`) now runs it the
  same way in every permission mode.
- **Still only the student approves, skips or resumes.** The model cannot start those three commands
  (`disable-model-invocation`), and the guard blocks its Skill calls to them, its runs of the approve, skip and resume
  tools, renaming or deleting a stop file, writing `APPROVE.txt`, and editing the command files. Tests prove each.
- **`/crew-resume` works while the kill switch is on.** It removes every stop file (`STOP` in the folder, `demo/STOP`,
  `~/STOP-AGENTS`) and says which ones it removed.
- **Item numbers.** `/today`, TODAY.html and MORNING.md number every item. `/approve 3`, `/skip 4` and several at once
  (`/approve 3 5`) take those numbers, as well as full ids. A number never changes or comes back, so a number from an
  older page cannot land on a different item. Before your first `/run`, `/today` also lists the last `/demo`'s numbered
  items, marked as practice.
- **Demo items can't be approved or skipped**, by number or by id, and `/approve` says so plainly.
- CI also runs the one-line install twice on Ubuntu 22.04, Ubuntu 24.04 and macOS.

## v1.1 (23 November 2026)

Easier to start, easier to watch, the same crew. No change to what the crew does or to any safety rule.

- **A smooth demo.** `tools/record_demo.mjs` now records frame by frame: every frame is a screenshot at a computed
  scroll position, so the pages move at one constant speed with no jumps and no repeated frames. `demo.mp4` (attached
  to the release) is 1280x720, 30 fps, 60 s. The README GIF is 960x540, 15 fps, 14 s, a seamless loop under 8 MB, with
  large captions. Both come from the offline demo, so only the made-up student and companies appear.
- **A new README**: a banner, badges, a three-step quickstart at the top, a diagram of how the agents hand off, an FAQ,
  "Using this at another school" (what to change without NUworks), and the advanced sections folded away.
- **CI.** Every push and pull request runs `./install.sh`, the Python tests on Python 3.9 and 3.13, the NUworks server
  tests and the personal-data scan (`.github/workflows/tests.yml`).
- **Template repository and Discussions.** "Use this template" starts your own copy; questions go to Discussions, and
  the issue form links there.
- **A social preview image** (`docs/social-preview.png`, 1280x640) and the README banner, both drawn from HTML in
  `docs/img/src/` by `tools/render_art.mjs`.
- `/setup` accepts a summer cycle, for a summer internship at another school.
- `/setup`, from the new-student test: it explains that NUworks alert emails are read from Mail and only saved
  postings go in `data/nuworks-import/`, and it writes email regions from the student's own cities only (a template
  city no longer slips in).
- The project's Claude Code settings turn off the co-author and pull request attribution lines Claude Code adds by
  default (`attribution` in `.claude/settings.json`).
- The commit history was rewritten to drop those co-author lines from earlier commit messages. Every commit keeps its
  author, dates and files; only the hashes changed. The `v1.0` tag points to the rewritten v1.0 commit.

## v1.0 (21 November 2026)

The first public release: twelve agents, six skills and nine commands; TODAY.html with review packs; prepare mode by
default, approvals only from the student, the guard hook, the kill switch and the facts checker; NUworks only through
the student's own job-alert emails and saved postings, with the browser reader off; the Northeastern rules; the talk
materials. Details in [docs/releases/v1.0.md](docs/releases/v1.0.md).
