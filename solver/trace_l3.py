exec(open('finish_l3g.py').read().split('box = [i for')[0])
s = test
steps = [('col-6 browns toward you', 'A7C6'), ('col-6 browns toward you again', 'A8C6'),
         ('yellows toward you 1', 'A5C6'),
         ('purple pair left', 'A3C7'), ('purple pair left', 'A3C6'), ('purple pair left', 'A3C5'), ('purple pair left', 'A3C4'),
         ('purples toward you (col 3)', 'A4C3'), ('purples toward you', 'A5C3'),
         ('purples down the wall', 'B8C3'), ('purples down', 'B9C3'), ('purples down', 'B10C3'),
         ('B8 browns right', 'B8C2'), ('B8 browns right', 'B8C3')]
for what, cell in steps:
    x = C(cell)
    n = cw.click(lv, s, x)
    if n is None:
        print('FAILS at "%s" (click %s): block there = %s' % (what, cell, s[x]))
        print(lv.show(s, mark=[x])); break
    moved = [lv.names[i] for i in range(lv.n) if s[i] != n[i]]
    print('ok: %-32s click %-6s changed %s' % (what, cell, moved))
    s = n
