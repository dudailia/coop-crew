# Closes items without submitting or sending: /skip <numbers or ids>. A skipped role keeps its files in out/<id>/.
# Run ONLY by the /skip command (the student typing it): the command runs this file itself, and tools/guard.py blocks any
# agent's call to it. Each item is named by its number in /today and TODAY.html (4 or #4) or by its full id. Rebuilds
# TODAY.html afterwards. Demo items (the sample student's practice run) are never touched.
# usage: python3 -I tools/skip.py <number or id> [...] [--why "..."]
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline as P

def skip(ids, why='skipped by the student'):
    c = P.db(); out = []
    for tok in ids:
        if P.is_demo_state():
            d = P.demo_item(tok)
            out.append(f'{tok}: not skipped. {d + ": " if d else ""}{P.DEMO_NOTE.format(verb="skipped")}.'); continue
        i, n, problem = P.resolve(c, tok)
        if problem: out.append(f'{tok}: not skipped. It {problem}'); continue
        name, tag = (i or tok), (f' (item {n})' if i and n else '')  # the id stays the first word of each line
        if i and c.execute('select 1 from roles where id = ?', (i,)).fetchone():
            P.set_status(c, i, 'skipped', why)
            c.execute("delete from approvals where id = ? and kind = 'application' and used_at is null", (i,))
            out.append(f'{name}: skipped{tag}')
        elif i and c.execute('select 1 from emails where id = ?', (i,)).fetchone():
            P.email_status(c, i, 'skipped', why)
            c.execute("delete from approvals where id = ? and kind = 'email' and used_at is null", (i,))
            out.append(f'{name}: skipped{tag} (nothing will be drafted or sent)')
        else:
            d = P.demo_item(tok)
            if d: out.append(f'{tok}: not skipped. {d}: {P.DEMO_NOTE.format(verb="skipped")}.')
            else: out.append(f'{tok}: not skipped. No item or id {tok} in your pipeline (numbers and ids are in TODAY.html; /today shows them)')
    c.commit(); return out

if __name__ == '__main__':
    a = sys.argv[1:]; why = 'skipped by the student'
    if '--why' in a: i = a.index('--why'); why = a[i + 1]; a = a[:i] + a[i + 2:]
    a = [x for y in a for x in re.split(r'[\s,]+', y) if x]
    if not a: sys.exit('usage: /skip <number or id> [...]   (for example /skip 4; the numbers are in /today and TODAY.html)')
    if any(not re.fullmatch(r'#?[A-Za-z0-9_.-]{1,80}', x) for x in a): sys.exit('use the item numbers or ids in TODAY.html, for example /skip 4')
    print('\n'.join(skip(a, why)))
    if not P.is_demo_state():
        import build_today; build_today.build()
