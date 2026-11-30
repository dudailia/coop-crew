# Before the talk: install coop-crew the day before

The room Wi-Fi will be shared by everyone, and the install downloads about 280 MB, mostly a browser engine. Do it at home the
day before. It takes about 10 minutes, most of it downloads. Bring your laptop charged.

**The short version:** install Claude Code and sign in (row 5 below), then paste this one line in a terminal. It checks
everything else and tells you the fix for anything missing:

```
curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/bootstrap.sh | bash
```

You can [read the script](https://github.com/dudailia/coop-crew/blob/v1.2/bootstrap.sh) before you run it. It installs
no system software itself, only coop-crew and its packages inside `~/coop-crew`, and running it again is safe.

## 1. What to install

| You need | Check it with | Get it |
|---|---|---|
| A Mac, Linux (Ubuntu 22.04 or newer), or Windows with WSL (Ubuntu) | | Windows: `wsl --install` in PowerShell (admin), then restart |
| git | `git --version` | Mac: `xcode-select --install`. Ubuntu/WSL: `sudo apt install git` |
| Python 3.9 or newer | `python3 --version` | Mac: `xcode-select --install`. Ubuntu/WSL: `sudo apt install python3` |
| Node.js 18 or newer (22+ for the form filler) | `node --version` | nodejs.org, or `nvm install 22` |
| Claude Code, signed in on a **paid** Claude plan (Pro or Max) | `claude --version` | `curl -fsSL https://claude.ai/install.sh \| bash` (Windows: inside WSL), from [code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup). If it says `~/.local/bin` is not in your PATH, run the line it prints. Open a new terminal, run `claude` and follow the browser prompts to sign in; no API key is needed |

Then, in a terminal (on Windows: inside the WSL Ubuntu terminal), paste the one line:

```
curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/bootstrap.sh | bash
```

It ends with "coop-crew is installed", "Health check: 0 problems" and what to type next. Then:

```
cd ~/coop-crew && claude
```

**Or let Claude Code do it:** start `claude` in any folder and paste this sentence. Claude checks your computer, runs the
same script and explains each step; choose Yes when it asks to run a command whose explanation matches.

```
Set up coop-crew for me by following https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/SETUP-WITH-CLAUDE.md
```

By hand, the same install is `git clone https://github.com/dudailia/coop-crew && cd coop-crew && ./install.sh`.

When `claude` starts the first time in the folder, **accept the trust dialog**: the highlighted answer is "No, exit", so
press the down arrow to choose "Yes, I trust this folder", then Enter. The permissions and hook it lists are the crew's
allowed tools and its safety guard, and they only load in a trusted folder.

## 2. Check that it works

Inside Claude Code, in the `coop-crew` folder:

1. `/tour`: a 3-minute tour of the crew, in plain English.
2. `/crew-doctor`: the health check. It should end with `0 problem(s)`. A `WARN` line is a note, not a failure (for
   example "no profile yet" before `/setup`, or Mail not set up).
3. `/demo`: the crew runs on a made-up student, in about 5 minutes. It should end with `Submitted: 0. Sent: 0.` and open
   TODAY.html with one review pack. This uses your Claude plan, like any Claude Code session.

Short on time? `/demo --offline` runs the same demo without agents, in seconds, and needs no network. No Claude access
at all? Run it in a terminal instead:

```
python3 -I tools/demo.py run --offline
```

You do **not** need to run `/setup` before the talk. Bring your CV as a PDF: `/setup` starts from it and takes about 10
minutes (`/setup --full` runs the whole interview instead, about 30).

## 3. Common errors and fixes

| You see | Fix |
|---|---|
| The one line says `need` next to something | Do the fix printed under it, open a new terminal, paste the line again |
| `~/coop-crew already exists and is not a coop-crew folder` | Rename that folder (for example `mv ~/coop-crew ~/coop-crew-old`), paste the line again |
| `you changed coop-crew's own files here, so it is not updating them` | Not an error: your copy is used as it is. To get the release again, `cd ~/coop-crew && git stash` and paste the line again |
| `Python 3.9 or newer (you have 3.8...)` on Ubuntu 20.04 | Use Ubuntu 22.04 or newer. WSL: `wsl --install -d Ubuntu-24.04` in PowerShell |
| `Stopped: git is missing` / `python3 is missing` | Mac: `xcode-select --install`. Ubuntu/WSL: `sudo apt install git python3` |
| `Stopped: python3 is 3.8.x; 3.9 or newer is needed` | Install a newer Python (python.org, or `brew install python`), open a new terminal |
| `Stopped: python3 lacks sqlite3 or zoneinfo` | Ubuntu/WSL: `sudo apt install python3-full` |
| `Stopped: Node.js is missing` or `... is too old` | Install Node 22 from nodejs.org or `nvm install 22`, open a new terminal, run `./install.sh` again |
| `Skipping jev-job-search: it needs Node 22+` | Not an error: everything else works. Upgrade Node later and run `vendor/jev/install.sh` |
| Chromium download fails or hangs | Retry on another network: `npx playwright install chromium` (WSL: `npx playwright install --with-deps chromium`) |
| `./install.sh: Permission denied` | `bash install.sh` |
| `claude: command not found` | Install Claude Code: `curl -fsSL https://claude.ai/install.sh \| bash` ([code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup)). If it was installed already, `~/.local/bin` is missing from your PATH: `echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc`, then open a new terminal |
| `/demo` stops at permission prompts, or the safety hook seems off | Run `claude` in the folder and accept the trust dialog, then try again |
| `/demo` says your plan has no access | Claude Code needs a paid plan (Pro or Max). Use the offline demo above |
| `STOP: the kill switch is on` | Type `/crew-resume` |
| WSL is very slow | You cloned under `/mnt/c`. Clone again in your Linux home folder (`cd ~`) |
| Anything else | Run `/crew-doctor` and bring the output; we will fix it at the start |

Nothing in this setup sends an email or submits an application: the crew works in prepare mode, and nothing leaves your
laptop until you approve that exact item.
