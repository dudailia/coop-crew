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
# Exit code 2 blocks the call and shows the reason to the agent.
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.abspath(os.environ.get('COOP_STATE') or ROOT)
STOPS = (f'{STATE}/STOP', f'{ROOT}/STOP', f'{ROOT}/demo/STOP', os.path.expanduser('~/STOP-AGENTS'))
READ_ONLY = {'Read', 'Glob', 'Grep', 'LS', 'TodoWrite', 'TaskList', 'TaskGet'}
STUDENT_ONLY_COMMANDS = {'approve', 'skip', 'crew-resume'}

# Something that loads a URL. Narrow on purpose: Python's open(...), the word "fetch" in prose, or a heredoc that edits a
# file mentioning a site are not fetches. `open` counts only as the macOS command (open <url>).
FETCH = (r'(?:\b(curl|wget|urllib|urlopen|httpx|aiohttp|lynx|w3m|playwright|chromium|puppeteer|webbrowser)\b'
         r'|\brequests\.(get|post|head|put|request|Session)\b|\bfetch\(|(^|[;&|(`]|\$\()\s*open\s)')
# Writing APPROVE.txt in any way (reading it, listing it or testing that it exists is fine): a redirect into it, tee, a
# file-changing command, dd of=, an editor, or any interpreter that names it.
APPROVE_WRITE = (r'>{1,2}\|?\s*["\']?[\w./~-]*APPROVE\.txt'
                 r'|\b(tee|cp|mv|ln|install|rsync|rm|truncate|touch|chmod|chown|ed|ex|vi|vim|nano|emacs)\b[^|;&]*APPROVE\.txt'
                 r'|\bsed\b[^|;&]*\s-i[^|;&]*APPROVE\.txt|\bperl\b[^|;&]*\s-[a-z]*i[^|;&]*APPROVE\.txt|\bof=\S*APPROVE\.txt'
                 r'|\b(python[\d.]*|pypy[\d.]*|node|ruby|php|osascript|awk|gawk)\b[^|;&]*APPROVE\.txt')
# Changing the pipeline with sqlite: a write statement, the pipeline opened without -readonly, or Python's sqlite3 module
# writing. `sqlite3 -readonly data/pipeline.sqlite "select ... from approvals"` is a read and is allowed.
SQLITE_WRITE = (r'(?s)('
                r'\bsqlite3?\b[^|&]*\b(insert|update|delete|drop|replace|create|alter|attach|detach|vacuum|reindex)\b'
                r'|\bsqlite3?\b[^|&]*\.(import|restore|load|clone)\b'
                r'|(^|[;&|(`]|\$\()\s*(\w+=\S*\s+)*sqlite3(?=\s|$)(?![^|;&]*\s-readonly\b)[^|;&]*pipeline\.sqlite'
                r'|\bimport\s+sqlite3\b.*\b(insert|update|delete|drop|replace|approvals|commit)\b)')
