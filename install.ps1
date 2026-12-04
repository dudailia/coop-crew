# coop-crew installer for Windows (native: Claude Code installed with PowerShell, no WSL needed).
#
# One line, in PowerShell (downloads coop-crew into your home folder, then installs it):
#   irm https://raw.githubusercontent.com/dudailia/coop-crew/windows-native/install.ps1 | iex
# Or, in a coop-crew folder you already have:
#   powershell -ExecutionPolicy Bypass -File install.ps1            install
#   powershell -ExecutionPolicy Bypass -File install.ps1 --check    only check what is installed, change nothing
#
# What it does, in order:
#   1. Checks git and Git Bash (Git for Windows), Python 3.9+ (python3, then py -3, then python: the first that really
#      runs), Node.js 18+ and Claude Code. For anything missing it prints the fix and stops. It never installs system
#      software itself.
#   2. Downloads coop-crew with git into %USERPROFILE%\coop-crew, or updates the copy already there (run from a coop-crew
#      folder, it installs that folder). Your own files (profile, assets, data, out, logs) are never touched.
#   3. Installs the Node packages, Playwright's Chromium (the PDF engine for resumes, about 280 MB), and the time zone
#      data Python lacks on Windows (the tzdata package, into vendor\python). Then the health check (/crew-doctor).
#   4. Prints exactly what to type next.
# On Windows, for now: no schedules (you type /run each day) and email is never sent for you (approved emails are saved
# as .eml drafts in data\outbox that you send yourself). The form filler (jev-job-search) is not installed on Windows yet:
# applications are review packs you submit by hand.
# Safe to run again: a second run updates and re-checks, and changes nothing that is already right.
# Environment: COOP_CREW_DIR (default %USERPROFILE%\coop-crew), COOP_CREW_REF (a tag or branch), COOP_CREW_REPO.
# The whole script is one function called on the last lines, so a download cut off half way runs nothing, and it never
# closes your PowerShell window.

