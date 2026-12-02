import time, cw, macro as M, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
X = C('CL1R3C4')
pr = M.Pricer(lv, dead)
print('price of green CL5R5C3:', pr.price(lv.init, C('CL5R5C3')), '| red CL1R3C5 uses RED_PRICE', M.RED_PRICE)
t = time.time()
ps = M.empty_plans(lv, lv.init, X, dead, pr, max_cost=40, max_nodes=100_000, deadline=time.time() + 350)
print('%d plans in %.0fs' % (len(ps), time.time() - t))
for cost, acts, ent in ps:
    S, u, e = cw.replay(lv, lv.init, acts)
    print('  cost %d, enters %s, real-board bamboo %d, error %s' % (cost, [lv.names[c] for c in ent], u, e))
G = C('CL5R5C3')
for cost, acts, ent in ps:
    P = cw.color_of(lv.init[X])
    b = M.one_colour(lv, lv.init, P, dead)
    real = lv.init
    for k, (a, x) in enumerate(acts):
        nb_ = cw.bamboo(b, x) if a == 'b' else cw.click(lv, b, x)
        if nb_ is None: print('plan board click fails at', k); break
        if not b[G] and nb_[G]:
            print('action %d (%s %s) moves a purple into the green cell; real board there: %s' % (k + 1, a, lv.names[x], real[G]))
        b = nb_
        r2 = cw.bamboo(real, x) if a == 'b' else cw.click(lv, real, x)
        if r2 is None:
            print('real board fails at action', k + 1, a, lv.names[x]); break
        real = r2
