"""Plain-language walkthrough of a plan for a cube level.

Usage: .venv/Scripts/python cube_walkthrough.py LEVEL PLAN [OUT] [--coords]

You stand facing the wall: columns run left -> right, layers top -> bottom, rows go from the wall
(row 1) toward you (the front).  Blocks are named by what you see - "the clump of 6 purple glass on
the bottom 2 layers", "the right end of the same chain", "slide it until it hits the wall" - and each
step keeps the exact cell names on a second line for checking.  A bamboo followed by clicks on the
chain it makes is one step.  Every step is replayed on the real rules while the text is written.
--coords writes the older one-line-per-step version with cell names only.
"""
import sys

import cw

NAME = {'bk': 'black', 'bn': 'brown', 'bl': 'blue', 'pk': 'pink', 'l': 'lime', 'r': 'red',
        'p': 'purple', 'o': 'orange', 'y': 'yellow', 'g': 'green', 'w': 'white', 'a': 'aqua'}
# direction index -> (singular, plural) of how a chain moves; coords are (col, -layer, row)
DIRS = {0: ('right 1 column', 'right %d columns'), 1: ('left 1 column', 'left %d columns'),
        2: ('up 1 layer', 'up %d layers'), 3: ('down 1 layer', 'down %d layers'),
        4: ('1 row away from the wall', '%d rows away from the wall'),
        5: ('1 row toward the wall', '%d rows toward the wall')}
END = {0: 'right end', 1: 'left end', 2: 'top end', 3: 'bottom end', 4: 'front end', 5: 'wall-side end'}
WAY = {0: 'right', 1: 'left', 2: 'up', 3: 'down', 4: 'toward the front', 5: 'toward the wall'}
UNIT = {0: 'column', 1: 'column', 2: 'layer', 3: 'layer', 4: 'row', 5: 'row'}
EDGE = {0: 'the right edge', 1: 'the left edge', 2: 'the top', 3: 'the bottom', 4: 'the front',
        5: 'the wall'}


ABOVE = False      # True: the player looks down from above, the wall row is ahead of them


def set_above():
    """Words for a player looking down from above: the wall row is the front wall ahead of them, the
    last row is against the empty wall behind them, up is toward them."""
    global ABOVE
    ABOVE = True
    END.update({4: 'back end', 5: 'front end'})
    WAY.update({2: 'up (toward you)', 3: 'down (away from you)', 4: 'back (toward the empty wall)',
                5: 'forward (toward the front wall)'})
    EDGE.update({0: 'the right wall', 1: 'the left wall', 2: 'the top layer', 4: 'the empty back wall', 5: 'the front wall'})
    AXES[1] = (2, 'row', ('front', 'back'), ('front', 'middle', 'back'), ('front', 'back'))


def ordinal(n):
    return '%d%s' % (n, {1: 'st', 2: 'nd', 3: 'rd'}.get(n if n < 20 else n % 10, 'th'))


def plural(n, word):
    return '%d %s%s' % (n, word, '' if n == 1 else 's')