function Install-CoopCrew {
  param([string[]]$Arguments)
  $ErrorActionPreference = 'Continue'
  $checkOnly = ($Arguments -contains '--check') -or ($Arguments -contains '-Check')
  $ref = if ($env:COOP_CREW_REF) { $env:COOP_CREW_REF } else { 'windows-native' }
  $repo = if ($env:COOP_CREW_REPO) { $env:COOP_CREW_REPO } else { 'https://github.com/dudailia/coop-crew.git' }

  function Say([string]$t) { Write-Host $t }
  function Section([string]$t) { Write-Host ''; Write-Host $t -ForegroundColor White }
  function Ok([string]$t) { Write-Host '  ok    ' -ForegroundColor Green -NoNewline; Write-Host $t }
  function Note([string]$t) { Write-Host '  note  ' -ForegroundColor Yellow -NoNewline; Write-Host $t }
  function Miss([string]$t) { Write-Host '  need  ' -ForegroundColor Red -NoNewline; Write-Host $t }
  function Fix([string]$t) { Write-Host "        $t" }
  # Runs a program and returns its exit code; its output goes to the screen unless -Quiet. Never throws.
  function Run-Native([string]$exe, [string[]]$argv, [switch]$Quiet) {
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return 127 }
    try {
      if ($Quiet) { & $exe @argv *> $null } else { & $exe @argv 2>&1 | ForEach-Object { Write-Host "    $_" } }
      return $LASTEXITCODE
    } catch { return 1 }
  }
  function Out-Native([string]$exe, [string[]]$argv) {
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return $null }
    try { $o = & $exe @argv 2>$null; if ($LASTEXITCODE -eq 0) { return (($o | Out-String).Trim()) } } catch { }
    return $null
  }

  $onWindows = ($env:OS -eq 'Windows_NT')
  if (-not $onWindows) {
    Say 'This installer is for Windows. On macOS or Linux, use the one-line install (bootstrap.sh) or ./install.sh.'
    return 1
  }
  Section 'coop-crew setup: checking your computer (Windows)'
  $missing = $false

  # git, and Git Bash: Claude Code runs its Bash tool, hooks and commands in Git Bash, and coop-crew's guard needs it
  $git = Get-Command git -ErrorAction SilentlyContinue
  $bash = $null
  if ($git) {
    Ok ('git ' + ((Out-Native 'git' @('--version')) -replace '^git version ', ''))
    $cands = @($env:CLAUDE_CODE_GIT_BASH_PATH,
               (Join-Path (Split-Path (Split-Path $git.Source)) 'bin\bash.exe'),
               (Join-Path (Split-Path (Split-Path (Split-Path $git.Source))) 'bin\bash.exe'),
               (Join-Path $env:ProgramFiles 'Git\bin\bash.exe'))
    foreach ($c in $cands) { if ($c -and (Test-Path -LiteralPath $c -PathType Leaf)) { $bash = $c; break } }
  } else {
    $missing = $true; Miss 'git (Git for Windows), to download coop-crew'
  }
  if ($bash) { Ok "Git Bash ($bash)" }
  else {
    $missing = $true; Miss 'Git Bash (comes with Git for Windows). Claude Code and the safety guard need it.'
  }
  if (-not $git -or -not $bash) {
    Fix 'Type this, then open a new PowerShell window:  winget install --id Git.Git -e'
    Fix 'or download it from https://git-scm.com/download/win'
  }

  # Python 3.9+: the first of python3, py -3, python that really runs (python3 is often a Microsoft Store stub)
  $py = $null
  foreach ($name in 'python3', 'py -3', 'python') {
    $cand = @($name -split ' ')
    if (-not (Get-Command $cand[0] -ErrorAction SilentlyContinue)) { continue }
    $pre = @($cand | Select-Object -Skip 1)
    $code = Run-Native $cand[0] ($pre + @('-c', 'import sys, sqlite3; sys.exit(0 if sys.version_info >= (3, 9) else 1)')) -Quiet
    if ($code -eq 0) { $py = $cand; break }
  }
  if ($py) {
    $pyPre = @($py | Select-Object -Skip 1)
    $pyv = Out-Native $py[0] ($pyPre + @('-c', 'import platform; print(platform.python_version())'))
    Ok "Python $pyv ($($py -join ' '))"
  } else {
    $missing = $true; Miss 'Python 3.9 or newer'
    Fix 'Type this, then open a new PowerShell window:  winget install --id Python.Python.3.13 -e'
    Fix 'or install it from https://www.python.org/downloads/windows/ (tick "Add python.exe to PATH").'
  }

  # Node.js 18+
  $nodeMajor = 0
  if (Get-Command node -ErrorAction SilentlyContinue) {
    # node -v (v22.11.0), not node -p: Windows PowerShell 5.1 drops the double quotes inside arguments it passes on
    $nv = Out-Native 'node' @('-v')
    if ($nv -match '^v(\d+)\.') { $nodeMajor = [int]$Matches[1] }
  }
  if ($nodeMajor -ge 18) { Ok ('Node.js ' + (Out-Native 'node' @('-v'))) }
  else {
    $missing = $true; Miss 'Node.js 18 or newer (22 recommended)'
    Fix 'Type this, then open a new PowerShell window:  winget install --id OpenJS.NodeJS.LTS -e'
    Fix 'or download the LTS installer from https://nodejs.org'
  }

  # Claude Code: not needed to install coop-crew, needed to use the crew
  $claude = [bool](Get-Command claude -ErrorAction SilentlyContinue)
  if ($claude) { Ok ('Claude Code ' + ((Out-Native 'claude' @('--version')) -split ' ')[0]) }
  else {
    Note 'Claude Code is not installed. coop-crew installs without it, but the crew runs inside it.'
    Fix 'Install it:  irm https://claude.ai/install.ps1 | iex'
    Fix 'then open a new PowerShell window, type  claude  and sign in. It needs a paid Claude plan (Pro or Max).'
  }

  if ($missing) {
    Section 'Fix the lines marked need above, open a new PowerShell window, and run the same line again.'
    Say 'It picks up where it stopped. Nothing was downloaded or changed.'
    return 1
  }
  if ($checkOnly) {
    Section 'Everything coop-crew needs to install is here.'
    return 0
  }

  # ---- 2. download or update coop-crew (or use the folder this script is in) ----
  $here = $PSScriptRoot
  if ($here -and (Test-Path -LiteralPath (Join-Path $here 'tools\crew_doctor.py'))) {
    $dir = $here
    Section "Installing coop-crew in $dir"
  } else {
    $dir = if ($env:COOP_CREW_DIR) { $env:COOP_CREW_DIR } else { Join-Path $env:USERPROFILE 'coop-crew' }
    Section "Getting coop-crew $ref into $dir"
    if (-not (Test-Path -LiteralPath $dir)) {
      $got = $false
      foreach ($try in 1, 2) {
        $code = Run-Native 'git' @('-c', 'advice.detachedHead=false', 'clone', '--quiet', '--depth', '1', '--branch', $ref, $repo, $dir)
        if ($code -eq 0) { $got = $true; break }
        if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue }
        if ($try -eq 1) { Note 'the download was interrupted; trying once more' }
      }
      if (-not $got) { Say "Could not download coop-crew $ref. Check your internet connection and run the line again."; return 1 }
      Ok 'downloaded'
    } elseif (-not (Test-Path -LiteralPath (Join-Path $dir '.git')) -or -not (Test-Path -LiteralPath (Join-Path $dir 'tools\crew_doctor.py'))) {
      Say "$dir already exists and is not a coop-crew folder. Nothing was changed."
      Fix 'Rename or move that folder, then run the line again. Or choose another place:'
      Fix '  $env:COOP_CREW_DIR = "$HOME\somewhere-else"; irm ... | iex'
      return 1
    } else {
      $origin = Out-Native 'git' @('-C', $dir, 'remote', 'get-url', 'origin')
      $dirty = Out-Native 'git' @('-C', $dir, 'status', '--porcelain', '--untracked-files=no')
      if ($env:COOP_CREW_REPO -eq $null -and $origin -notmatch 'dudailia/coop-crew') {
        Note "this copy comes from $origin, not dudailia/coop-crew: using it as it is, not updating it."
      } elseif ($dirty) {
        Note "you changed coop-crew's own files here, so it is not updating them. Using your copy as it is."
      } else {
        $before = Out-Native 'git' @('-C', $dir, 'rev-parse', 'HEAD')
        $code = Run-Native 'git' @('-C', $dir, 'fetch', '--quiet', '--depth', '50', 'origin', $ref) -Quiet
        if ($code -ne 0) { Note 'could not download the update. Using the copy you have.' }
        else {
          $target = Out-Native 'git' @('-C', $dir, 'rev-parse', 'FETCH_HEAD')
          if ($before -eq $target) { Ok "already up to date ($ref)" }
          else {
            $code = Run-Native 'git' @('-C', $dir, '-c', 'advice.detachedHead=false', 'checkout', '--quiet', $target)
            if ($code -eq 0) { Ok "updated to $ref" } else { Note 'could not update; using the copy you have.' }
          }
        }
      }
    }
  }

  # ---- 3. install and health check ----
  Section 'Installing (the first time downloads about 280 MB, so it can take a few minutes)'
  Push-Location -LiteralPath $dir
  try {
    $pyPre = @($py | Select-Object -Skip 1)
    Say 'Node packages...'
    if ((Run-Native 'npm' @('install', '--no-audit', '--no-fund', '--loglevel=error')) -ne 0) {
      Say 'Stopped: npm install failed (see above). Check your internet connection and run the line again.'; return 1
    }
    Say "Playwright's Chromium (the PDF engine for resumes)..."
    if ((Run-Native 'npx' @('--no-install', 'playwright', 'install', 'chromium')) -ne 0) {
      Say 'Stopped: Chromium did not install (see above). Run the line again.'; return 1
    }
    Say 'Time zone data for Python (tzdata, into vendor\python)...'
    if ((Run-Native $py[0] ($pyPre + @('-c', 'import zoneinfo; zoneinfo.ZoneInfo(''America/New_York'')')) -Quiet) -eq 0) {
      Ok 'this Python has time zone data already'
    } elseif ((Run-Native $py[0] ($pyPre + @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '--no-warn-script-location',
                                             '--upgrade', '--target', (Join-Path $dir 'vendor\python'), 'tzdata'))) -ne 0) {
      Say 'Stopped: could not install tzdata with pip (see above). Run the line again.'; return 1
    }
    Note 'the form filler (jev-job-search) is not installed on Windows yet: applications are review packs you submit by hand.'
    foreach ($d in 'profile', 'assets', 'data\incoming', 'out', 'logs') { New-Item -ItemType Directory -Force -Path $d | Out-Null }
    $local = Join-Path $dir '.claude\settings.local.json'
    if (-not (Test-Path -LiteralPath $local)) {
      $utf8 = New-Object System.Text.UTF8Encoding $false   # no byte-order mark: Claude Code reads plain UTF-8 JSON
      [System.IO.File]::WriteAllText($local, "{`n  `"disabledMcpjsonServers`": [`"nuworks`"]`n}`n", $utf8)
      Say 'NUworks reader registered but disabled (see mcp\nuworks\APPROVAL.md).'
    }
    if ((Run-Native $py[0] ($pyPre + @('-I', 'tools/pipeline.py', 'init')) -Quiet) -ne 0) {
      Say 'Stopped: the pipeline could not be created (tools/pipeline.py init).'; return 1
    }
    Section 'Health check'
    $out = @()
    try { $out = & $py[0] @pyPre -I tools/crew_doctor.py --install 2>&1 | ForEach-Object { "$_" } } catch { }
    $out | ForEach-Object { Write-Host $_ }
    $m = ($out | Select-String -Pattern '^(\d+) problem\(s\)' | Select-Object -Last 1)
    $problems = if ($m) { [int]$m.Matches[0].Groups[1].Value } else { -1 }
  } finally { Pop-Location }
  if ($problems -ne 0) {
    Section 'The health check found problems. Each FAIL line above gives its fix; fix them and run the line again.'
    return 1
  }

  # ---- 4. what to type next ----
  Section "coop-crew is installed in $dir. Health check: 0 problems (a WARN line is a note, not a problem)."
  Say ''
  Say 'Next, type these in PowerShell:'
  Say ''
  Say "  1.  cd `"$dir`"; claude"
  Say ''
  Say '  2.  Claude Code asks whether you trust this folder. The highlighted answer is "No, exit": press the down arrow'
  Say '      once to choose "Yes, I trust this folder", then press Enter. (That turns on the crew and its safety guard.)'
  Say ''
  Say '  3.  Then type, one at a time:'
  Say '        /tour             a 3-minute tour: the agents, the morning page, what approving means'
  Say '        /demo --offline   the crew on a made-up student, in a few seconds'
  Say '        /setup            make it yours: about 10 minutes, starting from your CV as a PDF'
  Say ''
  Say 'On Windows: no schedules (type /run each day), and emails are saved as .eml drafts in data\outbox that you send'
  Say 'yourself. Nothing is submitted or sent until you approve that exact item.'
  return 0
}

$coopCrewCode = Install-CoopCrew -Arguments $args | Select-Object -Last 1
if ($PSCommandPath) { exit $coopCrewCode }   # run as a file: report the result; run with iex: keep the window open
