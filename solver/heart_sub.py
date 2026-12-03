"""Local goal search with bamboo, for big levels (The Heart): fewest bamboo first, then fewest clicks.

Only cells inside a box may be clicked or bambooed, which keeps the search small.  States are
stored zlib-compressed, and the search is capped by states, seconds and a memory ceiling.

Usage: .venv/Scripts/python heart_sub.py LEVEL PREFIX GOAL BOX [--bamboo N] [--colors r,bl]
                                         [--cap N] [--secs S] [--out PLAN]
  PREFIX  plan to start from ('-' = the start position); the result is PREFIX + new actions.
  GOAL    'HL8R2C9=R' red concrete, '=r' red glass, '=.' empty, '=*r' red powder; join with '&'.
          A cell name with '!' instead of '=' means "anything but", e.g. 'HL16R10C9!Y'.
  BOX     'L2-10,R1-6,C6-12' (file layers/rows/columns, inclusive).
  --bamboo N   most bamboo this goal may use (default 4).  --colors: glass colours that may be
               bambooed (default r).
"""
import sys, time, heapq, zlib, itertools, re
import cw

args = sys.argv[1:]
def opt(name, default):
    if name in args:
        i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
    return default
max_b = int(opt('--bamboo', 4))
colors = opt('--colors', 'r').split(',')
cap = int(opt('--cap', 300000))
secs = float(opt('--secs', 240))
out = opt('--out', None)
level, prefix, goal_s, box_s = args

lv = cw.Level(level)
plan = [] if prefix == '-' else cw.parse_plan(lv, open(prefix).read())
plan = [p for p in plan if p[0] != '=']
s0 = lv.init
used = 0
for a, x in plan:
    s0 = cw.click(lv, s0, x) if a == 'c' else cw.bamboo(s0, x)
    used += a == 'b'
    assert s0 is not None, ('prefix fails at', a, lv.names[x])


def val(t):
    if t == '.': return 0
    if t == '~': return cw.WATER
    if t[0] == '*': return cw.powder(cw.CIDX[t[1:].lower()])
    return cw.enc(cw.CIDX[t.lower()], t[0].isupper())

conds = []
for c in goal_s.split('&'):
    m = re.fullmatch(r'(\w+)([=!])(.+)', c)
    conds.append((lv.cell(m.group(1)), m.group(2) == '=', val(m.group(3))))
def goal(s):
    return all((s[k] == v) == eq for k, eq, v in conds)

(z1, z2), (r1, r2), (c1, c2) = [tuple(map(int, p[1:].split('-'))) for p in box_s.split(',')]
BOX = [k for k in range(lv.n) if z1 <= -lv.coord[k][1] <= z2 and r1 <= lv.coord[k][2] <= r2
       and c1 <= lv.coord[k][0] <= c2]
GLASS_OK = {cw.enc(cw.CIDX[c], False) for c in colors}
print('box cells', len(BOX), 'bamboo used before', used, flush=True)

key0 = zlib.compress(s0, 1)
par = {key0: None}
tie = itertools.count()
pq = [(0, 0, next(tie), key0)]
t0 = time.time()
found = None
while pq:
    b, n, _, k = heapq.heappop(pq)
    s = zlib.decompress(k)
    if goal(s):
        found = k; break
    for x in BOX:
        v = s[x]
        if v & 1 and v < cw.POWDER:
            m = cw.click(lv, s, x); nb_, nn = b, n + 1; act = ('c', x)
        elif v in GLASS_OK and b < max_b:
            m = cw.bamboo(s, x); nb_, nn = b + 1, n + 1; act = ('b', x)
        else:
            continue
        if m is None: continue
        mk = zlib.compress(m, 1)
        if mk in par: continue
        par[mk] = (k, act)
        heapq.heappush(pq, (nb_, nn, next(tie), mk))
    if len(par) > cap or time.time() - t0 > secs:
        print('CAP: states %d, %.0fs, reached bamboo %d clicks %d' % (len(par), time.time() - t0, b, n)); break

if found is None:
    print('FAIL', len(par), 'states'); sys.exit(1)
acts = []
k = found
while par[k]:
    k, act = par[k][0], par[k][1]
    acts.append(act)
acts.reverse()
print('FOUND: %d actions, %d bamboo, %d states, %.0fs' % (len(acts), sum(a == 'b' for a, _ in acts), len(par), time.time() - t0))
print('  ' + ' '.join(('B:' if a == 'b' else '') + lv.names[x] for a, x in acts))
if out:
    old = open(prefix).read() if prefix != '-' else ''
    open(out, 'w').write(old + '== ' + goal_s + '\n' + ''.join('%s %s\n' % (a, lv.names[x]) for a, x in acts))
    print('written', out)
