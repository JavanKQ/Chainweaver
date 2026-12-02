import time, cw, planner as PL, driver as DR, macro as M
lv = cw.Level('levels/level1.txt'); C = lv.cell
sol = [p for p in cw.load_plan(lv, 'levels/level1_solution.txt') if p[0] != '=']
k = sol.index(('b', C('R5C4')))           # known solution: purple column first, then the lime
st = cw.replay(lv, lv.init, sol[:k])[0][-1]
PL.DEAD.clear()
d = DR.Driver(lv, 26, options=3, depth=6, minutes=4, log=print)
X = C('R6C6')
d.future = frozenset(C(n) for n in ['R7C1', 'R7C3', 'R7C4', 'R7C7', 'R7C8'] if st[C(n)])
print('colour plans for the lime:')
for acts, exp in d.color_routes(st, X):
    print('  ', cw.friendly(lv, acts).replace('\n', ' | '))
t = time.time()
u = d.unblock(st, X, 20, 1)
print('unblock options (%.0fs):' % (time.time() - t))
for c, a, s2 in u:
    print('   %d bamboo: %s | purple column moved up 2: %s' % (c, cw.friendly(lv, a).replace('\n', ' | '), s2[C('R7C4')] == 0 and s2[C('R6C4')] == 0))
