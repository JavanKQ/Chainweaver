"""Benchmark suite: known problems with known best answers.  Every solver change is run against
all of them; results are compared with the last run and regressions are flagged.

Usage: .venv/Scripts/python bench_suite.py [--only NAME] [--minutes-scale 1.0]
"""
import argparse, json, os, sys, time
import cw, engine as E, planner as PL, driver as DR, macro as M

RESULTS = 'bench_results.json'

# name, level, prefix plan, goal, known best extra bamboo, budget for the solver, minutes
CASES = [
    ('L1 full',            'levels/level1.txt', None, 'win', 26, 26, 6),
    ('L2 full',            'levels/level2.txt', None, 'win', 30, 32, 6),
    ('L3 from stage 8',    'levels/level3.txt', 'levels/bench_l3_stage8.txt', 'win', 8, 8, 8),
    ('L4 purple: touch',   'levels/level4.txt', None, ('touch', 'CL1R3C4'), 7, 20, 3),
    ('L4 purple: free it', 'levels/level4.txt', None, ('empty', 'CL1R3C4'), 12, 20, 4),
]


def run_case(case, scale):
    name, lf, prefix, goal, known, budget, minutes = case
    lv = cw.Level(lf)
    acts = [p for p in cw.load_plan(lv, prefix) if p[0] != '='] if prefix else []
    S, used, err = cw.replay(lv, lv.init, acts)
    st = S[-1]
    PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, st, log=lambda *a: None))
    t0 = time.time()
    res = {'solved': False, 'bamboo': None}
    deadline = time.time() + minutes * 60 * scale
    try:
        if goal == 'win':
            d = DR.Driver(lv, used + budget, options=3, depth=6, minutes=minutes * scale, log=lambda *a: None)
            for disc in range(0, 7):
                d.seen = {}
                plan = d.drive(st, used, [], disc)
                if plan:
                    S2, u, e = cw.replay(lv, st, plan)
                    if not e and cw.won(lv, S2[-1]):
                        res = {'solved': True, 'bamboo': u}
                    break
        else:
            kind, cell = goal
            X = lv.cell(cell)
            col = cw.color_of(st[X])
            pricer = M.Pricer(lv, PL.DEAD)
            if kind == 'touch':
                r = M.plan(lv, st, col, M.touching(lv, X, col), target=X, dead=PL.DEAD, max_cost=budget,
                           max_nodes=100_000, deadline=deadline, price_of=lambda i: pricer.price(st, i))
                plans = [r] if r else []
            else:
                # full recursive unblocking (other colours in the way get moved too)
                d = DR.Driver(lv, budget, options=3, depth=6, minutes=minutes * scale, log=lambda *a: None)
                plans = [(c, a, None) for c, a, _ in d.unblock(st, X, budget, 1)]
            for cost, a, ent in plans:
                S2, u, e = cw.replay(lv, st, a)
                ok = not e and (S2[-1][X] == 0 if kind == 'empty' else M.touching(lv, X, col)(S2[-1]))
                if ok:
                    res = {'solved': True, 'bamboo': u}
                    break
                res = {'solved': False, 'bamboo': None, 'note': 'plan needs other colours moved (%s)' % (e or 'goal not met')}
    except (DR.OutOfTime,):
        res['note'] = 'out of time'
    res['seconds'] = round(time.time() - t0, 1)
    res['mem_mb'] = round(cw._mem_mb())
    res['known'] = known
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    ap.add_argument('--minutes-scale', type=float, default=1.0)
    a = ap.parse_args()
    prev = json.load(open(RESULTS)) if os.path.exists(RESULTS) else {}
    cur = dict(prev)
    print('%-22s %-8s %-8s %-6s %-8s %s' % ('case', 'solved', 'bamboo', 'known', 'seconds', 'vs last run'))
    for case in CASES:
        if a.only and a.only not in case[0]:
            continue
        r = run_case(case, a.minutes_scale)
        p = prev.get(case[0])
        verdict = ''
        if p:
            if p['solved'] and not r['solved']:
                verdict = 'REGRESSION (was solved)'
            elif p['solved'] and r['solved'] and r['bamboo'] > p['bamboo']:
                verdict = 'REGRESSION (more bamboo)'
            elif r['solved'] and (not p['solved'] or r['bamboo'] < p['bamboo']):
                verdict = 'improved'
        print('%-22s %-8s %-8s %-6s %-8s %s %s' % (case[0], r['solved'], r['bamboo'], r['known'], r['seconds'], verdict, r.get('note', '')))
        cur[case[0]] = r
    json.dump(cur, open(RESULTS, 'w'), indent=1)


if __name__ == '__main__':
    main()
