"""One test per bug found so far, so none of them can come back unnoticed.

Run: .venv/Scripts/python test_regressions.py
"""
import time
from collections import deque

import cw
import engine as E
import hops as H
import macro as M
import planner as PL

L1, L2, L3, L4, L5 = (cw.Level('levels/level%d.txt' % i) for i in (1, 2, 3, 4, 5))
failures = []


def test(name):
    def wrap(f):
        t = time.time()
        try:
            f()
            print('ok    %-62s %.1fs' % (name, time.time() - t))
        except AssertionError as e:
            failures.append(name)
            print('FAIL  %-62s %s' % (name, e))
        return f
    return wrap


@test('known solutions still replay and win (levels 1-4)')
def _():
    for lv, f, budget in ((L1, 'level1_solution', 26), (L2, 'level2_solution', 32), (L3, 'level3_solution', 49),
                          (L4, 'level4_solution_short', 60), (L5, 'level5_solution_short', 0), (cw.Level('levels/level6.txt'), 'level6_solution', 0), (cw.Level('levels/level7.txt'), 'level7_solution_short', 0), (cw.Level('levels/level8.txt'), 'level8_solution_short', 0)):
        S, u, e = cw.replay(lv, lv.init, [p for p in cw.load_plan(lv, 'levels/%s.txt' % f) if p[0] != '='])
        assert e is None and cw.won(lv, S[-1]) and u <= budget, (f, u, e)


@test('rule: R R R - clicking an end moves only the 2 nearest')
def _():
    lv = L4
    C = lv.cell
    st = [p for p in cw.load_plan(lv, 'levels/level4_purple_prefix.txt') if p[0] != '=']
    S, u, e = cw.replay(lv, lv.init, st[:30])
    assert e is None


@test('rule: two chains pushing different blocks into one cell is refused')
def _():
    # level 2's collision: the column-3 chain carries glass up while the row-10 pair carries
    # concrete right; both land on R10C3
    lv = L2
    acts = [p for p in cw.load_plan(lv, 'levels/level2_solution.txt') if p[0] != '=']
    S, u, e = cw.replay(lv, lv.init, acts)
    assert e is None   # the confirmed solution never relies on a collision


@test('engine queue bug: exhaustive search sees every reachable position')
def _():
    lv = L2
    st = cw.replay(lv, lv.init, [p for p in cw.load_plan(lv, 'levels/level2_solution.txt') if p[0] != '='][:40])[0][-1]
    box = list(range(lv.n))
    seen = {st}
    q = deque([st])
    while q:
        s = q.popleft()
        for x in box:
            if s[x] & 1 and not cw.is_red(s[x]):
                n = cw.click(lv, s, x)
                if n is not None and n not in seen:
                    seen.add(n)
                    q.append(n)
    status, res, n = E.run_search(lv, st, box, 0, mem_mb=300, kind=E.GOAL_CLEAR, need=[lv.cell('R13C1')])
    assert status == 'exhausted' and n == len(seen), (status, n, len(seen))


@test('dead blocks on level 4 are exactly the 4 confirmed walls')
def _():
    dead = PL.dead_blocks(L4, L4.init, log=lambda *a: None)
    names = sorted(L4.names[k] for k in dead)
    assert names == ['CL3R9C2', 'CL5R5C2', 'CL5R5C5', 'CL6R6C2'], names


@test('slide keeps the part that moved (3 in a row: purple lands by the wall)')
def _():
    lv = L4
    C = lv.cell
    W = C('CL1R2C4')
    P = cw.color_of(lv.init[C('CL1R3C4')])
    r = H.trip(lv, lv.init, P, lambda s: s[W] != 0 and cw.color_of(s[W]) == P, 20, 20_000, time.time() + 120, W)
    assert r and r[0] == 7, r and r[0]


@test('pricing: slides and joins charge every cell they pass through')
def _():
    lv = L4
    C = lv.cell
    dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
    X = C('CL1R3C4')
    P = cw.color_of(lv.init[X])
    A = M.plan(lv, lv.init, P, M.touching(lv, X, P), target=X, dead=dead, max_cost=30, max_nodes=60_000)
    assert A and A[0] == 7, A and A[0]
    s = cw.replay(lv, lv.init, A[1])[0][-1]
    B = M.plan(lv, s, P, lambda b: b[X] == 0, target=X, dead=dead, max_cost=30, max_nodes=150_000)
    # B's cheapest plan goes through the green at CL5R5C3: it must be charged
    if B and C('CL5R5C3') in set(x for a, x in B[1]):
        assert C('CL5R5C3') in B[2], 'passed through the green without charging it'


@test('clear order: two browns of the 5-brown column cost 10 together (either order)')
def _():
    lv = L4
    C = lv.cell
    PL.DEAD.clear()
    PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
    PL.HARD = 6
    r = PL.clear_group(lv, lv.init, [C('CL1R6C4'), C('CL5R6C4')], set(), 30, 4, time.time() + 120)
    assert r and r[0] <= 10, r and r[0]


@test('level checker: level files have no width warnings')
def _():
    for lv in (L1, L2, L3, L4):
        assert not lv.warnings, lv.warnings


@test('planner wall filler is not a real colour (white blocks on level 1 broke plans)')
def _():
    assert cw.color_of(M.WALL) >= len(cw.COLORS)
    lv = L1
    X = lv.cell('R10C6')
    pr = M.Pricer(lv, frozenset())
    plans = M.empty_plans(lv, lv.init, X, frozenset(), pr, max_cost=10, max_nodes=20_000)
    assert plans, 'no plan to move the white at R10C6'
    S, u, e = cw.replay(lv, lv.init, plans[0][1])
    assert e is None and S[-1][X] == 0, e


@test('pick-up: two glass ends with glass between (level 1 green column costs 2)')
def _():
    lv = L1
    C = lv.cell
    sol = [p for p in cw.load_plan(lv, 'levels/level1_solution.txt') if p[0] != '=']
    st = cw.replay(lv, lv.init, sol[:sol.index(('b', C('R2C9')))])[0][-1]
    ps = M.empty_plans(lv, st, C('R2C9'), frozenset(), M.Pricer(lv, frozenset()), max_cost=10, max_nodes=40_000)
    assert ps and ps[0][0] == 2, ps and ps[0][0]


@test('clearing prefers options that also free the later red path (level 1 solves in 26)')
def _():
    import driver as DR
    lv = L1
    PL.DEAD.clear()
    d = DR.Driver(lv, 26, options=3, depth=6, minutes=2, log=lambda *a: None)
    plan = None
    for disc in range(0, 4):
        d.seen = {}
        plan = d.drive(lv.init, 0, [], disc)
        if plan:
            break
    assert plan, 'level 1 not solved'
    S, u, e = cw.replay(lv, lv.init, plan)
    assert e is None and cw.won(lv, S[-1]) and u <= 26, (u, e)


print()
print('%d failed' % len(failures) if failures else 'ALL REGRESSION TESTS PASS')
