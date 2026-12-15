"""Add the seat table (each seat's chips left, chips in front, folded, last action: plo.drills.table_at) to a
trainer file exported before the table page, without re-running the export. Only the spot descriptions
change; every array is copied as it is. The old file is kept beside the new one with ".before-tables".

For a file from the full game, the preflop spots' flags are also set again (tools/m7_export.pre_caution):
facing a 3-bet is not the hero's last decision there, as it was in the preflop-only solution.

    .venv/bin/python tools/add_tables.py data/trainer-postflop-v1.npz data/trainer-baseline-v2.npz

Light: builds the game tree only (about 0.2 GB, a second), never the solution's tables.
"""
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import config, drills, joint                         # noqa: E402
from plo.spots import spots                                   # noqa: E402
from plo.tree import build                                    # noqa: E402
import m5                                                     # noqa: E402
from m7_export import pre_caution                             # noqa: E402

WIDTHS = (16432, 256 * 128, 256 * 16, 256 * 16)                 # only the tree's shape is used here


def main(files):
    cfg = config.load()
    kept, _ = m5.kept_lines()
    flat = joint.flatten(build(cfg), len(cfg.seats), kept, float(cfg.stack_bb), WIDTHS)
    seats, n = list(cfg.seats), len(cfg.seats)
    blinds = [0.0] * n
    blinds[n - 2], blinds[n - 1] = cfg.small_blind, cfg.big_blind
    paths = {sp.id: sp.path for sp in spots(flat, cfg.seats, cfg.small_blind, cfg.big_blind)}
    for f in files:
        f = Path(f).resolve()                                   # follow a link to the real file
        with np.load(f, allow_pickle=False) as z:
            arrays = {k: z[k] for k in z.files}
        meta = json.loads(str(arrays["meta"]))
        stack = float(meta["stack_bb"])
        assert meta["seats"] == seats, f"{f}: seats {meta['seats']} differ from config {seats}"
        full = bool(meta.get("solution", {}).get("postflop"))
        for sp in meta["spots"]:
            sp["table"] = drills.table_at(flat, seats, blinds, stack, paths[sp["id"]])
            if full:
                sp["caution"] = pre_caution(sp["id"], sp["group"], sp["hero"], n)
        for sp in meta.get("post_spots", []):
            sp["table"] = drills.table_at(flat, seats, blinds, stack, tuple(sp["id"][5:].split("/")))
        arrays["meta"] = np.array(json.dumps(meta))
        tmp = f.with_name(f.stem + ".tables-tmp.npz")
        np.savez_compressed(tmp, **arrays)
        backup = f.with_name(f.name + ".before-tables")
        if not backup.exists():
            shutil.copy2(f, backup)
        os.replace(tmp, f)
        print(f"{f}: tables for {len(meta['spots'])} preflop and {len(meta.get('post_spots', [])):,} postflop spots"
              f" (old file kept as {backup.name})")


if __name__ == "__main__":
    main(sys.argv[1:])
