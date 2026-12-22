"""M7 plan (reports/trainer_export_plan.md): How many postflop decisions (weighted by how often they come up) would have >= 30 samples behind their
column's action values, for an EV pass of D deals per seat. Solver visits per column = sum over actions of
the plain average sums (one per visit at a non-traveller node, 5 travellers of 6 see it per deal)."""
import json, sys
import numpy as np
sys.path.insert(0, "tools")
from plo import config, joint, texture
from plo.tree import build
import m5
cfg = config.load()
kept_terms, kept = m5.kept_lines()
widths = (16432, texture.GROUPS * 128, texture.GROUPS * 16, texture.GROUPS * 16)
flat = joint.flatten(build(cfg), len(cfg.seats), kept_terms, float(cfg.stack_bb), widths)
S = np.load("data/m5-trial/checkpoints/0003999974400/strat.npy", mmap_mode="r")


T = 3_999_974_400
out = {}
vis_by_round = {r: [] for r in range(4)}
for node in range(len(flat.node_nact)):
    r = int(flat.node_use2[node])
    blk = flat.block(S, node)
    v = np.asarray(blk).sum(0)
    vis_by_round[r].append(v[v > 0])
for r in range(4):
    v = np.concatenate(vis_by_round[r]).astype(np.float64)
    row = {}
    for D in (50e6, 100e6, 300e6):
        ev = v * D / (5 * T)
        row[f"{int(D/1e6)}M"] = dict(share_ge30=float(v[ev >= 30].sum() / v.sum()), share_ge100=float(v[ev >= 100].sum() / v.sum()))
    out[["preflop", "flop", "turn", "river"][r]] = dict(columns=len(v), weight=float(v.sum()), **row)
    print(r, out[["preflop", "flop", "turn", "river"][r]], flush=True)
json.dump(out, open("reports/m7_ev_budget.json", "w"), indent=1)
