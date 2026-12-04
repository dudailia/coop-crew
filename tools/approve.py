# Records the student's approval of exact items. Run ONLY by the /approve command (the student typing it), never by an
# agent: the command runs this file itself (its allowed-tools line), and .claude/settings.json's PreToolUse hook
# (tools/guard.py) blocks any agent's call to this file and any agent's use of the /approve command. The student can also
# approve by writing ids, one per line, in APPROVE.txt.
# An approval covers one role's application (the applicant then submits that form) or one email with its follow-up (the
# sender then drafts or sends it in its window). NUworks roles are never submitted by the crew: approving one only marks it
# "apply in NUworks yourself". Each item is named by its number in /today and TODAY.html (3 or #3) or by its full id.
# Demo items (the sample student's practice run in demo/) can never be approved.
# usage: python3 -I tools/approve.py <number or id> [<number or id> ...]
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crew as K, pipeline as P

def approve(ids, source='session'):
    c = P.db(); out = []
    for tok in ids:
        tok = tok.strip().strip(',')
        if not tok: continue
        if P.is_demo_state():
            d = P.demo_item(tok)
            out.append(f'{tok}: NOT approved. {d + ": " if d else ""}{P.DEMO_NOTE.format(verb="approved")}.'); continue
        i, n, problem = P.resolve(c, tok)
        if problem: out.append(f'{tok}: NOT approved. It {problem}'); continue
        name, tag = (i or tok), (f' (item {n})' if i and n else '')  # the id stays the first word of each line
        r = c.execute('select id, status, channel, company, title from roles where id = ?', (i,)).fetchone() if i else None
        e = c.execute('select id, kind, company, status from emails where id = ?', (i,)).fetchone() if i else None
        if r:
            if r['status'] not in ('ready', 'approved'):
                out.append(f'{name}: NOT approved. Its status is "{r["status"]}"; only a role whose review pack passed the gate (ready) can be approved'); continue
            kind = 'application'
            c.execute('insert or replace into approvals(id, kind, approved_at, source) values (?,?,?,?)', (i, kind, P.stamp(), source))
            c.execute("update roles set status = 'approved', updated_at = ? where id = ?", (P.stamp(), i))
            P.event(c, 'approved', i, f'{kind} approved by the student ({source})')
            how = 'apply in NUworks yourself (the crew never applies there)' if r['channel'] == 'nuworks' else \
                  'the applicant re-checks the form, then submits it' if r['channel'] == 'form' else 'outreach drafts the email'
            out.append(f'{name}: approved{tag}: {r["company"]}, {r["title"]}. Next: {how}.')
        elif e:
            if e['kind'] == 'linkedin':
                c.execute('insert or replace into approvals(id, kind, approved_at, source) values (?,?,?,?)', (i, 'email', P.stamp(), source))
                P.event(c, 'approved', i, 'LinkedIn note approved: the student sends it by hand')
                out.append(f'{name}: approved{tag}: LinkedIn note for {e["company"]}. Send it yourself on LinkedIn (no LinkedIn automation).'); continue
            if e['status'] not in ('planned', 'approved'):
                out.append(f'{name}: NOT approved. The email is "{e["status"]}"'); continue
            c.execute('insert or replace into approvals(id, kind, approved_at, source) values (?,?,?,?)', (i, 'email', P.stamp(), source))
            P.email_status(c, i, 'approved', f'approved by the student ({source})')
            out.append(f'{name}: approved{tag}: email to {e["company"]}. It goes in its send window ({K.MODE} mode: '
                       f'{"saved as a draft for you to send" if K.MODE == "prepare" else "sent"}), with its follow-up 5 to 7 working days later unless they reply.')
        else:
            d = P.demo_item(tok)
            if d: out.append(f'{tok}: NOT approved. {d}: {P.DEMO_NOTE.format(verb="approved")}.')
            else: out.append(f'{tok}: NOT approved. No item or id {tok} in your pipeline (numbers and ids are in TODAY.html; /today shows them)')
    c.commit()
    return out

if __name__ == '__main__':
    # /approve passes everything as one quoted argument: split on spaces and commas, and accept only id characters.
    ids = [x for a in sys.argv[1:] if not a.startswith('--') for x in re.split(r'[\s,]+', a) if x]
    bad = [x for x in ids if not re.fullmatch(r'#?[A-Za-z0-9_.-]{1,80}', x)]
    if bad: sys.exit(f'not an item number or id: {", ".join(bad)} (use the numbers or ids in TODAY.html, for example /approve 3 4)')
    if not ids: sys.exit('usage: /approve <number or id> [...]   (for example /approve 3 4; the numbers are in /today and TODAY.html)')
    K.exit_if_stopped('/approve')
    print('\n'.join(approve(ids)))
