exec(open('finish_l3h.py').read().split("box = [i for")[0])
def run(seq, label):
    global st, plan, used
    S2, u, e = cw.replay(lv, st, seq)
    if e: raise SystemExit('%s FAILED: %s\n%s' % (label, e, lv.show(st)))
    st = S2[-1]; plan += seq; used += u
    print('ok  %-55s bamboo used %d' % (label, used))
plan = list(order[:cut]); C = lv.cell
c = lambda *n: [('c', C(x)) for x in n]
b = lambda *n: [('b', C(x)) for x in n]
run(c('A8C5', 'A8C6', 'A8C7'), 'reds slide right 3 in the near row')
run(b('A5C7', 'A6C7') + c('A5C7'), 'bamboo the 2 blacks, move them away 1')
run(c('A7C7'), 'reds move away 1 (into the shared row)')
run(b('B9C7', 'B9C8') + c('B9C7', 'B9C6'), 'bamboo left 2 of the 4 orange, slide left 2')
run(c('B8C7', 'B9C7', 'B10C7', 'B10C6'), 'reds down 2, then left 2')
print('cell in front of the column-6 browns (A8C6) now holds:', st[C('A8C6')])
box = [i for i, (x, y, z) in enumerate(lv.coord) if x <= 8]
status, res, n = E.run_search(lv, st, box, 0, mem_mb=900, max_states=3_500_000,
                              kind=E.GOAL_CLEAR, need=[C('B9C4'), C('B9C3')],
                              protect=[C(n) for n in ['B10C5', 'B9C5', 'B8C5', 'A6C5', 'B6C5', 'B5C5', 'B4C5', 'B3C5', 'B2C5']])
print('free-click phase:', status, n, 'positions')
if not res: raise SystemExit('free clicks cannot clear the way')
run(res[0][1], 'free clicks: browns/yellows/purples/browns/greens re-routed')
run(c('B9C5', 'B9C4'), 'orange pair slides left 2 more')
st9 = late[-1][1]
k = st9.index(('c', C('B10C5')))
run(st9[k:], 'original finish: reds climb, yellow + orange cleared at the top')
S, u, e = cw.replay(lv, lv.init, plan)
print('TOTAL bamboo %d / 49, won %s' % (u, cw.won(lv, S[-1])))
if cw.won(lv, S[-1]) and u <= 49:
    open('levels/level3_solution.txt', 'w').write('# Level 3 solution (%d bamboo): stage-9 fix found by the player, confirmed by the solver\n' % u + cw.format_plan(lv, plan))
    print('written levels/level3_solution.txt')
    print(cw.friendly(lv, plan[cut:]))
