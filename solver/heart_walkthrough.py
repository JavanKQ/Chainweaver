"""Picture walkthrough for The Heart (level 9), seen from above, layer by layer.

Usage: .venv/Scripts/python heart_walkthrough.py LEVEL PLAN OUT
  PLAN: '== Title' lines start a part; 'b CELL' = bamboo, 'c CELL' = click.

Positions are given the way the level was typed: layer 1 is the top layer, rows are counted from
the front of that layer (row 1 = its front row), and blocks are counted from the left end of that
row.  Each step shows only the layers the step touches, as they look BEFORE the step:
  @  the block to click (or to use bamboo on)
  +  a block ends up here         -  this block leaves
Every step is replayed on the real rules while the file is written.
"""
import sys
import textwrap

import cw

LEVEL, PLAN, OUT = sys.argv[1:4]
lv = cw.Level(LEVEL)
RC = cw.enc(cw.RED, True)
BAMBOO = next((int(l.split()[1]) for l in open(LEVEL) if l.startswith('bamboo ')), 0)
LET = {cw.CIDX['r']: 'r', cw.CIDX['y']: 'y', cw.CIDX['bl']: 'b'}
CNAME = {cw.CIDX['r']: 'red', cw.CIDX['y']: 'yellow', cw.CIDX['bl']: 'blue'}
DIRW = {0: 'right', 1: 'left', 2: 'up (toward you)', 3: 'down (one layer deeper)',
        4: 'back (away from the front)', 5: 'forward (toward the front)'}
ENDW = {0: 'right', 1: 'left', 2: 'top', 3: 'bottom', 4: 'back', 5: 'front'}
LAMPW = {'HL8R2C9': 'FRONT', 'HL8R10C1': 'LEFT', 'HL8R10C17': 'RIGHT', 'HL8R18C9': 'BACK',
         'HL16R10C9': 'FLOOR'}

# ---------------------------------------------------------------- geometry in the player's terms
LAY = {}                                   # layer -> {typed row -> (first col, last col)}
CELL = {}                                  # (layer, typed row, col) -> cell index
for k in range(lv.n):
    c, ml, fr = lv.coord[k]
    L, r = -ml, fr - 1
    CELL[(L, r, c)] = k
    lo, hi = LAY.setdefault(L, {}).get(r, (c, c))
    LAY[L][r] = (min(lo, c), max(hi, c))
LAMPS = {(-p[1], p[2] - 1, p[0]) for p in lv.lamps}
CMIN = min(c for L in LAY for r in LAY[L] for c in LAY[L][r]) - 1     # leaves room for side lamps


def where(k):
    """(layer, row counted in that layer, block counted from the left of that row)."""
    c, ml, fr = lv.coord[k]
    L, r = -ml, fr - 1
    rows = LAY[L]
    return L, r - min(rows) + 1, c - rows[r][0] + 1


def ordinal(n):
    return '%d%s' % (n, {1: 'st', 2: 'nd', 3: 'rd'}.get(n if n < 20 else n % 10, 'th'))


def place(k):
    L, r, b = where(k)
    return 'layer %d, row %d, %s block from the left' % (L, r, ordinal(b))


