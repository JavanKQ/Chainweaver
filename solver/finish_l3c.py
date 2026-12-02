import cw, engine as E
lv = cw.Level('levels/level3.txt'); C = lv.cell
fs = [p for p in cw.load_plan(lv, 'levels/level3_forced_start.txt') if p[0] != '=']
full = cw.load_plan(lv, 'levels/level3_plan50.txt')
stages, cur = [], []
for a, x in full:
    if a == '=': stages.append((x, cur)); cur = []
    else: cur.append((a, x))
done = set(fs)
early = [s for s in stages if s[0].split()[0] in ('S0', 'S1', 'S2', 'S3')]
late = [s for s in stages if s[0].split()[0] not in ('S0', 'S1', 'S2', 'S3')]
order = fs + [(a, x) for _, acts in early for a, x in acts if a == 'b' and (a, x) not in done] + [p for _, acts in late for p in acts]
cut = order.index(('b', C('B9C7')))
plan = order[:cut] + [('b', C('B9C7')), ('b', C('B9C8')), ('c', C('B9C7')), ('c', C('B9C6'))]
S, used, err = cw.replay(lv, lv.init, plan); assert not err, err
st = S[-1]
box = [i for i, (x, y, z) in enumerate(lv.coord) if x <= 8]
red_path = [C(n) for n in ['B9C7', 'B10C7', 'B10C6', 'B10C5', 'B9C5', 'B8C5', 'A6C5', 'B6C5', 'B5C5', 'B4C5', 'B3C5', 'B2C5']]
status, res, n = E.run_search(lv, st, box, 0, mem_mb=800, max_states=3_000_000, kind=E.GOAL_CLEAR,
                              need=[C('B9C4'), C('B9C3')], protect=red_path)
print('phase 1 (free clicks to empty the 2 cells left of the orange):', status, n, 'states')
if not res: raise SystemExit('no free-click way found')
p1 = res[0][1]; plan += p1 + [('c', C('B9C5')), ('c', C('B9C4'))]
S, used, err = cw.replay(lv, lv.init, plan); assert not err, err
print('bamboo used so far', used)
# phase 3: finish with a WIN search restricted to the red's column-5 climb + final blockers
st = S[-1]
box = [i for i, (x, y, z) in enumerate(lv.coord) if z == 0 and x <= 8]
status, res, n = E.run_search(lv, st, box, 49 - used, mem_mb=800, max_states=3_000_000, kind=E.GOAL_WIN, allow_red=True)
print('phase 3 (red finishes):', status, n, 'states')
if res:
    plan += res[0][1]
    S, u, e = cw.replay(lv, lv.init, plan)
    print('TOTAL bamboo %d / 49, won %s, error %s' % (u, cw.won(lv, S[-1]), e))
    if cw.won(lv, S[-1]) and u <= 49:
        open('levels/level3_solution.txt', 'w').write(
            '# Level 3 solution (%d bamboo): the player found the stage-9 fix, the solver confirmed it\n' % u + cw.format_plan(lv, plan))
        print('written levels/level3_solution.txt')
