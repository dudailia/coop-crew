#!/usr/bin/env python3
# PreToolUse hook for every agent in this project (.claude/settings.json). The safety rules in code, not only in prompts:
#  1. Kill switch: while STOP (or ~/STOP-AGENTS) exists, every tool call that could act is blocked, so a running cycle
#     stops at its next step. Reading files is still allowed.
#  2. Submits and sends have one door each: tools/applicant.py (checks the student's approval) and tools/send_due.py.
#     Direct jev submits, AppleScript, and any approval writing by an agent are blocked.
#  2b. Only the student approves, skips or resumes. /approve, /skip and /crew-resume run their tool themselves when the
#     student types them (each command's allowed-tools line: Claude Code runs it before the model sees anything, and no
#     PreToolUse hook fires for it). The model can never get there: the commands have disable-model-invocation, and here
#     its Skill calls to them, its runs of approve.py, skip.py and killswitch.py resume, and its edits to the command
#     files are blocked. If this file is also hooked to PreSkillShellCommand, a command the student typed passes.
#  3. No LinkedIn automation or scraping; NUworks only through the read-only nuworks MCP server.
#  4. Fail closed. A call the guard cannot read, or any error inside the guard, is blocked. The hook line in
#     .claude/settings.json ends in "|| exit 2" and sets onFailure "block", so a guard that cannot start at all (no Python,
#     a missing or broken guard.py) blocks the call too.
# Every system: Bash and PowerShell commands get the same rules, Windows spellings included (py -3, sh tools/py, backslash
# paths, PowerShell cmdlets), and file paths are compared with / separators and without case, so C:\...\approve.TXT is
# APPROVE.txt.
# Exit code 2 blocks the call and shows the reason to the agent.
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.abspath(os.environ.get('COOP_STATE') or ROOT)
STOPS = (f'{STATE}/STOP', f'{ROOT}/STOP', f'{ROOT}/demo/STOP', os.path.expanduser('~/STOP-AGENTS'))
READ_ONLY = {'Read', 'Glob', 'Grep', 'LS', 'TodoWrite', 'TaskList', 'TaskGet'}
STUDENT_ONLY_COMMANDS = {'approve', 'skip', 'crew-resume'}

# Something that runs a program: Python by any name (python3, python3.12, python.exe, the Windows launcher py -3, and
# coop-crew's own launcher sh tools/py), another interpreter, or a Windows shell. Not the "py" of a file name like x.py.
INTERP = (r'(?:\b(?:python[\d.]*|pypy[\d.]*|uv\s+run|sh|bash|zsh|cmd|pwsh|powershell|start-process|invoke-item|invoke-expression|iex)\b'
          r'|(?<![\w.-])py(?:\.exe)?\b)')
# A path: / or \ separators, a drive letter (C:\...), ~, or PowerShell's .\ prefix.
PATHCH = r'[\w./\\:~-]'
# Where a command starts: the line start, after ; & | ( or a backtick, or inside $( ).
START = r'(^|[;&|(`]|\$\()\s*'
# Something that loads a URL. Narrow on purpose: Python's open(...), the word "fetch" in prose, or a heredoc that edits a
# file mentioning a site are not fetches. `open` counts only as the macOS command (open <url>); `start` and `ii` (Windows)
# the same way.
FETCH = (r'(?:\b(curl|wget|urllib|urlopen|httpx|aiohttp|lynx|w3m|playwright|chromium|puppeteer|webbrowser'
         r'|invoke-webrequest|invoke-restmethod|iwr|irm|start-process|start-bitstransfer|bitsadmin|msedge|chrome|explorer)\b'
         r'|\bnet\.webclient\b|\brequests\.(get|post|head|put|request|Session)\b|\bfetch\('
         r'|' + START + r'(open|start|ii)\s)')
# Writing APPROVE.txt in any way (reading it, listing it or testing that it exists is fine): a redirect into it, tee, a
# file-changing command (PowerShell's and cmd's too), dd of=, an editor, or any interpreter that names it.
APPROVE_WRITE = (r'>{1,2}\|?\s*["\']?' + PATHCH + r'*APPROVE\.txt'
                 r'|\b(tee|cp|mv|ln|install|rsync|rm|truncate|touch|chmod|chown|ed|ex|vi|vim|nano|emacs|notepad'
                 r'|set-content|add-content|out-file|new-item|ni|copy-item|cpi|move-item|mi|remove-item|ri|rename-item|rni'
                 r'|clear-content|tee-object|del|erase|copy|xcopy|robocopy|move|ren|rename|icacls|attrib|mklink)\b[^|;&]*APPROVE\.txt'
                 r'|\b(write|append)all(text|lines|bytes)\b[^|;&]*APPROVE\.txt'
                 r'|\bsed\b[^|;&]*\s-i[^|;&]*APPROVE\.txt|\bperl\b[^|;&]*\s-[a-z]*i[^|;&]*APPROVE\.txt|\bof=\S*APPROVE\.txt'
                 r'|(' + INTERP + r'|\b(node|ruby|php|osascript|awk|gawk)\b)[^|;&]*APPROVE\.txt')
