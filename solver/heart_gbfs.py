"""Goal-directed best-first search with bamboo, for big levels (The Heart).

Like heart_sub.py, but ordered by   WB*bamboo + WC*clicks + WH*h,   where h sums, for each goal cell
that wants red concrete and does not have it yet, the distance to the nearest red concrete that is
not already sitting on a goal cell.  Much faster than heart_sub.py on long goals; not optimal.

Usage: .venv/Scripts/python heart_gbfs.py LEVEL PREFIX GOAL BOX [--bamboo N] [--colors r,bl]
                                          [--cap N] [--secs S] [--out PLAN] [--w WB,WC,WH]
  (GOAL and BOX as in heart_sub.py)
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
WB, WC, WH = map(float, opt('--w', '3,0.3,1').split(','))
level, prefix, goal_s, box_s = args

lv = cw.Level(level)
plan = [] if prefix == '-' else [p for p in cw.parse_plan(lv, open(prefix).read()) if p[0] != '=']
s0 = lv.init
for a, x in plan:
    s0 = cw.click(lv, s0, x) if a == 'c' else cw.bamboo(s0, x)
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

RC = cw.enc(cw.RED, True)
WANT = [k for k, eq, v in conds if eq and v == RC]
WANTSET = set(WANT)
co = lv.coord
RED_ONLY = bytes(1 if v == RC else 0 for v in range(256))
def h(s):
    if not WANT: return 0
    t = s.translate(RED_ONLY)
    reds = [m.start() for m in re.finditer(b'\x01', t)]
    spare = [k for k in reds if k not in WANTSET and cw.chains_at(lv, s, k)]   # only reds that can move
    tot = 0
    for g in WANT:
        if s[g] == RC: continue
        gx, gy, gz = co[g]
        tot += min((abs(co[k][0] - gx) + abs(co[k][1] - gy) + abs(co[k][2] - gz) for k in spare), default=50)
    return tot

(z1, z2), (r1, r2), (c1, c2) = [tuple(map(int, p[1:].split('-'))) for p in box_s.split(',')]
BOX = [k for k in range(lv.n) if z1 <= -lv.coord[k][1] <= z2 and r1 <= lv.coord[k][2] <= r2
       and c1 <= lv.coord[k][0] <= c2]
GLASS_OK = {cw.enc(cw.CIDX[c], False) for c in colors}
print('box cells', len(BOX), flush=True)

key0 = zlib.compress(s0, 1)
par = {key0: None}
info = {key0: (0, 0)}
tie = itertools.count()
pq = [(WH * h(s0), next(tie), key0)]
t0 = time.time(); found = None; best = 1e9
while pq:
    f, _, k = heapq.heappop(pq)
    s = zlib.decompress(k)
    b, n = info[k]
    if goal(s):
        found = k; break
    hv = h(s)
    if hv < best:
        best = hv; print('  best h %d at %d states (bamboo %d, clicks %d)' % (hv, len(par), b, n), flush=True)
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
        par[mk] = (k, act); info[mk] = (nb_, nn)
        heapq.heappush(pq, (WB * nb_ + WC * nn + WH * h(m), next(tie), mk))
    if len(par) > cap or time.time() - t0 > secs:
        print('CAP: states %d, %.0fs' % (len(par), time.time() - t0)); break

if found is None:
    print('FAIL', len(par), 'states'); sys.exit(1)
acts = []
k = found
while par[k]:
    k, act = par[k]
    acts.append(act)
acts.reverse()
print('FOUND: %d actions, %d bamboo, %d states, %.0fs' % (len(acts), sum(a == 'b' for a, _ in acts), len(par), time.time() - t0))
print('  ' + ' '.join(('B:' if a == 'b' else '') + lv.names[x] for a, x in acts))
if out:
    old = open(prefix).read() if prefix != '-' else ''
    open(out, 'w').write(old + '== ' + goal_s + '\n' + ''.join('%s %s\n' % (a, lv.names[x]) for a, x in acts))
    print('written', out)
