"""Pre-clear solver: empty every blocker on a fixed red route, colour group by colour group, then
walk the red.

Each group (all route blockers of one colour) is cleared by the leg-by-leg compiled planner
(macro_nb.progressive) in its own colour's world.  Every red-path cell that is empty must stay
empty at the end of each clear.  A group its own colour cannot clear is planned again allowing it
to pass through other colours at a price; the other-colour cells that plan has to enter are
cleared first (recursively, the same way), with their blocks kept out of the red path and out of
the plan's own corridor - then the plan is replayed on the new board.

Usage: .venv/Scripts/python preclear.py LEVEL ROUTE [--out FILE] [--cap N] [--budget N]
"""
import argparse
import sys
import time

import numpy as np

import cw
import macro as M
import macro_nb as MN
import planner as PL

print = __import__('functools').partial(print, flush=True)

OWN_ONLY = 99        # price of another colour's cell when a group must manage alone
CHAIN = 3            # price per other-colour cell when a chain reaction is allowed
RED = 99             # reds are never pushed around by a clear


class Pre:
    def __init__(self, lv, route, cap=200_000, beam=3, leg=10, rounds=8, log=print):
        self.lv, self.route, self.cap, self.beam, self.leg, self.rounds = lv, route, cap, beam, leg, rounds
        self.log = log
        exp = PL.expected_reds(lv, lv.init, route)
        self.red_path = frozenset().union(*exp)

    def prices(self, s, col, other):
        p = np.zeros(self.lv.n, np.int32)
        for i, v in enumerate(s):
            if v and cw.color_of(v) != col and i not in PL.DEAD:
                p[i] = RED if cw.is_red(v) else other
        return p

    def corridor(self, s, col, acts):
        """Cells blocks of this colour occupy at any moment of the plan (one-colour replay)."""
        b = M.one_colour(self.lv, s, col, PL.DEAD)
        out = set()
        for a, x in acts:
            b = cw.bamboo(b, x) if a == 'b' else cw.click(self.lv, b, x)
            if b is None:
                break
            out |= {i for i in range(self.lv.n) if b[i] and b[i] != M.WALL}
        return out

    def clear(self, s, cells, protect, budget, depth=0):
        """Empty every cell in `cells` (one colour); every empty cell of `protect` must stay
        empty.  Returns (bamboo, actions, new state) or None."""
        lv = self.lv
        cells = [k for k in cells if s[k]]
        if not cells:
            return 0, [], s
        if budget < 0 or any(k in PL.DEAD for k in cells):
            return None
        col = cw.color_of(s[cells[0]])
        need = sorted(set(cells) | {k for k in protect if s[k] == 0})
        ind = '  ' * depth
        for other in ((OWN_ONLY, CHAIN) if depth < 2 else (OWN_ONLY,)):
            t = time.time()
            r = MN.progressive(lv, s, col, 0, need, None, PL.DEAD, self.prices(s, col, other), budget,
                               self.cap, M.WALL, beam=self.beam, rounds=self.rounds, leg=self.leg)
            if not r:
                self.log('%s%s %s: no plan (others priced %d, %.0fs)' % (
                    ind, cw.COLORS[col], ' '.join(lv.names[k] for k in cells), other, time.time() - t))
                continue
            cost, acts = r
            S, u, err = cw.replay(lv, s, acts)
            if not err and all(not S[-1][k] for k in need):
                self.log('%s%s %s: cleared for %d (%.0fs)' % (ind, cw.COLORS[col], ' '.join(lv.names[k] for k in cells), u, time.time() - t))
                return u, acts, S[-1]
            # chain reaction: clear the other-colour cells the plan enters, then replay it
            entered = M._entered_cells(lv, s, col, PL.DEAD, acts)
            self.log('%s%s %s: plan for %d needs %s moved first' % (
                ind, cw.COLORS[col], ' '.join(lv.names[k] for k in cells), cost, ' '.join(lv.names[k] for k in sorted(entered))))
            keep_out = set(protect) | set(cells) | self.corridor(s, col, acts)
            s2, used, pre = s, 0, []
            ok = True
            by = {}
            for k in entered:
                by.setdefault(cw.color_of(s[k]), []).append(k)
            for c2, ks in sorted(by.items(), key=lambda kv: len(kv[1])):
                sub = self.clear(s2, ks, keep_out - set(ks), budget - cost - used, depth + 1)
                if sub is None:
                    ok = False
                    break
                used += sub[0]
                pre += sub[1]
                s2 = sub[2]
            if not ok:
                continue
            # re-plan this group on the new board (the old plan may no longer fit exactly)
            again = self.clear(s2, cells, protect, budget - used, depth + 1) if depth < 3 else None
            if again is None:
                continue
            return used + again[0], pre + again[1], again[2]
        return None

    def solve(self, s, budget, order=None):
        lv = self.lv
        red_b = sum(1 for a, _ in self.route if a == 'b')
        left = budget - red_b
        blockers = sorted(k for k in self.red_path if s[k] and not cw.is_red(s[k]))
        groups = {}
        for k in blockers:
            groups.setdefault(cw.color_of(s[k]), []).append(k)
        protect = {k for k in self.red_path if not cw.is_red(s[k])}
        plan, used = [], 0
        self.sections = []
        self.log('%d blockers in %d colour groups; %d bamboo on reds, %d for clearing' % (
            len(blockers), len(groups), red_b, left))
        if order:
            # fixed order of tasks (each a list of cells), then whatever is left, cheapest first
            for task in order:
                r = self.clear(s, task, protect, left - used)
                if r is None:
                    self.log('STUCK at task %s, bamboo used %d' % (' '.join(lv.names[k] for k in task), used))
                    return None, plan, s, used
                used += r[0]
                plan += r[1]
                s = r[2]
                self.sections.append(('clear %s %s (%d bamboo)' % (cw.COLORS[cw.color_of(lv.init[task[0]])], ' '.join(lv.names[k] for k in task), r[0]), r[1]))
                self.log('==> %s done for %d; clearing total %d of %d' % (' '.join(lv.names[k] for k in task), r[0], used, left))
            groups = {}
            for k in blockers:
                if s[k] and not cw.is_red(s[k]):
                    groups.setdefault(cw.color_of(s[k]), []).append(k)
        pending = dict(groups)
        while pending:
            # price every remaining group on the current board, do the cheapest
            best = None
            for col, ks in sorted(pending.items()):
                r = self.clear(s, ks, protect, left - used)
                if r and (best is None or r[0] < best[1][0]):
                    best = (col, r)
            if best is None:
                self.log('STUCK: no remaining group can be cleared (%s), bamboo used %d' % (
                    ', '.join(cw.COLORS[c] for c in pending), used))
                return None, plan, s, used
            col, (c, acts, s) = best
            self.sections.append(('clear %s %s (%d bamboo)' % (cw.COLORS[col], ' '.join(lv.names[k] for k in pending[col]), c), acts))
            used += c
            plan += acts
            del pending[col]
            self.log('==> %s group done for %d; clearing total %d of %d' % (cw.COLORS[col], c, used, left))
        S, u, err = cw.replay(lv, s, self.route)
        won = not err and cw.won(lv, S[-1])
        self.sections.append(('the red route (%d bamboo)' % red_b, list(self.route)))
        self.log('red route: %s' % ('walks through, WON' if won else 'fails: %s' % err))
        return won, plan + list(self.route), S[-1] if not err else s, used + red_b


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('level')
    ap.add_argument('route')
    ap.add_argument('--out')
    ap.add_argument('--cap', type=int, default=200_000)
    ap.add_argument('--budget', type=int)
    ap.add_argument('--order', help='tasks in order, e.g. CL5R5C4+CL6R7C7,CL1R3C4+CL1R5C4')
    a = ap.parse_args(argv)
    lv = cw.Level(a.level)
    route = [p for p in cw.load_plan(lv, a.route) if p[0] != '=']
    s = lv.init
    PL.DEAD.clear()
    PL.DEAD.update(PL.dead_blocks(lv, s, log=lambda *x: None))
    t = time.time()
    pre = Pre(lv, route, cap=a.cap)
    order = [[lv.cell(x) for x in t.split('+')] for t in a.order.split(',')] if a.order else None
    won, plan, st, used = pre.solve(s, a.budget or lv.bamboo, order)
    print('%s | bamboo %d / %s | %.0fs' % ('WON' if won else 'not solved', used, lv.bamboo, time.time() - t))
    if a.out and won:
        S, u, err = cw.replay(lv, lv.init, plan)
        assert not err and cw.won(lv, S[-1]) and u == used, (err, u, used)
        text = '# pre-clear solver plan (%d bamboo, verified)\n' % u
        for title, acts in pre.sections:
            text += '# == %s\n' % title + cw.format_plan(lv, acts)
        open(a.out, 'w', encoding='utf-8').write(text)
        print('written', a.out)


if __name__ == '__main__':
    sys.exit(main())