# Changing the pipeline with sqlite: a write statement, the pipeline opened without -readonly, or Python's sqlite3 module
# writing. `sqlite3 -readonly data/pipeline.sqlite "select ... from approvals"` is a read and is allowed.
SQLITE_WRITE = (r'(?s)('
                r'\bsqlite3?\b[^|&]*\b(insert|update|delete|drop|replace|create|alter|attach|detach|vacuum|reindex)\b'
                r'|\bsqlite3?\b[^|&]*\.(import|restore|load|clone)\b'
                r'|' + START + r'(\w+=\S*\s+)*' + PATHCH + r'*\bsqlite3(\.exe)?(?=\s|$)(?![^|;&]*\s-readonly\b)[^|;&]*pipeline\.sqlite'
                r'|\bimport\s+sqlite3\b.*\b(insert|update|delete|drop|replace|approvals|commit)\b)')

def runs(tool):
    """Running tools/<tool>, or importing its code, in any way. Reading it (cat, sed, grep, git diff) is not running it."""
    t = re.escape(tool); mod = re.escape(tool[:-3])
    return (INTERP + r'[^|;&]*\b' + t + r'\b'                                  # an interpreter runs it
            r'|' + START + r'(\w+=\S*\s+)*(&\s*)?' + PATHCH + r'*\b' + t + r'\b'  # run as the command itself (./x.py, & .\x.py)
            r'|' + t + r'\b[^;&]*\|\s*xargs\b'                                  # piped into xargs
            r'|\bimport\s+' + mod + r'\b|\bfrom\s+' + mod + r'\s+import\b|-m\s+' + mod + r'\b'
            r'|run_path\([^)]*' + mod)                                          # its code, imported

BASH_RULES = [
    (r'\bjev\b[^|;&]*\b(submit|daily|resume\s+--submit)\b|\bjev\b[^|;&]*--submit|--force\b[^|;&]*\bjev\b',
     'jev submits only through tools/applicant.py, which checks the student\'s approval'),
    (r'\bosascript\b', 'AppleScript is off limits to agents: Mail is used only by tools/send_due.py and tools/email_audit.py'),
    (runs('approve.py'), 'only the student approves (/approve or APPROVE.txt); an agent cannot run approve.py'),
    # skip.py the same way: skipping is the student's decision (/skip)
    (runs('skip.py'), 'only the student skips items (/skip); an agent cannot run skip.py'),
    (r'killswitch(\.py)?\b[^|;&]*\bresume\b', 'the kill switch is turned off only by the student (/crew-resume)'),
    (APPROVE_WRITE, 'APPROVE.txt is written by the student only'),
    (SQLITE_WRITE, 'the pipeline changes only through tools/pipeline.py (every change is an event); read it with sqlite3 -readonly'),
    (r'send_due\.py[^|;&]*--mark-sent', 'only the student records a hand-sent email'),
    (r'\b(rm|mv|unlink|shred|remove-item|move-item|rename-item)\b[^|;&]*\bSTOP\b|STOP-AGENTS'
     r'|' + START + r'(del|erase|rd|rmdir|ren|rename|move|ri|mi|rni)\b[^|;&]*\bSTOP\b'
     r'|(\bos\.(remove|unlink|rename|replace)|\.unlink\(|\.rename\(|\bshutil\.(move|rmtree)|::(delete|move)\()[^;&|]*\bSTOP\b'
     r'|\bSTOP\b[^;&|]*\.(unlink|rename|replace)\(',
     'the kill switch is turned off only by the student (/crew-resume)'),
    # a fetcher anywhere in the command plus the site anywhere in it: a URL kept in a variable or a loop list is caught too
    (r'(?s)^(?=.*' + FETCH + r').*linkedin\.com', 'no LinkedIn automation or scraping'),
    (r'(?s)^((?=.*' + FETCH + r').*symplicity\.com|(?=.*\b(curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b).*https?://[^\s\'"]*nuworks)',
     'NUworks is read only through the nuworks MCP server'),
    (r'\bsmtp|sendmail\b|\bmsmtp\b|\bmutt\b|\bsend-mailmessage\b', 'no SMTP: email goes only through the student\'s approved drafts'),
]
PATH_RULES = [
    (r'(^|/)APPROVE\.txt$', 'APPROVE.txt is written by the student only'),
    (r'(^|/)data/pipeline\.sqlite', 'the pipeline changes only through tools/pipeline.py'),
    (r'(^|/)\.claude/settings(\.local)?\.json$|(^|/)\.mcp\.json$', 'agents do not change the safety settings'),
    (r'(^|/)tools/(guard|approve|skip|killswitch|applicant|send_due|mail|jev)\.py$|(^|/)tools/py$', 'agents do not change the safety tools'),
    (r'(^|/)\.claude/commands/', 'agents do not change the student\'s commands (/approve, /skip and /crew-resume run tools themselves)'),
]

