# The kill switch. /stop creates the STOP file: every job, tool and agent stops at its next step (tools/guard.py blocks
# every acting tool call; every python tool exits). /crew-resume deletes every stop file the guard honours: STOP in this
# folder (and in demo/ or the state folder) and ~/STOP-AGENTS (the kit's switch), and says which it removed.
# resume is run ONLY by /crew-resume (the student typing it): the command runs this file itself, and tools/guard.py blocks
# any agent's call to it.
# usage: python3 -I tools/killswitch.py stop|resume|status
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crew as K

def where(p):
    n = lambda x: os.path.normcase(os.path.normpath(x))   # Windows mixes separators: C:\Users\me/STOP-AGENTS
    home = os.path.normpath(os.path.expanduser('~'))
    if n(p) == n(f'{K.ROOT}/STOP'): return f'STOP in this folder ({p})'
    if n(p).startswith(n(home) + os.sep): return '~' + os.path.normpath(p)[len(home):].replace(os.sep, '/')
    return p

if __name__ == '__main__':
    a = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if a == 'stop':
        open(K.STOPFILE, 'w', encoding='utf-8').write(f'stopped by the student at {K.now():%F %T}\n')
        K.log('killswitch', 'STOP on'); print(f'STOPPED. Every job stops at its next step. Turn it off with /crew-resume. ({K.STOPFILE})')
    elif a == 'resume':
        removed, failed = [], []
        for p in K.STOPFILES:
            if os.path.lexists(p):
                try: os.remove(p); removed.append(p)
                except OSError as e: failed.append(f'{where(p)} ({e.strerror})')
        K.log('killswitch', 'STOP off' + (f' (removed {", ".join(removed)})' if removed else ''))
        if failed: print(f'Could NOT remove {", ".join(failed)}: the kill switch is still on. Delete it yourself.'); sys.exit(1)
        print('Kill switch off' + (f'. Removed: {", ".join(where(p) for p in removed)}.' if removed else ': it was not on (no stop file found).'))
    else:
        on = [p for p in K.STOPFILES if os.path.exists(p)]
        print(f'kill switch: {"ON (" + ", ".join(on) + ")" if on else "off"}'); sys.exit(1 if on else 0)
