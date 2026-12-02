"""Coverage check: could the planner have found a known solution?

Walks a known plan and, at each point, asks whether ONE planner move (pick up a chain, slide it,
join a neighbour, corner-click - see macro.py/hops.py) reproduces the board the known plan
reaches a few clicks later.  The first point where nothing matches shows exactly which kind of
move the planner is missing.

Usage: py movecheck.py LEVEL PLAN [--from N] [--lookahead 12]
"""
import argparse
import sys

import cw
import hops as H


def macro_successors(lv, s):
    """Every board one planner move away from s, with a label for the kind of move.
    (Pick-ups are folded in: a move may start by making a chain concrete.)"""
    out = []
    colours = {cw.color_of(v) for v in s if v}
    for col in colours:
        starts = []
        for cells, axis in H.carriers(lv, s, col):
            starts.append((0, [], s, cells, axis, 'chain'))
        for x in range(lv.n):
            v = s[x]
            if not v or cw.color_of(v) != col or v & 1:
                continue
            n = cw.bamboo(s, x)
            starts.append((1, [('b', x)], n, None, None, 'bamboo %s' % lv.names[x]))
            for d in (0, 2, 4):
                y = lv.nb[x][d]
                if y >= 0 and s[y] and cw.color_of(s[y]) == col and not s[y] & 1:
                    starts.append((2, [('b', x), ('b', y)], cw.bamboo(n, y), (x, y), d, 'bamboo pair'))
        for cost, acts, b, cells, axis, how in starts:
            out.append((b, 'pick-up (%s)' % how))
            chains = [(cells, axis)] if cells else H.carriers(lv, b, col)
            for cl, ax in chains:
                for sign in (1, -1):
                    for steps, b2, cl2, clicks in H.slide(lv, b, cl, ax, sign):
                        if steps:
                            out.append((b2, 'slide %d (%s)' % (steps, how)))
                for c, a, b2, cl2, ax2 in H.hops_from(lv, b, cl, ax, col):
                    out.append((b2, 'join (%s)' % how))
                for q in (cl[0], cl[-1]):
                    if b[q] & 1:
                        ch = [p for p, d in cw.chains_at(lv, b, q) if lv.nb[q][d] >= 0 and b[lv.nb[q][d]] == 0]
                        if len(ch) > 1:
                            b2 = cw.click(lv, b, q)
                            if b2 is not None:
                                out.append((b2, 'corner click (%s)' % how))
    return out


def check(lv, plan, start=0, lookahead=12, log=print):
    acts = [p for p in plan if p[0] != '=']
    states, used, err = cw.replay(lv, lv.init, acts)
    if err:
        raise SystemExit('plan does not replay: ' + err)
    i, gaps = start, []
    while i < len(acts):
        succ = macro_successors(lv, states[i])
        boards = {}
        for b, label in succ:
            boards.setdefault(b, label)
        best = None
        for j in range(min(lookahead, len(acts) - i), 0, -1):
            if states[i + j] in boards:
                best = (j, boards[states[i + j]])
                break
        if best:
            i += best[0]
            continue
        a, x = acts[i]
        gaps.append(i)
        log('  NOT COVERED at action %d: %s %s  (next actions: %s)' % (
            i + 1, 'bamboo' if a == 'b' else 'click', lv.names[x],
            ', '.join(('b:' if t == 'b' else '') + lv.names[c] for t, c in acts[i + 1:i + 6])))
        i += 1
    return gaps


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('level')
    ap.add_argument('plan')
    ap.add_argument('--from', dest='start', type=int, default=0)
    ap.add_argument('--lookahead', type=int, default=12)
    a = ap.parse_args(argv)
    lv = cw.Level(a.level)
    plan = cw.load_plan(lv, a.plan)
    gaps = check(lv, plan, a.start, a.lookahead)
    n = len([p for p in plan if p[0] != '='])
    print('%s: %d actions, %d not covered by a single planner move' % (a.plan, n, len(gaps)))
    return 0 if not gaps else 1


if __name__ == '__main__':
    sys.exit(main())
