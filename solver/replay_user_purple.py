import pickle, cw
lv = cw.Level('levels/level4.txt'); C = lv.cell
t1 = pickle.load(open('trip1.pkl', 'rb'))
steps = [('trip 1 (tool-found, matches your description)', t1[1]),
         ('bamboo the purple between red and blue', [('b', C('CL1R3C4'))]),
         ('bamboo the right 2 of the layer-8 purples', [('b', C('CL8R5C2')), ('b', C('CL8R5C3'))]),
         ('slide them right under the leftover concrete', [('c', C(n)) for n in ['CL8R5C3', 'CL8R5C4', 'CL8R5C5', 'CL8R5C6']]),
         ('push the column up all the way', [('c', C(n)) for n in ['CL7R5C7', 'CL6R5C7', 'CL5R5C7', 'CL4R5C7', 'CL3R5C7', 'CL2R5C7']]),
         ('bamboo the purple next to it (layer 2)', [('b', C('CL2R5C6'))]),
         ('move it left 2', [('c', C('CL2R5C6')), ('c', C('CL2R5C5'))]),
         ('bamboo the purple above it (layer 1)', [('b', C('CL1R5C4'))]),
         ('click the corner (moves down and left)', [('c', C('CL2R5C4'))]),
         ('slide the stuck purple 2 toward you', [('c', C('CL1R3C4')), ('c', C('CL1R4C4'))])]
s, used = lv.init, 0
for label, acts in steps:
    S, u, err = cw.replay(lv, s, acts)
    used += u
    if err:
        print('FAILED at "%s": %s' % (label, err)); print(lv.show(s)); break
    s = S[-1]
    print('ok  %-48s bamboo %d' % (label, used))
else:
    X = C('CL1R3C4')
    print('purple between red and blue now: %s  (bamboo used %d)' % ('GONE' if not s[X] else 'still there', used))
    pickle.dump((s, used, [a for _, acts in steps for a in acts]), open('purple_freed.pkl', 'wb'))
