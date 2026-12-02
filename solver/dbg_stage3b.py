import time, cw, planner as PL, driver as DR, macro as M
lv = cw.Level('levels/level4.txt'); C = lv.cell
plan = [p for p in cw.load_plan(lv, 'levels/level4_after_stage2.txt') if p[0] != '=']
S, used, e = cw.replay(lv, lv.init, plan); s = S[-1]
s = cw.bamboo(s, C('CL1R8C4')); s = cw.click(lv, s, C('CL1R8C4')); s = cw.click(lv, s, C('CL1R7C4'))
PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, s, log=lambda *a: None))
G = (C('CL1R5C4'), C('CL1R3C4'))
pr = M.Pricer(lv, PL.DEAD)
for nodes in (200_000, 1_000_000):
    t = time.time()
    ps = M.empty_plans(lv, s, G, PL.DEAD, pr, max_cost=29, max_nodes=nodes)
    print('planner only, both lane purples, %d nodes: %s %.0fs' % (nodes, [(p[0], [lv.names[x] for x in p[2]]) for p in ps] or 'none', time.time() - t))
    if ps:
        S2, u, e = cw.replay(lv, s, ps[0][1]); print('   real board: bamboo', u, 'error', e)
        break
d = DR.Driver(lv, 29, options=3, depth=6, minutes=5, log=lambda *a: None)
t = time.time()
try:
    r = d.unblock(s, G, 29, 1)
except DR.OutOfTime:
    r = None; print('  (time)')
print('full unblocker, both lane purples:', [x[0] for x in r] if r else 'none', '%.0fs' % (time.time() - t))
