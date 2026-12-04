# /today in one allowed command: rebuilds TODAY.html and MORNING.md, opens TODAY.html (and needs-reply.html, if there is
# one) in the browser, and prints the numbered items (the numbers /approve and /skip take) and MORNING.md. Reads the
# pipeline and logs only; never touches Mail. Before the student's first /run, when a /demo has run, it also lists the
# demo's numbered items, marked as practice: demo items can't be approved or skipped.
# usage: python3 -I tools/today.py [--no-open] | --items
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crew as K, pipeline as P

LABEL = {'hold': 'question for you (HOLD)', 'pack': 'review pack', 'nuworks': 'NUworks: apply yourself', 'email': 'email or LinkedIn note'}

def open_page(path):
    for opener in ('open', 'xdg-open', 'wslview'):  # macOS, Linux, WSL
        if shutil.which(opener):
            subprocess.run([opener, path], capture_output=True); return True
    return False

def item_lines(c):
    out = []
    for n, kind, r in P.today_items(c):
        what = f"{r['company']}: {r['title']}" if kind != 'email' else f"{r['company']}: {r['person'] or r['to']}"
        state = r['status'] if kind in ('pack', 'nuworks') else LABEL[kind]
        out.append(f'  {n:>3}. {what}  [{state if kind != "pack" else LABEL[kind] + ", " + state}]  ({r["id"]})')
    return out

def main():
    import build_today, morning
    if '--items' in sys.argv:  # used for the demo's list below
        print('\n'.join(item_lines(P.db()))); return
    page = build_today.build(); morning.build()
    if '--no-open' not in sys.argv and os.environ.get('COOP_DEMO_NO_OPEN') != '1':
        opened = [p for p in (page, f'{K.STATE}/needs-reply.html') if os.path.exists(p) and open_page(p)]
        print('Opened in your browser: ' + (', '.join(os.path.basename(p) for p in opened) or f'nothing (open {page} yourself)'))
    mine = item_lines(P.db())
    if P.is_demo_state():
        print('\nDemo items (practice: they can\'t be approved or skipped):\n' + ('\n'.join(mine) or '  none'))
    elif mine:
        print('\nYour items (approve or skip by number, for example /approve ' + mine[0].split('.')[0].strip() + '):\n' + '\n'.join(mine))
    else:
        print('\nYour items: none yet. They appear here, numbered, after /setup and /run.')
        if os.path.exists(f'{P.DEMO_DIR}/data/pipeline.sqlite'):
            r = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--items'], capture_output=True, text=True,
                               env={**os.environ, 'COOP_STATE': P.DEMO_DIR})
            if r.stdout.strip():
                print(f'\nFrom the last /demo (practice, the sample student: these can\'t be approved or skipped; page: {P.DEMO_DIR}/TODAY.html):\n'
                      + r.stdout.rstrip())
    print('\n' + K.read(f'{K.STATE}/MORNING.md'))

if __name__ == '__main__':
    main()
