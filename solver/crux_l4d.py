"""From the ORIGINAL start: cheapest way to get all layer-1 purples out of column 4 (the red's lane),
leaving every currently-empty red-path cell empty.  Compiled planner, memory-capped (~1.5M positions)."""
import time, numpy as np, cw, macro as M, macro_nb as MN, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
st = lv.init
dead = PL.dead_blocks(lv, st, log=lambda *a: None)
route = [p for p in cw.load_plan(lv, 'levels/level4_route.txt') if p[0] != '=']
exp = PL.expected_reds(lv, st, route)
red_path = frozenset().union(*exp)
P = cw.CIDX['p']
lane = [C('CL1R%dC4' % r) for r in (3, 4, 5)]
keep = [k for k in red_path if not st[k] and k not in lane]
prices = np.zeros(lv.n, np.int32)
for i, v in enumerate(st):
    if v and cw.color_of(v) != P and i not in dead:
        prices[i] = M.RED_PRICE if cw.is_red(v) else 3
for lim in (12, 18, 24):
    t = time.time()
    r = MN.plan_nb(lv, st, P, 0, lane + keep, lane[0], dead, prices, lim, 1_500_000, [], 0.0, M.SWITCH, M.W_DIST, M.WALL)
    print('cost limit %d: %s (%s, %d positions, %.0fs)' % (lim, ('cost %d' % r[0]) if r else 'none', MN.plan_nb.status, MN.plan_nb.nodes, time.time() - t))
    if r:
        S, u, e = cw.replay(lv, st, r[1])
        print('real board: bamboo %d, error %s' % (u, e))
        print(cw.friendly(lv, r[1]))
        break
