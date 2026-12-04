#!/usr/bin/env bash
# coop-crew bootstrap: from nothing to a working install with one line, on macOS, Linux, or Windows inside WSL:
#
#   curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/v1.2/bootstrap.sh | bash
#
# Read it before you run it: https://github.com/dudailia/coop-crew/blob/v1.2/bootstrap.sh
#
# What it does, in order:
#   1. Checks git, Python 3.9+, Node.js 18+ (22+ for the form filler) and Claude Code. For anything missing it prints the
#      fix for your system and stops. It never installs system software itself.
#   2. Downloads coop-crew v1.2 (that release only, about 10 MB) into ~/coop-crew with git, or updates the copy already there. Your own files (profile/,
#      assets/, data/, out/, logs/) are never touched, and if you changed coop-crew's files it leaves them as they are.
#   3. Runs ./install.sh in that folder: the Node packages and Playwright's Chromium (about 280 MB, mostly the browser
#      that makes the resume PDFs), then the health check.
#   4. Prints exactly what to type next.
# It is safe to run again: a second run updates and re-checks, and changes nothing that is already right.
#
#   ... | bash -s -- --check     only step 1: check what is installed, change nothing
# Environment: COOP_CREW_DIR (default ~/coop-crew), COOP_CREW_REF (default v1.2: a release tag or a branch).
# The whole script is one function called on the last line, so a download cut off half way runs nothing.

