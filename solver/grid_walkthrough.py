"""Picture walkthrough for flat levels: one text grid per step, with the block to click marked.

Usage: py grid_walkthrough.py LEVEL WALKTHROUGH PLAN OUT
  WALKTHROUGH is the text from cube_walkthrough.py (its step sentences and [click ...] lines are
  reused); PLAN is the plan it was made from.  Each grid shows the board BEFORE the step:
  @ = the block to click, R = red, . = empty, L = lamp, # = wall, S = sea lantern.
"""
import re, sys
import cw

lv = cw.Level(sys.argv[1])
text = open(sys.argv[2]).read()
plan = [lv.cell(l.split()[1]) for l in open(sys.argv[3]) if l.startswith('c ')]
out = sys.argv[4]

pos = {}                                   # (row, col) -> cell index
for k in range(lv.n):
    c = lv.coord[k]
    pos[(-c[1], c[0])] = k
lamps = {(-p[1], p[0]) for p in lv.lamps}
rows = [r for r, _ in pos] + [r for r, _ in lamps]
cols = [c for _, c in pos] + [c for _, c in lamps]
R = range(min(rows), max(rows) + 1)
C = range(min(cols), max(cols) + 1)
LETTER = {i: n[0].upper() for i, n in enumerate(cw.COLORS)}


def picture(st, mark=None):
    lines = ['      ' + ''.join('%-2d' % c if c % 2 else '  ' for c in C).rstrip()]
    for r in R:
        cells = []
        for c in C:
            if (r, c) in lamps:
                cells.append('L ')
            elif (r, c) not in pos:
                cells.append('  ')
            else:
                k = pos[(r, c)]
                v = st[k]
                if k == mark:
                    cells.append('@ ')
                elif v == 0:
                    cells.append('. ')
                else:
                    ch = LETTER[v // 2 - 1]
                    cells.append(ch if v & 1 else ch.lower())
                    cells[-1] += ' '
        lines.append('  %3d ' % r + ''.join(cells).rstrip())
    return '\n'.join(lines)


steps = re.findall(r'^\s*(\d+)\. (.*?)\n\s*\[click ([A-Za-z0-9*]+)(?: x(\d+))?[^\]]*\]', text, re.M | re.S)
st = lv.init
i = 0
res = ['%s - picture walkthrough (%d clicks)' % (sys.argv[1], len(plan)), '',
       'Each picture is the board BEFORE the step.  @ = the block to click.  R = red, . = empty,',
       'L = lamp.  Row numbers are down the left side; odd column numbers are along the top.',
       'If a step says "N clicks", keep clicking the same chain end as it moves.', '']
for num, words, cell, n in steps:
    n = int(n or 1)
    assert plan[i] == lv.cell(cell), (num, cell, lv.names[plan[i]])
    res.append('STEP %s  (%s)' % (num, ('%d clicks' % n) if n > 1 else '1 click'))
    res.append('  ' + ' '.join(words.split()))
    res.append(picture(st, plan[i]))
    res.append('')
    for x in plan[i:i + n]:
        st = cw.click(lv, st, x)
        assert st is not None, num
    i += n
assert i == len(plan), (i, len(plan))
res.append('FINAL BOARD - %s' % ('WON: every lamp is touching red.  Press check answer.' if cw.won(lv, st) else 'not won'))
res.append(picture(st))
open(out, 'w').write('\n'.join(res) + '\n')
print('written', out, len(steps), 'steps')
