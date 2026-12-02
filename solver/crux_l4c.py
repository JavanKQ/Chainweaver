import time, numpy as np, cw, macro as M, macro_nb as MN, planner as PL
exec(open('crux_l4.py').read().split("layers = int")[0])
dead = PL.dead_blocks(lv, st, log=lambda *a: None)
group = (C('CL1R4C4'), C('CL1R5C4'))
keep_clear = tuple(k for k in (red_path | set(need)) if not st[k] and k not in group)
P = cw.color_of(st[group[0]])
prices = np.zeros(lv.n, np.int32)
for i, v in enumerate(st):
    if v and cw.color_of(v) != P and i not in dead:
        prices[i] = M.RED_PRICE if cw.is_red(v) else 3
for lim, nodes in ((20, 2_000_000), (40, 4_000_000)):
    t = time.time()
    r = MN.plan_nb(lv, st, P, 0, list(group) + list(keep_clear), group[0], dead, prices, lim, nodes, [], 0.0,
                   M.SWITCH, M.W_DIST, M.WALL)
    print('purples, cost limit %d: %s, search %s after %d positions, %.0fs' % (lim, ('cost %d' % r[0]) if r else 'none',
          MN.plan_nb.status, MN.plan_nb.nodes, time.time() - t))
    if r: print(cw.friendly(lv, r[1])); break
