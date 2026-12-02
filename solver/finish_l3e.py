exec(open('finish_l3c.py').read().split('box = [i for i')[0])
box = [i for i, (x, y, z) in enumerate(lv.coord) if z == 0 or (-4 <= z <= 2 and x != 6)]
status, res, n = E.run_search(lv, st, box, 0, mem_mb=900, max_states=3_500_000,
                              kind=E.GOAL_CLEAR, need=[C('B9C4')], allow_red=True)
print('free clicks (reds allowed) to empty B9C4:', status, n, 'states')
if res:
    print(cw.friendly(lv, res[0][1]))
    print(lv.show(res[0][2]))
