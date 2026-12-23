#!/usr/bin/env python3
"""cmpanim2.py ENGINE PORT [CHARA_ID] : one actor's sequence of animation statuses over a whole cutscene, original code against the port, whatever step a change falls in. Each entry: status x ticks, @step"""
import sys, difflib
from cmpanim import load, NM
def seq(t, k):
    r = []
    for x in t:
        v = x['c'].get(k); v = v[0] if v else None
        if not r or r[-1][0] != v: r.append([v, 0, x['in']])
        r[-1][1] += 1
    return r
E = load(sys.argv[1], 0); P = load(sys.argv[2], 1)
if not E or not P: sys.exit('no ticks in ' + sys.argv[1 if not E else 2])
# the port keeps running after the END: stop with the engine's last step
last = E[-1]['in']; end = next((i for i, x in enumerate(P) if x['out'] == last and x['tm'] < 0), len(P)); P = P[:end + 1]
ks = [int(sys.argv[3])] if len(sys.argv) > 3 else sorted({k for x in E for k in x['c']} | {k for x in P for k in x['c']})
for k in ks:
    a = seq(E, k); b = seq(P, k); sm = difflib.SequenceMatcher(None, [x[0] for x in a], [x[0] for x in b], autojunk=False)
    bad = [o for o in sm.get_opcodes() if o[0] != 'equal']
    f = lambda l: ' '.join(f'{v}x{n}@{s}' for v, n, s in l) or '-'
    print(f'{NM.get(k, k)}: {len(a)} runs in the engine, {len(b)} in the port, {len(bad)} differences')
    for _, i, j, m, n in bad: print(f'   engine {f(a[i:j])}   port {f(b[m:n])}')
