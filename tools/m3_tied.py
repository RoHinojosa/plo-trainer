"""M3 checks, exact and in the M1 games (.venv/bin/python tools/m3_tied.py, about 15 minutes):
(1) the engine finds the same group for every hand as tables.Boards.place (3,000 random deals);
(2) exact grouped solves with the shared tables: one strategy per (card, group), as in M2, against one per
group tied over every turn and river card, as the engine plays. Results: reports/m3_line.json, "exact_tied"."""
import sys, time, json
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
from plo import groups, kernel, subgame, tables
from plo.exact import Exact

fl, tu = tables.load("flop"), tables.load("turn")
(fb, ft), (tb, tt) = fl, tu
perms = tables.PERMS
combs = np.array([[__import__("math").comb(c, k) for k in range(5)] for c in range(53)], np.int64)
rng = np.random.default_rng(0)
bad = 0
for _ in range(3000):
    d = rng.permutation(52)[:9]
    hand, board = d[:4].astype(np.int64), np.sort(d[4:]).astype(np.int64)
    for n, (bo, tab) in ((3, fl), (4, tu)):
        b = np.sort(d[4:4 + n]).astype(np.int64)
        c1, i1 = kernel.place(b, hand, bo.canon, bo.perm, perms, combs)
        c2, i2 = bo.place(b, [hand])
        if c1 != c2 or i1 != i2[0]:
            bad += 1
print("place mismatches:", bad, flush=True)

bb, btn, _ = subgame.btn_vs_bb_ranges()
FL = {"dry rainbow": ("Ks 7d 2c", 1), "connected two-tone": ("Jh Th 8c", 2), "monotone": ("9s 6s 3s", 3)}
res = {}
for name, (fs, seed) in FL.items():
    sub = subgame.make(fs, [bb, btn], 7.5, (3.5, 3.5), 30.0, size=2000, seed=seed)
    H = sub.size
    g = []
    for p in (0, 1):
        hands = sub.hands[p]
        cid, idx = fb.place(sub.flop, hands)
        fg = ft[cid, idx][None].astype(np.int64)
        tg = []
        for t in range(subgame.TURNS):
            cid, idx = tb.place(np.append(sub.flop, sub.runout[t]), hands)
            tg.append(tt[cid, idx].astype(np.int64))
        rg = []
        for b in range(subgame.BOARDS):
            out = np.empty(H, np.int64)
            groups.river_play(sub.board(b), hands, out, np.zeros((52, 52), np.int64))
            rg.append(out)
        g.append([fg, np.stack(tg), np.stack(rg)])
    for mode in ("per card", "tied"):
        t0 = time.time()
        x = Exact(sub.tree(), sub, groups=g)
        if mode == "tied":
            x.groups = [[gs.ravel().copy() for gs in gp] for gp in g]
            x.n_groups = [[int(gs.max()) + 1 for gs in gp] for gp in g]
        curve = []
        while x.iterations < 150:
            x.run(50)
            avg = x.grouped()
            nc, gains = x.nash_conv(avg)
            curve.append((x.iterations, 100 * nc / sub.pot, x.value(0, avg)))
            print(f"{name} {mode} {x.iterations}: {100 * nc / sub.pot:.2f}% of pot, BB value {curve[-1][2]:.3f} ({time.time() - t0:.0f}s)", flush=True)
        res[f"{name} | {mode}"] = curve
d = json.load(open("reports/m3_line.json")); d["exact_tied"] = res; json.dump(d, open("reports/m3_line.json", "w"), indent=1)
