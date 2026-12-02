exec(open('finish_l3g.py').read().split('box = [i for')[0])
from collections import deque
box = [i for i, (x, y, z) in enumerate(lv.coord) if x <= 8]
# reference BFS with free clicks only (non-red concrete in box)
seen = {test}; q = deque([test])
while q and len(seen) < 3000:
    s = q.popleft()
    for x in box:
        v = s[x]
        if v & 1 and not cw.is_red(v):
            n = cw.click(lv, s, x)
            if n is not None and n not in seen:
                seen.add(n); q.append(n)
print('reference BFS reaches', len(seen), '(capped at 3000)')
status, res, n = E.run_search(lv, test, box, 0, mem_mb=300, max_states=5000, kind=E.GOAL_CLEAR, need=[C('B12C10')])
print('engine reaches', n, status)
