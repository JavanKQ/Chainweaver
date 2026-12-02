import time, cw, planner as PL, driver as DR, macro as M
lv = cw.Level('levels/level1.txt'); C = lv.cell
sol = [p for p in cw.load_plan(lv, 'levels/level1_solution.txt') if p[0] != '=']
k = sol.index(('b', C('R2C9')))
st = cw.replay(lv, lv.init, sol[:k])[0][-1]
X = C('R2C9')
pr = M.Pricer(lv, frozenset())
t = time.time()
ps = M.empty_plans(lv, st, X, frozenset(), pr, max_cost=10, max_nodes=40_000)
print('plans for the green:', [(c, len(a)) for c, a, _ in ps], '%.1fs' % (time.time() - t))
for c, a, e in ps:
    S, u, err = cw.replay(lv, st, a); print('  real board: bamboo', u, 'error', err, 'empty', not S[-1][X] if not err else '-')
