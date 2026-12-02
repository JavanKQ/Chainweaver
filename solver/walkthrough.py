"""Builds a plain-language, stage-by-stage walkthrough of a level 3 plan.

Usage: py walkthrough.py LEVEL FORCED_START_PLAN FULL_PLAN [OUT]
Steps are described by what the blocks look like and which way they move,
with counted positions only as a backup.
"""
import sys

import cw

COLOR_NAME = {'bk': 'black', 'bn': 'brown', 'bl': 'blue', 'pk': 'pink', 'l': 'lime', 'r': 'red',
              'p': 'purple', 'o': 'orange', 'y': 'yellow', 'g': 'green', 'w': 'white', 'a': 'aqua'}
# direction index -> (word for movement, word for the end of a chain pointing that way)
MOVE = {0: ('right', 'right'), 1: ('left', 'left'), 2: ('up', 'top'), 3: ('down', 'bottom'),
        4: ('toward you', 'near'), 5: ('away from you', 'far')}


def ordinal(n):
    return '%d%s' % (n, 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th'))


class Describer:
    def __init__(self, lv):
        self.lv = lv
        g = {gr['kind']: gr for gr in lv.grids}
        self.flat, self.vert = g.get('flat'), g.get('vertical')

    def where(self, x):
        c, y, z = self.lv.coord[x]
        if self.flat and y == 0 and z == 0:
            return 'shared row, %s from left' % ordinal(c)
        if self.flat and z != 0:
            r = z + self.flat['shared']
            return 'flat grid, %s row from far edge, %s from left' % (ordinal(r), ordinal(c))
        r = self.vert['shared'] - y if self.vert else -y
        return 'wall grid, %s row from top, %s from left' % (ordinal(r), ordinal(c))

    def color(self, v):
        return COLOR_NAME[cw.COLORS[cw.color_of(v)]]

    def run_along(self, st, x, axis):
        """Cells of the same colour touching x in a straight line along `axis` (0=x,1=y,2=z)."""
        col = cw.color_of(st[x])
        cells = [x]
        for d in (axis * 2, axis * 2 + 1):
            p = self.lv.nb[x][d]
            while p >= 0 and st[p] and cw.color_of(st[p]) == col:
                cells.append(p)
                p = self.lv.nb[p][d]
        return cells

    def orientation(self, axis, x):
        _, y, z = self.lv.coord[x]
        if axis == 0:
            return 'side-to-side row'
        if axis == 1:
            return 'up-and-down column'
        return 'line running away from you'

    def bamboo_group(self, st, cells):
        """Describe one or more bamboo uses that belong together."""
        lv = self.lv
        if len(cells) == 2:
            a, b = cells
            for axis in range(3):
                run = self.run_along(st, a, axis)
                if b in run and len(run) >= 2:
                    ends = self._ends(run, axis)
                    col = self.color(st[a])
                    n = len(run)
                    if set(cells) == set(ends):
                        what = 'both ends of the %d-long %s %s' % (n, col, self.orientation(axis, a))
                    else:
                        order = self._order(run, axis)
                        idx = sorted(order.index(c) + 1 for c in cells)
                        what = 'the %s and %s of the %d %s blocks in a %s (counting from the %s)' % (
                            ordinal(idx[0]), ordinal(idx[1]), n, col, self.orientation(axis, a),
                            ('left', 'top', 'far end')[axis])
                    return 'Bamboo %s  (%s)' % (what, self.span(cells))
        parts = [self.single(st, x) for x in cells]
        return 'Bamboo ' + '; then '.join(parts)

    def _order(self, run, axis):
        sign = -1 if axis == 1 else 1      # rows count from the top, lines from the far end
        return sorted(run, key=lambda i: sign * self.lv.coord[i][axis])

    def landmark(self, st, x):
        rel = {0: 'just left of', 1: 'just right of', 2: 'just below', 3: 'just above',
               4: 'just behind (farther than)', 5: 'just in front of (nearer than)'}
        for d in range(6):
            q = self.lv.nb[x][d]
            if q >= 0 and st[q]:
                c = self.color(st[q])
                return ' %s %s %s block' % (rel[d], 'an' if c[0] in 'aeiou' else 'a', c)
        return ''

    def _ends(self, run, axis):
        key = lambda i: self.lv.coord[i][axis]
        return [min(run, key=key), max(run, key=key)]

    def single(self, st, x):
        col = self.color(st[x])
        best = None
        for axis in range(3):
            run = self.run_along(st, x, axis)
            if len(run) > 1 and (best is None or len(run) > len(best[1])):
                best = (axis, run)
        if best:
            axis, run = best
            ends = self._ends(run, axis)
            if x in ends:
                end_dir = 2 * axis + (1 if x == ends[0] else 0)
                pos = 'the %s end of the %d-long %s %s' % (MOVE[end_dir][1], len(run), col,
                                                           self.orientation(axis, x))
            else:
                pos = 'a middle block of the %d-long %s %s' % (len(run), col, self.orientation(axis, x))
        else:
            pos = 'the lone %s block%s' % (col, self.landmark(st, x))
        return '%s  (%s)' % (pos, self.where(x))

    def span(self, cells):
        return ' & '.join(self.where(x) for x in cells)

    def click(self, st, x, times):
        lv = self.lv
        chains = [(p, d) for p, d in cw.chains_at(lv, st, x) if lv.nb[x][d] >= 0 and st[lv.nb[x][d]] == 0]
        col = self.color(st[x])
        bits = []
        for p, d in chains:
            n = len(p)
            word, end = MOVE[d]
            bits.append('the %d-long %s chain slides %s' % (n, col, word))
        p, d = chains[0]
        end = MOVE[d][1]
        if len(chains) == 1:
            head = 'Click the %s end of the %d-long %s chain' % (end, len(p), col)
            res = 'it slides %s' % MOVE[d][0]
            if times > 1:
                res += ' one step per click, %d steps in all' % times
                head += ' %d times (keep clicking the same end as it moves)' % times
            return '%s -> %s.  (%s)' % (head, res, self.where(x))
        return ('Click the %s block where %d %s chains meet -> %s.  (%s)  ** moves %d chains at once'
                % (col, len(chains), col, ' AND '.join(bits), self.where(x), len(chains)))


def build(lv, stages):
    D = Describer(lv)
    st, used, out = lv.init, 0, []
    for num, title, acts in stages:
        out += ['=' * 78, 'STAGE %s: %s' % (num, title), '=' * 78]
        k, step = 0, 0
        while k < len(acts):
            a, x = acts[k]
            step += 1
            if a == 'b':
                group = [x]
                if k + 1 < len(acts) and acts[k + 1][0] == 'b':
                    y = acts[k + 1][1]
                    if any(y in D.run_along(st, x, ax) for ax in range(3)):
                        group.append(y)
                        k += 1
                text = D.bamboo_group(st, group)
                for y in group:
                    st = cw.bamboo(st, y)
                    used += 1
                text += '   [bamboo used: %d]' % used
                if used > lv.bamboo:
                    text += '   <-- OUT OF BAMBOO HERE (budget %d): stop' % lv.bamboo
                out.append('%3d. %s' % (step, text))
                k += 1
                continue
            # count repeated clicks on the same single chain moving the same way
            times = 1
            chains = [(p, d) for p, d in cw.chains_at(lv, st, x) if lv.nb[x][d] >= 0 and st[lv.nb[x][d]] == 0]
            n = cw.click(lv, st, x)
            text_state = st
            if len(chains) == 1:
                d = chains[0][1]
                cur, nxt_cell = n, lv.nb[x][d]
                while (k + times < len(acts) and acts[k + times] == ('c', nxt_cell)):
                    ch2 = [(p, dd) for p, dd in cw.chains_at(lv, cur, nxt_cell)
                           if lv.nb[nxt_cell][dd] >= 0 and cur[lv.nb[nxt_cell][dd]] == 0]
                    if len(ch2) != 1 or ch2[0][1] != d:
                        break
                    cur = cw.click(lv, cur, nxt_cell)
                    nxt_cell = lv.nb[nxt_cell][d]
                    times += 1
                n = cur
            out.append('%3d. %s' % (step, D.click(text_state, x, times)))
            st = n
            k += times
        out += ['', 'Check after stage %s (bamboo used: %d). Lowercase = glass, Capital = concrete:' % (num, used),
                lv.show(st), '']
    return out, st, used


def main():
    lv = cw.Level(sys.argv[1])
    fs = [p for p in cw.load_plan(lv, sys.argv[2]) if p[0] != '=']
    full = cw.load_plan(lv, sys.argv[3])
    outf = sys.argv[4] if len(sys.argv) > 4 else 'levels/level3_walkthrough.txt'
    done = set(fs)
    stages, cur = [], []
    for a, x in full:
        if a == '=':
            stages.append((x, cur))
            cur = []
        else:
            cur.append((a, x))
    if cur:
        stages.append(('finish', cur))
    early = [s for s in stages if s[0].split()[0] in ('S0', 'S1', 'S2', 'S3')]
    late = [s for s in stages if s[0].split()[0] not in ('S0', 'S1', 'S2', 'S3')]
    pending_red = [(a, x) for _, acts in early for a, x in acts if a == 'b' and (a, x) not in done]
    names = {'S4': 'Pink line in the far row slides left (makes room in column 6)',
             'S5': 'Orange pair in the flat grid moves away from you',
             'S7': 'Brown relay on the wall grid (clears the way for the purple)',
             'S8': 'Purple comes up from the wall grid and frees the far purple',
             'S9': 'Column-6 shuffle in the flat grid (opens a gap for the red)',
             'S11': 'Red crosses the far row, comes down the left side; column-6 shuffle again',
             'S12': 'Red crosses into the wall grid and climbs to the sea lantern'}
    plan = [('1', 'Forced start (already played)', fs), ('2', 'Bamboo the remaining red blocks', pending_red)]
    for k, (n, acts) in enumerate(late, 3):
        plan.append((str(k), names.get(n.split()[0], n), acts))
    head = ['LEVEL 3 WALKTHROUGH (plan uses 50 bamboo; you have 49, so it stops one short near the end)',
            '',
            'How to read it:',
            '  Flat grid  = the grid lying on its back. "Far" = away from you, "near" = toward you.',
            '  Wall grid  = the standing grid. "Up"/"down" as you look at it.',
            '  Shared row = the one row both grids share (where they cross).',
            '  Positions in (brackets) count from the edges, e.g. "3rd row from the far edge,',
            '  5th from the left", only in case the description is ambiguous.',
            '  A step marked ** moves two chains at once; watch exactly what moves there.',
            '  After each stage, compare the game with the "Check" board.  If anything differs,',
            '  stop and report the stage and step number.',
            '']
    body, st, used = build(lv, plan)
    open(outf, 'w', encoding='utf-8').write('\n'.join(head + body) + '\n')
    print('written', outf, '| bamboo', used, '| wins', cw.won(lv, st))


if __name__ == '__main__':
    main()
