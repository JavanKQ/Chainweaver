"""Through the lane, the player's rule exactly: clear only the next cell; cells BEHIND the red are
free to use, cells AHEAD of it (the rest of the red's path) must not get anything new in them.
Reds may step back and return.  Exhaustive local searches with the compiled engine."""
import time, pickle, cw, engine as E, planner as PL, driver as DR
lv = cw.Level('levels/level4.txt'); C = lv.cell
s, u, plan, left = pickle.load(open('lane_start.pkl', 'rb'))
d = DR.Driver(lv, 60, minutes=20, log=lambda *a: None)
lane = {C('CL1R%dC4' % r) for r in range(2, 9)}
import sys
LAY = int(sys.argv[1]) if len(sys.argv) > 1 else 4
PURPLE = cw.CIDX['p']
# only purples and reds move (everything else frozen): clicks/bamboo only on empty, purple or red cells
box = [k for k in range(lv.n) if -lv.coord[k][1] <= LAY and
       (s[k] == 0 or cw.is_red(s[k]) or cw.color_of(s[k]) == PURPLE)]
print('search area: layers 1-%d, %d cells (other colours frozen)' % (LAY, len(box)))
while True:
    exp = PL.expected_reds(lv, s, left)
    status, i, need, s2, done, spent = d.walk(s, left, exp, cw.is_red)
    plan += done; u += spent; s = s2; left = left[i:]
    if status != 'blocked' or need[0] not in lane:
        print(('LANE PASSED' if status == 'blocked' else 'walk: ' + status) + ' | bamboo used %d' % u)
        break
    ahead = sorted(frozenset().union(*exp[i + 1:]) - set(need)) if i + 1 < len(exp) else []
    t = time.time()
    stay_empty = [k for k in ahead if s[k] == 0]          # empty cells ahead must stay empty
    # lane cells still holding blocks (rows ahead of the red): all of them must end up empty, and
    # the reds may step back and must return to where they are now
    lane_blocked = [k for k in ahead + list(need) if s[k] and not cw.is_red(s[k]) and k in lane]
    st_, res, n = E.run_search(lv, s, box, 60 - u, mem_mb=800, max_states=1_400_000,
                               kind=E.GOAL_EMPTY_REDS_BACK, need=sorted(set(list(need) + stay_empty + lane_blocked)),
                               allow_red=True, red_target=s)
    print('  next cell %-9s: %s (%s, %d positions, %.0fs)' % (lv.names[need[0]],
          ('cleared for %d' % res[0][0]) if res else 'NOT cleared', st_, n, time.time() - t))
    if not res:
        break
    c, a, s = res[0]; u += c; plan += a
    print('     ' + cw.friendly(lv, a).replace('\n', '\n     '))
pickle.dump((s, u, plan, left), open('lane_end2.pkl', 'wb'))
print(lv.show(s).split('-- layer 3')[0])
