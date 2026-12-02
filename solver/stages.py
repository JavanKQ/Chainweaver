"""Stage solver: each red checkpoint of a fixed red route is its own stage.

A stage = from the current board, get every red exactly where it is at the next checkpoint (the red
reaching and joining the next red), using as little bamboo as possible.  Only the current board and
the bamboo left are carried from stage to stage.  Each stage is a cheapest-first search with the
compiled engine (every colour may move, reds included); the search area starts tight around the
stage's red path and widens only if needed.

Usage: .venv/Scripts/python stages.py LEVEL ROUTE [--prefix PLAN] [--out FILE]
"""
import argparse
import sys
import time

import cw
import engine as E

print = __import__('functools').partial(print, flush=True)


def checkpoints(route):
    """Split a red route at each red bamboo after the first hop: [(start, end)] action ranges."""
    cuts = [0]
    seen_click = False
    for i, (a, x) in enumerate(route):
        if a == 'c':
            seen_click = True
        elif a == 'b' and seen_click and i != cuts[-1]:
            cuts.append(i)
            seen_click = False
    cuts.append(len(route))
    return [(cuts[k], cuts[k + 1]) for k in range(len(cuts) - 1)]


def red_board(lv, s):
    return bytes(v if cw.is_red(v) else 0 for v in s)


def solve_stage(lv, s, seg, rest, budget, driver, log, max_nodes=400):
    """Best way through one stage (the red actions `seg`): whenever the red is blocked, branch over
    the driver's clearing options; explore all combinations within the stage.  Options are judged by
    bamboo spent + a quick estimate of what the REST of the route's blockers will cost from the board
    they leave (so ties go to the option that sets up later stages).  Returns (bamboo, actions, state)."""
    import planner as PL
    import macro as M
    pricer = M.Pricer(lv, PL.DEAD, cap=6_000)
    rest_exp = PL.expected_reds(lv, s, seg + rest) or []
    rest_cells = frozenset().union(*rest_exp[len(seg):]) if len(rest_exp) > len(seg) else frozenset()
    found = []
    nodes = [0]

    def estimate(b):
        return sum(min(pricer.price(b, k), 12) for k in rest_cells if b[k] and not cw.is_red(b[k]))

    def rec(s, used, acts, left):
        nodes[0] += 1
        if nodes[0] > max_nodes:
            return
        exp = PL.expected_reds(lv, s, left + rest)
        if exp is None:
            return
        status, i, need, s2, done, spent = driver.walk(s, left, exp[:len(left)], cw.is_red)
        u2 = used + spent
        if u2 > budget:
            return
        if status == 'done':
            found.append((u2 + estimate(s2), u2, acts + done, s2))
            return
        if status != 'blocked':
            return
        # the clearer prefers options that also free cells the red needs later - in ANY later stage
        driver.future = frozenset(k for k in frozenset().union(*exp[i:]) if s2[k] and not cw.is_red(s2[k]))
        # clear the blocker alone, or together with later same-colour blockers on the route
        X = need[0]
        col = cw.color_of(s2[X])
        later = sorted(k for k in driver.future if k != X and s2[k] and cw.color_of(s2[k]) == col)
        groups = [X] + [(X, k) for k in later[:3]] + ([tuple([X] + later[:3])] if len(later) > 1 else [])
        tried = set()
        for g in groups:
            for c, a2, s3 in driver.unblock(s2, g, budget - u2, 1):
                if s3 in tried:
                    continue
                tried.add(s3)
                rec(s3, u2 + c, acts + done + a2, left[i:])

    rec(s, 0, [], seg)
    if not found:
        return None
    found.sort(key=lambda f: (f[0], f[1]))
    score, used, acts, st = found[0]
    log('      %d ways through this stage; best: %d bamboo now, ~%d estimated for the rest' % (
        len(found), used, score - used))
    return used, acts, st


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('level')
    ap.add_argument('route')
    ap.add_argument('--prefix')
    ap.add_argument('--mem', type=int, default=800)
    ap.add_argument('--cap', type=int, default=1_400_000)
    ap.add_argument('--options', type=int, default=3)
    ap.add_argument('--stage-minutes', type=float, default=8)
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    lv = cw.Level(a.level)
    route = [p for p in cw.load_plan(lv, a.route) if p[0] != '=']
    prefix = [p for p in cw.load_plan(lv, a.prefix) if p[0] != '='] if a.prefix else []
    S, used, err = cw.replay(lv, lv.init, prefix)
    s = S[-1]
    plan = list(prefix)
    import planner as PL
    import driver as DR
    PL.DEAD.clear()
    PL.DEAD.update(PL.dead_blocks(lv, s, log=lambda *x: None))
    stages = checkpoints(route)
    print('%d stages; bamboo used so far %d of %s' % (len(stages), used, lv.bamboo))
    for k, (i0, i1) in enumerate(stages, 1):
        left = lv.bamboo - used
        print('stage %d/%d (route actions %d-%d), bamboo left %d' % (k, len(stages), i0 + 1, i1, left))
        d = DR.Driver(lv, left, options=a.options, depth=6, minutes=a.stage_minutes, log=lambda *x: None)
        t = time.time()
        try:
            r = solve_stage(lv, s, route[i0:i1], route[i1:], left, d, print)
        except DR.OutOfTime:
            r = None
            print('    (stage time limit reached)')
        if r is None:
            print('  STUCK at stage %d: no way found within the bamboo left' % k)
            break
        c, acts, s = r
        used += c
        plan += acts
        print('  stage %d done: %d bamboo (total %d, %.0fs)' % (k, c, used, time.time() - t))
    won = cw.won(lv, s)
    print('WON' if won else 'not finished', '| bamboo used %d / %s' % (used, lv.bamboo))
    if a.out:
        open(a.out, 'w', encoding='utf-8').write('# stage-solver plan (%d bamboo, won=%s)\n' % (used, won)
                                                 + cw.format_plan(lv, plan))
        print('written', a.out)


if __name__ == '__main__':
    sys.exit(main())
