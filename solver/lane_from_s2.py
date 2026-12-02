import time, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
plan = [p for p in cw.load_plan(lv, 'levels/level4_after_stage2.txt') if p[0] != '=']
S, used, e = cw.replay(lv, lv.init, plan); s = S[-1]
route = [p for p in cw.load_plan(lv, 'levels/level4_route_from_stage3.txt') if p[0] != '=']
red_path = frozenset().union(*PL.expected_reds(lv, s, route))
P = cw.CIDX['p']
lane = [C('CL1R%dC4' % r) for r in range(2, 9)]
need = sorted(set(k for k in lane if s[k] and cw.color_of(s[k]) == P) | set(k for k in red_path if s[k] == 0))
print('bamboo left %d; lane purples: %s' % (60 - used, [lv.names[k] for k in lane if s[k] and cw.color_of(s[k]) == P]))
for LAY in (4, 6, 8):
    box = [k for k in range(lv.n) if -lv.coord[k][1] <= LAY and (s[k] == 0 or cw.color_of(s[k]) == P)]
    t = time.time()
    st_, res, n = E.run_search(lv, s, box, 60 - used - 1, mem_mb=800, max_states=1_400_000, kind=E.GOAL_EMPTY, need=need)
    print('layers 1-%d (%d cells): %s (%s, %d positions, %.0fs)' % (LAY, len(box),
          ('CLEARED for %d bamboo' % res[0][0]) if res else 'none', st_, n, time.time() - t))
    if res:
        print(cw.friendly(lv, res[0][1])); break