class Geo:
    """Words for positions in the cube."""

    def __init__(self, lv):
        self.lv = lv
        cs = [p for p in lv.coord]
        self.cmin, self.cmax = min(p[0] for p in cs), max(p[0] for p in cs)
        self.lmin, self.lmax = min(-p[1] for p in cs), max(-p[1] for p in cs)
        self.rmin, self.rmax = min(p[2] for p in cs), max(p[2] for p in cs)
        self.flat = self.rmin == self.rmax      # a 2D grid: 'layers' are just rows, named by number

    def xyz(self, k):
        c, y, r = self.lv.coord[k]
        return c, -y, r                                    # column, layer (1 = top), row

    # single values -------------------------------------------------------------
    def layer(self, l):
        if self.flat:
            return 'row %d' % l
        top, bot = l - self.lmin + 1, self.lmax - l + 1
        if top == 1:
            return 'the top layer'
        if bot == 1:
            return 'the bottom layer'
        return 'the %s layer from the %s' % ((ordinal(top), 'top') if top <= bot else (ordinal(bot), 'bottom'))

    def col(self, c):
        if self.flat:
            return 'column %d' % c
        lft, rgt = c - self.cmin + 1, self.cmax - c + 1
        if lft == 1:
            return 'the left edge'
        if rgt == 1:
            return 'the right edge'
        return 'the %s column from the %s' % ((ordinal(lft), 'left') if lft <= rgt else (ordinal(rgt), 'right'))

    def row(self, r):
        wall, front = r - self.rmin + 1, self.rmax - r + 1
        if wall == 1:
            return 'the front row (against the front wall)' if ABOVE else 'the row against the wall'
        if front == 1:
            return 'the back row (against the empty wall)' if ABOVE else 'the front row'
        if ABOVE:
            return 'the %s row from the %s' % ((ordinal(wall), 'front') if wall <= front else (ordinal(front), 'back'))
        return 'the %s row from the %s' % ((ordinal(wall), 'wall') if wall <= front else (ordinal(front), 'front'))

    def cell(self, k):
        c, l, r = self.xyz(k)
        if self.flat:
            return '%s, %s' % (self.layer(l), self.col(c))
        return '%s, %s, %s' % (self.layer(l), self.row(r), self.col(c))

    # ranges --------------------------------------------------------------------
    def _span(self, vals, lo, hi, one, many_lo, many_hi, mid):
        a, b = min(vals), max(vals)
        if a == b:
            return one(a)
        n = b - a + 1
        if a == lo:
            return many_lo % n
        if b == hi:
            return many_hi % n
        return mid % (a - lo + 1, b - lo + 1)

    def area(self, cells):
        xs = [self.xyz(k) for k in cells]
        if self.flat:
            rs, cs = sorted({p[1] for p in xs}), sorted({p[0] for p in xs})
            return '%s, %s' % ('row %d' % rs[0] if len(rs) == 1 else 'rows %d-%d' % (rs[0], rs[-1]),
                               'column %d' % cs[0] if len(cs) == 1 else 'columns %d-%d' % (cs[0], cs[-1]))
        return ', '.join([
            self._span([p[1] for p in xs], self.lmin, self.lmax, lambda v: self.layer(v), 'the top %d layers',
                       'the bottom %d layers', 'layers %d-%d from the top'),
            self._span([p[2] for p in xs], self.rmin, self.rmax, lambda v: self.row(v), 'the %d rows nearest the wall',
                       'the front %d rows', 'rows %d-%d from the wall'),
            self._span([p[0] for p in xs], self.cmin, self.cmax, lambda v: self.col(v), 'the left %d columns',
                       'the right %d columns', 'columns %d-%d from the left')])

    def offset(self, frm, to):
        """'1 right and 1 toward the wall' from cell frm to cell to (None if far)."""
        (c0, l0, r0), (c1, l1, r1) = self.xyz(frm), self.xyz(to)
        dc, dl, dr = c1 - c0, l1 - l0, r1 - r0
        if abs(dc) + abs(dl) + abs(dr) > 3:
            return None
        parts = []
        if dl:
            parts.append('%d %s' % (abs(dl), 'down' if dl > 0 else 'up'))
        if dc:
            parts.append('%d %s' % (abs(dc), 'right' if dc > 0 else 'left'))
        if dr:
            parts.append('%d %s' % (abs(dr), ('back' if dr > 0 else 'forward') if ABOVE else
                                     ('toward the front' if dr > 0 else 'toward the wall')))
        return ' and '.join(parts)


# axis words inside a clump: (axis index in xyz, noun, words for 2 / 3 values, end words)
AXES = [(1, 'layer', ('upper', 'lower'), ('upper', 'middle', 'lower'), ('top', 'bottom')),
        (2, 'row', ('wall-side', 'front'), ('wall-side', 'middle', 'front'), ('wall-side', 'front')),
        (0, 'column', ('left', 'right'), ('left', 'middle', 'right'), ('leftmost', 'rightmost'))]


def _axis_word(vals, v, ax):
    _, _, two, three, ends = ax
    vals = sorted(vals)
    i = vals.index(v)
    if len(vals) == 2:
        return two[i]
    if len(vals) == 3:
        return three[i]
    if i == 0:
        return ends[0]
    if i == len(vals) - 1:
        return ends[1]
    return '%s-from-%s' % (ordinal(i + 1), ends[0].replace('most', ''))


def clumps(lv, s, v):
    """6-connected groups of cells holding exactly value v (one colour's glass)."""
    seen, out = set(), []
    for k in range(lv.n):
        if s[k] != v or k in seen:
            continue
        comp, stack = [], [k]
        seen.add(k)
        while stack:
            a = stack.pop()
            comp.append(a)
            for b in lv.nb[a]:
                if b >= 0 and b not in seen and s[b] == v:
                    seen.add(b)
                    stack.append(b)
        out.append(comp)
    return out


