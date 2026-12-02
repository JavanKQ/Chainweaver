exec(open('finish_l3c.py').read().split('cut = order.index')[0])
# end of stage 8 = start of the last stage in the walkthrough order
stage9_first = late[-1][1][0]
cut = len(order) - len(late[-1][1])
assert order[cut] == stage9_first
S, used, err = cw.replay(lv, lv.init, order[:cut]); assert not err
st = S[-1]
print('end of stage 8: bamboo used', used, '-> %d left' % (49 - used))
box = [i for i, (x, y, z) in enumerate(lv.coord) if x <= 8 and z >= -4]
status, res, n = E.run_search(lv, st, box, 49 - used, mem_mb=900, max_states=3_500_000,
                              kind=E.GOAL_WIN, allow_red=True)
print(status, n, 'states')
if res:
    plan = order[:cut] + res[0][1]
    S, u, e = cw.replay(lv, lv.init, plan)
    print('TOTAL bamboo %d / 49, won %s, error %s' % (u, cw.won(lv, S[-1]), e))
    if cw.won(lv, S[-1]) and u <= 49:
        open('levels/level3_solution.txt', 'w').write('# Level 3 solution (%d bamboo)\n' % u + cw.format_plan(lv, plan))
        print('written levels/level3_solution.txt')
        print(cw.friendly(lv, res[0][1]))