BASH_RULES = [
    (r'\bjev\b[^|;&]*\b(submit|daily|resume\s+--submit)\b|\bjev\b[^|;&]*--submit|--force\b[^|;&]*\bjev\b',
     'jev submits only through tools/applicant.py, which checks the student\'s approval'),
    (r'\bosascript\b', 'AppleScript is off limits to agents: Mail is used only by tools/send_due.py and tools/email_audit.py'),
    # running approve.py (or importing its code) is blocked; reading it (cat, sed, grep, git diff) is not
    (r'\b(python[\d.]*|pypy[\d.]*|uv\s+run|sh|bash|zsh)\b[^|;&]*\bapprove\.py\b'          # an interpreter runs it
     r'|(^|[;&|(`]|\$\()\s*(\w+=\S*\s+)*[\w./-]*\bapprove\.py\b'                          # run as the command itself
     r'|approve\.py\b[^;&]*\|\s*xargs\b'                                                  # piped into xargs
     r'|\bimport\s+approve\b|\bfrom\s+approve\s+import\b|-m\s+approve\b|run_path\([^)]*approve',  # its code, imported
     'only the student approves (/approve or APPROVE.txt); an agent cannot run approve.py'),
    # skip.py the same way: skipping is the student's decision (/skip)
    (r'\b(python[\d.]*|pypy[\d.]*|uv\s+run|sh|bash|zsh)\b[^|;&]*\bskip\.py\b'
     r'|(^|[;&|(`]|\$\()\s*(\w+=\S*\s+)*[\w./-]*\bskip\.py\b|skip\.py\b[^;&]*\|\s*xargs\b'
     r'|\bimport\s+skip\b|\bfrom\s+skip\s+import\b|-m\s+skip\b|run_path\([^)]*skip\.py',
     'only the student skips items (/skip); an agent cannot run skip.py'),
    (r'killswitch(\.py)?\b[^|;&]*\bresume\b', 'the kill switch is turned off only by the student (/crew-resume)'),
    (APPROVE_WRITE, 'APPROVE.txt is written by the student only'),
    (SQLITE_WRITE, 'the pipeline changes only through tools/pipeline.py (every change is an event); read it with sqlite3 -readonly'),
    (r'send_due\.py[^|;&]*--mark-sent', 'only the student records a hand-sent email'),
    (r'\b(rm|mv|unlink|shred)\b[^|;&]*\bSTOP\b|STOP-AGENTS'
     r'|(\bos\.(remove|unlink|rename|replace)|\.unlink\(|\.rename\(|\bshutil\.(move|rmtree))[^;&|]*\bSTOP\b'
     r'|\bSTOP\b[^;&|]*\.(unlink|rename|replace)\(',
     'the kill switch is turned off only by the student (/crew-resume)'),
    # a fetcher anywhere in the command plus the site anywhere in it: a URL kept in a variable or a loop list is caught too
    (r'(?s)^(?=.*' + FETCH + r').*linkedin\.com', 'no LinkedIn automation or scraping'),
    (r'(?s)^((?=.*' + FETCH + r').*symplicity\.com|(?=.*\b(curl|wget)\b).*https?://[^\s\'"]*nuworks)', 'NUworks is read only through the nuworks MCP server'),
    (r'\bsmtp|sendmail\b|\bmsmtp\b|\bmutt\b', 'no SMTP: email goes only through the student\'s approved drafts'),
]
PATH_RULES = [
    (r'(^|/)APPROVE\.txt$', 'APPROVE.txt is written by the student only'),
    (r'(^|/)data/pipeline\.sqlite', 'the pipeline changes only through tools/pipeline.py'),
    (r'(^|/)\.claude/settings(\.local)?\.json$|(^|/)\.mcp\.json$', 'agents do not change the safety settings'),
    (r'(^|/)tools/(guard|approve|skip|killswitch|applicant|send_due|mail|jev)\.py$', 'agents do not change the safety tools'),
    (r'(^|/)\.claude/commands/', 'agents do not change the student\'s commands (/approve, /skip and /crew-resume run tools themselves)'),
]

def block(msg):
    print(f'coop-crew guard: blocked. {msg}', file=sys.stderr); sys.exit(2)

def main():
    try: ev = json.load(sys.stdin)
    except Exception: sys.exit(0)
    tool = ev.get('tool_name', ''); inp = ev.get('tool_input') or {}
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
    if tool == 'Bash':
        cmd = inp.get('command', '')
        for rx, why in BASH_RULES:
            if re.search(rx, cmd, re.I): block(why)
    if tool in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
        p = inp.get('file_path') or inp.get('notebook_path') or ''
        for rx, why in PATH_RULES:
            if re.search(rx, p): block(why)
    if tool == 'WebFetch':
        u = inp.get('url', '')
        if re.search(r'linkedin\.com', u, re.I): block('no LinkedIn scraping: record the profile URL from a search result or the firm\'s own page instead')
        if re.search(r'symplicity\.com|nuworks', u, re.I): block('NUworks is read only through the nuworks MCP server')
    sys.exit(0)

if __name__ == '__main__':
    main()
