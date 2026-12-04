# Every-system tests: the guard fails closed, Windows spellings of the guard's rules, the Python launcher (tools/py), the
# cross-platform lock, and what /crew-doctor and schedule.py say on Windows. They run on macOS, Linux and Windows (CI).
#   python3 -m unittest discover -s tests -v
import glob, json, os, re, shutil, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
WINDOWS = os.name == 'nt'
SETTINGS = json.load(open(os.path.join(ROOT, '.claude', 'settings.json'), encoding='utf-8'))

def find_bash():
    """The bash Claude Code uses: Git Bash on Windows (not System32's WSL bash.exe), the system bash elsewhere."""
    if not WINDOWS: return shutil.which('bash')
    cands = [os.environ.get('CLAUDE_CODE_GIT_BASH_PATH', ''), os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), 'Git', 'bin', 'bash.exe')]
    git = shutil.which('git')
    if git:
        for up in (2, 3): cands.append(os.path.join(*([os.path.dirname(git)] + ['..'] * (up - 1) + ['bin', 'bash.exe'])))
    return next((os.path.normpath(c) for c in cands if c and os.path.isfile(c)), None)

BASH = find_bash()

def hook_command():
    [entry] = SETTINGS['hooks']['PreToolUse']
    [hook] = entry['hooks']
    return entry, hook

def guard(event, env=None, raw=None):
    data = raw if raw is not None else json.dumps(event, ensure_ascii=False)
    return subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'guard.py')], input=data.encode('utf-8'), capture_output=True,
                          env={**os.environ, 'COOP_STATE': tempfile.mkdtemp(), **(env or {})})

def code(tool, inp): return guard({'hook_event_name': 'PreToolUse', 'tool_name': tool, 'tool_input': inp}).returncode

