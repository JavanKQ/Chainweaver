import cw, engine as E
lv = cw.Level('levels/level3.txt')
fs = [p for p in cw.load_plan(lv, 'levels/level3_forced_start.txt') if p[0] != '=']
# rebuild the walkthrough order (forced start, remaining reds, stages S4..) exactly as walkthrough.py does
full = cw.load_plan(lv, 'levels/level3_plan50.txt')
stages, cur = [], []
for a, x in full:
    if a == '=': stages.append((x, cur)); cur = []
    else: cur.append((a, x))
done = set(fs)
early = [s for s in stages if s[0].split()[0] in ('S0', 'S1', 'S2', 'S3')]
late = [s for s in stages if s[0].split()[0] not in ('S0', 'S1', 'S2', 'S3')]
order = fs + [(a, x) for _, acts in early for a, x in acts if a == 'b' and (a, x) not in done] + [p for _, acts in late for p in acts]
# cut just before the bamboo on the 4-long wall-grid orange (B9C7)
cut = order.index(('b', lv.cell('B9C7')))
states, used, err = cw.replay(lv, lv.init, order[:cut]); assert not err
st = states[-1]
print('bamboo used before the orange step:', used)
box = [i for i, p in enumerate(lv.coord) if p[2] == 0]          # wall grid + shared row
status, res, n = E.run_search(lv, st, box, 49 - used, mem_mb=1000, max_states=3_000_000,
                              kind=E.GOAL_WIN, allow_red=True)
print(status, n, 'states')
if res:
    c, acts, end = res[0]
    plan = order[:cut] + acts
    s2, u2, e2 = cw.replay(lv, lv.init, plan)
    print('total bamboo', u2, 'won', cw.won(lv, s2[-1]), 'error', e2)
    open('levels/level3_solution.txt', 'w').write('# Level 3 solution (%d bamboo) - found by the player, confirmed by the solver\n' % u2 + cw.format_plan(lv, plan))
    print(cw.friendly(lv, acts))
