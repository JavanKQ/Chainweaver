import time, cw, macro as M, planner as PL
exec(open('crux_l4.py').read().split("layers = int")[0])
dead = PL.dead_blocks(lv, st, log=lambda *a: None)
pr = M.Pricer(lv, dead)
avoid_all = red_path | set(need)
for group, label in (((C('CL1R4C4'), C('CL1R5C4')), 'both purples'), ((C('CL1R6C4'),), 'the brown')):
    t = time.time()
    # goal: the target cells empty AND every red-path cell that is empty now still empty at the end
    # (passing through on the way is fine)
    keep_clear = tuple(k for k in avoid_all if not st[k] and k not in group)
    ps = M.empty_plans(lv, st, tuple(group) + keep_clear, dead, pr, max_cost=40, max_nodes=600_000)
    print('%-13s: %s  %.0fs' % (label, ['cost %d' % p[0] for p in ps] or 'none', time.time() - t))
    for c, acts, ent in ps[:1]:
        S2, u, e = cw.replay(lv, st, acts)
        print('   real board: bamboo %d, error %s, cleared %s, red path still clear %s, other colours in its way: %s' % (
            u, e, (not e) and all(not S2[-1][g] for g in group), (not e) and all(not S2[-1][k] for k in keep_clear),
            [lv.names[x] for x in ent]))
        print('   ' + cw.friendly(lv, acts).replace('\n', '\n   '))