def path_forms(p):
    """The ways a file path can name a file: as given, normalised (a/../b, a//b), and resolved (links; Windows short names
    such as APPROV~1.TXT), all with / separators. Windows ignores trailing dots and spaces and reads name::$DATA as name."""
    slash = p.replace('\\', '/')
    out = []
    for q in (slash, os.path.normpath(slash) if p else '', os.path.realpath(p) if p else ''):
        q = re.sub(r'::\$DATA$', '', q.replace('\\', '/'), flags=re.I)
        out.append(q if q.endswith('/..') or q in ('.', '..') else q.rstrip(' .'))
    return out

def block(msg):
    print(f'coop-crew guard: blocked. {msg}', file=sys.stderr); sys.exit(2)

def main():
    for s in (sys.stdout, sys.stderr):
        try: s.reconfigure(encoding='utf-8', errors='replace')
        except Exception: pass
    try: ev = json.loads(sys.stdin.buffer.read().decode('utf-8', errors='replace'))
    except Exception: ev = None
    if not isinstance(ev, dict):
        block('the guard could not read this tool call, so it is blocked (it fails closed).')
    tool = ev.get('tool_name', ''); inp = ev.get('tool_input') or {}
    if not isinstance(inp, dict): block('the guard could not read this tool call\'s input, so it is blocked (it fails closed).')
    # A command's inline shell line (PreSkillShellCommand, if hooked): one the student typed passes; tools check STOP
    if ev.get('hook_event_name') == 'PreSkillShellCommand' and ev.get('invoked_by') == 'user': sys.exit(0)
    if any(os.path.exists(p) for p in STOPS) and tool not in READ_ONLY:
        block('The kill switch is on (STOP file). Stop the cycle now: make no further tool calls and tell the student '
              'that everything is stopped. Only the student turns it off, with /crew-resume.')
    if tool in ('Skill', 'SlashCommand'):
        name = str(inp.get('skill') or inp.get('command') or inp.get('name') or '').strip().lstrip('/').split()
        cmd_name = name[0].split(':')[-1].lower() if name else ''
        if cmd_name in STUDENT_ONLY_COMMANDS:
            block(f'/{cmd_name} is the student\'s own command: only the student types it. Tell them the exact command to type.')
    # Bash, PowerShell (Windows), and any other tool that runs a command line get the same rules
    if tool in ('Bash', 'PowerShell') or 'command' in inp:
        cmd = inp.get('command', '')
        if not isinstance(cmd, str): block('the guard could not read this command, so it is blocked (it fails closed).')
        for rx, why in BASH_RULES:
            if re.search(rx, cmd, re.I): block(why)
    if tool in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
        p = inp.get('file_path') or inp.get('notebook_path') or ''
        if not isinstance(p, str): block('the guard could not read this file path, so it is blocked (it fails closed).')
        for q in path_forms(p):
            for rx, why in PATH_RULES:
                if re.search(rx, q, re.I): block(why)
    if tool == 'WebFetch':
        u = inp.get('url', '')
        if re.search(r'linkedin\.com', u, re.I): block('no LinkedIn scraping: record the profile URL from a search result or the firm\'s own page instead')
        if re.search(r'symplicity\.com|nuworks', u, re.I): block('NUworks is read only through the nuworks MCP server')
    sys.exit(0)

if __name__ == '__main__':
    try: main()
    except SystemExit: raise
    except BaseException as e:  # fail closed: an error in the guard never lets a call through
        print(f'coop-crew guard: blocked. The guard hit an error ({type(e).__name__}: {e}), so this call is blocked. '
              'Tell the student to run /crew-doctor.', file=sys.stderr)
        sys.exit(2)
