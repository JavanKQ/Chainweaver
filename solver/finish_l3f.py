exec(open('finish_l3c.py').read().split('box = [i for i')[0])
# 1. reds down 2 and left 2, exactly as the plan does it
reds = [('c', C(n)) for n in ['B8C7', 'B9C7', 'B10C7', 'B10C6']]
S2, _, e = cw.replay(lv, st, reds); assert not e, e
st = S2[-1]; plan += reds
# 2. free clicks only (no bamboo), reds stay put, anything in columns 1-8 of either grid may move
box = [i for i, (x, y, z) in enumerate(lv.coord) if x <= 8]
status, res, n = E.run_search(lv, st, box, 0, mem_mb=900, max_states=3_500_000,
                              kind=E.GOAL_CLEAR, need=[C('B9C4'), C('B9C3')])
print('phase 2 (free clicks to empty the 2 cells left of the orange pair):', status, n, 'states')
if not res: raise SystemExit('not reachable with free clicks')
plan += res[0][1]
print(cw.friendly(lv, res[0][1]))
S3, used, e = cw.replay(lv, lv.init, plan); assert not e, e
st = S3[-1]
# 3. orange pair left 2, then finish (4 bamboo left)
plan += [('c', C('B9C5')), ('c', C('B9C4'))]
S3, used, e = cw.replay(lv, lv.init, plan); assert not e, e
st = S3[-1]
box = [i for i, (x, y, z) in enumerate(lv.coord) if z == 0 and x <= 8]
status, res, n = E.run_search(lv, st, box, 49 - used, mem_mb=900, max_states=3_500_000, kind=E.GOAL_WIN, allow_red=True)
print('phase 3 (finish with %d bamboo):' % (49 - used), status, n, 'states')
if res:
    plan += res[0][1]
    S, u, e = cw.replay(lv, lv.init, plan)
    print('TOTAL bamboo %d / 49, won %s, error %s' % (u, cw.won(lv, S[-1]), e))
    print(cw.friendly(lv, res[0][1]))
    if cw.won(lv, S[-1]) and u <= 49:
        open('levels/level3_solution.txt', 'w').write(
            '# Level 3 solution (%d bamboo): stage-9 fix found by the player, confirmed by the solver\n' % u + cw.format_plan(lv, plan))
        print('written levels/level3_solution.txt')
