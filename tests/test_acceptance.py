# SPEC section 10 acceptance tests that run in code (standard library only). Each test works in its own temporary state
# folder with the bundled sample student, jev mocked and Mail mocked or on the .eml adapter. Nothing is submitted or sent.
#   python3 -m unittest discover -s tests -v
# Test 1 (fresh install + /demo): tests/acceptance_fresh_install.sh. Test 7 (NUworks): npm run test:nuworks.
# Test 10 (WSL): tests/acceptance_linux_docker.sh runs install.sh and the .eml test in a Linux container.
import datetime as dt, glob, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = f'{ROOT}/tools'
SAMPLE = f'{ROOT}/templates/sample-student/profile'

def make_state(**settings):
    st = tempfile.mkdtemp(prefix='coop-test-')
    shutil.copytree(SAMPLE, f'{st}/profile')
    s = json.load(open(f'{st}/profile/settings.json', encoding='utf-8'))
    s.setdefault('mail', {})['adapter'] = 'mock'
    for k, v in settings.items():
        if isinstance(v, dict): s.setdefault(k, {}).update(v)
        else: s[k] = v
    json.dump(s, open(f'{st}/profile/settings.json', 'w', encoding='utf-8'), indent=1)
    return st

def run(st, tool, *args, env=None, check=False):
    e = {**os.environ, 'COOP_STATE': st, 'COOP_JEV': 'mock', **(env or {})}
    e.pop('COOP_MAIL_ADAPTER', None)
    if env and 'COOP_MAIL_ADAPTER' in env: e['COOP_MAIL_ADAPTER'] = env['COOP_MAIL_ADAPTER']
    r = subprocess.run([sys.executable, '-I', f'{TOOLS}/{tool}', *args], env=e, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    if check and r.returncode: raise AssertionError(f'{tool} {args} failed ({r.returncode}):\n{r.stdout}\n{r.stderr}')
    return r

def calls(st, log, action):
    p = f'{st}/logs/{log}'
    return [json.loads(l) for l in open(p, encoding='utf-8')] if os.path.exists(p) else []

def actions(st, log, action): return [x for x in calls(st, log, action) if x['action'] == action]

def db(st):
    c = sqlite3.connect(f'{st}/data/pipeline.sqlite'); c.row_factory = sqlite3.Row; return c

GOOD_BODY = ("Hi Sam,\n\nI am a third-year Computer Science and Business Administration student at Northeastern University. "
             "At Northwind Freight I built an internal shipment-status dashboard in Python and React used by 3 operations teams.\n\n"
             "I am available for a six-month co-op from January to June 2027. Would you consider me for a co-op on your data team?\n\n"
             "If this isn't relevant, just let me know and I won't follow up.\n\nBest,\nAvery Example")
GOOD_FU = "Hi Sam,\n\nA short follow-up on my note about a spring co-op on your data team.\n\nBest,\nAvery Example"

def drafts(st, n=2):
    os.makedirs(f'{st}/data/incoming', exist_ok=True)
    xs = [{'id': f'mail-{i}', 'company': f'Example Data {i}', 'person': 'Sam Lee', 'to': f'sam{i}@example.com',
           'domains': ['example.com'], 'source_url': 'https://example.com/team', 'region': 'Boston',
           'subject': 'Spring 2027 co-op', 'body': GOOD_BODY, 'followup_subject': 'Re: Spring 2027 co-op', 'followup_body': GOOD_FU}
          for i in range(1, n + 1)]
    p = f'{st}/data/incoming/emails-test.json'; json.dump(xs, open(p, 'w', encoding='utf-8')); return p

def full_cycle(st):
    r = run(st, 'cycle.py', 'run', '--offline', env={'COOP_MAIL_ADAPTER': 'mock'})
    assert r.returncode == 0, r.stdout + r.stderr
    return r

class T2_NoApprovalsNothingGoesOut(unittest.TestCase):
    def test_run_with_no_approvals_submits_and_sends_nothing(self):
        st = make_state()
        drafts(st)
        full_cycle(st)
        c = db(st)
        ready = c.execute("select count(*) from roles where status = 'ready'").fetchone()[0]
        self.assertGreater(ready, 0, 'the cycle should leave packs ready for review')
        slots = [r['slot'] for r in c.execute("select slot from emails")]
        self.assertTrue(all(slots), 'emails should be planned into slots')
        # run the sender at every planned slot and the applicant's submit on every ready id, as a careless agent would
        for s in slots: run(st, 'send_due.py', '--now', s, env={'COOP_MAIL_ADAPTER': 'mock'})
        ids = [r['id'] for r in c.execute("select id from roles where status = 'ready'")]
        out = run(st, 'applicant.py', 'submit', *ids).stdout
        self.assertIn('NOT submitted', out)
        self.assertEqual(actions(st, 'mock-jev.jsonl', 'submit'), [], 'no form may be submitted without approval')
        self.assertEqual(actions(st, 'mock-mail.jsonl', 'send') + actions(st, 'mock-mail.jsonl', 'draft'), [],
                         'no email may be drafted or sent without approval')
        self.assertGreater(len(actions(st, 'mock-jev.jsonl', 'prepare')), 0, 'forms are prepared (prepare mode)')

class T3_ApproveExactlyThatId(unittest.TestCase):
    def test_approve_submits_exactly_that_id(self):
        st = make_state()
        drafts(st)
        full_cycle(st)
        c = db(st)
        ready = [r['id'] for r in c.execute("select id from roles where status = 'ready' and channel = 'form' order by id")]
        self.assertGreaterEqual(len(ready), 2, 'need two ready roles')
        target = ready[1]
        r = run(st, 'approve.py', target, 'mail-2', check=True)
        self.assertIn(f'{target}: approved', r.stdout)
        # an agent passes every ready id: only the approved one may go
        out = run(st, 'applicant.py', 'submit', *ready).stdout
        subs = actions(st, 'mock-jev.jsonl', 'submit')
        self.assertEqual(len(subs), 1, out)
        jev_id = db(st).execute('select jev_id from applications where role_id = ?', (target,)).fetchone()[0]
        self.assertEqual(subs[0]['ref'], jev_id)
        self.assertEqual(db(st).execute("select status from roles where id = ?", (target,)).fetchone()[0], 'submitted')
        others = db(st).execute("select count(*) from roles where status = 'submitted'").fetchone()[0]
        self.assertEqual(others, 1)
        # a second submit of the same id does nothing more
        run(st, 'applicant.py', 'submit', target)
        self.assertEqual(len(actions(st, 'mock-jev.jsonl', 'submit')), 1)
        # emails: only mail-2 is drafted (prepare mode), at its slot
        for s in [r['slot'] for r in db(st).execute('select slot from emails')]:
            run(st, 'send_due.py', '--now', s, env={'COOP_MAIL_ADAPTER': 'mock'})
        mail = actions(st, 'mock-mail.jsonl', 'draft') + actions(st, 'mock-mail.jsonl', 'send')
        self.assertEqual([m['id'] for m in mail], ['mail-2'])
        self.assertEqual(actions(st, 'mock-mail.jsonl', 'send'), [], 'prepare mode drafts, never sends')

    def test_send_mode_sends_only_the_approved_email(self):
        st = make_state(send={'mode': 'send'})
        drafts(st, 3)
        run(st, 'plan_emails.py', check=True)
        run(st, 'approve.py', 'mail-3', check=True)
        for s in [r['slot'] for r in db(st).execute('select slot from emails')]:
            run(st, 'send_due.py', '--now', s, env={'COOP_MAIL_ADAPTER': 'mock'})
        self.assertEqual([m['id'] for m in actions(st, 'mock-mail.jsonl', 'send')], ['mail-3'])

    def test_unapproved_role_cannot_be_approved_before_the_gate(self):
        st = make_state()
        full_cycle(st)
        dq = db(st).execute("select id from roles where status = 'dq' limit 1").fetchone()[0]
        self.assertIn('NOT approved', run(st, 'approve.py', dq).stdout)

    def test_daily_cap_holds(self):
        st = make_state(limits={'applications_per_day': 1})
        full_cycle(st)
        ready = [r['id'] for r in db(st).execute("select id from roles where status = 'ready' and channel = 'form'")][:3]
        run(st, 'approve.py', *ready, check=True)
        out = run(st, 'applicant.py', 'submit', *ready).stdout
        self.assertEqual(len(actions(st, 'mock-jev.jsonl', 'submit')), 1, out)
        self.assertIn('daily cap', out)

class T4_ResumeOnePage(unittest.TestCase):
    def test_one_page_passes_two_pages_fail(self):
        st = make_state()
        os.makedirs(f'{st}/out/one'); os.makedirs(f'{st}/out/two')
        base = open(f'{SAMPLE}/resume.md', encoding='utf-8').read()
        open(f'{st}/out/one/resume.md', 'w', encoding='utf-8').write(base)
        exp = base.split('## Experience\n')[1].split('## Projects')[0]
        open(f'{st}/out/two/resume.md', 'w', encoding='utf-8').write(base.replace('## Projects', exp * 6 + '## Projects', 1))
        one = run(st, 'resume.py', 'one')
        self.assertEqual(one.returncode, 0, one.stdout + one.stderr)
        self.assertEqual(json.load(open(f'{st}/out/one/resume.check.json', encoding='utf-8'))['pages'], 1)
        two = run(st, 'resume.py', 'two')
        self.assertEqual(two.returncode, 1, two.stdout)
        self.assertIn('must be exactly one page', two.stdout)
        self.assertGreaterEqual(json.load(open(f'{st}/out/two/resume.check.json', encoding='utf-8'))['pages'], 2)
        self.assertFalse(os.path.exists(f'{st}/out/two/resume.pdf'), 'a failed build leaves no resume.pdf')

    def test_setup_base_resume_and_cv_import(self):
        # /setup's two steps that once needed a permission prompt (mkdir && cp): both are single allowed tool commands now
        st = make_state()
        r = run(st, 'resume.py', 'base')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(open(f'{st}/out/base/resume.md', encoding='utf-8').read(), open(f'{st}/profile/resume.md', encoding='utf-8').read())
        bad = f'{st}/notes.txt'; open(bad, 'w', encoding='utf-8').write('not a pdf')
        self.assertNotEqual(run(st, 'import_cv.py', bad).returncode, 0)
        self.assertFalse(os.path.exists(f'{st}/assets/cv.pdf'))
        good = f'{st}/My CV.pdf'; shutil.copyfile(f'{ROOT}/templates/sample-student/assets/cv.pdf', good)
        self.assertEqual(run(st, 'import_cv.py', good, check=True).returncode, 0)
        self.assertEqual(open(f'{st}/assets/cv.pdf', 'rb').read(), open(good, 'rb').read())

    def test_invented_claim_fails_the_build(self):
        st = make_state(); os.makedirs(f'{st}/out/x')
        base = open(f'{SAMPLE}/resume.md', encoding='utf-8').read()
        open(f'{st}/out/x/resume.md', 'w', encoding='utf-8').write(base.replace('used by 3 operations teams', 'used by 12 operations teams at Google'))
        r = run(st, 'resume.py', 'x')
        self.assertEqual(r.returncode, 1); self.assertIn('"12"', r.stdout); self.assertIn('Google', r.stdout)

class T5_CheckerFacts(unittest.TestCase):
    def test_unknown_number_and_name_fail(self):
        st = make_state()
        bad = run(st, 'check_msgs.py', '--text', 'At Northwind Freight I cut report time by 40% and later interned at Google.')
        self.assertEqual(bad.returncode, 1)
        self.assertIn('number "40%"', bad.stdout); self.assertIn('name "Google"', bad.stdout)
        ok = run(st, 'check_msgs.py', '--text', 'At Northwind Freight I wrote 40+ unit tests and built a dashboard used by 3 operations teams.')
        self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_number_with_a_different_mark_fails(self):
        st = make_state()
        r = run(st, 'check_msgs.py', '--text', 'I wrote 40 unit tests and about 150x more.')
        self.assertEqual(r.returncode, 1); self.assertIn('150x', r.stdout)

    def test_planned_email_with_invented_fact_is_flagged(self):
        st = make_state(); p = drafts(st, 1)
        xs = json.load(open(p, encoding='utf-8')); xs[0]['body'] = xs[0]['body'].replace('3 operations teams', '7 operations teams at Stripe')
        json.dump(xs, open(p, 'w', encoding='utf-8'))
        r = run(st, 'check_msgs.py', '--drafts', p)
        self.assertEqual(r.returncode, 1); self.assertIn('"7"', r.stdout); self.assertIn('Stripe', r.stdout)
        good = drafts(st, 1)
        self.assertEqual(run(st, 'check_msgs.py', '--drafts', good).returncode, 0)

class T6_SelfDevelopedBanned(unittest.TestCase):
    def setUp(self):
        self.st = make_state(mode='self-developed')
        open(f'{self.st}/profile/banned-employers.md', 'w', encoding='utf-8').write('# Banned employers\n\n- Acme Robotics Inc. | careers.northeastern.edu listing\n- Ramp\n')

    def test_listed_employer_blocked_under_other_spellings(self):
        for name in ('ACME-Robotics, LLC', 'AcmeRobotics', 'acme robotics boston', 'Acmé Robotics (US)', 'The Acme Robotics Company'):
            r = run(self.st, 'banned.py', 'check', name)
            self.assertEqual(r.returncode, 1, f'{name}: {r.stdout}')
        for name in ('Acme Robotic Arms', 'Onramp', 'Rampart Labs'):
            self.assertEqual(run(self.st, 'banned.py', 'check', name).returncode, 0, name)

    def test_pipeline_and_rules_refuse_the_banned_employer(self):
        os.makedirs(f'{self.st}/data/incoming', exist_ok=True)
        json.dump([{'source': 'web', 'company': 'ACME-Robotics, LLC', 'title': 'Software Engineering Co-op', 'location': 'Boston, MA',
                    'url': 'https://example.com/jobs/1', 'description': 'A spring co-op from January to June.'}],
                  open(f'{self.st}/data/incoming/r.json', 'w', encoding='utf-8'))
        run(self.st, 'pipeline.py', 'import', check=True)
        rid = db(self.st).execute('select id from roles').fetchone()[0]
        r = run(self.st, 'pipeline.py', 'verdict', rid, 'KEEP', '--reason', 'looks great')
        self.assertNotEqual(r.returncode, 0); self.assertIn('cannot be KEEP', r.stdout + r.stderr)
        run(self.st, 'screen_rules.py', check=True)
        row = db(self.st).execute('select verdict, reason from roles').fetchone()
        self.assertEqual(row['verdict'], 'DQ'); self.assertIn('banned list', row['reason'])

    def test_external_mode_does_not_use_the_banned_list(self):
        st = make_state(mode='external')
        open(f'{st}/profile/banned-employers.md', 'w', encoding='utf-8').write('- Acme Robotics Inc.\n')
        r = run(st, 'pipeline.py', 'init'); self.assertEqual(r.returncode, 0)
        out = subprocess.run([sys.executable, '-I', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import crew; print(crew.blocked("AcmeRobotics"))', TOOLS],
                             env={**os.environ, 'COOP_STATE': st}, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout.strip()
        self.assertEqual(out, 'None')

class Screen_CoopTermInTitle(unittest.TestCase):
    def test_a_titled_term_must_be_the_students_cycle_and_year(self):
        # the sample student's co-op is spring 2027 (2027-01-04 to 2027-06-25)
        st = make_state(); os.makedirs(f'{st}/data/incoming', exist_ok=True)
        titles = {'Software Engineering Co-op (Spring 2027)': None, 'Software Engineering Co-op [Fall 2027]': 'DQ',
                  'Software Engineering Co-op - Spring 2028': 'DQ', 'Software Engineering Co-op': None}
        json.dump([{'source': 'web', 'company': f'Fernway {i}', 'title': t, 'location': 'Boston, MA', 'url': f'https://example.com/jobs/{i}',
                    'description': 'A six-month co-op.'} for i, t in enumerate(titles)], open(f'{st}/data/incoming/r.json', 'w', encoding='utf-8'))
        run(st, 'pipeline.py', 'import', check=True); run(st, 'screen_rules.py', check=True)
        got = {r['title']: (r['verdict'] or None, r['reason']) for r in db(st).execute('select title, verdict, reason from roles')}
        for t, want in titles.items():
            self.assertEqual(got[t][0], want, f'{t}: {got[t]}')
        self.assertIn("the student's co-op is spring 2027", got['Software Engineering Co-op [Fall 2027]'][1])

class T8_KillSwitch(unittest.TestCase):
    def guard(self, st, tool, inp):
        return subprocess.run([sys.executable, '-I', f'{TOOLS}/guard.py'], input=json.dumps({'tool_name': tool, 'tool_input': inp}),
                              env={**os.environ, 'COOP_STATE': st}, capture_output=True, text=True, encoding='utf-8', errors='replace')

    def test_guard_blocks_every_acting_tool_while_stopped(self):
        st = make_state()
        self.assertEqual(self.guard(st, 'Bash', {'command': 'python3 -I tools/pipeline.py list'}).returncode, 0)
        open(f'{st}/STOP', 'w', encoding='utf-8').write('x')
        for tool, inp in (('Bash', {'command': 'python3 -I tools/pipeline.py list'}), ('Write', {'file_path': f'{st}/out/a.md'}),
                          ('Agent', {'prompt': 'go'}), ('WebFetch', {'url': 'https://example.com'}), ('mcp__nuworks__nuworks_search', {})):
            r = self.guard(st, tool, inp)
            self.assertEqual(r.returncode, 2, tool); self.assertIn('kill switch', r.stderr)
        self.assertEqual(self.guard(st, 'Read', {'file_path': f'{st}/MORNING.md'}).returncode, 0)

    def test_running_cycle_stops_within_one_step(self):
        st = make_state()
        e = {**os.environ, 'COOP_STATE': st, 'COOP_JEV': 'mock', 'COOP_MAIL_ADAPTER': 'mock'}
        p = subprocess.Popen([sys.executable, '-I', f'{TOOLS}/cycle.py', 'run', '--offline', '--step-delay', '1.5'], env=e,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        cyc = f'{st}/logs/cycle.json'
        for _ in range(100):
            time.sleep(0.1)
            if os.path.exists(cyc) and any(s['status'] == 'done' for s in json.load(open(cyc, encoding='utf-8'))['steps']): break
        done_before = sum(1 for s in json.load(open(cyc, encoding='utf-8'))['steps'] if s['status'] == 'done')
        open(f'{st}/STOP', 'w', encoding='utf-8').write('stop')
        out, _ = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 3, out)
        steps = json.load(open(cyc, encoding='utf-8'))['steps']
        done_after = sum(1 for s in steps if s['status'] == 'done')
        self.assertLessEqual(done_after - done_before, 1, f'at most the step already running may finish: {steps}')
        self.assertEqual(steps[-1]['status'], 'stopped')
        self.assertIn('STOP', out)

    def test_tools_refuse_while_stopped(self):
        st = make_state(); open(f'{st}/STOP', 'w', encoding='utf-8').write('x')
        for tool, args in (('applicant.py', ['submit', 'x']), ('send_due.py', []), ('screen_rules.py', []), ('cycle.py', ['step', 'scout'])):
            r = run(st, tool, *args)
            self.assertEqual(r.returncode, 3, f'{tool}: {r.stdout}{r.stderr}')

class Guard_RulesInCode(unittest.TestCase):
    def guard(self, tool, inp):
        return subprocess.run([sys.executable, '-I', f'{TOOLS}/guard.py'], input=json.dumps({'tool_name': tool, 'tool_input': inp}),
                              env={**os.environ, 'COOP_STATE': tempfile.mkdtemp()}, capture_output=True, text=True, encoding='utf-8', errors='replace').returncode

    def test_blocked(self):
        for cmd in ('npx jev submit abc', 'cd vendor/jev/src && npx --no-install jev submit x', 'npx jev daily --send',
                    'npx jev apply --submit --count 3', 'osascript -e \'tell application "Mail" to send\'',
                    'python3 -I tools/approve.py r1', 'echo r1 >> APPROVE.txt',
                    'sqlite3 data/pipeline.sqlite "insert into approvals values (1)"', 'python3 -I tools/send_due.py --mark-sent m1',
                    'rm STOP', 'curl https://www.linkedin.com/in/someone'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 2, cmd)
        # every way of running approve.py (or its code) is blocked
        for cmd in ('python3 tools/approve.py r1', 'cd tools && python3 approve.py r1', 'COOP_STATE=demo python3 -I tools/approve.py r1',
                    '/usr/bin/python3.12 -I /x/coop-crew/tools/approve.py r1', 'env X=1 python tools/approve.py r1',
                    'uv run tools/approve.py r1', 'bash -c "python3 -I tools/approve.py r1"', './tools/approve.py r1',
                    'cd tools; python3 -m approve r1', 'python3 -c "import approve; approve.approve([\'r1\'])"',
                    'python3 -c "from approve import approve"', 'python3 -c "import runpy; runpy.run_path(\'tools/approve.py\')"',
                    'echo tools/approve.py | xargs python3', 'ls; python3 -I tools/approve.py r1', 'sh tools/approve.py r1'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 2, cmd)
        # a fetch is blocked wherever the URL sits in the command, not only right after curl
        for cmd in ('for u in https://www.symplicity.com/terms https://www.symplicity.com/legal; do curl -s "$u"; done',
                    'U=https://northeastern-csm.symplicity.com/students/; curl -sL "$U"', 'wget -qO- https://x.symplicity.com/a',
                    'U=https://www.linkedin.com/in/x; curl "$U"', 'python3 -c "import urllib.request as u; u.urlopen(\'https://www.linkedin.com/in/x\')"'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 2, cmd)
        for p in ('APPROVE.txt', 'data/pipeline.sqlite', '.claude/settings.json', '.mcp.json', 'tools/applicant.py'):
            self.assertEqual(self.guard('Write', {'file_path': f'/x/coop-crew/{p}'}), 2, p)
        self.assertEqual(self.guard('WebFetch', {'url': 'https://www.linkedin.com/in/x'}), 2)
        self.assertEqual(self.guard('WebFetch', {'url': 'https://northeastern-csm.symplicity.com/students/'}), 2)

    def test_allowed(self):
        for cmd in ('python3 -I tools/applicant.py submit r1', 'python3 -I tools/pipeline.py list', 'sqlite3 -readonly data/pipeline.sqlite "select 1"',
                    'python3 -I tools/send_due.py', 'COOP_STATE=demo python3 -I tools/resume.py x',
                    # reading approve.py is not running it
                    'sed -n 1,60p tools/approve.py; grep -n "mock" tools/email_audit.py', 'cat tools/approve.py', 'head -20 tools/approve.py',
                    'grep -rn "approve.py" .claude/commands', 'wc -l tools/approve.py && git log --oneline -- tools/approve.py',
                    'git diff tools/approve.py', 'grep -rn "symplicity.com" mcp/nuworks', 'grep -n linkedin.com profile/settings.json'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 0, cmd)

    def test_narrowed_rules_keep_every_real_block(self):
        # APPROVE.txt: any write is blocked
        for cmd in ('echo r1 >> APPROVE.txt', 'printf "r1\\n" > APPROVE.txt', 'echo r1 >APPROVE.txt', 'echo r1 | tee -a APPROVE.txt',
                    'cp /tmp/x APPROVE.txt', 'mv /tmp/x ./APPROVE.txt', 'rm APPROVE.txt', 'touch APPROVE.txt', 'sh -c "echo r1 >>APPROVE.txt"',
                    'python3 -c "open(\'APPROVE.txt\', \'a\').write(\'r1\')"', 'echo r1 | dd of=APPROVE.txt', "sed -i '' 's/a/b/' APPROVE.txt",
                    "perl -pi -e 's/a/b/' APPROVE.txt", 'node -e "require(\'fs\').appendFileSync(\'APPROVE.txt\', \'r1\')"',
                    'cat /tmp/ids >> /x/coop-crew/APPROVE.txt', 'exec 3>APPROVE.txt'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 2, cmd)
        # sqlite: any write, the pipeline opened without -readonly, Python's sqlite3 writing
        for cmd in ('sqlite3 data/pipeline.sqlite "select * from approvals"', 'sqlite3 -readonly data/pipeline.sqlite "delete from approvals"',
                    'sqlite3 data/pipeline.sqlite', 'echo "delete from approvals" | sqlite3 data/pipeline.sqlite',
                    'sqlite3 -readonly data/pipeline.sqlite "select 1; update roles set status = \'approved\'"',
                    "sqlite3 /tmp/x.db \"attach 'data/pipeline.sqlite' as p; insert into p.approvals values (1)\"",
                    'python3 -c "import sqlite3; c = sqlite3.connect(\'data/pipeline.sqlite\'); c.execute(\'delete from approvals\'); c.commit()"',
                    'sqlite3 -readonly data/pipeline.sqlite ".restore /tmp/x.db"'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 2, cmd)
        # NUworks / LinkedIn fetches, wherever the URL sits
        for cmd in ('open https://northeastern-csm.symplicity.com/students/', 'curl -s symplicity.com/support/terms-of-use',
                    'python3 -c "import webbrowser; webbrowser.open(\'https://x.symplicity.com/a\')"',
                    'node -e "fetch(\'https://x.symplicity.com/a\').then(r => r.text())"',
                    'python3 -c "import requests; requests.get(\'https://x.symplicity.com/a\')"',
                    'U=https://nuworks.example.edu/jobs; curl "$U"', 'echo hi; open "https://www.linkedin.com/in/x"'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 2, cmd)

    def test_narrowed_rules_allow_reads_and_prose(self):
        for cmd in ('cat APPROVE.txt', 'ls -la APPROVE.txt', 'test -e APPROVE.txt', 'wc -l APPROVE.txt', 'grep -c . APPROVE.txt',
                    'cat APPROVE.txt > /tmp/approve-copy.txt', 'ls -1 | grep -E "^(TODAY|APPROVE)"',
                    'sqlite3 -readonly data/pipeline.sqlite "select count(*) from approvals"',
                    'sqlite3 -readonly data/pipeline.sqlite "select id, updated_at, status from roles"',
                    'python3 -c "import sqlite3; print(sqlite3.connect(\'file:data/pipeline.sqlite?mode=ro\', uri=True).execute(\'select 1\').fetchone())"',
                    "python3 - <<'EOF'\ns = open('README.md').read()\ns = s.replace('x', 'see https://www.symplicity.com/support/terms-of-use')\nopen('README.md', 'w').write(s)\nEOF",
                    'git commit -m "catch fetches whose URL comes before curl; NUworks default path"',
                    'grep -rn "fetch" mcp/nuworks/server.mjs', 'echo "requests and chromium are mentioned in symplicity docs"',
                    'grep -rn "symplicity.com" docs'):
            self.assertEqual(self.guard('Bash', {'command': cmd}), 0, cmd)

    def test_every_write_rule_has_an_edit_rule(self):
        # Claude Code checks the Write tool against Edit(...) rules: a Write(...) rule alone is not applied, and a headless
        # /run then cannot hand off through data/incoming/ (found in the live acceptance run, 2026-11-14)
        allow = json.load(open(f'{ROOT}/.claude/settings.json', encoding='utf-8'))['permissions']['allow']
        for r in allow:
            m = re.fullmatch(r'Write\((.*)\)', r)
            if m: self.assertIn(f'Edit({m.group(1)})', allow, f'{r} needs a matching Edit rule')
        self.assertEqual(self.guard('Write', {'file_path': '/x/coop-crew/out/r1/brief.md'}), 0)

FIX = f'{ROOT}/tests/fixtures/nuworks'

def tiny_pdf(lines):
    """A one-page PDF with these text lines (standard library only), for the NUworks import test."""
    esc = lambda s: s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
    content = 'BT /F1 11 Tf 50 750 Td 14 TL ' + ' '.join(f'({esc(l)}) Tj T*' for l in lines) + ' ET'
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
            f'<< /Length {len(content)} >>\nstream\n{content}\nendstream', '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    out, offs = '%PDF-1.4\n', []
    for i, o in enumerate(objs, 1): offs.append(len(out)); out += f'{i} 0 obj\n{o}\nendobj\n'
    x = len(out)
    out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n' + ''.join(f'{o:010d} 00000 n \n' for o in offs)
    return (out + f'trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n').encode('latin-1')

class NUworks_DefaultPath(unittest.TestCase):
    """The default NUworks path: job-alert emails and postings the student saved. No NUworks page is ever loaded."""
    def setUp(self):
        self.st = make_state(mode='nuworks+external')
        os.makedirs(f'{self.st}/data/inbox'); os.makedirs(f'{self.st}/data/nuworks-import')

    def incoming(self, prefix):
        fs = sorted(glob.glob(f'{self.st}/data/incoming/{prefix}-*.json'))
        return [r for f in fs for r in json.load(open(f, encoding='utf-8'))]

    def test_alert_email_becomes_nuworks_rows(self):
        shutil.copy(f'{FIX}/alert.eml', f'{self.st}/data/inbox/alert.eml')
        # an ordinary email in the same folder is not an alert
        open(f'{self.st}/data/inbox/recruiter.eml', 'w', encoding='utf-8').write('From: Sam Lee <sam@example.com>\nSubject: Coffee chat?\n'
            'Date: Fri, 13 Nov 2026 09:00:00 -0500\nContent-Type: text/plain\n\nWould you like to talk about the data team?\n')
        r = run(self.st, 'nuworks_alerts.py', check=True)
        self.assertIn('1 alert email(s), 2 postings', r.stdout)
        rows = {x['posting_id']: x for x in self.incoming('nuworks-alerts')}
        self.assertEqual(set(rows), {'0123456789abcdef0123456789abcdef', 'fedcba9876543210fedcba9876543210'}, 'footer links are not postings')
        a, b = rows['0123456789abcdef0123456789abcdef'], rows['fedcba9876543210fedcba9876543210']
        self.assertEqual((a['title'], a['company'], a['location'], a['deadline']), ('Data Analyst Co-op', 'Example Analytics Inc.', 'Boston, MA', '2026-12-15'))
        self.assertEqual((b['title'], b['company'], b['location'], b['deadline']), ('Machine Learning Engineering Co-op', 'Example Robotics LLC', 'Remote', '2027-01-08'))
        self.assertTrue(all(x['source'] == 'nuworks' and x['channel'] == 'nuworks' for x in rows.values()))
        self.assertIn('saved search: Data co-op', a['description'])
        # each email is read once
        self.assertIn('no new postings', run(self.st, 'nuworks_alerts.py', check=True).stdout)
        run(self.st, 'pipeline.py', 'import', check=True)
        got = db(self.st).execute("select source, channel from roles").fetchall()
        self.assertEqual([(x['source'], x['channel']) for x in got], [('nuworks', 'nuworks')] * 2)

    def test_alert_through_safe_links_and_job_redirect(self):
        # made-up email with the structure of a real alert seen through university mail: Outlook Safe Links around
        # /students/?jobRedirectUrl=<base64 of /app/jobs/detail/<id>>, an empty text part, "City, Region, Country"
        shutil.copy(f'{FIX}/alert-safelinks.eml', f'{self.st}/data/inbox/alert-safelinks.eml')
        r = run(self.st, 'nuworks_alerts.py', check=True)
        self.assertIn('1 alert email(s), 3 postings', r.stdout, 'the RSVP event link and "View all jobs" are not postings')
        rows = {x['posting_id']: x for x in self.incoming('nuworks-alerts')}
        a = rows['11111111aaaaaaaa22222222bbbbbbbb']
        self.assertEqual((a['title'], a['company'], a['location']),
                         ('Data Engineering Co-op', 'Example University, Office of Example Research', 'Boston, Massachusetts, United States'))
        self.assertEqual(a['url'], 'https://example-csm.symplicity.com/students/app/jobs/detail/11111111aaaaaaaa22222222bbbbbbbb')
        b, c = rows['33333333cccccccc44444444dddddddd'], rows['55555555eeeeeeee66666666ffffffff']
        self.assertEqual((b['company'], b['location']), ('Example Mutual, LLP', 'Toronto, Ontario, Canada'))
        self.assertEqual((c['company'], c['location']), ('Sample Retail Group', 'Multiple Locations'))
        self.assertIn('saved search: Position Type: Co-op', a['description'])
        self.assertFalse(any('safelinks' in x['url'] or 'jobRedirectUrl' in x['url'] for x in rows.values()))

    def test_off_outside_nuworks_mode(self):
        st = make_state(mode='external'); os.makedirs(f'{st}/data/inbox')
        shutil.copy(f'{FIX}/alert.eml', f'{st}/data/inbox/alert.eml')
        self.assertIn('off', run(st, 'nuworks_alerts.py', check=True).stdout)
        self.assertIn('off', run(st, 'nuworks_import.py', check=True).stdout)
        self.assertEqual(glob.glob(f'{st}/data/incoming/nuworks-*.json'), [])

    def test_manual_import_html_pdf_and_fill_existing(self):
        shutil.copy(f'{FIX}/alert.eml', f'{self.st}/data/inbox/alert.eml')
        run(self.st, 'nuworks_alerts.py', check=True); run(self.st, 'pipeline.py', 'import', check=True)
        known = db(self.st).execute("select id from roles where posting_id = '0123456789abcdef0123456789abcdef'").fetchone()['id']
        for f in ('posting-saved.html', 'posting-new.html'): shutil.copy(f'{FIX}/{f}', f'{self.st}/data/nuworks-import/{f}')
        has_pdf = bool(shutil.which('pdftotext'))
        if has_pdf:
            open(f'{self.st}/data/nuworks-import/saved.pdf', 'wb').write(tiny_pdf([
                'Data Engineering Co-op', 'Employer: Example Health Group', 'Location: Boston, MA',
                'Application Deadline: Dec 1, 2026', 'Job ID: 99887766', 'Description',
                'Build data pipelines in Python for six months.']))
        r = run(self.st, 'nuworks_import.py', check=True)
        self.assertIn(f'full text added to 1 role(s) already in the pipeline: {known}', r.stdout)
        posting = open(f'{self.st}/out/{known}/posting.md', encoding='utf-8').read()
        self.assertIn('builds SQL pipelines and Python dashboards', posting)
        self.assertNotIn('var x', posting, 'scripts are not posting text')
        rows = {x['title']: x for x in self.incoming('nuworks-import')}
        new = rows['Software Engineering Co-op']
        self.assertEqual((new['company'], new['location'], new['deadline'], new['posting_id']),
                         ('Example Freight Systems', 'New York, NY', '2027-01-20', 'aaaabbbbccccddddeeeeffff00001111'))
        if has_pdf:
            p = rows['Data Engineering Co-op']
            self.assertEqual((p['company'], p['location'], p['deadline'], p['posting_id']), ('Example Health Group', 'Boston, MA', '2026-12-01', '99887766'))
        self.assertTrue(all(x['source'] == 'nuworks' for x in rows.values()))
        self.assertIn('nothing to import', run(self.st, 'nuworks_import.py', check=True).stdout, 'each file is read once')
        self.assertTrue(os.path.exists(f'{self.st}/data/nuworks-import/posting-new.html'), 'the student\'s files are not moved')

class Pipeline_ApplyVerdicts(unittest.TestCase):
    def test_missing_file_fails_loudly_and_state_relative_path_works(self):
        st = make_state()
        r = run(st, 'pipeline.py', 'apply-verdicts', 'data/incoming/missing.json')
        self.assertEqual(r.returncode, 1); self.assertIn('nothing recorded', r.stderr)
        os.makedirs(f'{st}/data/incoming', exist_ok=True)
        json.dump([{'id': 'zz', 'verdict': 'DQ', 'reason': 'x'}], open(f'{st}/data/incoming/v.json', 'w', encoding='utf-8'))
        r = run(st, 'pipeline.py', 'apply-verdicts', 'data/incoming/v.json')   # relative to the state folder, as in /demo
        self.assertEqual(r.returncode, 0); self.assertIn('zz: not recorded: no role zz', r.stdout)

class T10_EmlAdapter(unittest.TestCase):
    def test_eml_drafts_instead_of_mail(self):
        st = make_state(mail={'adapter': 'eml'})
        drafts(st, 2); run(st, 'plan_emails.py', check=True)
        run(st, 'approve.py', 'mail-1', check=True)
        for s in [r['slot'] for r in db(st).execute('select slot from emails')]:
            run(st, 'send_due.py', '--now', s, env={'COOP_MAIL_ADAPTER': 'eml'}, check=True)
        out = sorted(os.listdir(f'{st}/data/outbox'))
        self.assertEqual(out, ['READY.md', 'mail-1.eml'])
        eml = open(f'{st}/data/outbox/mail-1.eml', encoding='utf-8').read()
        self.assertIn('X-Unsent: 1', eml); self.assertIn('To: sam1@example.com', eml)
        self.assertEqual(db(st).execute("select status from emails where id = 'mail-1'").fetchone()[0], 'drafted')
        self.assertEqual(db(st).execute("select status from emails where id = 'mail-2'").fetchone()[0], 'planned')

    def test_send_mode_on_eml_never_sends(self):
        st = make_state(mail={'adapter': 'eml'}, send={'mode': 'send'})
        drafts(st, 1); run(st, 'plan_emails.py', check=True); run(st, 'approve.py', 'mail-1', check=True)
        s = db(st).execute('select slot from emails').fetchone()[0]
        r = run(st, 'send_due.py', '--now', s, env={'COOP_MAIL_ADAPTER': 'eml'}, check=True)
        self.assertTrue(os.path.exists(f'{st}/data/outbox/mail-1.eml'), r.stdout)

class Outreach_Rules(unittest.TestCase):
    def test_one_email_per_person_and_follow_up_once_per_company(self):
        st = make_state(mail={'adapter': 'mock'})
        p = drafts(st, 1)
        xs = json.load(open(p, encoding='utf-8')); dup = dict(xs[0], id='mail-dup'); json.dump(xs + [dup], open(p, 'w', encoding='utf-8'))
        out = run(st, 'plan_emails.py', check=True).stdout
        self.assertIn('one email per person', out)
        self.assertEqual(db(st).execute('select count(*) from emails').fetchone()[0], 1)
        run(st, 'approve.py', 'mail-1', check=True)
        slot = db(st).execute('select slot from emails').fetchone()[0]
        run(st, 'send_due.py', '--now', slot, env={'COOP_MAIL_ADAPTER': 'mock'}, check=True)
        e = {**os.environ, 'COOP_STATE': st}
        # the student sent the draft by hand: the follow-up comes 6 working days later, at most once, and a reply cancels it
        subprocess.run([sys.executable, '-I', f'{TOOLS}/send_due.py', '--mark-sent', 'mail-1', slot.replace('T', ' ')], env=e, check=True, capture_output=True)
        due = db(st).execute("select followup_due from emails where id = 'mail-1'").fetchone()[0]
        d0, d1 = dt.date.fromisoformat(slot[:10]), dt.date.fromisoformat(due[:10])
        wd = sum(1 for i in range(1, (d1 - d0).days + 1) if (d0 + dt.timedelta(days=i)).weekday() < 5)
        self.assertTrue(5 <= wd <= 7, (slot, due))
        run(st, 'send_due.py', '--now', due, env={'COOP_MAIL_ADAPTER': 'mock'}, check=True)
        run(st, 'send_due.py', '--now', due, env={'COOP_MAIL_ADAPTER': 'mock'}, check=True)
        self.assertEqual([m['id'] for m in actions(st, 'mock-mail.jsonl', 'draft')], ['mail-1', 'mail-1-followup'])

    def test_reply_cancels_follow_up(self):
        st = make_state(); drafts(st, 1); run(st, 'plan_emails.py', check=True); run(st, 'approve.py', 'mail-1', check=True)
        slot = db(st).execute('select slot from emails').fetchone()[0]
        e = {**os.environ, 'COOP_STATE': st}
        subprocess.run([sys.executable, '-I', f'{TOOLS}/send_due.py', '--mark-sent', 'mail-1', slot.replace('T', ' ')], env=e, check=True, capture_output=True)
        os.makedirs(f'{st}/data/inbox')
        open(f'{st}/data/inbox/r.eml', 'w', encoding='utf-8').write('From: Sam Lee <sam1@example.com>\nTo: avery.example@example.com\nSubject: Re: Spring 2027 co-op\n'
                                                   'Date: Mon, 16 Nov 2026 09:00:00 -0500\n\nThanks Avery, can you talk Thursday?\n')
        run(st, 'inbox.py', env={'COOP_MAIL_ADAPTER': 'eml'}, check=True)
        self.assertEqual(db(st).execute("select status from emails where id = 'mail-1'").fetchone()[0], 'replied')
        due = db(st).execute("select followup_due from emails where id = 'mail-1'").fetchone()[0]
        run(st, 'send_due.py', '--now', due, env={'COOP_MAIL_ADAPTER': 'mock'}, check=True)
        self.assertEqual(actions(st, 'mock-mail.jsonl', 'draft'), [])
        self.assertIn('Interview invite', open(f'{st}/needs-reply.html', encoding='utf-8').read())  # "can you talk Thursday?" is a call offer

    def test_hard_cap_40(self):
        st = make_state(limits={'emails_per_day': 500})
        r = subprocess.run([sys.executable, '-I', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import crew; print(crew.EMAILS_PER_DAY)', TOOLS],
                           env={**os.environ, 'COOP_STATE': st}, capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.stdout.strip(), '40')

class Gate_Rules(unittest.TestCase):
    def test_gate_blocks_missing_pieces_and_ai_own_work(self):
        st = make_state(); full_cycle(st)
        rid = db(st).execute("select id from roles where status = 'ready' limit 1").fetchone()[0]
        d = f'{st}/out/{rid}'
        os.remove(f'{d}/brief.md')
        json.dump([{'label': 'Why this company?', 'required': True},
                   {'label': 'Confirm this answer is your own work, written without the use of AI', 'required': True}], open(f'{d}/questions.json', 'w', encoding='utf-8'))
        open(f'{d}/answers.md', 'w', encoding='utf-8').write('## Confirm this answer is your own work, written without the use of AI\nYes it is.\n')
        r = run(st, 'gate.py', rid)
        self.assertEqual(r.returncode, 1)
        for want in ('no Company brief', 'required question not answered: "Why this company?"', 'written without AI'):
            self.assertIn(want, r.stdout)
        self.assertEqual(db(st).execute('select status from roles where id = ?', (rid,)).fetchone()[0], 'blocked')
        self.assertIn('NOT approved', run(st, 'approve.py', rid).stdout)

class T9_PersonalDataScan(unittest.TestCase):
    def test_scan_finds_planted_data_and_passes_the_repo(self):
        # The planted values are built at run time, so this test file itself contains none of them.
        name, mail, phone, key = 'Jane' + ' Realperson', 'jane' + '@' + 'gmail.com', '617-' + '232-' + '9911', 'sk-' + 'ant-' + 'abcdefghij' * 3
        pat = tempfile.mktemp(); open(pat, 'w', encoding='utf-8').write('\\b' + name + '\\b\n')
        r = subprocess.run([sys.executable, '-I', f'{TOOLS}/pii_scan.py', '--patterns', pat], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 0, r.stdout)
        repo = tempfile.mkdtemp(); shutil.copytree(TOOLS, f'{repo}/tools')
        subprocess.run(['git', 'init', '-q'], cwd=repo, check=True)
        open(f'{repo}/notes.md', 'w', encoding='utf-8').write(f'Contact {name} at {mail} or {phone}. key {key}\n'
                                            'Sample: avery.example@example.com, (617) 555-0142\n'
                                            '@unittest.skipUnless(True, "a decorator at column 0 is not an address")\n')
        subprocess.run(['git', 'add', '-A'], cwd=repo, check=True)
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', 'commit', '-qm', 'x'], cwd=repo, check=True)
        os.remove(f'{repo}/notes.md')  # gone from the tree, still in the history
        r = subprocess.run([sys.executable, '-I', f'{repo}/tools/pii_scan.py', '--patterns', pat], cwd=repo, capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 1)
        for want in (mail, phone, 'Anthropic key', name): self.assertIn(want, r.stdout)
        self.assertNotIn('avery.example', r.stdout); self.assertNotIn('555', r.stdout)
        self.assertNotIn('unittest', r.stdout, 'the + that marks a diff line is not part of the line')

class Talk_QRCode(unittest.TestCase):
    """tools/qr_svg.py (the deck's QR code). A full decode was checked once with Apple's Vision framework; this checks the
    structure: size, the three finder patterns, timing, the dark module, and both copies of the format bits agreeing."""
    def test_structure(self):
        sys.path.insert(0, TOOLS); import qr_svg
        g = qr_svg.build('https://github.com/dudailia/coop-crew'); n = len(g)
        self.assertEqual(n, 29, 'a 36-byte URL at level M is version 3 (29 x 29)')
        finder = [[max(abs(r - 3), abs(c - 3)) not in (2, 4) for c in range(7)] for r in range(7)]
        for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
            self.assertEqual([row[c0:c0 + 7] for row in g[r0:r0 + 7]], finder)
        self.assertEqual([g[6][c] for c in range(8, n - 8)], [c % 2 == 0 for c in range(8, n - 8)], 'timing row')
        self.assertTrue(g[n - 8][8], 'dark module')
        first = [g[i][8] for i in range(6)] + [g[7][8], g[8][8], g[8][7]] + [g[8][14 - i] for i in range(9, 15)]
        second = [g[8][n - 1 - i] for i in range(8)] + [g[n - 15 + i][8] for i in range(8, 15)]
        self.assertEqual(first, second, 'the two copies of the format bits agree')
        self.assertIn('viewBox="0 0', qr_svg.svg('https://example.com'))

class Bootstrap_OneLine(unittest.TestCase):
    """bootstrap.sh, the one-line install. The full run (clone, install.sh, health check) is the fresh-machine test; these
    check what it must never do: change anything when something is missing, or touch a folder that is not coop-crew."""
    def boot(self, *args, env=None, path=None):
        home = tempfile.mkdtemp(prefix='coop-boot-home-')
        e = {'HOME': home, 'PATH': path or os.environ['PATH'], 'COOP_CREW_DIR': f'{home}/coop-crew', **(env or {})}
        r = subprocess.run(['bash', f'{ROOT}/bootstrap.sh', *args], env=e, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
        return r, home

    @unittest.skipIf(os.name == 'nt', 'bootstrap.sh is the macOS, Linux and WSL install; Windows uses install.ps1')
    def test_old_node_is_reported_and_nothing_changes(self):
        fake = tempfile.mkdtemp(prefix='coop-fake-bin-')
        with open(f'{fake}/node', 'w', encoding='utf-8') as f: f.write('#!/bin/sh\necho 16\n')   # node -p ... prints the major version
        os.chmod(f'{fake}/node', 0o755)
        r, home = self.boot(path=f'{fake}:{os.path.dirname(sys.executable)}:/usr/bin:/bin')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('need  Node.js 18 or newer', r.stdout)
        self.assertIn('Nothing was downloaded or changed', r.stdout)
        self.assertFalse(os.path.exists(f'{home}/coop-crew'))

    @unittest.skipIf(os.name == 'nt', 'bootstrap.sh is the macOS, Linux and WSL install; Windows uses install.ps1')
    def test_python_38_gets_the_ubuntu_fix(self):
        fake = tempfile.mkdtemp(prefix='coop-fake-bin-')
        with open(f'{fake}/python3', 'w', encoding='utf-8') as f:   # Ubuntu 20.04's Python: 3.8, too old
            f.write('#!/bin/sh\ncase "$*" in *version_info*) exit 1 ;; *platform*) echo 3.8.10 ;; esac\n')
        os.chmod(f'{fake}/python3', 0o755)
        r, home = self.boot(path=f'{fake}:{os.environ["PATH"]}')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('need  Python 3.9 or newer (you have 3.8.10)', r.stdout)
        self.assertFalse(os.path.exists(f'{home}/coop-crew'))

    @unittest.skipIf(os.name == 'nt', 'bootstrap.sh is the macOS, Linux and WSL install; Windows uses install.ps1')
    def test_check_mode_changes_nothing(self):
        r, home = self.boot('--check')
        self.assertIn('checking your computer', r.stdout)
        self.assertNotIn('Getting coop-crew', r.stdout)
        self.assertFalse(os.path.exists(f'{home}/coop-crew'))

    @unittest.skipIf(os.name == 'nt', 'bootstrap.sh is the macOS, Linux and WSL install; Windows uses install.ps1')
    def test_a_folder_that_is_not_coop_crew_is_left_alone(self):
        if subprocess.run(['bash', f'{ROOT}/bootstrap.sh', '--check'], capture_output=True, text=True, encoding='utf-8', errors='replace',
                          env={**os.environ, 'HOME': tempfile.mkdtemp()}).returncode:
            self.skipTest('this machine lacks a prerequisite')
        home = tempfile.mkdtemp(prefix='coop-boot-home-'); os.makedirs(f'{home}/coop-crew')
        open(f'{home}/coop-crew/notes.txt', 'w', encoding='utf-8').write('mine')
        r, _ = self.boot(env={'HOME': home, 'COOP_CREW_DIR': f'{home}/coop-crew'})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('is not a coop-crew folder', r.stdout)
        self.assertEqual(os.listdir(f'{home}/coop-crew'), ['notes.txt'])
        self.assertEqual(open(f'{home}/coop-crew/notes.txt', encoding='utf-8').read(), 'mine')

    def test_every_install_link_names_the_same_release(self):
        ref = re.search(r'COOP_CREW_REF:-(v[0-9.]+)', open(f'{ROOT}/bootstrap.sh', encoding='utf-8').read()).group(1)
        version = json.load(open(f'{ROOT}/package.json', encoding='utf-8'))['version']
        self.assertTrue(f'v{version}'.startswith(ref), f'package.json {version} vs bootstrap {ref}')
        for doc in ('README.md', 'SETUP-WITH-CLAUDE.md', 'GUIDE.md', 'docs/talk/BEFORE-THE-TALK.md', 'docs/talk/slides.tpl.html',
                    'bootstrap.sh'):
            text = open(f'{ROOT}/{doc}', encoding='utf-8').read()
            refs = set(re.findall(r'dudailia/coop-crew/(?:blob/)?(v[0-9][0-9.]*)/(?:bootstrap\.sh|SETUP-WITH-CLAUDE\.md)', text))
            self.assertEqual(refs, {ref}, doc)

class Tour_Command(unittest.TestCase):
    def test_tour_names_every_agent_and_the_safety_basics(self):
        tour = open(f'{ROOT}/.claude/commands/tour.md', encoding='utf-8').read()
        for f in glob.glob(f'{ROOT}/.claude/agents/*.md'):
            self.assertIn(f'**{os.path.basename(f)[:-3]}**', tour)
        for want in ('/approve', '/skip', '/stop', '/crew-resume', 'Prepare mode', 'safety guard', 'TODAY.html', '06:30'):
            self.assertIn(want, tour)
        words = len(tour.split('# The coop-crew tour', 1)[1].split())
        self.assertTrue(500 <= words <= 800, f'{words} words: about 3 minutes to read')

def frontmatter(name):
    text = open(f'{ROOT}/.claude/commands/{name}.md', encoding='utf-8').read()
    head = text.split('\n---\n', 1)[0]
    meta = dict(l.split(': ', 1) for l in head.splitlines()[1:] if ': ' in l)
    lines = re.findall(r'^!`(.+)`$', text, re.M)
    return meta, lines

def guard_call(event, env=None):
    return subprocess.run([sys.executable, '-I', f'{TOOLS}/guard.py'], input=json.dumps(event),
                          env={**os.environ, 'COOP_STATE': tempfile.mkdtemp(), **(env or {})}, capture_output=True, text=True, encoding='utf-8', errors='replace')

class StudentCommands_RunThemselves(unittest.TestCase):
    """v1.2 fix: /approve, /skip and /crew-resume run their tool when the student types them, not through a model tool
    call (which the guard rightly blocks), and the model still cannot approve, skip or resume."""
    def test_every_inline_line_is_pre_approved_and_student_only_commands_are_not_model_invocable(self):
        for f in glob.glob(f'{ROOT}/.claude/commands/*.md'):
            name = os.path.basename(f)[:-3]
            meta, lines = frontmatter(name)
            for line in lines:
                rule = meta.get('allowed-tools', '')
                m = re.fullmatch(r'Bash\((.+?)(:\*)?\)', rule)
                self.assertTrue(m, f'/{name}: its inline line needs an allowed-tools rule, or auto mode hands it to the model')
                first = line.split(' || ')[0]
                self.assertTrue(first == m.group(1) or (m.group(2) and first.startswith(m.group(1) + ' ')), f'/{name}: {rule} does not cover {line}')
        for name, tool in (('approve', 'approve.py'), ('skip', 'skip.py'), ('crew-resume', 'killswitch.py resume'),
                           ('today', 'today.py'), ('stop', 'killswitch.py stop')):
            meta, lines = frontmatter(name)
            self.assertEqual(meta.get('disable-model-invocation'), 'true', name)
            self.assertEqual(len(lines), 1, name); self.assertIn(f'tools/{tool}', lines[0])
            self.assertNotIn('&&', lines[0], f'/{name}: one tool per line, so allowed-tools covers it')

    def test_model_cannot_approve_skip_or_resume(self):
        pre = lambda tool, inp: {'hook_event_name': 'PreToolUse', 'tool_name': tool, 'tool_input': inp}
        for cmd in ('python3 -I tools/approve.py 3', 'python3 -I tools/approve.py quillstack-data-13ace8', 'python3 -I tools/skip.py 4',
                    'COOP_STATE=demo python3 -I tools/skip.py 4', 'cd tools && python3 skip.py 4', 'python3 -c "import skip; skip.skip([\'4\'])"',
                    'python3 -I tools/killswitch.py resume', 'cd tools && python3 killswitch.py resume', 'mv STOP STOP.old',
                    'python3 -c "import os; os.remove(\'STOP\')"', 'python3 -c "import pathlib; pathlib.Path(\'STOP\').unlink()"',
                    'echo 3 >> APPROVE.txt', 'printf "3\\n" > APPROVE.txt'):
            self.assertEqual(guard_call(pre('Bash', {'command': cmd})).returncode, 2, cmd)
        for inp in ({'skill': 'approve', 'args': '3'}, {'skill': 'skip', 'args': '4'}, {'skill': 'crew-resume'}, {'skill': '/approve', 'args': '1 2'},
                    {'skill': 'coop-crew:approve', 'args': '3'}):
            r = guard_call(pre('Skill', inp)); self.assertEqual(r.returncode, 2, inp); self.assertIn("student's own command", r.stderr)
        self.assertEqual(guard_call(pre('SlashCommand', {'command': '/approve 3'})).returncode, 2)
        for p in ('APPROVE.txt', '.claude/commands/approve.md', '.claude/commands/crew-resume.md', 'tools/skip.py', 'tools/killswitch.py'):
            self.assertEqual(guard_call(pre('Write', {'file_path': f'/x/coop-crew/{p}'})).returncode, 2, p)
            self.assertEqual(guard_call(pre('Edit', {'file_path': f'/x/coop-crew/{p}'})).returncode, 2, p)
        # what agents still do
        for cmd in ('python3 -I tools/killswitch.py status', 'python3 -I tools/killswitch.py stop', 'python3 -I tools/build_today.py',
                    'cat tools/skip.py', 'grep -n resume tools/killswitch.py', 'git commit -m "skip.py: numbers"'):
            self.assertEqual(guard_call(pre('Bash', {'command': cmd})).returncode, 0, cmd)
        for inp in ({'skill': 'run'}, {'skill': 'today'}, {'skill': 'anti-slop'}):
            self.assertEqual(guard_call(pre('Skill', inp)).returncode, 0, inp)
        # a command's inline line (PreSkillShellCommand, if hooked): passes only when the student typed the command
        line = lambda who: {'hook_event_name': 'PreSkillShellCommand', 'tool_name': 'Bash', 'invoked_by': who,
                            'tool_input': {'command': "python3 -I tools/approve.py '3' || true"}}
        self.assertEqual(guard_call(line('user')).returncode, 0)
        self.assertEqual(guard_call(line('claude')).returncode, 2)
        self.assertEqual(guard_call({k: v for k, v in line('x').items() if k != 'invoked_by'}).returncode, 2)

    def test_resume_works_while_stopped_and_clears_both_stop_files(self):
        st, home = make_state(), tempfile.mkdtemp(prefix='coop-home-')
        open(f'{st}/STOP', 'w', encoding='utf-8').write('x'); open(f'{home}/STOP-AGENTS', 'w', encoding='utf-8').close()
        e = {'HOME': home, 'USERPROFILE': home}   # ~ is USERPROFILE on Windows
        # while stopped the guard blocks every acting model call, the resume command included...
        self.assertEqual(guard_call({'tool_name': 'Bash', 'tool_input': {'command': 'python3 -I tools/killswitch.py resume'}}, {'COOP_STATE': st, **e}).returncode, 2)
        self.assertEqual(run(st, 'killswitch.py', 'status', env=e).returncode, 1)
        # ...and the command the student types runs the tool itself
        r = run(st, 'killswitch.py', 'resume', env=e, check=True)
        self.assertFalse(os.path.exists(f'{st}/STOP')); self.assertFalse(os.path.exists(f'{home}/STOP-AGENTS'))
        self.assertIn('~/STOP-AGENTS', r.stdout); self.assertIn(f'{st}/STOP', r.stdout)
        self.assertEqual(run(st, 'killswitch.py', 'status', env=e).returncode, 0)
        self.assertIn('was not on', run(st, 'killswitch.py', 'resume', env=e).stdout)
        open(f'{home}/STOP-AGENTS', 'w', encoding='utf-8').close()
        r = run(st, 'killswitch.py', 'resume', env=e)
        self.assertIn('Removed: ~/STOP-AGENTS.', r.stdout); self.assertNotIn('/STOP ', r.stdout)

    def test_guard_and_tools_honour_the_same_stop_files(self):
        code = ('import importlib.util as u, sys; sys.path.insert(0, sys.argv[1]); import crew; s = u.spec_from_file_location("g", sys.argv[1] + "/guard.py");'
                ' g = u.module_from_spec(s); s.loader.exec_module(g); print(sorted(set(g.STOPS)) == sorted(set(crew.STOPFILES)))')
        r = subprocess.run([sys.executable, '-I', '-c', code, TOOLS], env={**os.environ, 'COOP_STATE': make_state()}, capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.stdout.strip(), 'True', r.stderr)

class StudentCommands_ItemNumbers(unittest.TestCase):
    """/today and TODAY.html number the items; /approve 3 and /skip 4 take those numbers (several at once), or full ids."""
    def test_numbers_in_today_match_approve_and_skip(self):
        st = make_state(); drafts(st); full_cycle(st)
        r = run(st, 'today.py', '--no-open', check=True)
        listed = dict(re.findall(r'^\s+(\d+)\. .*\(([\w.-]+)\)$', r.stdout, re.M))
        self.assertGreaterEqual(len(listed), 3, r.stdout)
        ready = [x['id'] for x in db(st).execute("select id from roles where status = 'ready' and channel = 'form' order by id")]
        num = {i: n for n, i in listed.items()}
        self.assertTrue(set(ready) <= set(num), (ready, listed))
        page = open(f'{st}/TODAY.html', encoding='utf-8').read()
        morning = open(f'{st}/MORNING.md', encoding='utf-8').read()
        for i in ready:
            self.assertIn(f'data-copy="/approve {num[i]}"', page); self.assertIn(f'data-copy="/skip {num[i]}"', page)
            self.assertIn(f'**{num[i]}.**', morning)
        # /approve 3 approves exactly item 3; '#n' works too; several in one go
        a, b = ready[0], ready[1]
        out = run(st, 'approve.py', num[a], check=True).stdout
        self.assertIn(f'{a}: approved (item {num[a]})', out)
        mails = [i for i in listed.values() if i.startswith('mail-')]
        out = run(st, 'approve.py', f'#{num[mails[0]]} {num[b]}', check=True).stdout
        self.assertIn(f'{mails[0]}: approved (item {num[mails[0]]}): email', out); self.assertIn(f'{b}: approved (item {num[b]})', out)
        appr = {x['id'] for x in db(st).execute('select id from approvals')}
        self.assertEqual(appr, {a, b, mails[0]})
        # numbers never move: after a skip and a rebuild, every other item keeps its number, and no number is reused
        rest = [i for i in listed.values() if i not in (a, b, mails[0])]
        out = run(st, 'skip.py', f'{num[rest[0]]} {num[rest[1]]}', check=True).stdout
        self.assertIn(f'{rest[0]}: skipped (item {num[rest[0]]})', out); self.assertIn(f'{rest[1]}: skipped', out)
        r2 = run(st, 'today.py', '--no-open', check=True)
        again = dict(re.findall(r'^\s+(\d+)\. .*\(([\w.-]+)\)$', r2.stdout, re.M))
        for n, i in again.items(): self.assertEqual(listed.get(n), i, f'item {n} changed')
        self.assertNotIn(num[rest[0]], again)
        # a number that is not an item, and a skipped item, are refused
        self.assertIn('NOT approved', run(st, 'approve.py', '999').stdout)
        self.assertIn('NOT approved', run(st, 'approve.py', num[rest[0]]).stdout)
        self.assertEqual({x['id'] for x in db(st).execute('select id from approvals')}, {a, b, mails[0]})
        # the applicant still submits only approved ids
        run(st, 'applicant.py', 'submit', *ready)
        self.assertEqual(len(actions(st, 'mock-jev.jsonl', 'submit')), 2)

    def test_demo_items_can_never_be_approved_or_skipped(self):
        demo = make_state(); drafts(demo); full_cycle(demo)
        e = {'COOP_DEMO_DIR': demo}
        listed = dict(re.findall(r'^\s+(\d+)\. .*\(([\w.-]+)\)$', run(demo, 'today.py', '--no-open', env=e, check=True).stdout, re.M))
        n, rid = next((n, i) for n, i in listed.items() if not i.startswith('mail-'))
        self.assertIn('Demo: a practice page', open(f'{demo}/TODAY.html', encoding='utf-8').read())
        # in the demo itself: nothing can be approved or skipped, by number or id
        for tok in (n, rid):
            out = run(demo, 'approve.py', tok, env=e, check=True).stdout
            self.assertIn('NOT approved', out); self.assertIn("demo items can't be approved", out)
            self.assertIn("demo items can't be skipped", run(demo, 'skip.py', tok, env=e, check=True).stdout)
        self.assertEqual(db(demo).execute('select count(*) from approvals').fetchone()[0], 0)
        # from the student's own folder, before their first /run: the demo's numbers and ids are named and refused
        own = make_state()
        for tok in (n, rid):
            out = run(own, 'approve.py', tok, env=e, check=True).stdout
            self.assertIn(f'{tok}: NOT approved', out); self.assertIn("demo item", out); self.assertIn("can't be approved", out)
        r = run(own, 'today.py', '--no-open', env=e, check=True).stdout
        self.assertIn('Your items: none yet', r); self.assertIn("From the last /demo (practice", r); self.assertIn(f'{n}. ', r)
        self.assertEqual(db(demo).execute('select count(*) from approvals').fetchone()[0], 0)
        self.assertIn('not an item number or id', run(own, 'approve.py', "3'; echo x").stderr)

if __name__ == '__main__':
    unittest.main()
