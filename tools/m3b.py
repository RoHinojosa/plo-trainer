"""M3b: board memory for grouped strategies (POSTFLOP_PLAN.md; owner approval 2026-12-12).

    .venv/bin/python tools/m3b.py engine-m1 [--deals 100000000]        # the engine inside the M1 games
    .venv/bin/python tools/m3b.py classes                               # flop and turn texture classes, flop subsets
    .venv/bin/python tools/m3b.py exact --turn T --river R              # exact harness, one memory setting
    .venv/bin/python tools/m3b.py line --flop F --turn T --river R --deals N   # the M3 line with board memory
    .venv/bin/python tools/m3b.py yardstick                             # saved lines on the 20-card games

Memory settings. Turn: card (every turn card its own strategy; exact harness only), none, t16, t64 (texture
classes). River: card (exact harness only), none, turn, coarse (12), texture (48), both (turn class × 48), hand (the
hand's own strength on the turn, 16 levels).
Flop (line only): none, exact (every stored flop), c64, c128 (texture classes), s74, s184 (only the
representative flops are dealt), or an M1 flop's name ("dry rainbow"...: only that flop is dealt, every
turn and river card; measures what scoring in a game with a 7-card runout deck adds). Every result is added to reports/m3b.json; finished settings are skipped.
"""
import argparse
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plo import groups, solver, subgame, tables, texture    # noqa: E402
from plo.exact import Exact                                 # noqa: E402

OUT = Path("reports/m3b.json")
CLASSES = Path("data/groups/texture.npz")
FLOPS = {"dry rainbow": ("Ks 7d 2c", 1), "connected two-tone": ("Jh Th 8c", 2), "monotone": ("9s 6s 3s", 3)}
G = texture.GROUPS
NO_LEVELS = np.zeros(1, np.int64)
BATCH = 20_000_000


def peak_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6


def results():
    return json.loads(OUT.read_text()) if OUT.exists() else []


def add(row):
    data = results() + [row]
    OUT.write_text(json.dumps(data, indent=1))


def games():
    bb, btn, _ = subgame.btn_vs_bb_ranges()
    for name, (flop, seed) in FLOPS.items():
        yield name, subgame.make(flop, [bb, btn], 7.5, (3.5, 3.5), 30.0, size=2000, seed=seed)


def hand_groups(sub, flop, turn):
    """Per player: (flop group (H,), turn group (T, H), river group (boards, H), stored flop, stored turn
    boards (T,)), T the runout deck's size."""
    (fb, ft), (tb, tt) = flop, turn
    out = []
    for p in (0, 1):
        hands = sub.hands[p]
        cid, idx = fb.place(sub.flop, hands)
        fg = ft[cid, idx].astype(np.int64)
        tg, tids = [], []
        for t in range(sub.turns):                      # hands holding the turn card (card removal) never
            free = ~(hands == sub.runout[t]).any(1)     # see this turn: group 0, chance 0
            g = np.zeros(sub.size, np.int64)
            tid, idx = tb.place(np.append(sub.flop, sub.runout[t]), hands[free])
            g[free] = tt[tid, idx]
            tg.append(g)
            tids.append(tid)
        rg = []
        for b in range(sub.boards):
            board = sub.board(b)
            free = ~np.isin(hands, board[3:]).any(1)
            r = np.zeros(sub.size, np.int64)
            out_ = np.empty(int(free.sum()), np.int64)
            groups.river_play(board, np.ascontiguousarray(hands[free]), out_, np.zeros((52, 52), np.int64))
            r[free] = out_
            rg.append(r)
        out.append((fg, np.stack(tg), np.stack(rg), cid, np.array(tids)))
    return out