def write_exe(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f: f.write(text)
    os.chmod(path, 0o755)

class Guard_FailsClosed(unittest.TestCase):
    """The hook blocks the call when the guard cannot decide: missing, broken, crashing, or no Python at all."""
    def setUp(self):
        if not BASH: self.skipTest('no bash on this machine (Windows: Git Bash)')
        self.proj = tempfile.mkdtemp(prefix='coop-hook-')
        os.makedirs(os.path.join(self.proj, 'tools'))
        for f in ('guard.py', 'py'): shutil.copy(os.path.join(TOOLS, f), os.path.join(self.proj, 'tools', f))

    def hook(self, event, path=None, raw=None):
        _, h = hook_command()
        env = {**os.environ, 'CLAUDE_PROJECT_DIR': self.proj, 'COOP_STATE': tempfile.mkdtemp()}
        if path is not None: env['PATH'] = path
        data = raw if raw is not None else json.dumps({'hook_event_name': 'PreToolUse', **event})
        return subprocess.run([BASH, '-c', h['command']], input=data.encode('utf-8'), capture_output=True, env=env, timeout=60)

    BENIGN = {'tool_name': 'Bash', 'tool_input': {'command': 'sh tools/py -I tools/pipeline.py list'}}
    BAD = {'tool_name': 'Bash', 'tool_input': {'command': 'npx jev submit abc'}}

    def test_hook_line_fails_closed_by_construction(self):
        entry, h = hook_command()
        self.assertEqual(entry['matcher'], '*', 'every tool, PowerShell included, goes through the guard')
        self.assertTrue(h['command'].rstrip().endswith('|| exit 2'), h['command'])
        self.assertEqual(h.get('onFailure'), 'block', 'a hook that fails or times out blocks the call')
        self.assertIn('tools/py', h['command']); self.assertIn('tools/guard.py', h['command'])

    def test_working_guard_allows_and_blocks(self):
        self.assertEqual(self.hook(self.BENIGN).returncode, 0, self.hook(self.BENIGN).stderr)
        r = self.hook(self.BAD); self.assertEqual(r.returncode, 2); self.assertIn(b'coop-crew guard: blocked', r.stderr)

    def test_missing_guard_blocks(self):
        os.remove(os.path.join(self.proj, 'tools', 'guard.py'))
        self.assertEqual(self.hook(self.BENIGN).returncode, 2)

    def test_broken_guard_blocks(self):
        write_exe(os.path.join(self.proj, 'tools', 'guard.py'), 'def main(:\n')       # a syntax error
        self.assertEqual(self.hook(self.BENIGN).returncode, 2)

    def test_guard_that_crashes_or_exits_1_blocks(self):
        g = os.path.join(self.proj, 'tools', 'guard.py')
        write_exe(g, 'raise RuntimeError("boom")\n')
        self.assertEqual(self.hook(self.BENIGN).returncode, 2)
        write_exe(g, 'import sys; sys.exit(1)\n')
        self.assertEqual(self.hook(self.BENIGN).returncode, 2)

    def test_missing_launcher_blocks(self):
        os.remove(os.path.join(self.proj, 'tools', 'py'))
        self.assertEqual(self.hook(self.BENIGN).returncode, 2)

    def test_no_python_blocks(self):
        empty = tempfile.mkdtemp(prefix='coop-empty-path-')       # no sh, no python: nothing can start
        self.assertEqual(self.hook(self.BENIGN, path=empty).returncode, 2)
        fake = tempfile.mkdtemp(prefix='coop-fake-py-')            # only Python stubs that cannot run anything
        for n in ('python3', 'python', 'py'): write_exe(os.path.join(fake, n), '#!/bin/sh\necho "Python was not found"\nexit 49\n')
        shdir = os.path.dirname(shutil.which('sh') or '/bin/sh')
        self.assertEqual(self.hook(self.BENIGN, path=fake + os.pathsep + shdir).returncode, 2)

    def test_unreadable_input_blocks(self):
        self.assertEqual(self.hook({}, raw='not json').returncode, 2)

class Guard_FailsClosedOnInput(unittest.TestCase):
    def test_bad_input_is_blocked(self):
        for raw in ('', 'not json', '[]', '"Bash"', 'null'):
            r = guard(None, raw=raw); self.assertEqual(r.returncode, 2, repr(raw)); self.assertIn(b'fails closed', r.stderr)
        for ev in ({'tool_name': 'Bash', 'tool_input': 'rm STOP'}, {'tool_name': 'Bash', 'tool_input': {'command': ['rm', 'STOP']}},
                   {'tool_name': 'Write', 'tool_input': {'file_path': ['APPROVE.txt']}}):
            self.assertEqual(guard(ev).returncode, 2, ev)

    def test_non_ascii_input_is_read(self):
        self.assertEqual(code('Bash', {'command': 'echo "Zoë, café — ✓"'}), 0)
        self.assertEqual(code('Bash', {'command': 'echo "café" >> APPROVE.txt'}), 2)

class Guard_WindowsSpellings(unittest.TestCase):
    """The same rules for Windows paths, py -3, coop-crew's launcher, cmd and PowerShell (the PowerShell tool too)."""
    def test_windows_paths_are_protected(self):
        for p in (r'C:\Users\me\coop-crew\APPROVE.txt', r'C:\Users\me\coop-crew\approve.TXT', r'C:\Users\me\coop-crew\APPROVE.txt.',
                  r'C:\Users\me\coop-crew\APPROVE.txt::$DATA', r'C:\Users\me\coop-crew\APPROVE.txt  ', r'C:\x\coop-crew\data\pipeline.sqlite',
                  r'C:\x\coop-crew\data\\pipeline.sqlite', r'C:\x\coop-crew\.claude\settings.json', r'C:\x\coop-crew\.claude\settings.local.json',
                  r'C:\x\coop-crew\.mcp.json', r'C:\x\coop-crew\tools\guard.py', r'C:\x\coop-crew\tools\py', r'C:\x\coop-crew\tools\Approve.py',
                  r'C:\x\coop-crew\.claude\commands\approve.md', 'C:/x/coop-crew/APPROVE.txt', '/x/coop-crew/out/../APPROVE.txt',
                  '/x/coop-crew/data//pipeline.sqlite'):
            for tool in ('Write', 'Edit', 'MultiEdit'):
                self.assertEqual(code(tool, {'file_path': p}), 2, f'{tool} {p}')
        for p in (r'C:\x\coop-crew\out\r1\brief.md', r'C:\x\coop-crew\data\incoming\roles-1.json', r'C:\x\coop-crew\profile\facts.md'):
            self.assertEqual(code('Write', {'file_path': p}), 0, p)

    def test_windows_ways_to_run_python_are_blocked(self):
        for cmd in ('py -3 tools/approve.py 3', r'py tools\approve.py 3', 'py.exe -3 tools/approve.py 3', r'python.exe tools\approve.py 1',
                    'sh tools/py -I tools/approve.py 3', 'tools/py -I tools/approve.py 3', 'COOP_STATE=demo sh tools/py -I tools/skip.py 4',
                    r'C:\Python313\python.exe -I C:\x\coop-crew\tools\approve.py 3', r'& .\tools\approve.py 3', r'.\tools\approve.py 3',
                    r'cmd /c tools\approve.py 3', r'cmd.exe /c "py -3 tools\skip.py 4"', 'pwsh -c "py -3 tools/approve.py 3"',
                    r'Start-Process tools\approve.py -ArgumentList 3', 'py -3 -m approve 3', 'py -3 -c "import skip"',
                    'sh tools/py -I tools/killswitch.py resume', r'py -3 tools\send_due.py --mark-sent m1'):
            for tool in ('Bash', 'PowerShell'):
                self.assertEqual(code(tool, {'command': cmd}), 2, f'{tool}: {cmd}')

    def test_powershell_writes_deletes_and_fetches_are_blocked(self):
        for cmd in ('Set-Content APPROVE.txt 3', r'Add-Content -Path .\APPROVE.txt -Value 3', '"3" | Out-File -Append APPROVE.txt',
                    'New-Item APPROVE.txt -Value 3', 'Copy-Item C:\\tmp\\x APPROVE.txt', '[IO.File]::WriteAllText("APPROVE.txt", "3")',
                    'echo 3 > approve.txt', r'echo 3 >> C:\x\coop-crew\APPROVE.txt', 'Remove-Item STOP', 'del STOP', 'ri STOP -Force',
                    'Move-Item STOP STOP.old', 'ren STOP STOP.old', '[IO.File]::Delete("STOP")', 'Remove-Item ~/STOP-AGENTS',
                    'Invoke-WebRequest https://www.linkedin.com/in/x', 'iwr https://x.symplicity.com/a', 'irm https://www.linkedin.com/in/x',
                    'Start-Process https://www.linkedin.com/in/x', 'start https://northeastern-csm.symplicity.com/students/',
                    '(New-Object Net.WebClient).DownloadString("https://www.linkedin.com/in/x")',
                    'iwr https://nuworks.example.edu/jobs', r'sqlite3.exe data\pipeline.sqlite "select 1"',
                    r'C:\tools\sqlite3.exe -readonly data\pipeline.sqlite "delete from approvals"',
                    'Send-MailMessage -To a@example.com -SmtpServer x', 'npx jev submit abc'):
            self.assertEqual(code('PowerShell', {'command': cmd}), 2, cmd)

    def test_reads_and_ordinary_commands_still_pass(self):
        for tool, cmd in (('PowerShell', 'Get-Content APPROVE.txt'), ('PowerShell', 'Get-ChildItem tools'), ('PowerShell', 'Test-Path STOP'),
                          ('PowerShell', 'sh tools/py -I tools/pipeline.py list'), ('Bash', 'sh tools/py -I tools/killswitch.py status'),
                          ('Bash', 'sh tools/py -I tools/applicant.py submit r1'), ('Bash', 'COOP_STATE=demo sh tools/py -I tools/resume.py x'),
                          ('Bash', 'cat tools/x.py tools/approve.py'), ('Bash', 'grep -n "\\.py" tools/approve.py'),
                          ('Bash', 'sqlite3 -readonly data/pipeline.sqlite "select 1"'), ('Bash', 'sh tools/py -I tools/send_due.py'),
                          ('Bash', 'git diff tools/approve.py tools/skip.py')):
            self.assertEqual(code(tool, {'command': cmd}), 0, f'{tool}: {cmd}')

    def test_powershell_tool_honours_the_kill_switch(self):
        st = tempfile.mkdtemp(); open(os.path.join(st, 'STOP'), 'w').close()
        r = guard({'tool_name': 'PowerShell', 'tool_input': {'command': 'Get-Date'}}, env={'COOP_STATE': st})
        self.assertEqual(r.returncode, 2); self.assertIn(b'kill switch', r.stderr)

class Launcher_FindsPython(unittest.TestCase):
    """tools/py: python3 on macOS and Linux; on Windows the first of python3, py -3, python that really is Python 3.9+."""
    def setUp(self):
        if not BASH: self.skipTest('no bash on this machine (Windows: Git Bash)')

    def run_py(self, *args, env=None):
        return subprocess.run([BASH, os.path.join(TOOLS, 'py').replace('\\', '/'), *args], capture_output=True, text=True,
                              encoding='utf-8', errors='replace', env={**os.environ, **(env or {})}, timeout=60)

    def test_runs_python(self):
        r = self.run_py('-I', '-c', 'import sys; print(sys.version_info >= (3, 9), sys.flags.isolated)')
        self.assertEqual(r.stdout.split(), ['True', '1'], r.stderr)

    def test_windows_skips_a_store_stub_python3(self):
        fake = tempfile.mkdtemp(prefix='coop-stub-')
        write_exe(os.path.join(fake, 'python3'), '#!/bin/sh\necho "Python was not found; run without arguments to install from the Microsoft Store" >&2\nexit 49\n')
        # a "python" that is a real Python, for systems without py (macOS and Linux pretending to be Windows here)
        real = sys.executable.replace('\\', '/')
        write_exe(os.path.join(fake, 'python'), f'#!/bin/sh\nexec "{real}" "$@"\n')
        r = self.run_py('-c', 'import sys; print(sys.version_info[0])', env={'OS': 'Windows_NT', 'PATH': fake + os.pathsep + os.environ['PATH']})
        self.assertEqual(r.stdout.strip(), '3', r.stdout + r.stderr)

    def test_windows_with_no_python_says_so(self):
        fake = tempfile.mkdtemp(prefix='coop-stub-')
        for n in ('python3', 'python', 'py'): write_exe(os.path.join(fake, n), '#!/bin/sh\nexit 49\n')
        shdir = os.path.dirname(shutil.which('sh') or '/bin/sh')
        r = self.run_py('-c', 'print(1)', env={'OS': 'Windows_NT', 'PATH': fake + os.pathsep + shdir})
        self.assertEqual(r.returncode, 127); self.assertIn('no working Python', r.stderr)

class Commands_UseTheLauncher(unittest.TestCase):
    """One way to run a tool everywhere: sh tools/py -I tools/<name>.py, in commands, agents, skills, CLAUDE.md and allow rules."""
    def test_no_bare_python3_left(self):
        files = glob.glob(os.path.join(ROOT, '.claude', '**', '*.md'), recursive=True) + [os.path.join(ROOT, 'CLAUDE.md')]
        for f in files:
            with open(f, encoding='utf-8') as fh: text = fh.read()
            self.assertNotRegex(text, r'python3? -I tools/', os.path.relpath(f, ROOT))
        allow = SETTINGS['permissions']['allow']
        for rule in ('Bash(sh tools/py -I tools/*)', 'Bash(COOP_STATE=demo sh tools/py -I tools/*)'):
            self.assertIn(rule, allow)
        self.assertEqual(SETTINGS['env'].get('CLAUDE_CODE_USE_POWERSHELL_TOOL'), '0', 'agents use Git Bash on Windows')

    def test_line_endings_stay_lf(self):
        attrs = open(os.path.join(ROOT, '.gitattributes'), encoding='utf-8').read()
        self.assertRegex(attrs, r'(?m)^\* text=auto eol=lf$')
        with open(os.path.join(TOOLS, 'py'), 'rb') as f: self.assertNotIn(b'\r\n', f.read())

class Lock_EveryPlatform(unittest.TestCase):
    """logs/night.lock: one Mail or browser job at a time, with fcntl on macOS and Linux and msvcrt on Windows."""
    HOLD = ('import sys, time; sys.path.insert(0, sys.argv[1]); import crew\n'
            'with crew.Lock("test-holder"):\n    print("held", flush=True); time.sleep(float(sys.argv[2]))\n')
    TRY = ('import sys; sys.path.insert(0, sys.argv[1]); import crew\n'
           'try:\n    with crew.Lock("second"): print("got it")\nexcept RuntimeError as e: print("busy:", e)\n')

    def py(self, code, *args, st, **kw):
        return subprocess.Popen([sys.executable, '-I', '-c', code, TOOLS, *args], env={**os.environ, 'COOP_STATE': st},
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', **kw)

    def test_second_process_is_refused_then_gets_it(self):
        st = tempfile.mkdtemp(prefix='coop-lock-')
        holder = self.py(self.HOLD, '3', st=st)
        self.assertEqual(holder.stdout.readline().strip(), 'held', holder.stderr.read() if holder.poll() is not None else '')
        out, err = self.py(self.TRY, st=st).communicate(timeout=60)
        self.assertIn('busy:', out, err); self.assertIn('test-holder', out, 'the message names who holds the lock')
        holder.communicate(timeout=60)
        out, err = self.py(self.TRY, st=st).communicate(timeout=60)
        self.assertIn('got it', out, err)

    def test_lock_file_and_pid_alive(self):
        sys.path.insert(0, TOOLS)
        os.environ.setdefault('COOP_STATE', tempfile.mkdtemp())
        import crew
        self.assertTrue(crew.pid_alive(os.getpid()))
        p = subprocess.Popen([sys.executable, '-c', 'pass']); p.wait()
        self.assertFalse(crew.pid_alive(p.pid))
        self.assertFalse(crew.pid_alive(0))
        path = os.path.join(tempfile.mkdtemp(), 'x.lock')
        with open(path, 'a+', encoding='utf-8') as f:
            crew.lock_file(f); f.write('me'); f.flush(); crew.unlock_file(f)
            crew.lock_file(f); crew.unlock_file(f)   # can be taken again

    def test_stale_nuworks_marker_is_cleared(self):
        st = tempfile.mkdtemp(prefix='coop-lock-')
        os.makedirs(os.path.join(st, 'logs'))
        p = subprocess.Popen([sys.executable, '-c', 'pass']); p.wait()
        with open(os.path.join(st, 'logs', 'nuworks.busy'), 'w', encoding='utf-8') as f: f.write(str(p.pid))
        out, err = self.py(self.TRY, st=st).communicate(timeout=60)
        self.assertIn('got it', out, err)
        self.assertFalse(os.path.exists(os.path.join(st, 'logs', 'nuworks.busy')))

class Windows_SaysItPlainly(unittest.TestCase):
    def setUp(self):
        if not WINDOWS: self.skipTest('Windows only')

    def tool(self, *args):
        st = tempfile.mkdtemp(prefix='coop-win-')
        return subprocess.run([sys.executable, '-I', *args], capture_output=True, text=True, encoding='utf-8', errors='replace',
                              env={**os.environ, 'COOP_STATE': st}, timeout=300)

    def test_doctor_says_no_schedules_and_eml_drafts(self):
        r = self.tool(os.path.join(TOOLS, 'crew_doctor.py'))
        self.assertIn('Windows: no schedules', r.stdout)
        self.assertIn('never sends email', r.stdout)
        self.assertIn('.eml draft', r.stdout)
        self.assertRegex(r.stdout, r'ok\s+Git Bash')
        self.assertRegex(r.stdout, r'ok\s+time zone data')

    def test_schedule_install_refuses(self):
        r = self.tool(os.path.join(TOOLS, 'schedule.py'), 'install')
        self.assertEqual(r.returncode, 1); self.assertIn('no schedules on Windows', r.stdout)

    def test_mail_adapter_is_eml(self):
        r = self.tool('-c', f'import sys; sys.path.insert(0, {TOOLS!r}); import crew; print(crew.mail_adapter())')
        self.assertEqual(r.stdout.strip(), 'eml', r.stderr)

if __name__ == '__main__':
    unittest.main()
