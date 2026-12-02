exec(open('finish_l3c.py').read().split('box = [i for i')[0])
# both grids, minus the free-sliding chains that cannot matter here
box = [i for i, (x, y, z) in enumerate(lv.coord)
       if z == 0 or (-4 <= z <= 2 and x != 6)]
print('searchable cells', len(box), 'bamboo left', 49 - used)
status, res, n = E.run_search(lv, st, box, 49 - used, mem_mb=900, max_states=3_500_000,
                              kind=E.GOAL_WIN, allow_red=True)
print(status, n, 'states')
if res:
    plan += res[0][1]
    S, u, e = cw.replay(lv, lv.init, plan)
    print('TOTAL bamboo %d / 49, won %s, error %s' % (u, cw.won(lv, S[-1]), e))
    if cw.won(lv, S[-1]) and u <= 49:
        open('levels/level3_solution.txt', 'w').write(
            '# Level 3 solution (%d bamboo): the player found the stage-9 fix, the solver confirmed it\n' % u + cw.format_plan(lv, plan))
        print('written levels/level3_solution.txt')
        print(cw.friendly(lv, res[0][1]))
