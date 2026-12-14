"""Price every action of every hand in the trainer's spots, and write the one file the trainer reads.

    .venv/bin/python -m plo.export data/trial-s1 data/trial-s2 --out data/trainer.npz --deals 300000000

Several solution folders are pooled (their strategy sums are added). For each seat, the hero tries every
action on random deals while everyone else plays the pooled average; the average of what each action
won, per hand and spot, is its EV in bb. The count of deals behind each number is saved with it.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from plo import config, kernel, solver
from plo.handtype import describe
from plo.hands import classes
from plo.spots import spots

CHUNKS = 96


def pooled_solver(cfg, folders):
    s = solver.preflop(cfg, seed=1)
    meta = s.load(folders[0])
    s.linear = False
    total = meta["iterations"]
    for folder in folders[1:]:
        other = solver.preflop(cfg, seed=1)
        total += other.load(folder)["iterations"]
        s.strat += other.strat
    s.iterations = total
    return s


def sample_values(s, avg, deals_per_seat, seed=0, log=print):
    flat = s.flat
    qsum = np.zeros(avg.shape, np.float64)
    qcnt = np.zeros((len(flat.node_nact), flat.n_columns), np.int32)
    pol, out = np.full(qcnt.shape, -1, np.int8), np.zeros((CHUNKS, 2))
    for seat in range(flat.n_players):
        t = time.time()
        kernel.run_dev(s.game, flat.n_players, flat.tree_arrays(), s.val, avg.reshape(-1), s.ctab, seat, CHUNKS,
                       deals_per_seat // CHUNKS, 9_000_000 + seed * 100_000_000 + seat * 1_000_000, 0,
                       qsum.reshape(-1), qcnt.reshape(-1), pol.reshape(-1), out)
        log(f"seat {seat}: {deals_per_seat:,} deals in {time.time() - t:.0f}s")
    return qsum, qcnt


MIN_EACH = 15            # visits needed in each half before a hand counts toward a spot's noise figure


def noise(qa, na, qb, nb, first, k, node):
    """Typical error (bb) of a hand's 'EV given up' at this spot: how far the two halves disagree, halved."""
    ok = (na[node] >= MIN_EACH) & (nb[node] >= MIN_EACH)
    if not ok.any():
        return None
    a = qa[first:first + k][:, ok] / na[node][ok]
    b = qb[first:first + k][:, ok] / nb[node][ok]
    diff = (a.max(0) - a) - (b.max(0) - b)
    w = classes()[1][ok].astype(np.float64)
    return float(np.sqrt((w * (diff ** 2).mean(0)).sum() / w.sum()) / 2)


def build(folders, out, deals_per_seat, seed=0, log=print):
    cfg = config.load()
    s = pooled_solver(cfg, folders)
    avg = s.average()
    half = deals_per_seat // 2          # two independent halves: their disagreement measures the noise
    qa, na = sample_values(s, avg, half, 2 * seed, log)
    qb, nb = sample_values(s, avg, half, 2 * seed + 1, log)
    qsum, qcnt = qa + qb, na + nb
    flat = s.flat
    listing = spots(flat, cfg.seats, cfg.small_blind, cfg.big_blind)
    arrays, spot_se = {}, []
    for i, sp in enumerate(listing):
        first, k = flat.node_first[sp.node], flat.node_nact[sp.node]
        count = qcnt[sp.node]
        arrays[f"freq{i}"] = avg[first:first + k].astype(np.float32)
        arrays[f"ev{i}"] = (qsum[first:first + k] / np.maximum(count, 1)).astype(np.float32)
        arrays[f"n{i}"] = count.astype(np.int32)
        spot_se.append(noise(qa, na, qb, nb, first, k, sp.node))
        if sp.group == "vs_3bet":        # how likely each hand got here: it raised first in
            open_node = flat.paths[sp.path[:sp.path.index(next(l for l in sp.path if l != "fold"))]]
            j = next(j for j in range(flat.node_nact[open_node])
                     if flat.labels[flat.node_first[open_node] + j].startswith("raise"))
            arrays[f"reach{i}"] = avg[flat.node_first[open_node] + j].astype(np.float32)
    reps, weights = classes()
    prov = json.loads((Path(folders[0]) / "meta.json").read_text()).get("provenance", {})
    meta = dict(
        version=solver.VERSION, stack_bb=cfg.stack_bb, seats=list(cfg.seats),
        solution=dict(name=prov.get("name") or ", ".join(folders), folders=list(folders),
                      flop_value=prov.get("flop_value", {}).get("version", "v0")),
        solution_deals=s.iterations, deals_per_seat=deals_per_seat, built=time.strftime("%Y-%m-%d %H:%M"),
        spots=[dict(id=sp.id, group=sp.group, hero=sp.hero, title=sp.title, history=sp.history,
                    pot=sp.pot, to_call=sp.to_call, actions=list(sp.actions), ev_se=se, caution=sp.caution)
               for sp, se in zip(listing, spot_se)],
        tags=[describe([int(c) for c in rep]) for rep in reps])
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, meta=json.dumps(meta), weights=weights.astype(np.float64),
                        reps=reps.astype(np.int8), **arrays)
    log(f"wrote {out}: {len(listing)} spots")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--out", default="data/trainer.npz")
    ap.add_argument("--deals", type=int, default=300_000_000, help="deals per seat")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    build(args.folders, args.out, args.deals, args.seed)


if __name__ == "__main__":
    main()
