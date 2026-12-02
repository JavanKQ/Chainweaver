import time, cw, hops as H
lv = cw.Level('levels/level4.txt'); C = lv.cell
W = C('CL1R2C4'); P = cw.color_of(lv.init[C('CL1R3C4')])
import heapq
orig = H.trip
calls = {'n': 0}
def goal(s):
    calls['n'] += 1
    return s[W] != 0 and cw.color_of(s[W]) == P
for mn in (2000, 30000):
    calls['n'] = 0
    t = time.time()
    r = H.trip(lv, lv.init, P, goal, max_cost=20, max_nodes=mn, deadline=time.time() + 100, target=W)
    print('max_nodes', mn, '->', 'FOUND %d bamboo' % r[0] if r else 'none', 'goal checks', calls['n'], '%.1fs' % (time.time() - t))