def sym(v):
    if v == 0:
        return '.'
    if v == cw.WATER:
        return '~'
    if cw.is_powder(v):
        return '*' + LET[(v - cw.POWDER) // 2]
    ch = LET[v // 2 - 1]
    return ch.upper() if v & 1 else ch


def colour(v):
    if cw.is_powder(v):
        return CNAME[(v - cw.POWDER) // 2]
    return CNAME[v // 2 - 1]


def hot_rows(st, after, mark, layers):
    """Typed rows (shared by all the given layers) that hold a mark."""
    out = set()
    for L in layers:
        for r, (lo, hi) in LAY[L].items():
            for c in range(lo, hi + 1):
                k = CELL[(L, r, c)]
                if k == mark or after[k] != st[k]:
                    out.add(r)
    return out


def picture(st, L, after=None, mark=None, crop=False, window=None):
    """Lines for one layer.  With `after`, cells that change get + / - marks.  crop: only the rows
    near the marks (2 rows of context each side)."""
    rows = LAY[L]
    r0 = min(rows)
    lamp_rows = {r for (l, r, c) in LAMPS if l == L}
    lo_r, hi_r = min(list(rows) + list(lamp_rows)), max(list(rows) + list(lamp_rows))
    head = '  Layer %d' % L
    if crop:
        hot = window or [r for r in rows for c in range(rows[r][0], rows[r][1] + 1)
                         if CELL[(L, r, c)] == mark or (after is not None and after[CELL[(L, r, c)]] != st[CELL[(L, r, c)]])]
        if hot:
            a_, b_ = max(lo_r, min(hot) - 2), min(hi_r, max(hot) + 2)
            if (a_, b_) != (lo_r, hi_r):
                head += '  (rows %d-%d of %d)' % (max(a_, r0) - r0 + 1, min(b_, max(rows)) - r0 + 1, len(rows))
            lo_r, hi_r = a_, b_
    lines = [head]
    for r in range(lo_r, hi_r + 1):
        toks = {}
        for (l, rr, c) in LAMPS:
            if l == L and rr == r:
                toks[c] = ' L'
        if r in rows:
            lo, hi = rows[r]
            for c in range(lo, hi + 1):
                k = CELL[(L, r, c)]
                v = st[k]
                s = sym(v)
                if k == mark:
                    t = '@' + s[-1] if len(s) == 1 else '@' + s[1]
                elif after is not None and after[k] != v:
                    if after[k]:
                        t = '+*' if cw.is_powder(after[k]) else '+' + sym(after[k])
                    else:
                        t = '-*' if cw.is_powder(v) else '-' + s
                else:
                    t = s.rjust(2)
                toks[c] = t
        if not toks:
            continue
        c0, c1 = min(toks), max(toks)
        body = ' ' * ((c0 - CMIN) * 3) + ' '.join(toks.get(c, '  ') for c in range(c0, c1 + 1))
        label = ('row %2d' % (r - r0 + 1)) if r in rows else '      '
        lines.append('    %s  %s' % (label, body.rstrip()))
    return lines


def chains(st, x):
    """Directions the chains ending at x would move if x were clicked."""
    v = st[x]
    glass, out = v & 0xFE, []
    for d in range(6):
        p = lv.nb[x][d]
        n = 0
        while p >= 0 and st[p] == glass:
            p = lv.nb[p][d]; n += 1
        dest = lv.nb[x][d ^ 1]
        if p >= 0 and st[p] == v and dest >= 0 and st[dest] == 0:
            out.append((d ^ 1, n + 2))
    return out


def falls(before, after):
    """Words for powder that fell during a step (stacks keep their order as they fall)."""
    cols = {}
    for k in range(lv.n):
        c, ml, fr = lv.coord[k]
        cols.setdefault((c, fr), []).append((-ml, k))
    out = []
    for key, cells in cols.items():
        cells.sort()
        gone = [k for _, k in cells if cw.is_powder(before[k]) and after[k] != before[k]]
        land = [k for _, k in cells if after[k] != before[k] and after[k] != 0
                and (cw.is_powder(after[k]) or before[k] == cw.WATER)]
        for k, p in zip(gone, land):
            v = before[k]
            if cw.is_powder(after[p]):
                out.append('The %s powder on layer %d falls and stops on layer %d (still powder: it is resting on the block under it).'
                           % (colour(v), where(k)[0], where(p)[0]))
            else:
                out.append('The %s powder on layer %d falls into the water on layer %d and turns into %s concrete.'
                           % (colour(v), where(k)[0], where(p)[0], colour(v)))
    return out


def changed_layers(a, b):
    return sorted({where(k)[0] for k in range(lv.n) if a[k] != b[k]})


# ---------------------------------------------------------------- read the plan, group steps
parts = []
for a, x in cw.parse_plan(lv, open(PLAN).read()):
    if a == '=':
        parts.append((x, []))
    else:
        if not parts:
            parts.append(('Plan', []))
        parts[-1][1].append((a, x))


def simple(st, x):
    """If clicking x moves exactly one chain and drops no powder: (new state, move direction)."""
    if st[x] == 0 or not st[x] & 1 or cw.is_powder(st[x]):
        return None
    ch = chains(st, x)
    if len(ch) != 1:
        return None
    n = cw.click(lv, st, x)
    if n is None or any(cw.is_powder(st[k]) or cw.is_powder(n[k]) for k in range(lv.n) if st[k] != n[k]):
        return None
    return n, ch[0][0]


res = []
w = res.append
total_b = sum(a == 'b' for _, acts in parts for a, _ in acts)
total_c = sum(a == 'c' for _, acts in parts for a, _ in acts)
w('%s - picture walkthrough, seen from above' % PLAN)
w('%d clicks and %d bamboo (of %d).' % (total_c, total_b, BAMBOO))
w('')
w('How to read it')
w('  You look down from above.  Layer 1 is the top layer (nearest you); higher numbers are deeper.')
w('  In every layer, row 1 is its front row, and blocks are counted from the left end of the row,')
w('  exactly as you typed the map.  The lamps sit in layer 8 (front, back, left, right) and under')
w('  the centre of layer 16 (the floor lamp).')
w('  R r = red concrete / red glass, Y y = yellow, B b = blue, *r *y *b = powder, ~ = water,')
w('  . = empty, L = lamp.')
w('  Each picture is the layer BEFORE the step:  @ = the block to click (or to use bamboo on),')
w('  + = a block ends up here,  - = this block leaves.  A step that crosses layers shows each')
w('  layer it touches.  "N clicks" means: click the marked end, then keep clicking that same end')
w('  of the chain as it moves, N clicks in all.')
w('  A chain moves toward the end you click.  Where two chains end on the same block, one click')
w('  moves both.  Powder falls by itself as soon as the block under it moves away.')
w('')
toc_at = len(res)
toc = []
w('=' * 78)
w('START - every layer')
w('=' * 78)
st = lv.init
for L in sorted(LAY):
    res.extend(picture(st, L))
    w('')

n = 0
for pi, (title, acts) in enumerate(parts, 1):
    w('=' * 78)
    w('PART %d: %s' % (pi, title))
    w('=' * 78)
    part_start = st
    first = n + 1
    i = 0
    while i < len(acts):
        n += 1
        before = st
        a0, x0 = acts[i]
        step = [acts[i]]
        i += 1
        mid = None                                   # state just before the first click
        if a0 == 'b':
            st = cw.bamboo(st, x0)
            if i < len(acts) and acts[i] == ('c', x0):
                step.append(acts[i]); i += 1
                mid = st
                st = cw.click(lv, st, x0)
        else:
            mid = st
            st = cw.click(lv, st, x0)
        assert st is not None, (n, lv.names[x0])
        if mid is not None:                          # walk on while the same end keeps moving alone
            r = simple(mid, x0)
            if r:
                d, last = r[1], x0
                while i < len(acts) and acts[i][0] == 'c' and acts[i][1] == lv.nb[last][d]:
                    r2 = simple(st, acts[i][1])
                    if not r2 or r2[1] != d:
                        break
                    st, last = r2[0], acts[i][1]
                    step.append(acts[i]); i += 1
        nclicks = sum(a == 'c' for a, _ in step)
        v = before[x0]
        head = 'STEP %d  (%s' % (n, place(x0))
        if a0 == 'b':
            head += ', bamboo' + ('' if not nclicks else ' + 1 click' if nclicks == 1 else ' + %d clicks' % nclicks)
        else:
            head += ', %d click%s' % (nclicks, '' if nclicks == 1 else 's')
        w(head + ')')
        words = []
        if a0 == 'b':
            words.append('Use bamboo on the %s glass marked @ - it turns into %s concrete.'
                         % (colour(v), colour(v)) + (' Then click it.' if nclicks else ''))
        else:
            words.append('Click the %s block marked @.' % colour(v))
        if mid is not None:
            ch = chains(mid, x0)
            cv = mid[x0]
            if len(ch) == 1:
                d, ln = ch[0]
                what = 'pair' if ln == 2 else '%d-long chain' % ln
                if nclicks > 1:
                    words.append('The %s %s walks %s: keep clicking its %s end as it moves, %d clicks in all.'
                                 % (colour(cv), what, DIRW[d], ENDW[d], nclicks))
                else:
                    words.append('The %s %s moves 1 %s.' % (colour(cv), what, DIRW[d]))
            elif ch:
                words.append('%d %s chains end on this block, so one click moves them all: %s.'
                             % (len(ch), colour(cv), ', '.join('one ' + DIRW[d] for d, _ in ch)))
        words += falls(before, st)
        for nm, side in LAMPW.items():
            k = lv.cell(nm)
            if st[k] == RC and before[k] != RC:
                words.append('** The %s lamp is lit now. **' % side)
            if before[k] == RC and st[k] != RC:
                words.append('(The %s lamp goes out here - it is lit again later.)' % side)
        for line in words:
            w('  ' + line)
        layers = sorted(set(changed_layers(before, st)) | {where(x0)[0]})
        win = hot_rows(before, st, x0, layers)
        for L in layers:
            res.extend(picture(before, L, after=st, mark=x0, crop=True, window=win))
        w('')
    lit = [side for nm, side in LAMPW.items() if st[lv.cell(nm)] == RC]
    w('-' * 78)
    w('END OF PART %d.  Lamps lit: %s.  Bamboo used so far: %d of %d.'
      % (pi, ', '.join(lit) if lit else 'none',
         sum(a == 'b' for _, acts2 in parts[:pi] for a, _ in acts2), BAMBOO))
    toc.append('  Part %2d  steps %2d-%2d  %s' % (pi, first, n, title))
    w('Check - the layers this part changed should now look like this:')
    for L in changed_layers(part_start, st):
        res.extend(picture(st, L))
    w('')

w('=' * 78)
w('FINISH - every layer')
w('=' * 78)
for L in sorted(LAY):
    res.extend(picture(st, L))
    w('')
lit = [side for nm, side in LAMPW.items() if st[lv.cell(nm)] == RC]
w('Lamps lit: %s.%s' % (', '.join(lit), '  Press check answer.' if cw.won(lv, st) else
                         '  (Not every lamp yet - do not press check answer.)'))
note = [] if cw.won(lv, st) else [
    'NOTE: this route stops with %s lit - not every lamp.' % ', '.join(lit),
    'It is a test that the rules (above all the powder) work in the game the way the solver thinks;',
    'do not press check answer at the end.',
    'Things worth watching: whole powder stacks falling together (steps where the text says powder',
    'falls), and powder turning into concrete only when it lands in water.', '']
res[toc_at:toc_at] = note + ['Parts'] + toc + ['']


def wrap(line, width=100):
    """Wraps long prose lines; picture rows keep their exact layout."""
    body = line.lstrip()
    if len(line) <= width or body.startswith(('row ', 'Layer ')):
        return [line]
    ind = line[:len(line) - len(body)]
    extra = ' ' * (22 if body.startswith('Part ') else 2)   # TOC titles line up under the title
    return textwrap.wrap(body, width, initial_indent=ind, subsequent_indent=ind + extra)


res = [piece for line in res for piece in wrap(line)]
open(OUT, 'w').write('\n'.join(res) + '\n')
print('written %s: %d steps, %d lines' % (OUT, n, len(res)))