def columns(sub, hg, fclass, turn, river, tclass):
    """Per player, per street, the (K, H) strategy column of each hand. fclass: the flop's class (int).
    turn: 'card', or anything else with tclass (stored turn board -> class, or None for no memory)."""
    out = []
    for fg, tg, rg, cid, tids in hg:
        f = (fclass * G + fg)[None]
        if turn == "card":
            tc = np.arange(sub.turns)
        else:
            tc = np.zeros(sub.turns, np.int64) if tclass is None else tclass[tids].astype(np.int64)
        t = tc[:, None] * G + tg
        if river == "card":
            rc = np.arange(sub.boards)
        elif river == "hand":
            levels = load_classes()["turn_hand16"]
            r = levels[tg[np.arange(sub.boards) // (sub.turns - 1)]] * G + rg
            out.append([f, t, r])
            continue
        else:
            mode = texture.RIVER_MODES[river]
            rc = np.array([texture.river_class(mode, sub.board(b), tc[b // (sub.turns - 1)], 0, NO_LEVELS)
                           for b in range(sub.boards)])
        r = rc[:, None] * G + rg
        out.append([f, t, r])
    return out


def score(sub, x, avg, cols):
    """Exact best response in the M1 game against the engine's average played through `cols`."""
    f = x.f
    table = np.zeros((f.n_actions, f.n_columns))
    for node in range(len(f.node_nact)):
        a, n, q, rnd = f.node_first[node], f.node_nact[node], f.node_player[node], x.round[node]
        x._view(table, node)[...] = avg[a:a + n][:, cols[q][rnd]]
    nc, gains = x.nash_conv(table)
    return dict(pct_pot=100 * nc / sub.pot, gains=list(gains), value0=x.value(0, table))


def engine_m1(args):
    flop, turn = tables.load("flop"), tables.load("turn")
    done = {(r["name"], r["mode"]) for r in results() if r["step"] == "engine-m1"}
    for name, sub in games():
        hg = hand_groups(sub, flop, turn)
        H = sub.size
        for mode in ("tied", "per card"):
            if (name, mode) in done:
                continue
            turn_m, river_m = ("none", "none") if mode == "tied" else ("card", "card")
            cols = columns(sub, hg, 0, turn_m, river_m, None)
            maps = np.zeros((3, 2, H * sub.boards), np.int64)
            for p in (0, 1):
                for street, K in enumerate((1, sub.turns, sub.boards)):
                    maps[street, p, :H * K] = cols[p][street].T.ravel()       # index h * K + k
            s = solver.subgame(sub, seed=20, maps=maps)
            x = Exact(sub.tree(), sub)
            curve, t0 = [], time.time()
            for target in (10_000_000, 30_000_000, args.deals):
                while s.iterations < target - solver.CHUNKS:
                    s.run(min(BATCH, target - s.iterations))
                r = score(sub, x, s.average(), cols)
                r.update(deals=s.iterations, seconds=time.time() - t0)
                curve.append(r)
                print(f"engine in M1, {name}, {mode}, {s.iterations:,} deals: {r['pct_pot']:.2f}% of pot, "
                      f"BB value {r['value0']:.3f} ({r['seconds']:.0f}s)", flush=True)
            add(dict(step="engine-m1", name=name, flop=sub.flop.tolist(), mode=mode, curve=curve))


def build_classes(args):
    (fb, ft), (tb, tt) = tables.load("flop"), tables.load("turn")
    out = dict(np.load(CLASSES)) if CLASSES.exists() else {}
    if "turn_hand16" not in out:
        t0 = time.time()
        local = np.load(tables.FOLDER / "turn-b256-local.npy", mmap_mode="r")
        cen, cnt = np.load(tables.FOLDER / "turn-b256.centers.npy"), np.load(tables.FOLDER / "turn-b256.counts.npy")
        mult = np.bincount(tb.canon, minlength=len(tb)).astype(np.float64)
        out["turn_hand16"], out["turn_group_strength"] = texture.hand_levels(local, tt, cen, cnt, mult)
        np.savez(CLASSES, **out)
        print(f"turn hand levels in {time.time() - t0:.0f}s", flush=True)
    todo = [("flop", k) for k in (64, 74, 128, 184)] + [("turn", k) for k in (16, 64)]
    for street, k in todo:
        if f"{street}{k}" in out:
            continue
        t0 = time.time()
        b, t = (fb, ft) if street == "flop" else (tb, tt)
        labels, reps, weight = texture.classes(b, t, k)
        out[f"{street}{k}"], out[f"{street}{k}_reps"], out[f"{street}{k}_weight"] = labels, reps, weight
        np.savez(CLASSES, **out)
        print(f"{street} {k} classes in {time.time() - t0:.0f}s; boards per class {np.bincount(labels).min()}–"
              f"{np.bincount(labels).max()}", flush=True)


def load_classes():
    return dict(np.load(CLASSES))


def exact(args):
    key = dict(step="exact", turn=args.turn, river=args.river)
    if any(all(r.get(a) == b for a, b in key.items()) for r in results()):
        print("already done", flush=True)
        return
    flop, turn = tables.load("flop"), tables.load("turn")
    cl = load_classes() if args.turn.startswith("t") else {}
    tclass = cl[f"turn{args.turn[1:]}"] if args.turn.startswith("t") else None
    rows = []
    for name, sub in games():
        hg = hand_groups(sub, flop, turn)
        cols = columns(sub, hg, 0, args.turn, args.river, tclass)
        g = [[c for c in cp] for cp in cols]
        x = Exact(sub.tree(), sub, groups=g)
        x.groups = [[c.ravel().copy() for c in cp] for cp in cols]     # columns already hold the memory
        x.n_groups = [[int(c.max()) + 1 for c in cp] for cp in cols]
        t0 = time.time()
        x.run(args.iterations)
        avg = x.grouped()
        nc, gains = x.nash_conv(avg)
        classes_used = [int(len(np.unique(cols[0][s] // G))) for s in (1, 2)]
        rows.append(dict(name=name, pct_pot=100 * nc / sub.pot, gains=list(gains), value0=x.value(0, avg),
                         turn_classes_here=classes_used[0], river_classes_here=classes_used[1]))
        print(f"exact, turn {args.turn}, river {args.river}, {name}: {100 * nc / sub.pot:.2f}% of pot "
              f"(turn classes on this flop {classes_used[0]} of 7 cards, river {classes_used[1]} of 42) "
              f"({time.time() - t0:.0f}s)", flush=True)
    add(dict(key, iterations=args.iterations, flops=rows))


def line_memory(flop_opt, turn_opt, river_opt, n_flops):
    cl = load_classes()
    sub_cdf, sub_flops = np.zeros(0), np.zeros((0, 3), np.int64)
    if flop_opt in FLOPS:                                # one M1 flop only, every turn and river card
        from plo.cards import parse
        fclass = np.zeros(0, np.int32)
        sub_flops, sub_cdf = np.array([sorted(parse(FLOPS[flop_opt][0]))], np.int64), np.ones(1)
    elif flop_opt == "none":
        fclass = np.zeros(0, np.int32)
    elif flop_opt == "exact":
        fclass = np.arange(n_flops, dtype=np.int32)
    else:
        k = flop_opt[1:]
        fclass = cl[f"flop{k}"]
        if flop_opt.startswith("s"):
            fb = tables.Boards("flop")
            sub_flops = fb.boards[cl[f"flop{k}_reps"]].astype(np.int64)
            sub_cdf = np.cumsum(cl[f"flop{k}_weight"])
    tclass = np.zeros(0, np.int32) if turn_opt == "none" else cl[f"turn{turn_opt[1:]}"]
    rinfo = [texture.RIVER_MODES[river_opt]] + (list(cl["turn_hand16"]) if river_opt == "hand" else [])
    return fclass, tclass, np.array(rinfo), sub_cdf, sub_flops


def line(args):
    name = f"flop {args.flop}, turn {args.turn}, river {args.river}"
    folder = Path(args.folder or f"data/m3b-{args.flop.replace(' ', '-')}-{args.turn}-{args.river}")
    bb, btn, open_label = subgame.btn_vs_bb_ranges()
    flop, turn = tables.load("flop"), tables.load("turn")
    memory = line_memory(args.flop, args.turn, args.river, len(flop[0]))
    s = solver.line(np.stack([bb, btn]), flop, turn, seed=1, memory=memory)
    print(f"{name}: {s.flat.n_columns:,} columns, strategy tables {s.regret.nbytes * 5 / 1e9:.1f} GB", flush=True)
    if (folder / "meta.json").exists():
        s.load(folder)
        print(f"resumed at {s.iterations:,} deals", flush=True)
    log = []
    while s.iterations < args.deals - solver.CHUNKS:
        t0, d0 = time.time(), s.iterations
        s.run(min(BATCH, args.deals - s.iterations))
        log.append(dict(deals=s.iterations, deals_per_s=(s.iterations - d0) / (time.time() - t0), peak_gb=peak_gb()))
        print(f"{s.iterations:,} deals: {log[-1]['deals_per_s']:,.0f} deals/s, peak memory {peak_gb():.1f} GB", flush=True)
        s.save(folder, dict(line=f"BTN {open_label}, SB fold, BB call", memory=name))
    avg = s.average()
    fb = flop[0]
    rows = []
    for gname, sub in games():
        if args.flop in FLOPS and gname != args.flop:
            continue
        hg = hand_groups(sub, flop, turn)
        fclass, tclass = memory[0], memory[1]
        fc = int(fclass[hg[0][3]]) if len(fclass) else 0
        cols = columns(sub, hg, fc, "x", args.river, tclass if len(tclass) else None)
        r = score(sub, Exact(sub.tree(), sub), avg, cols)
        r["name"] = gname
        rows.append(r)
        print(f"{name}, {gname}: exact best response wins {r['pct_pot']:.2f}% of pot, BB value {r['value0']:.3f}",
              flush=True)
    add(dict(step="line", flop_memory=args.flop, turn=args.turn, river=args.river, deals=s.iterations,
             columns=s.flat.n_columns, speed=log, flops=rows))


YARDSTICK_TURNS = 20
YARD_SOLVES = [("64 flop textures", "c64"), ("128 flop textures", "c128")] + [(f"{n} only", n) for n in FLOPS]


def saved_average(folder):
    """A saved line's average strategy (plain average), without rebuilding the solver."""
    from plo import postflop
    f = postflop.flat(7.5, [3.5, 3.5], 30.0, 1, **postflop.HEADS_UP)
    strat = np.load(Path(folder) / "strat.npy")
    out = np.empty_like(strat)
    for node in range(len(f.node_nact)):
        a, n = f.node_first[node], f.node_nact[node]
        block = strat[a:a + n]
        total = block.sum(axis=0)
        out[a:a + n] = np.where(total > 0, block / np.where(total > 0, total, 1.0), 1.0 / n)
    return out


def yardstick(args):
    """Score saved lines (16 turn textures, hand-strength river) by exact best response in the M1 flops'
    games with a 20-card runout deck, hands free to hold runout cards (card removal weighted exactly)."""
    import gc
    done = {(r["solve"], r["name"]) for r in results() if r["step"] == "yardstick"}
    flop, turn = tables.load("flop"), tables.load("turn")
    bb, btn, _ = subgame.btn_vs_bb_ranges()
    cl = load_classes()
    prepared = []
    for name, (fs, seed) in FLOPS.items():
        sub = subgame.make(fs, [bb, btn], 7.5, (3.5, 3.5), 30.0, size=2000, seed=seed, turns=YARDSTICK_TURNS,
                           removal=True)
        prepared.append((name, sub, hand_groups(sub, flop, turn)))
    cids = {name: hg[0][3] for name, _, hg in prepared}
    del flop, turn
    gc.collect()
    for name, sub, hg in prepared:
        todo = [(label, opt) for label, opt in YARD_SOLVES
                if (label, name) not in done and (opt not in FLOPS or opt == name)]
        if not todo:
            continue
        t0 = time.time()
        x = Exact(sub.tree(), sub, solve=False)
        print(f"{name}: {sub.turns}-card runout, {sub.boards} boards, {sub.size} hands; scorer ready in "
              f"{time.time() - t0:.0f}s, peak memory {peak_gb():.1f} GB", flush=True)
        for label, opt in todo:
            t0 = time.time()
            folder = f"data/m3b-{opt.replace(' ', '-')}-t16-hand"
            avg = saved_average(folder)
            fc = int(cl[f"flop{opt[1:]}"][cids[name]]) if opt in ("c64", "c128") else 0
            cols = columns(sub, hg, fc, "x", "hand", cl["turn16"])
            r = score(sub, x, avg, cols)
            del avg
            r.update(step="yardstick", solve=label, folder=folder, name=name, turns=sub.turns,
                     seconds=time.time() - t0, peak_gb=peak_gb())
            add(r)
            print(f"  {label}: exact best response wins {r['pct_pot']:.2f}% of pot (BB {100 * r['gains'][0]:.1f}, "
                  f"BTN {100 * r['gains'][1]:.1f} bb/100), BB value {r['value0']:.3f} ({r['seconds']:.0f}s, "
                  f"peak {r['peak_gb']:.1f} GB)", flush=True)
        del x
        gc.collect()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["engine-m1", "classes", "exact", "line", "yardstick"])
    ap.add_argument("--deals", type=int, default=100_000_000)
    ap.add_argument("--iterations", type=int, default=150)
    ap.add_argument("--flop", default="none")
    ap.add_argument("--turn", default="none")
    ap.add_argument("--river", default="none")
    ap.add_argument("--folder", default=None)
    args = ap.parse_args()
    {"engine-m1": engine_m1, "classes": build_classes, "exact": exact, "line": line,
     "yardstick": yardstick}[args.step](args)


if __name__ == "__main__":
    main()
