"""Before the red arrives: from the player's 12-bamboo opening, get the purples out of the layer-1 lane
(rows 2-8, column 4) with purple moves only; no other cell of the red's path may end up occupied."""
import sys, time, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
pre = [p for p in cw.load_plan(lv, 'levels/level4_purple_prefix.txt') if p[0] != '=']
s = cw.replay(lv, lv.init, pre)[0][-1]
route = [p for p in cw.load_plan(lv, 'levels/level4_route_after_purple.txt') if p[0] != '=']
red_path = frozenset().union(*PL.expected_reds(lv, s, route))
P = cw.CIDX['p']
lane = [C('CL1R%dC4' % r) for r in range(2, 9)]
need = sorted(set(k for k in lane if s[k] and cw.color_of(s[k]) == P) | set(k for k in red_path if s[k] == 0))
for LAY in (6, 8):
    box = [k for k in range(lv.n) if -lv.coord[k][1] <= LAY and (s[k] == 0 or cw.color_of(s[k]) == P)]
    t = time.time()
    st_, res, n = E.run_search(lv, s, box, 60 - 12 - 33, mem_mb=800, max_states=1_400_000,
                               kind=E.GOAL_EMPTY, need=need)
    print('layers 1-%d (%d cells): %s (%s, %d positions, %.0fs)' % (LAY, len(box),
          ('CLEARED for %d bamboo' % res[0][0]) if res else 'none', st_, n, time.time() - t))
    if res:
        print(cw.friendly(lv, res[0][1])); break
