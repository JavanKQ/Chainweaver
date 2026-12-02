exec(open('finish_l3f.py').read().split('# 2. free clicks')[0])
print('cell in front of the column-6 browns (A8C6):', st[C('A8C6')], '(13 = red concrete)')
print('A9C6:', st[C('A9C6')])
test = bytearray(st); test[C('A8C6')] = 0; test = bytes(test)
box = [i for i, (x, y, z) in enumerate(lv.coord) if x <= 8]
status, res, n = E.run_search(lv, test, box, 0, mem_mb=900, max_states=3_500_000,
                              kind=E.GOAL_CLEAR, need=[C('B9C4'), C('B9C3')])
print('WITHOUT that red: free clicks reach', n, 'positions ->', 'SOLVED' if res else 'still blocked')
if res:
    print(cw.friendly(lv, res[0][1]))
