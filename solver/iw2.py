"""IW(2) novelty search (clicks only) with a fixed numpy pair table; capped states and time."""
import sys, time, collections
import numpy as np
sys.path.insert(0, '.')
import cw

def iw2(lv, cap=300_000, secs=300, start=None, goal=None):
    s0 = start or lv.init
    goal = goal or (lambda s: cw.won(lv, s))
    n = lv.n
    A = n * 32
    seen = np.zeros(A * A, dtype=np.bool_)        # pair table
    base = np.arange(n) * 32
    iu = np.triu_indices(n, 1)
    def novel(s):
        ids = base + np.frombuffer(s, dtype=np.uint8)
        pi = ids[iu[0]] * A + ids[iu[1]]
        new = ~seen[pi]
        if new.any():
            seen[pi] = True
            return True
        return False
    novel(s0)
    par = {s0: None}; q = collections.deque([s0]); t = time.time()
    while q:
        s = q.popleft()
        if goal(s):
            p = []
            while par[s]: a, x = par[s]; p.append(x); s = a
            return p[::-1], len(par)
        for x in range(n):
            if s[x] & 1:
                m = cw.click(lv, s, x)
                if m is not None and m not in par and novel(m):
                    par[m] = (s, x); q.append(m)
        if len(par) > cap or time.time() - t > secs:
            return None, len(par)
    return 'exhausted', len(par)

if __name__ == '__main__':
    lv = cw.Level(sys.argv[1])
    t = time.time()
    r, cnt = iw2(lv)
    print(sys.argv[1], 'IW(2) states', cnt, '%.0fs' % (time.time() - t),
          r if not isinstance(r, list) else '%d clicks: %s' % (len(r), ' '.join(lv.names[x] for x in r)))
