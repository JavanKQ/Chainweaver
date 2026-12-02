"""Plan shortener: removes detours from a winning plan.

Repeatedly tries deleting runs of clicks (a run = consecutive clicks pushing one chain one way),
alone or two at a time (a push and the later push back), and keeps a deletion only if the whole
plan still replays to a win with no more bamboo.  Section headers ('# == title') are kept.

Usage: .venv/Scripts/python shorten.py LEVEL PLAN OUT
"""
import sys
import time

import cw
from cube_walkthrough import read_sections


def runs(lv, plan):
    """[(start, end)] index ranges of click runs (same chain, same way, each click at the new front)."""
    out, i = [], 0
    while i < len(plan):
        if plan[i][1][0] != 'c':
            i += 1
            continue
        j = i + 1
        if j < len(plan) and plan[j][1][0] == 'c':
            x0, x1 = plan[i][1][1], plan[j][1][1]
            d = next((d for d in range(6) if lv.nb[x0][d] == x1), None)
            if d is not None:
                while j < len(plan) and plan[j][1][0] == 'c' and plan[j][1][1] == lv.nb[plan[j - 1][1][1]][d]:
                    j += 1
            else:
                j = i + 1
        out.append((i, j))
        i = j
    return out


def ok(lv, plan, budget):
    S, u, err = cw.replay(lv, lv.init, [a for _, a in plan])
    return not err and cw.won(lv, S[-1]) and u <= budget


def shorten(lv, plan, budget, log=print, minutes=10):
    deadline = time.time() + minutes * 60
    changed = True
    while changed and time.time() < deadline:
        changed = False
        rs = runs(lv, plan)
        # single runs, longest first
        for i, j in sorted(rs, key=lambda r: r[0] - r[1]):
            cand = plan[:i] + plan[j:]
            if ok(lv, cand, budget):
                log('  removed %d clicks (single run)' % (j - i))
                plan, changed = cand, True
                break
        if changed:
            continue
        # pairs of runs: a push and a later push back
        for a in range(len(rs)):
            for b in range(a + 1, len(rs)):
                (i1, j1), (i2, j2) = rs[a], rs[b]
                cand = plan[:i1] + plan[j1:i2] + plan[j2:]
                if ok(lv, cand, budget):
                    log('  removed %d clicks (two runs)' % (j1 - i1 + j2 - i2))
                    plan, changed = cand, True
                    break
            if changed or time.time() > deadline:
                break
    return plan


def main(argv=None):
    argv = argv or sys.argv[1:]
    lv = cw.Level(argv[0])
    sections = read_sections(lv, argv[1])
    plan = [(k, a) for k, (_, acts) in enumerate(sections) for a in acts]
    S, used, err = cw.replay(lv, lv.init, [a for _, a in plan])
    assert not err and cw.won(lv, S[-1]), 'plan does not win to begin with'
    n0 = len(plan)
    plan = shorten(lv, plan, used)
    S, u, err = cw.replay(lv, lv.init, [a for _, a in plan])
    assert not err and cw.won(lv, S[-1]) and u <= used
    text = '# shortened plan (%d bamboo, %d actions, verified win)\n' % (u, len(plan))
    for k, (title, _) in enumerate(sections):
        acts = [a for kk, a in plan if kk == k]
        if acts:
            text += '# == %s\n' % title + cw.format_plan(lv, acts)
    open(argv[2], 'w', encoding='utf-8').write(text)
    print('%d -> %d actions, bamboo %d; written %s' % (n0, len(plan), u, argv[2]))


if __name__ == '__main__':
    main()
