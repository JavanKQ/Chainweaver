import cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt')
ro = PL.red_only(lv.init)
reds = [lv.names[i] for i in range(lv.n) if ro[i]]
print('reds (%d):' % len(reds), ', '.join(reds))
status, res, n = E.run_search(lv, ro, range(lv.n), 60, 800, 3_000_000, kind=E.GOAL_WIN, allow_red=True)
print('red-only, blockers ignored:', status, n, 'positions', 'cost %d' % res[0][0] if res else 'NO WIN')
if res: print(cw.friendly(lv, res[0][1]))
