"""M5: what real postflop play pays at each kept line's flop, against Baseline v2's flop formula (v0.1).

    .venv/bin/python tools/m5_flopev.py [--folder data/m5-trial] [--deals 40000000] [--count-deals 5000000]

Three measurements on one saved one-game solve, all with its plain average strategy:

1. Flop value by kept line. Deals are played out naturally (every seat draws from the average). When a deal
   enters a kept line's postflop tree, each player still in gets two numbers for the same cards:
     - real play: what the playout to the end actually paid (the postflop trees, showdown on the hand's board);
     - the formula: what Baseline v2's frozen flop value (realization factor v0.1, K boards) would have paid
       at that flop for these hands.
   Both are shown as a share of the pot at the flop, beside the raw all-in equity share (K boards, no factor),
   so real / equity and formula / equity are realization rates. The paired difference is in bb per time the
   line is reached, with a 95% interval from chunk-to-chunk spread (statistical confidence).
2. BTN first in (UTG, HJ, CO fold). At that spot every BTN action is played out separately for the same cards
   (the rest of the hand drawn from the average), so for the hands that limp we see what raising would have
   paid them, and the other way round. Values in bb per hand, net of what the BTN puts in.
3. Training of each seat's postflop tables. From the solve's own counts (line_visits: how often each seat's
   training walk entered each kept line over the whole run), and from a short training run at the saved
   regrets that counts updates per information set (kernel.COUNT; the run's changes are thrown away), shown
   per 1B deals both as a plain mean over information sets and weighted by how often each is updated.
Results go to reports/m5_flopev.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from numba import njit, prange

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import joint, kernel                       # noqa: E402
from plo.tree import build                          # noqa: E402
from plo.kernel import column, deal, terminal_value  # noqa: E402
import m5                                          # noqa: E402

OUT = Path("reports/m5_flopev.json")
CHUNKS = 96
BTN = 3


@njit
def _draw(avg, cell, sj, nact):
    total = 0.0
    for k in range(nact):
        total += avg[cell + k * sj]
    if total <= 0.0:
        return np.random.randint(nact)
    x = np.random.random() * total
    j = 0
    acc = avg[cell]
    while (x >= acc or avg[cell + j * sj] == 0.0) and j < nact - 1:
        j += 1
        acc += avg[cell + j * sj]
    return j


@njit
def _play(node, n, cls, cls2, scores, eq, lazy, tree, val, avg, out, entry):
    """Natural playout from `node` (a node index >= 0, or a terminal as -t-1). out[p]: every seat's value.
    entry[0]: the first kept line entered on the way (unchanged if none)."""
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    while node >= 0:
        if node_line[node] >= 0 and entry[0] < 0:
            entry[0] = node_line[node]
        p = node_player[node]
        c = column(node_use2[node], p, cls, cls2, lazy)
        j = _draw(avg, node_base[node] + c * node_sc[node], node_sj[node], node_nact[node])
        node = act_child[node_first[node] + j]
    t = -node - 1
    for q in range(n):
        out[q] = terminal_value(t, q, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)


@njit(parallel=True)
def run_probe(n, tree, val, avg, cards, chunks, iters, base_seed, probe, lpot, linv, llive, L, P, Qc, Nc):
    """L[ch, line, seat]: count, sum real share, sum formula share, sum equity share, sum d, sum d^2
    (d = real - formula, in bb). P[ch, j, k]: sum over hands at the probe node of avg_j * value of action k;
    P[ch, j, nact]: sum of avg_j. Qc[ch, class, k], Nc[ch, class]: per preflop class of the probe player."""
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    K = val[0]
    nl = lpot.shape[0]
    lkind = np.full(nl, 2, np.int64)
    pa = node_nact[probe]
    pp = node_player[probe]
    for ch in prange(chunks):
        np.random.seed(base_seed + ch)
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        cls2 = np.zeros((3, n), np.int64)
        scores = np.zeros((K, n), np.int64)
        board = np.zeros(5, np.int64)
        tmp = np.zeros(4, np.int64)
        eq = np.zeros(n)
        lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
        out = np.zeros(n)
        side = np.zeros(n)
        entry = np.full(1, -1, np.int64)
        dummy = np.full(1, -1, np.int64)
        sig = np.zeros(pa)
        q = np.zeros(pa)
        for _ in range(iters):
            deal(kernel.JOINT, n, K, deck, cards, cls, cls2, scores, board, tmp)
            entry[0] = -1
            node = 0
            while node >= 0 and node_use2[node] == 0:       # preflop, by hand, so the probe node can branch
                p = node_player[node]
                c = column(0, p, cls, cls2, lazy)
                cell = node_base[node] + c * node_sc[node]
                sj = node_sj[node]
                if node == probe:
                    total = 0.0
                    for k in range(pa):
                        sig[k] = avg[cell + k * sj]
                        total += sig[k]
                    for k in range(pa):
                        sig[k] = sig[k] / total if total > 0.0 else 1.0 / pa
                        dummy[0] = 0                         # side playouts do not count as line entries
                        _play(act_child[node_first[node] + k], n, cls, cls2, scores, eq, lazy, tree, val, avg,
                              side, dummy)
                        q[k] = side[pp]
                    for j in range(pa):
                        for k in range(pa):
                            P[ch, j, k] += sig[j] * q[k]
                        P[ch, j, pa] += sig[j]
                    for k in range(pa):
                        Qc[ch, cls[pp], k] += q[k]
                    Nc[ch, cls[pp]] += 1.0
                j = _draw(avg, cell, sj, node_nact[node])
                node = act_child[node_first[node] + j]
            _play(node, n, cls, cls2, scores, eq, lazy, tree, val, avg, out, entry)
            li = entry[0]
            if li < 0:
                continue
            for s in range(n):
                if llive[li, s] == 0:
                    continue
                f = terminal_value(li, s, cls, scores, eq, lkind, lpot, linv, llive, val)
                pot = lpot[li]
                d = out[s] - f
                L[ch, li, s, 0] += 1.0
                L[ch, li, s, 1] += (out[s] + linv[li, s]) / pot
                L[ch, li, s, 2] += (f + linv[li, s]) / pot
                L[ch, li, s, 3] += eq[s] / K
                L[ch, li, s, 4] += d
                L[ch, li, s, 5] += d * d


def ci95(per_chunk_sums, per_chunk_counts):
    """Mean of a ratio estimate and its 95% interval from the spread of the chunk means."""
    tot = per_chunk_counts.sum()
    mean = per_chunk_sums.sum() / tot if tot else float("nan")
    ok = per_chunk_counts > 0
    if ok.sum() < 2:
        return mean, float("nan")
    m = per_chunk_sums[ok] / per_chunk_counts[ok]
    w = per_chunk_counts[ok] / per_chunk_counts[ok].mean()
    var = np.sum(w ** 2 * (m - mean) ** 2) / (ok.sum() - 1) / ok.sum()
    return float(mean), float(1.96 * np.sqrt(var))


def flop_values(s, kept, avg, cfg, deals, seed):
    flat = s.flat
    n = flat.n_players
    nl = len(kept)
    lpot = np.array([r["pot"] for r in kept])
    linv = np.zeros((nl, n))
    llive = np.zeros((nl, n), np.int8)
    for i, r in enumerate(kept):
        for seat, inv in zip(r["seats"], r["invested"]):
            linv[i, seat] = inv
            llive[i, seat] = 1
    probe = flat.paths[("fold",) * BTN]
    assert flat.node_player[probe] == BTN
    pa = int(flat.node_nact[probe])
    labels = flat.labels[flat.node_first[probe]:flat.node_first[probe] + pa]
    per = max(1, deals // CHUNKS)
    L = np.zeros((CHUNKS, nl, n, 6))
    P = np.zeros((CHUNKS, pa, pa + 1))
    Qc = np.zeros((CHUNKS, 16432, pa))              # per class sums, kept for later use
    Nc = np.zeros((CHUNKS, 16432))
    t0 = time.time()
    run_probe(n, flat.tree_arrays(), s.val, avg, s.ctab, CHUNKS, per, seed, probe, lpot, linv, llive, L, P, Qc, Nc)
    print(f"{per * CHUNKS:,} deals played out in {time.time() - t0:.0f}s", flush=True)
    lines = []
    for i, r in enumerate(kept):
        seats = []
        for seat, inv in zip(r["seats"], r["invested"]):
            cnt = L[:, i, seat, 0]
            real, real_ci = ci95(L[:, i, seat, 1], cnt)
            form, form_ci = ci95(L[:, i, seat, 2], cnt)
            eqs, _ = ci95(L[:, i, seat, 3], cnt)
            diff, diff_ci = ci95(L[:, i, seat, 4], cnt)
            seats.append(dict(seat=cfg.seats[seat], invested=inv, real_share=real, real_ci=real_ci,
                              formula_share=form, formula_ci=form_ci, equity_share=eqs,
                              real_minus_formula_bb=diff, diff_ci=diff_ci))
        lines.append(dict(line="/".join(r["names"]), pot=r["pot"], preflop=r["preflop"], reach=float(L[:, i, r["seats"][0], 0].sum())
                          / (per * CHUNKS), seats=seats))
    W = P[:, :, pa].sum(0)
    btn = dict(labels=list(labels), spots=float(Nc.sum()) / (per * CHUNKS), share=(W / W.sum()).tolist(),
               rows=[])
    for j in range(pa):
        row = dict(action=labels[j], share=float(W[j] / W.sum()), values={})
        for k in range(pa):
            m, h = ci95(P[:, j, k], P[:, j, pa])
            row["values"][labels[k]] = dict(bb=m, ci=h)
        btn["rows"].append(row)
    return lines, btn


def training(s, kept, folder, cfg, deals, seed):
    """Updates per information set in each kept line, per seat and street, from a short training run at the
    saved regrets (counted, then thrown away), scaled to 1B deals; and entries over the whole run."""
    flat = s.flat
    s.regret = np.load(Path(folder) / "regret.npy")
    s.strat = np.zeros(s.regret.shape, np.float64)        # untouched pages stay free
    s.opts |= kernel.COUNT
    t0 = time.time()
    start = s.iterations
    s.run(deals)
    print(f"counting run: {s.iterations:,} deals in {time.time() - t0:.0f}s; lost updates "
          f"{100 * s.lost_updates():.2f}%", flush=True)
    raw = s.vis.astype(np.float64)
    scale = 1e9 / (s.iterations - start)
    # which line each postflop node belongs to: walk down from each line root
    nn = len(flat.node_nact)
    owner = np.full(nn, -1, np.int64)
    roots = np.flatnonzero(flat.node_line >= 0)
    for r in roots:
        stack = [r]
        while stack:
            x = stack.pop()
            owner[x] = flat.node_line[r]
            a, k = flat.node_first[x], flat.node_nact[x]
            stack.extend(int(c) for c in flat.act_child[a:a + k] if c >= 0)
    width = np.array(flat.node_width) if flat.node_width is not None else None
    entries = np.load(Path(folder) / "line_visits.npy")
    meta = json.loads((Path(folder) / "meta.json").read_text())
    out = []
    for i, r in enumerate(kept):
        rows = []
        for seat in r["seats"]:
            st = {}
            for street, use2 in (("flop", 1), ("turn", 2), ("river", 3)):
                nodes = np.flatnonzero((owner == i) & (flat.node_player == seat) & (flat.node_use2 == use2))
                if len(nodes) == 0:
                    continue
                tot, sq, cells = 0.0, 0.0, 0
                for x in nodes:
                    w = int(width[x]) if width is not None else flat.n_columns
                    c = raw[flat.node_cbase[x]:flat.node_cbase[x] + w]
                    tot += c.sum()
                    sq += (c * (c - 1)).sum()               # unbiased for the sum of squared rates (Poisson counts)
                    cells += w
                # per 1B deals: the plain mean over every information set, and the mean weighted by how often
                # each one is updated (what a typical spot this seat actually trains in gets)
                st[street] = dict(nodes=int(len(nodes)), info_sets=cells, updates_per_info_set=tot * scale / cells,
                                  updates_typical_spot=(sq / tot * scale) if tot else 0.0)
            rows.append(dict(seat=cfg.seats[seat], entries_whole_run=float(entries[i, seat]),
                             entries_per_deal=float(entries[i, seat] / meta["iterations"]), streets=st))
        out.append(dict(line="/".join(r["names"]), pot=r["pot"], preflop=r.get("preflop", ""), seats=rows))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default="data/m5-trial")
    ap.add_argument("--deals", type=int, default=40_000_000)
    ap.add_argument("--count-deals", type=int, default=20_000_000, help="0: keep the counts of an earlier run")
    ap.add_argument("--seed", type=int, default=7_000_000)
    args = ap.parse_args()
    cfg, s = m5.make()
    _, kept = m5.kept_lines()
    paths = {t: " / ".join(path) for t, path, _ in joint.flop_endings(build(cfg))}
    for r in kept:
        r["preflop"] = paths[r["term"]]
    folder = Path(args.folder)
    meta = json.loads((folder / "meta.json").read_text())
    base = np.load("data/baseline-v2/flop_factor.npy")
    assert np.allclose(np.asarray(s.val[4]), base), "flop formula differs from Baseline v2's"
    s.regret = None
    s.strat = np.load(folder / "strat.npy")
    avg = s.average(np.float32).reshape(-1)
    s.strat = None
    print(f"average ready ({meta['iterations']:,} deals), peak memory {m5.peak_gb():.1f} GB", flush=True)
    lines, btn = flop_values(s, kept, avg, cfg, args.deals, args.seed)
    del avg
    result = dict(deals=meta["iterations"], playout_deals=args.deals, lines=lines, btn_first_in=btn)
    if not args.count_deals and OUT.exists():
        result["training"] = json.loads(OUT.read_text()).get("training", [])
    OUT.write_text(json.dumps(result, indent=1))
    for l in sorted(lines, key=lambda x: -x["reach"])[:24]:
        print(f"{l['line']:12s} pot {l['pot']:5.1f} ({l['preflop']}) reach {100 * l['reach']:5.2f}%: " + "; ".join(
            f"{x['seat']} real {100 * x['real_share']:.1f}% formula {100 * x['formula_share']:.1f}% "
            f"equity {100 * x['equity_share']:.1f}% ({x['real_minus_formula_bb']:+.2f} ± {x['diff_ci']:.2f} bb)"
            for x in l["seats"]), flush=True)
    for row in btn["rows"]:
        print(f"BTN first in, hands that {row['action']} ({100 * row['share']:.1f}%): " + ", ".join(
            f"{k} {v['bb']:+.3f} ± {v['ci']:.3f}" for k, v in row["values"].items()), flush=True)
    print({k: v for k, v in btn.items() if k not in ("rows", "labels", "share")}, flush=True)
    if args.count_deals:
        result["training"] = training(s, kept, folder, cfg, args.count_deals, args.seed)
    else:                                              # keep the counts of an earlier run
        result["training"] = json.loads(OUT.read_text()).get("training", []) if OUT.exists() else []
    OUT.write_text(json.dumps(result, indent=1))
    for l in result["training"]:
        if l["line"] == "BB/BTN" or l["line"] == "SB/BB/BTN":
            for x in l["seats"]:
                print(f"{l['line']} pot {l['pot']} ({l['preflop']}): {x['seat']} entries/deal "
                      f"{100 * x['entries_per_deal']:.2f}%; " + ", ".join(
                          f"{k} {v['updates_per_info_set']:,.0f} per info set, typical spot "
                          f"{v['updates_typical_spot']:,.0f}" for k, v in x["streets"].items()), flush=True)
    print(f"peak memory {m5.peak_gb():.1f} GB", flush=True)


if __name__ == "__main__":
    main()