coop_crew_bootstrap() {
  set -uo pipefail
  local REF="${COOP_CREW_REF:-v1.2}"
  local REPO="${COOP_CREW_REPO:-https://github.com/dudailia/coop-crew.git}"
  local DIR="${COOP_CREW_DIR:-$HOME/coop-crew}"
  local CHECK_ONLY=0
  [ "${1:-}" = "--check" ] && CHECK_ONLY=1

  local B='' R='' G='' Y='' N=''
  if [ -t 1 ]; then B=$'\033[1m'; R=$'\033[31m'; G=$'\033[32m'; Y=$'\033[33m'; N=$'\033[0m'; fi
  say()  { printf '%s\n' "$*"; }
  section() { printf '\n%s%s%s\n' "$B" "$*" "$N"; }
  ok()   { printf '  %sok%s    %s\n' "$G" "$N" "$*"; }
  note() { printf '  %snote%s  %s\n' "$Y" "$N" "$*"; }
  miss() { printf '  %sneed%s  %s\n' "$R" "$N" "$*"; }
  fix()  { printf '        %s\n' "$@"; }
  tilde() { case "$1" in "$HOME"/*) printf '~/%s' "${1#"$HOME"/}" ;; *) printf '%s' "$1" ;; esac; }

  # ---- 1. which system ----
  local OS
  case "$(uname -s)" in
    Darwin) OS=macos ;;
    Linux) if grep -qi microsoft /proc/version 2>/dev/null; then OS=wsl; else OS=linux; fi ;;
    MINGW*|MSYS*|CYGWIN*)
      say "This is Git Bash on Windows. On Windows, coop-crew installs from PowerShell (no WSL needed):"
      fix "1. Open PowerShell (Start menu, type PowerShell)." \
          "2. Paste:  irm https://raw.githubusercontent.com/dudailia/coop-crew/windows-native/install.ps1 | iex" \
          "(It still works inside WSL too: open Ubuntu and paste the same curl line there.)"
      return 1 ;;
    *) say "coop-crew runs on macOS, Linux, or Windows inside WSL. This system ($(uname -s)) is not one of them."; return 1 ;;
  esac
  local SHELL_RC="~/.bashrc"
  case "${SHELL:-}" in */zsh) SHELL_RC="~/.zshrc" ;; esac

  section "coop-crew setup: checking your computer ($OS)"
  local MISSING=0 CLAUDE=yes NODE_MAJOR=0

  # macOS: without the Command Line Tools, /usr/bin/git and /usr/bin/python3 are stubs that open an installer window.
  local CLT=yes
  if [ "$OS" = macos ] && ! xcode-select -p >/dev/null 2>&1; then CLT=no; fi
  usable() {  # usable <command>: on PATH, and not a macOS stub without the Command Line Tools
    local p; p="$(command -v "$1" 2>/dev/null)" || return 1
    [ "$CLT" = no ] && [ "$p" = "/usr/bin/$1" ] && return 1
    return 0
  }
  apt_fix() { fix "Type this, then your Ubuntu password when it asks (the letters do not show as you type):" "  sudo apt update && sudo apt install -y $*"; }

  # git
  if usable git; then ok "git $(git --version | awk '{print $3}')"
  else
    MISSING=1; miss "git, to download coop-crew"
    if [ "$OS" = macos ]; then fix "Type  xcode-select --install  and click Install in the window that opens (about 5 to 10 minutes)." \
                                   "It gives you git and Python 3 together."
    else apt_fix git; fi
  fi

  # Python 3.9+ with sqlite3 and zoneinfo
  if usable python3; then
    local PYV; PYV="$(python3 -c 'import platform; print(platform.python_version())' 2>/dev/null)"
    if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
      MISSING=1; miss "Python 3.9 or newer (you have $PYV)"
      if [ "$OS" = macos ]; then fix "Install the latest Python from https://www.python.org/downloads/ (or  brew install python), then open a new terminal."
      else fix "Ubuntu 20.04 comes with Python 3.8, which is too old. Use Ubuntu 22.04 or newer." \
               "On Windows, in PowerShell:  wsl --install -d Ubuntu-24.04 , then run this line in that Ubuntu."; fi
    elif ! python3 -c 'import sqlite3, zoneinfo' 2>/dev/null; then
      MISSING=1; miss "Python $PYV is missing parts coop-crew uses (sqlite3 or zoneinfo)"
      if [ "$OS" = macos ]; then fix "Install Python from https://www.python.org/downloads/, then open a new terminal."
      else apt_fix python3-full; fi
    else ok "Python $PYV"; fi
  else
    MISSING=1; miss "Python 3.9 or newer"
    if [ "$OS" = macos ]; then
      if [ "$CLT" = no ]; then fix "The same  xcode-select --install  as for git gives you Python 3."
      else fix "Install Python from https://www.python.org/downloads/, then open a new terminal."; fi
    else apt_fix python3; fi
  fi

  # Node.js 18+ (22+ for the form filler)
  if command -v node >/dev/null 2>&1; then
    NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
    if [ "$NODE_MAJOR" -lt 18 ]; then
      MISSING=1; miss "Node.js 18 or newer (you have $(node -v))"
    elif [ "$NODE_MAJOR" -lt 22 ]; then
      ok "Node.js $(node -v)"
      note "Node.js 22 or newer adds the form filler. Without it, applications are review packs you submit by hand."
    else ok "Node.js $(node -v)"; fi
  else
    MISSING=1; miss "Node.js 18 or newer (22 recommended)"
  fi
  if [ "$NODE_MAJOR" -lt 18 ]; then
    if [ "$OS" = macos ]; then fix "Download the LTS installer from https://nodejs.org and open it (or  brew install node), then open a new terminal."
    else fix "Install it with nvm, the Node version manager (no password needed):" \
             "  curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash" \
             "then open a new terminal and type  nvm install 22"; fi
  fi

  # Claude Code: not needed to install coop-crew, needed to use the crew
  if command -v claude >/dev/null 2>&1; then ok "Claude Code $(claude --version 2>/dev/null | awk '{print $1}')"
  elif [ -x "$HOME/.local/bin/claude" ]; then
    CLAUDE=path; note "Claude Code is installed but your terminal cannot find it yet (~/.local/bin is not in your PATH)."
    fix "Type this, then open a new terminal:" "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> $SHELL_RC"
  else
    CLAUDE=no; note "Claude Code is not installed. coop-crew installs without it, but the crew runs inside it."
    fix "Install it:  curl -fsSL https://claude.ai/install.sh | bash" \
        "then open a new terminal, type  claude  and sign in in the browser. It needs a paid Claude plan (Pro or Max)."
  fi

  if [ "$MISSING" = 1 ]; then
    section "Fix the lines marked need above, open a new terminal, and paste the same line again."
    say "It picks up where it stopped. Nothing was downloaded or changed."
    return 1
  fi
  if [ "$CHECK_ONLY" = 1 ]; then
    section "Everything coop-crew needs to install is here."
    [ "$CLAUDE" = yes ] || say "Fix the Claude Code note above before you use the crew."
    return 0
  fi

  # ---- 2. download or update coop-crew ----
  case "$DIR" in /mnt/[a-z]/*) note "$DIR is on the Windows drive, where WSL is very slow. Use your Linux home folder: unset COOP_CREW_DIR." ;; esac
  section "Getting coop-crew $REF into $(tilde "$DIR")"
  if [ ! -e "$DIR" ]; then
    # Only the release itself (about 10 MB), not the whole history; one retry for a flaky network.
    local TRY
    for TRY in 1 2; do
      if git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$REF" "$REPO" "$DIR"; then break; fi
      rm -rf "$DIR"
      if [ "$TRY" = 2 ]; then
        say "${R}Could not download coop-crew $REF.${N} Check your internet connection and paste the line again."; return 1
      fi
      note "the download was interrupted; trying once more"
    done
    ok "downloaded"
  elif [ ! -d "$DIR/.git" ] || [ ! -f "$DIR/tools/crew_doctor.py" ]; then
    say "${R}$(tilde "$DIR") already exists and is not a coop-crew folder.${N} Nothing was changed."
    fix "Rename or move that folder, then paste the line again. Or choose another place:" \
        "  curl -fsSL https://raw.githubusercontent.com/dudailia/coop-crew/$REF/bootstrap.sh | COOP_CREW_DIR=~/somewhere-else bash"
    return 1
  else
    local ORIGIN LS=""; ORIGIN="$(git -C "$DIR" remote get-url origin 2>/dev/null || true)"
    if ! printf '%s' "$ORIGIN" | grep -qi 'dudailia/coop-crew'; then
      note "this copy comes from ${ORIGIN:-no remote}, not dudailia/coop-crew: using it as it is, not updating it."
    elif [ -n "$(git -C "$DIR" status --porcelain --untracked-files=no 2>/dev/null)" ]; then
      note "you changed coop-crew's own files here, so it is not updating them. Using your copy as it is:"
      git -C "$DIR" status --short --untracked-files=no | sed 's/^/          /'
    elif ! LS="$(git -C "$DIR" ls-remote origin "refs/tags/$REF" "refs/heads/$REF" 2>/dev/null)"; then
      note "could not reach GitHub to check for updates. Using the copy you have."
    elif [ -z "$LS" ]; then
      say "${R}coop-crew has no version called $REF.${N} Nothing was changed."; return 1
    else
      # A shallow copy (the default) fetches only what it needs; a full clone is left a full clone.
      local DEPTH=() BEFORE TARGET; BEFORE="$(git -C "$DIR" rev-parse HEAD)"
      [ "$(git -C "$DIR" rev-parse --is-shallow-repository 2>/dev/null)" = true ] && DEPTH=(--depth 1)
      case "$LS" in
        *refs/tags/*)
          git -C "$DIR" fetch --quiet ${DEPTH[@]+"${DEPTH[@]}"} origin "+refs/tags/$REF:refs/tags/$REF" || {
            note "could not download the update. Using the copy you have."; LS=""; }
          if [ -n "$LS" ]; then
            TARGET="$(git -C "$DIR" rev-parse "refs/tags/$REF^{commit}")"
            [ "$BEFORE" = "$TARGET" ] || git -C "$DIR" -c advice.detachedHead=false checkout --quiet "$TARGET"
          fi ;;
        *)
          [ "${#DEPTH[@]}" -gt 0 ] && DEPTH=(--depth 50)
          git -C "$DIR" fetch --quiet ${DEPTH[@]+"${DEPTH[@]}"} origin "+refs/heads/$REF:refs/remotes/origin/$REF" || {
            note "could not download the update. Using the copy you have."; LS=""; }
          if [ -n "$LS" ]; then
            TARGET="$(git -C "$DIR" rev-parse "refs/remotes/origin/$REF")"
            if [ "$BEFORE" = "$TARGET" ]; then :
            elif git -C "$DIR" merge-base --is-ancestor "$BEFORE" "$TARGET" 2>/dev/null; then
              git -C "$DIR" checkout --quiet -B "$REF" "$TARGET"
            else note "this copy has commits of your own that $REF does not have; keeping your copy."; fi
          fi ;;
      esac
      if [ -n "$LS" ]; then
        if [ "$BEFORE" = "$(git -C "$DIR" rev-parse HEAD)" ]; then ok "already up to date ($REF)"; else ok "updated to $REF"; fi
      fi
    fi
  fi

  # ---- 3. install and health check ----
  section "Installing (the first time downloads about 280 MB, so it can take a few minutes)"
  if [ "$OS" != macos ]; then
    say "On Linux, Chromium needs a few system libraries. If they are missing, Playwright asks for your password to install"
    say "them with apt (sudo). That is the only system change; press Ctrl-C at the password prompt to stop the install instead."
  fi
  local LOG; LOG="$(mktemp "${TMPDIR:-/tmp}/coop-crew-install.XXXXXX")"
  if ! ( cd "$DIR" && COOP_BOOTSTRAP=1 ./install.sh </dev/null ) 2>&1 | tee "$LOG"; then
    section "${R}The install stopped.${N} The line starting with \"Stopped:\" above says why."
    say "Common errors and their fixes: https://github.com/dudailia/coop-crew/blob/$REF/docs/talk/BEFORE-THE-TALK.md#3-common-errors-and-fixes"
    say "Fix it and paste the same line again. Full log: $LOG"
    return 1
  fi
  local PROBLEMS; PROBLEMS="$(grep -Eo '^[0-9]+ problem\(s\)' "$LOG" | tail -1 | grep -Eo '^[0-9]+')"
  mkdir -p "$DIR/logs" && mv "$LOG" "$DIR/logs/bootstrap.log"
  if [ "${PROBLEMS:-1}" != 0 ]; then
    section "${R}The health check found ${PROBLEMS:-some} problem(s).${N} Each FAIL line above gives its fix."
    say "Fix them and paste the same line again. Log: $(tilde "$DIR")/logs/bootstrap.log"
    return 1
  fi

  # ---- 4. what to type next ----
  local D; D="$(tilde "$DIR")"
  section "${G}coop-crew is installed${N}${B} in $D. Health check: 0 problems (a WARN line is a note, not a problem)."
  if [ "$CLAUDE" != yes ]; then
    say ""
    say "First, Claude Code: follow the note under \"checking your computer\" above, then open a new terminal."
    say "No Claude plan yet? You can still see the crew work on a made-up student:  cd $D && python3 -I tools/demo.py run --offline"
  fi
  cat <<EOF

${B}Next, type these:${N}

  1.  cd $D && claude

  2.  Claude Code asks "Is this a project you created or one you trust?". The highlighted answer is "No, exit":
      press the down arrow once to choose "Yes, I trust this folder", then press Enter.
      (Trusting the folder turns on the crew's commands, its allowed tools and its safety guard.)

  3.  Then type, one at a time:
        /tour             a 3-minute tour: the agents, the morning page, what approving means
        /demo --offline   the crew on a made-up student, in a few seconds
        /setup            make it yours: about 10 minutes, starting from your CV as a PDF

Nothing is submitted or sent until you approve that exact item.
EOF
  return 0
}

coop_crew_bootstrap "$@"
