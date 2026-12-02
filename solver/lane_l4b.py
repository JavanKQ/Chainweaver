import time, pickle, cw, macro as M, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
s, u, plan, left = pickle.load(open('lane_end.pkl', 'rb'))
dead = PL.dead_blocks(lv, s, log=lambda *a: None)
X = C('CL1R3C4')
pr = M.Pricer(lv, dead)
for nodes in (300_000, 1_400_000):
    t = time.time()
    ps = M.empty_plans(lv, s, X, dead, pr, max_cost=60 - u, max_nodes=nodes)
    print('nodes %d: %s  %.0fs' % (nodes, ['cost %d' % p[0] for p in ps] or 'none', time.time() - t))
    if ps:
        c, acts, ent = ps[0]
        S, uu, e = cw.replay(lv, s, acts)
        print('real board: bamboo %d, error %s, cell empty %s, reds unmoved %s, other colours in the way %s' % (
            uu, e, (not e) and not S[-1][X], (not e) and all(S[-1][k] == s[k] for k in range(lv.n) if cw.is_red(s[k])),
            [lv.names[x] for x in ent]))
        print(cw.friendly(lv, acts))
        break
