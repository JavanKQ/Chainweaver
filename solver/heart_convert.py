"""Turn levels/level9_raw.txt (The Heart, typed as the player sees it) into levels/level9.txt.

Every layer and row is centred (as typed): columns 1..17 with the centre at column 9, rows 1..17
(row 1 = front) - but the level file adds a border row in front, so file row = typed row + 1.
Outside the room is solid.  Lamps sit in the walls behind the centre of each '+':
front/back/left/right in layer 8, and under the floor + (layer 16) as a 17th layer.
"""
import re
TOK = re.compile(r'water|\*(?:[Bb][KkNnLl]|[Pp][Kk]|[LlRrPpOoYyGgWwAa])|[Bb][KkNnLl]|[Pp][Kk]|[LlRrPpOoYyGgWwAa]|\.')
layers = []
for line in open('levels/level9_raw.txt'):
    line = line.strip()
    if line.lower().startswith('layer'):
        layers.append([]); continue
    if line:
        layers[-1].append(TOK.findall(line))
out = ['// Level 9 - "The Heart".  3D, oddly shaped and symmetric; 5 redstone lamps; concrete powder.',
       '// view: above - the player looks down; layer 1 is nearest them, row 1 (file row 2) the front.',
       '// Made from level9_raw.txt by heart_convert.py - edit the raw file, not this one.',
       '// *r = red powder (falls; becomes concrete when it lands in water), WATER = water.',
       'bamboo 32', 'grid H cube']
for z, L in enumerate(layers, 1):
    out.append('layer')
    rows = ['#'] * 19                       # file rows 1..19; typed row r -> file row r + 1
    top = 9 - len(L) // 2
    for i, toks in enumerate(L):
        rows[top + i] = '%d|%s' % (9 - len(toks) // 2, ''.join(t.upper() if t == 'water' else t for t in toks))
    if z == 8:
        rows[0] = '9|LAMP'; rows[18] = '9|LAMP'
        assert rows[9].startswith('1|'); rows[9] = '0|LAMP' + rows[9][2:] + 'LAMP'
    while rows and rows[-1] == '#': rows.pop()
    out += rows
out += ['layer'] + ['#'] * 9 + ['9|LAMP']      # the floor lamp, under the centre of the floor +
open('levels/level9.txt', 'w').write('\n'.join(out) + '\n')
print('written levels/level9.txt')
