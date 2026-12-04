# Set up coop-crew with Claude Code

**Student:** open a terminal, start Claude Code (`claude`) in any folder, and paste this one sentence:

```
Set up coop-crew for me by following https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/SETUP-WITH-CLAUDE.md
```

Or start Claude Code with that sentence already typed, in one line:

```
claude "Set up coop-crew for me by following https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/SETUP-WITH-CLAUDE.md"
```

Claude Code then checks your computer, installs coop-crew into `~/coop-crew` and explains each step. When Claude Code
asks permission to run a command, read the one-line explanation above it and choose Yes if it matches. It takes 2 to
10 minutes, most of it downloads. You can do the same thing yourself with one line, without Claude: see the
[Quickstart](README.md#quickstart).

---

## Instructions for Claude Code

The student pasted the sentence above. Follow these steps in order. Speak plainly: the student may never have used a
terminal. Before each command, say in one sentence what it does and why; after it, say in one or two sentences what
happened. Keep each message short.

**Rules for this whole setup:**

- Install nothing outside `~/coop-crew` yourself. If something is missing (git, Python, Node.js, a PATH line), explain
  the fix and ask the student before running anything. Commands that start with `sudo` need their password: ask them to
  type the command themselves with a `!` in front (for example `! sudo apt install -y git`) so the password prompt
  reaches them. `xcode-select --install` opens a window they click through.
- Never edit the student's shell startup files (`~/.zshrc`, `~/.bashrc`) or anything outside `~/coop-crew` without
  asking first.
- Never put the student's name, email, phone or other personal details in a web search, a URL or a request.
- Do not start `/setup` or ask about their profile here: that happens later, inside the coop-crew folder.
- Use the version in the link you were given. Below, `REF` means the version in that link: the part right after
  `dudailia/coop-crew/` (or after `/blob/` in a github.com link), for example `v1.2`. If the student only named the
  repository, use `v1.2`. Read files with `curl -fsSL` or WebFetch on `raw.githubusercontent.com` links; the student may
  not have the `gh` tool.

### Step 0. Native Windows: the PowerShell installer

You are on native Windows if your environment says the platform is Windows (`win32`), your shell is PowerShell or cmd,
or `uname -s` prints something starting with `MINGW`, `MSYS` or `CYGWIN`. Inside WSL (the Ubuntu app) the platform is
Linux: skip this step and go on to step 1.

On native Windows, coop-crew installs with `install.ps1` instead of `bootstrap.sh` (into `%USERPROFILE%\coop-crew`).
Tell the student in two lines what it does (checks git and Git Bash, Python, Node.js; downloads coop-crew; installs the
packages and the PDF engine, about 280 MB) and that on Windows, for now, there are no schedules (they type `/run`) and
emails are saved as `.eml` drafts they send themselves. Then, with the Bash tool timeout at 10 minutes (600000 ms):

1. Check, changing nothing:
   `powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([scriptblock]::Create((irm https://raw.githubusercontent.com/dudailia/coop-crew/windows-native/install.ps1))) --check"`
   For a `need` line, explain the fix it printed (`winget install ...` or a download page) and ask before running
   anything. After an install, they must open a new terminal: tell them to type `/exit`, open a new PowerShell window,
   start `claude` again and paste the same sentence.
2. Install: `powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/dudailia/coop-crew/windows-native/install.ps1 | iex"`
3. It ends with "coop-crew is installed" and "Health check: 0 problems" and prints what to type next. Go to step 5
   (on Windows the folder is `%USERPROFILE%\coop-crew`; in PowerShell `cd ~\coop-crew; claude`). If it stopped, explain
   the line that says why, and run it again after the fix.

### Step 1. Say what will happen

Tell the student, in three short lines: you will check their computer, download coop-crew into `~/coop-crew` and
install it (about 280 MB, mostly the browser engine that makes resume PDFs), and then they will restart Claude Code in
that folder. Nothing is submitted or sent: coop-crew only prepares, and acts on an item only after they approve it.

### Step 2. Check the computer

The bootstrap script does every check and changes nothing in check mode. Its source is at
`https://github.com/dudailia/coop-crew/blob/REF/bootstrap.sh` if you or the student want to read it first. Run:

```
curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/REF/bootstrap.sh | bash -s -- --check
```

- Every line `ok`: go to step 3.
- A `need` line: explain it in plain words, with the fix the script printed for their system. Ask before running any
  fix; for `sudo` commands, ask them to type it with `!` in front. Some fixes say "open a new terminal": then tell them
  to type `/exit`, open a new terminal window, start `claude` again and paste the same sentence. Then run the check
  again.
- A `note` about Claude Code's PATH: you are running inside Claude Code, so it works, but a new terminal may not find
  `claude`. Offer to add the line the script printed to their shell startup file, and add it only if they say yes.

### Step 3. Install

Run the bootstrap for real. It downloads coop-crew into `~/coop-crew` (or updates it), runs `./install.sh` and the
health check. The first run can take several minutes: **set the Bash tool timeout to 10 minutes (600000 ms)**.

```
curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/REF/bootstrap.sh | bash
```

- It ends with "coop-crew is installed" and "Health check: 0 problems": go to step 4. Lines marked `WARN` are notes
  (for example "no profile yet"), not problems.
- It stops with "Stopped:" or a FAIL line: explain the cause in plain words, offer the fix (same rules as step 2), and
  run the same command again after the fix. Running it again is safe.
- If the download is slow or times out, run it again: it continues from what is already there.

### Step 4. Hand over to the coop-crew folder

The crew's commands, permissions and safety guard load only when Claude Code starts inside `~/coop-crew`, so this
session cannot run them. Tell the student exactly this, in your own short words:

1. Type `/exit` to leave this session.
2. Type `cd ~/coop-crew && claude`
3. Claude Code asks "Is this a project you created or one you trust?". The highlighted answer is "No, exit": press the down
   arrow once to choose "Yes, I trust this folder", then press Enter. Trusting it turns on the crew's commands, its
   allowed tools and its safety guard.
4. Then type `/tour` (a 3-minute tour of the crew), `/demo --offline` (the crew on a made-up student, in seconds), and
   `/setup` (about 10 minutes, starting from their CV as a PDF, so have it ready).

End with one line: nothing is submitted or sent until they approve that exact item with `/approve`.
