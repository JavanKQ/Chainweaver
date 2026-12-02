"""Step-by-step through the layer-1 lane (the player's idea): the red pair only needs the ONE cell in
front of it; cells it has left behind are free for shuffling purples.  Each step is an exhaustive
local search (compiled engine) to clear just that next cell, without moving any red."""
import sys, time, pickle, cw, engine as E, planner as PL, driver as DR

lv = cw.Level('levels/level4.txt'); C = lv.cell
pre = [p for p in cw.load_plan(lv, 'levels/level4_purple_prefix.txt') if p[0] != '=']
S, used, e = cw.replay(lv, lv.init, pre); st = S[-1]
route = [p for p in cw.load_plan(lv, 'levels/level4_route_after_purple.txt') if p[0] != '=']
PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, st, log=lambda *a: None))
lane = {C('CL1R%dC4' % r) for r in range(2, 9)}

# ---- 1. advance along the route with the driver's cheapest choices until the red enters the lane
d = DR.Driver(lv, 60, options=3, depth=6, minutes=20, log=lambda *a: None)
plan, s, u, left = list(pre), st, used, route
while True:
    exp = PL.expected_reds(lv, s, left)
    status, i, need, s2, done, spent = d.walk(s, left, exp, cw.is_red)
    plan += done; u += spent; s = s2; left = left[i:]
    if status != 'blocked':
        print('walk ended:', status); break
    if need[0] in lane:
        break
    d.future = frozenset(k for k in frozenset().union(*exp[i:]) if s[k] and not cw.is_red(s[k]))
    opts = d.unblock(s, need[0], 60 - u, 1)
    if not opts:
        print('could not clear', lv.names[need[0]]); sys.exit()
    c, a, s = opts[0]; u += c; plan += a
    print('  cleared %-9s for %d (total %d)' % (lv.names[need[0]], c, u))
print('red reaches the layer-1 lane with %d bamboo used' % u)
print(lv.show(s).split('-- layer 2')[0])
pickle.dump((s, u, plan, left), open('lane_start.pkl', 'wb'))

# ---- 2. through the lane: clear only the next cell, any non-red block may use any other cell
box = [k for k, (x, y, z) in enumerate(lv.coord) if -y <= 3]
while True:
    exp = PL.expected_reds(lv, s, left)
    if exp is None:
        print('route no longer fits'); break
    status, i, need, s2, done, spent = d.walk(s, left, exp, cw.is_red)
    plan += done; u += spent; s = s2; left = left[i:]
    if status != 'blocked' or need[0] not in lane:
        print('lane passed!' if status == 'blocked' else 'walk: ' + status, '| bamboo used', u)
        break
    t = time.time()
    st_, res, n = E.run_search(lv, s, box, 60 - u, mem_mb=800, max_states=1_400_000,
                               kind=E.GOAL_CLEAR, need=need)
    print('  next cell %-9s: %s (%s, %d positions, %.0fs)' % (lv.names[need[0]],
          ('cleared for %d' % res[0][0]) if res else 'NOT cleared', st_, n, time.time() - t))
    if not res:
        break
    c, a, s = res[0]; u += c; plan += a
pickle.dump((s, u, plan, left), open('lane_end.pkl', 'wb'))
open('levels/level4_lane_attempt.txt', 'w').write('# lane attempt (%d bamboo)\n' % u + cw.format_plan(lv, plan))
