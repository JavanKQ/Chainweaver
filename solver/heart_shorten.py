"""Shortens a Heart plan that only has to reach a partial goal (some lamps lit), keeping its parts.

Same method as shorten.py (delete runs of clicks, alone or a push and a later push back, keep a
deletion only if the plan still replays and still reaches the goal with no more bamboo), but the
goal is a list of cells that must hold red concrete at the end instead of a full win.

Usage: .venv/Scripts/python heart_shorten.py LEVEL PLAN GOALCELLS OUT [--minutes M]
  PLAN      plan file; '== Title' lines start a part and are kept.
  GOALCELLS cells that must be red concrete at the end, e.g. HL8R2C9,HL8R10C1
"""
import sys

import cw
import shorten


def main():
    args = sys.argv[1:]
    minutes = 10.0
    if '--minutes' in args:
        i = args.index('--minutes'); minutes = float(args[i + 1]); del args[i:i + 2]
    level, path, goal_s, out = args
    lv = cw.Level(level)
    goal = [lv.cell(c) for c in goal_s.split(',')]
    rc = cw.enc(cw.RED, True)

    titles, plan = [], []
    for a, x in cw.parse_plan(lv, open(path).read()):
        if a == '=':
            titles.append(x)
        else:
            plan.append((max(len(titles) - 1, 0), (a, x)))
    if not titles:
        titles = ['plan']

    def ok(lv_, cand, budget):
        S, u, err = cw.replay(lv_, lv_.init, [a for _, a in cand])
        return not err and u <= budget and all(S[-1][k] == rc for k in goal)

    S, used, err = cw.replay(lv, lv.init, [a for _, a in plan])
    assert not err and all(S[-1][k] == rc for k in goal), 'plan does not reach the goal to begin with'
    shorten.ok = ok                                  # the run-deleting loop calls shorten.ok
    n0 = len(plan)
    plan = shorten.shorten(lv, plan, used, minutes=minutes)
    S, u, err = cw.replay(lv, lv.init, [a for _, a in plan])
    assert ok(lv, plan, used)
    lines = []
    for k, t in enumerate(titles):
        lines.append('== %s' % t)
        lines += ['%s %s' % (a, lv.names[x]) for s, (a, x) in plan if s == k]
    open(out, 'w').write('\n'.join(lines) + '\n')
    print('%d -> %d actions, %d bamboo; written %s' % (n0, len(plan), u, out))


if __name__ == '__main__':
    main()
