import time, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
s = lv.init
route = [p for p in cw.load_plan(lv, 'levels/level4_route.txt') if p[0] != '=']
red_path = frozenset().union(*PL.expected_reds(lv, s, route))
P = cw.CIDX['p']
lane = [C('CL1R%dC4' % r) for r in range(2, 9)]
need = sorted(set(k for k in lane if s[k] and cw.color_of(s[k]) == P) | set(k for k in red_path if s[k] == 0))
box = [k for k in range(lv.n) if s[k] == 0 or cw.color_of(s[k]) == P]
for budget in (20, 30):
    t = time.time()
    st_, res, n = E.run_search(lv, s, box, budget, mem_mb=800, max_states=1_400_000, kind=E.GOAL_EMPTY, need=need)
    print('original board, purples only, whole cube, up to %d bamboo: %s (%s, %d positions, %.0fs)' % (
        budget, ('CLEARED for %d' % res[0][0]) if res else 'none', st_, n, time.time() - t))
    if res: print(cw.friendly(lv, res[0][1])); break
