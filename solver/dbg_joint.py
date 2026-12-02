import time, cw, engine as E, planner as PL
lv = cw.Level('levels/level1.txt'); C = lv.cell
sol = [p for p in cw.load_plan(lv, 'levels/level1_solution.txt') if p[0] != '=']
k = sol.index(('b', C('R2C9')))           # our solution's green step
S, used, e = cw.replay(lv, lv.init, sol[:k]); st = S[-1]
print('bamboo before green step:', used)
for need in (['R2C9'], ['R4C11'], ['R2C9', 'R4C11'], ['R2C9', 'R4C11', 'R6C11']):
    nd = [C(n) for n in need]
    for prot_name, prot in (('protected', [C(n) for n in ['R2C8','R2C10','R2C11','R3C11','R5C11','R7C11','R7C9','R7C8','R7C7','R7C6','R7C5','R7C4','R7C3','R7C2','R7C1','R7C0']]), ('free', [])):
        for radius in (2, 3, 4):
            box = cw.near(lv, nd, radius)
            t = time.time()
            status, res, n = E.run_search(lv, st, box, 10, 600, 2_000_000, kind=E.GOAL_CLEAR, need=nd, protect=prot)
            print('%-28s %-9s r=%d: %s cost %s (%d positions, %.1fs)' % (need, prot_name, radius, status, res[0][0] if res else '-', n, time.time() - t))