def pick_in_clump(geo, clump, chosen):
    """Words for the chosen cells inside one clump, e.g. 'the 2 in the left column and the upper one'."""
    xyz = {k: geo.xyz(k) for k in clump}
    vals = {ax[0]: sorted({p[ax[0]] for p in xyz.values()}) for ax in AXES}
    left, parts = set(chosen), []
    # whole slices first (all clump cells on one layer / row / column), biggest first
    while True:
        best = None
        for ax in AXES:
            i = ax[0]
            if len(vals[i]) < 2:
                continue
            for v in vals[i]:
                sl = {k for k in clump if xyz[k][i] == v}
                if len(sl) >= 2 and sl <= left and (best is None or len(sl) > len(best[0])):
                    best = (sl, ax, v)
        if best is None:
            break
        sl, ax, v = best
        noun = ax[1]
        parts.append('the %d %s the %s %s' % (len(sl), 'on' if noun == 'layer' and not geo.flat else 'in', _axis_word(vals[ax[0]], v, ax), 'row' if geo.flat and noun == 'layer' else noun))
        left -= sl
    # single cells: fewest axis words that pick them out
    for k in sorted(left):
        words = None
        for mask in (1, 2, 4, 3, 5, 6, 7):
            axs = [AXES[j] for j in range(3) if mask >> j & 1 and len(vals[AXES[j][0]]) > 1]
            if not axs:
                continue
            same = [q for q in clump if all(xyz[q][ax[0]] == xyz[k][ax[0]] for ax in axs)]
            if len(same) == 1:
                words = axs
                break
        if words is None:
            parts.append('the one on %s' % geo.cell(k))
            continue
        adj = [_axis_word(vals[ax[0]], xyz[k][ax[0]], ax) for ax in words if ax[1] != 'column']
        colw = [_axis_word(vals[ax[0]], xyz[k][ax[0]], ax) for ax in words if ax[1] == 'column']
        if colw and not adj:
            parts.append('the %s one' % colw[0])
        else:
            parts.append('the %s one%s' % (' '.join(adj), ' in the %s column' % colw[0] if colw else ''))
    return parts


def join(parts):
    return parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]


def chain_words(geo, path, d):
    """'the 3-long purple chain lying left-right on ...' (colour added by the caller)."""
    k = path[0]
    c, l, r = geo.xyz(k)
    ax = d // 2
    if geo.flat:
        how = ('lying left-right in %s' % geo.layer(l)) if ax == 0 else ('running up-down in %s' % geo.col(c))
    elif ax == 0:
        how = 'lying left-right on %s, %s' % (geo.layer(l), geo.row(r))
    elif ax == 1:
        how = 'standing upright in %s, %s' % (geo.row(r), geo.col(c))
    else:
        how = 'running %s on %s, %s' % ('front-to-back' if ABOVE else 'toward the wall', geo.layer(l), geo.col(c))
    return '%d-long' % len(path), how


