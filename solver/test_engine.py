"""Checks the compiled engine against the reference simulator in cw.py."""
import time, numpy as np
import cw, engine as E

def check_clicks(levelf, planf):
    lv = cw.Level(levelf); plan = [p for p in cw.load_plan(lv, planf) if p[0] != '=']
    nb = np.array(lv.nb, np.int32); lv.nb_np = nb
    pbuf = np.zeros((6, E.MAXLEN), np.int32); plen = np.zeros(6, np.int32); pdir = np.zeros(6, np.int32)
    wt = np.zeros(6 * E.MAXLEN, np.int32); wv = np.zeros(6 * E.MAXLEN, np.uint8); out = np.zeros(lv.n, np.uint8)
    st = lv.init; n_checked = 0
    for a, x in plan:
        if a == 'b':
            st = cw.bamboo(st, x); continue
        # every concrete cell: compiled click must equal reference click
        arr = np.frombuffer(st, np.uint8).copy()
        for y in range(lv.n):
            ref = cw.click(lv, st, y)
            ok = E.click_into(nb, arr, y, out, pbuf, plen, pdir, wt, wv)
            assert (ref is None) == (not ok), (levelf, lv.names[y])
            if ok: assert bytes(out) == ref, (levelf, lv.names[y])
            n_checked += 1
        st = cw.click(lv, st, x)
    return n_checked

for l, p in [('levels/level1.txt', 'levels/level1_solution.txt'), ('levels/level2.txt', 'levels/level2_solution.txt'),
             ('levels/level3.txt', 'levels/level3_plan50.txt')]:
    print('clicks match on', l, check_clicks(l, p), 'positions x cells')

# clear search: same optimum as the reference search
lv = cw.Level('levels/level3.txt')
plan = [p for p in cw.load_plan(lv, 'levels/level3_forced_start.txt')]
states, used, err = cw.replay(lv, lv.init, plan); st = states[-1]
for need in (['A2C8'], ['B9C7'], ['A6C7*'], ['B4C5', 'B5C5']):
    nd = [lv.cell(c) for c in need]
    box = cw.near(lv, nd, 3)
    t = time.time(); ref = cw.clear_cells(lv, st, nd, radius=3, max_bamboo=8, limits=cw.Limits(400000, 120, 1500)); t1 = time.time() - t
    t = time.time(); status, res, n = E.run_search(lv, st, box, 8, need=nd); t2 = time.time() - t
    rc = ref[0] if ref else None; ec = res[0][0] if res else None
    print('clear', need, 'reference', rc, '%.2fs' % t1, '| engine', ec, status, n, 'states %.2fs' % t2)
    assert rc == ec
    if res:  # engine's actions must replay to its end state
        s2, _, e = cw.replay(lv, st, res[0][1]); assert e is None and s2[-1] == res[0][2]
print('ALL OK')

# regression for the queue bug: an exhaustive free-click search must find every reachable position
from collections import deque
lv = cw.Level('levels/level2.txt')
st = cw.replay(lv, lv.init, [p for p in cw.load_plan(lv, 'levels/level2_solution.txt') if p[0] != '='][:40])[0][-1]
box = list(range(lv.n))
seen = {st}; q = deque([st])
while q:
    s = q.popleft()
    for x in box:
        if s[x] & 1 and not cw.is_red(s[x]):
            n = cw.click(lv, s, x)
            if n is not None and n not in seen:
                seen.add(n); q.append(n)
status, res, n = E.run_search(lv, st, box, 0, mem_mb=300, kind=E.GOAL_CLEAR, need=[lv.targets[0]] if False else [lv.cell('R13C1')])
assert status == 'exhausted' and n == len(seen), (status, n, len(seen))
print('exhaustive search matches reference BFS:', n, 'positions')
print('ALL OK (including regression)')
