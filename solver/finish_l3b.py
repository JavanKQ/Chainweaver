exec(open('finish_l3.py').read().split('box = ')[0])
pre = [('b', lv.cell('B9C7')), ('b', lv.cell('B9C8')), ('c', lv.cell('B9C7')), ('c', lv.cell('B9C6'))]
s2, u2, e2 = cw.replay(lv, st, pre); assert not e2, e2
st2 = s2[-1]; used2 = used + u2
print('after 2-orange move: bamboo', used2)
box = [i for i, (x, y, z) in enumerate(lv.coord) if z == 0 and x <= 7]
status, res, n = E.run_search(lv, st2, box, 49 - used2, mem_mb=1000, max_states=3_000_000,
                              kind=E.GOAL_WIN, allow_red=True)
print(status, n, 'states')
if res:
    c, acts, end = res[0]
    plan = order[:cut] + pre + acts
    s3, u3, e3 = cw.replay(lv, lv.init, plan)
    print('TOTAL bamboo', u3, 'won', cw.won(lv, s3[-1]), 'error', e3)
    open('levels/level3_solution.txt', 'w').write('# Level 3 solution (%d bamboo): player found the stage-9 fix, solver confirmed\n' % u3 + cw.format_plan(lv, plan))
