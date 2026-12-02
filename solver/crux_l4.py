"""Focused, exhaustive search on the crux: empty layer 1, column 4, rows 3-6 of non-red blocks,
starting from the player's 12-bamboo opening, without pushing anything into other cells the red
route still needs.  Compiled engine, every click/bamboo of every colour inside the search area."""
import sys, time, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
pre = [p for p in cw.load_plan(lv, 'levels/level4_purple_prefix.txt') if p[0] != '=']
S, used, e = cw.replay(lv, lv.init, pre); st = S[-1]
route = [p for p in cw.load_plan(lv, 'levels/level4_route_after_purple.txt') if p[0] != '=']
exp = PL.expected_reds(lv, st, route)
red_path = frozenset().union(*exp)
need = [C('CL1R%dC4' % r) for r in (3, 4, 5, 6)]
protect = sorted(red_path - set(need))
print('start: bamboo used %d; in the column now:' % used,
      ', '.join('%s=%s' % (lv.names[k], cw.COLORS[cw.color_of(st[k])] if st[k] else '.') for k in need))
layers = int(sys.argv[1]) if len(sys.argv) > 1 else 2
box = [i for i, (x, y, z) in enumerate(lv.coord) if -y <= layers]
print('search area: layers 1-%d (%d cells), all colours, up to %d bamboo' % (layers, len(box), 60 - used))
t = time.time()
status, res, n = E.run_search(lv, st, box, 60 - used, mem_mb=900, max_states=1_600_000,
                              kind=E.GOAL_CLEAR, need=need, protect=protect, allow_red=False)
print(status, n, 'positions, %.0fs' % (time.time() - t))
if res:
    c, acts, end = res[0]
    print('CLEARED for %d bamboo:' % c)
    print(cw.friendly(lv, acts))
    open('levels/level4_crux.txt', 'w').write('# layer-1 column clear after the player opening (%d bamboo)\n' % c + cw.format_plan(lv, pre + acts))