class Writer:
    def __init__(self, lv):
        self.lv, self.geo = lv, Geo(lv)
        self.last_end = None            # where the last moved chain's front end stopped
        self.history = {}               # frozenset(chain cells) -> step it was last moved in
        self.short = {}                 # cell just bamboo'd -> short words to click it by

    # bamboo -------------------------------------------------------------------
    def bamboo_text(self, s, cells):
        lv, geo = self.lv, self.geo
        parts, done = [], set()
        self.short = {}
        for k in cells:
            if k in done:
                continue
            col = NAME[cw.COLORS[cw.color_of(s[k])]]
            clump = next(c for c in clumps(lv, s, s[k]) if k in c)
            mine = [q for q in cells if q in clump]
            done |= set(mine)
            if len(clump) == 1:
                rel = geo.offset(self.last_end, k) if self.last_end is not None else None
                self.short[k] = 'it' if len(cells) == 1 else 'the lone %s block' % col
                if rel:
                    parts.append('the lone %s glass %s from where that chain\'s end stopped' % (col, rel))
                else:
                    parts.append('the lone %s glass on %s' % (col, geo.cell(k)))
                continue
            for q in mine:
                one = pick_in_clump(geo, clump, [q])[0]
                self.short[q] = one if len(cells) == len(mine) else '%s of the %s clump' % (one, col)
            what = 'the clump of %d %s glass on %s' % (len(clump), col, geo.area(clump))
            if len(mine) == len(clump):
                parts.append('all of %s' % what)
            else:
                parts.append('%s of %s: %s' % (len(mine), what, join(pick_in_clump(geo, clump, mine))))
        return 'Bamboo %s.' % '; and '.join(parts)

    # clicks -------------------------------------------------------------------
    def click_text(self, s, x, d, k, movers, moved_dirs, fresh, step):
        """s = state before the first click; d = move direction; k = clicks in the run."""
        lv, geo = self.lv, self.geo
        col = NAME[cw.COLORS[cw.color_of(s[x])]]
        paths = [p for p, dd in cw.chains_at(lv, s, x) if dd in moved_dirs]
        if movers > 1:
            num = {2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six'}[movers]
            allm = 'both' if movers == 2 else 'all %s' % num
            ways = join(['one %s' % WAY[dd] for dd in moved_dirs])
            if x == self.last_end:
                return 'Click that same end again - it is now a corner where %s %s chains meet, so %s ' \
                       'move at once: %s.' % (num, col, allm, ways)
            if x in fresh:
                where = 'it' if self.short.get(x) == 'it' else self.short.get(x, 'the block you just bamboo\'d')
            else:
                where = 'the %s block on %s' % (col, geo.cell(x))
            return 'Click %s - it is a corner where %s %s chains meet, so %s move at once: %s.' % (
                where, num, col, allm, ways)
        path = paths[0]
        key = frozenset(path)
        if x in fresh:
            lead = 'then click ' + self.short.get(x, 'it')
        elif key & set(fresh):
            lead = 'then click the %s of that new chain' % END[d]
        elif key in self.history:
            n = self.history[key]
            lead = 'click the %s of the same %s chain' % (END[d], col) if n == step - 1 else \
                'click the %s of the %s chain you moved in step %d' % (END[d], col, n)
        else:
            ln, how = chain_words(geo, path, d)
            lead = 'click the %s of the %s %s chain %s' % (END[d], ln, col, how)
        times = '' if k == 1 else ' (%d clicks)' % k
        unit = 'row' if self.geo.flat and d in (2, 3) else UNIT[d]
        moved = '%d %s' % (k, unit + ('s' if k > 1 else ''))
        text = '%s%s: it slides %s %s' % (lead, times, moved, WAY[d])
        end = lv.nb[x][d]
        for _ in range(k - 1):
            end = lv.nb[end][d]
        nxt = lv.nb[end][d]
        if nxt < 0:
            c, l, r = geo.xyz(end)
            at_edge = {0: c == geo.cmax, 1: c == geo.cmin, 2: l == geo.lmin, 3: l == geo.lmax,
                       4: r == geo.rmax, 5: r == geo.rmin}[d]
            text += ', all the way to %s' % EDGE[d] if at_edge or d == 5 else ', up against the wall'
        return text + '.'


def describe_plain(lv, s, acts, step0, w):
    out, i, step = [], 0, step0
    while i < len(acts):
        lines, refs, fresh = [], [], []
        if acts[i][0] == 'b':
            cells = []
            while i < len(acts) and acts[i][0] == 'b':
                cells.append(acts[i][1])
                i += 1
            lines.append(w.bamboo_text(s, cells))
            refs.append('bamboo ' + ' '.join(lv.names[c] for c in cells))
            for c in cells:
                s = cw.bamboo(s, c)
            fresh = cells
            # a click that uses the new block belongs to the same step
            if i < len(acts) and acts[i][0] == 'c':
                x = acts[i][1]
                if x not in fresh and not any(set(p) & set(fresh) for p, _ in cw.chains_at(lv, s, x)):
                    out.append(fmt(step, lines, refs))
                    step += 1
                    continue
            else:
                out.append(fmt(step, lines, refs))
                step += 1
                continue
        a, x = acts[i]
        n = cw.click(lv, s, x)
        if n is None:
            raise SystemExit('step %d: click %s does nothing - plan does not replay' % (step, lv.names[x]))
        moved_dirs = [dd for dd in range(6) if lv.nb[x][dd] >= 0 and not s[lv.nb[x][dd]] and n[lv.nb[x][dd]]]
        d = moved_dirs[0] if moved_dirs else None
        s0, k, last = s, 1, x
        s = n
        i += 1
        while len(moved_dirs) == 1 and i < len(acts) and acts[i][0] == 'c' and acts[i][1] == lv.nb[last][d]:
            n2 = cw.click(lv, s, acts[i][1])
            if n2 is None:
                break
            md = [dd for dd in range(6) if lv.nb[acts[i][1]][dd] >= 0 and not s[lv.nb[acts[i][1]][dd]]
                  and n2[lv.nb[acts[i][1]][dd]]]
            if md != [d]:
                break
            s = n2
            last = acts[i][1]
            k += 1
            i += 1
        text = w.click_text(s0, x, d, k, len(moved_dirs), moved_dirs, fresh, step)
        lines.append(text[0].upper() + text[1:])
        refs.append('click %s%s' % (lv.names[x], '' if k == 1 else ' x%d (to %s)' % (k, lv.names[last])))
        # remember where chains ended up
        for dd in moved_dirs:
            e = lv.nb[last][dd]
            for p, _ in cw.chains_at(lv, s, e):
                w.history[frozenset(p)] = step
        w.last_end = lv.nb[last][d] if len(moved_dirs) == 1 else None   # a corner has two ends
        out.append(fmt(step, lines, refs))
        step += 1
    return out, s, step


def fmt(step, lines, refs):
    head = '%3d. %s' % (step, ' '.join(lines))
    return head + '\n       [%s]' % '; '.join(refs)


# ----------------------------------------------------------------------------- old style
def read_sections(lv, path):
    sections, cur = [], None
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if line.startswith('# =='):
            cur = (line[4:].strip(), [])
            sections.append(cur)
        elif line and not line.startswith('#'):
            a, x = line.split()[:2]
            if cur is None:
                cur = ('plan', [])
                sections.append(cur)
            cur[1].append((a, lv.cell(x)))
    return sections


def click_dir(lv, s, n, x):
    """Direction the clicked end moved (the cell beyond x that the click filled)."""
    for d in range(6):
        y = lv.nb[x][d]
        if y >= 0 and not s[y] and n[y]:
            return d
    return None


def describe(lv, s, acts, step0):
    out, i, step = [], 0, step0
    while i < len(acts):
        a, x = acts[i]
        if a == 'b':
            cells = []
            while i < len(acts) and acts[i][0] == 'b':
                cells.append(acts[i][1])
                s = cw.bamboo(s, acts[i][1])
                i += 1
            cols = sorted({NAME[cw.COLORS[cw.color_of(s[c])]] for c in cells})
            out.append('%3d. Bamboo %s (%s).' % (step, ' and '.join(lv.names[c] for c in cells), '/'.join(cols)))
            step += 1
            continue
        col = NAME[cw.COLORS[cw.color_of(s[x])]]
        n = cw.click(lv, s, x)
        if n is None:
            raise SystemExit('step %d: click %s does nothing - plan does not replay' % (step, lv.names[x]))
        moved_dirs = [dd for dd in range(6) if lv.nb[x][dd] >= 0 and not s[lv.nb[x][dd]] and n[lv.nb[x][dd]]]
        movers = len(moved_dirs)
        d = click_dir(lv, s, n, x)
        s = n
        k, last = 1, x
        i += 1
        while d is not None and i < len(acts) and acts[i][0] == 'c' and acts[i][1] == lv.nb[last][d]:
            n2 = cw.click(lv, s, acts[i][1])
            if n2 is None or click_dir(lv, s, n2, acts[i][1]) != d:
                break
            s = n2
            last = acts[i][1]
            k += 1
            i += 1
        how = DIRS[d][0] if k == 1 else DIRS[d][1] % k if d is not None else 'one step'
        if movers > 1 and k == 1:
            out.append('%3d. Click %s - a corner: both %s chains move at once (%s).' % (
                step, lv.names[x], col, ' and '.join(WAY[dd].split(' (')[0] for dd in moved_dirs)))
        elif k == 1:
            out.append('%3d. Click %s: the %s chain moves %s.' % (step, lv.names[x], col, how))
        else:
            out.append('%3d. Click %s and keep clicking its front end (%d clicks, last at %s): the %s chain moves %s.' % (
                step, lv.names[x], k, lv.names[last], col, how))
        step += 1
    return out, s, step


def part_title(lv, title):
    """'clear p CL1R3C4 CL1R5C4 (12 bamboo)' -> 'Move 2 purple blocks off the red's path (12 bamboo)'."""
    t = title.split()
    if len(t) >= 3 and t[0] == 'clear' and t[1] in NAME:
        cells = [x for x in t[2:] if x.upper().startswith('C') and 'L' in x.upper()]
        cost = title[title.find('('):] if '(' in title else ''
        n = len(cells)
        return 'Move %s %s off the red\'s path %s  (%s)' % (
            'the' if n == 1 else n, NAME[t[1]] + (' block' if n == 1 else ' blocks'), cost, ' '.join(cells))
    if title.startswith('the red route'):
        return 'Walk the red along its path ' + title[len('the red route'):].strip()
    return title


FLAT_HEADER = """How to read this: rows are counted from the top (row 1) and columns from the left
(column 1), the same as the layout you typed in.  "(6 clicks)" means click the end, then click it
again where it moved to, 6 clicks in all.  A chain slides toward the end you click.  The [...]
line under each step gives the exact cells (R<row>C<column>) if you need to check one.
"""

ABOVE_HEADER = """How to read this: you look down from above.  Layers go from the top layer (just under
the ceiling, nearest you) down to the bottom layer.  The front wall is ahead of you and the empty
wall is behind you; rows are counted from the front or the back, columns from the left or the
right.  "Up" is toward you, "forward" is toward the front wall, "back" is toward the empty wall.
"(6 clicks)" means click the end, then click it again where it moved to, 6 clicks in all.
A chain slides toward the end you click.  The [...] line under each step gives the exact cells
(CL<layer>R<row>C<column>; layer 1 = top, row 1 = the front wall) if you need to check one.
"""

HEADER = """How to read this: stand facing the wall.  Columns go left -> right, layers go from the
top layer down to the bottom layer, and rows go from the row against the wall toward you
(the front).  "Wall-side end" / "front end" are a chain's ends toward / away from the wall.
"(6 clicks)" means click the end, then click it again where it moved to, 6 clicks in all.
A chain slides toward the end you click.  The [...] line under each step gives the exact
cells (CL<layer>R<row>C<column>; layer 1 = top, row 1 = the wall) if you need to check one.
"""


def main(argv=None):
    argv = argv or sys.argv[1:]
    coords = '--coords' in argv
    above = '--above' in argv or 'view: above' in open(argv[0], encoding='utf-8').read()
    argv = [a for a in argv if a not in ('--coords', '--above')]
    if above:
        set_above()
    lv = cw.Level(argv[0])
    sections = read_sections(lv, argv[1])
    s = lv.init
    total = sum(1 for _, acts in sections for a, _ in acts if a == 'b')
    if coords:
        lines = ['%s - walkthrough (%d bamboo)' % (argv[0], total),
                 'Cells: CL<layer>R<row>C<column>; layer 1 is the top, row 1 is the wall row, columns from the left.',
                 'Every block starts as glass; "bamboo" turns it to concrete.', '']
    else:
        w = Writer(lv)
        lines = ['%s - walkthrough (%d bamboo)' % (argv[0], total), '', FLAT_HEADER if w.geo.flat else ABOVE_HEADER if ABOVE else HEADER]
    w = Writer(lv)
    step, used = 1, 0
    for k, (title, acts) in enumerate(sections, 1):
        b = sum(1 for a, _ in acts if a == 'b')
        used += b
        if coords:
            lines.append('PART %d: %s  [bamboo used so far: %d]' % (k, title, used))
            text, s, step = describe(lv, s, acts, step)
        else:
            lines.append('PART %d: %s' % (k, part_title(lv, title)) + ('   [bamboo used after this part: %d]' % used if lv.bamboo else ''))
            w.last_end = None
            text, s, step = describe_plain(lv, s, acts, step, w)
        lines += text
        lines.append('')
    lines.append('Result: %s, %d bamboo of %s.' % ('WON' if cw.won(lv, s) else 'NOT won', used, lv.bamboo))
    out = '\n'.join(lines) + '\n'
    if len(argv) > 2:
        open(argv[2], 'w', encoding='utf-8').write(out)
        print('written', argv[2])
    else:
        print(out)


if __name__ == '__main__':
    main()
