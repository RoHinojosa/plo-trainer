"""Hand-group tables for the flop and the turn (POSTFLOP_PLAN.md 1b; B = 256 per street, owner 2026-12-12).

One table per street, one byte per entry: for every board that is different after swapping suits (1,755
flops, 16,432 four-card boards), the group (0..255) of every four-card hand avoiding it, as plo/groups.py
builds it. A real board is turned into its stored form by a suit swap, and the hand is swapped the same way.
Within a row, a hand's place is its combination index among the board's live cards, so it is computed, not
searched for.

    .venv/bin/python -m plo.tables flop [--workers 8]      # about 1 hour
    .venv/bin/python -m plo.tables turn [--workers 8]      # 3-4 hours

Builds are resumable: finished rows are recorded and kept.
"""
import argparse
import itertools
import json
import os
import subprocess
import time
from math import comb
from pathlib import Path

import numpy as np

B = 256
SEED = 0
FOLDER = Path("data/groups")
PERMS = np.array(list(itertools.permutations(range(4))), np.int64)        # 24 suit swaps
STREETS = {"flop": 3, "turn": 4}


def colex(sorted_cards):
    """Combination index of sorted card sets, (N, k) -> (N,)."""
    k = sorted_cards.shape[1]
    return sum(np.array([comb(int(c), j + 1) for c in range(52)], np.int64)[sorted_cards[:, j]] for j in range(k))


class Boards:
    """The stored boards of a street and, for every real board, which stored board it is and the suit swap
    that turns it into that one."""

    def __init__(self, street):
        n = STREETS[street]
        raw = np.array(list(itertools.combinations(range(52), n)), np.int64)
        best_key = np.full(len(raw), np.iinfo(np.int64).max)
        best_perm = np.zeros(len(raw), np.int64)
        for i, p in enumerate(PERMS):
            s = np.sort((raw & ~3) | p[raw & 3], axis=1)
            key = colex(s)
            better = key < best_key
            best_key[better], best_perm[better] = key[better], i
        keys, canon = np.unique(best_key, return_inverse=True)
        self.street, self.n = street, n
        self.boards = np.sort((raw & ~3) | PERMS[best_perm][np.arange(len(raw))[:, None], raw & 3], axis=1)
        self.boards = self.boards[np.unique(canon, return_index=True)[1]]              # (M, n), sorted cards
        self.canon = np.zeros(comb(52, n), np.int32)
        self.perm = np.zeros(comb(52, n), np.uint8)
        idx = colex(raw)
        self.canon[idx] = canon
        self.perm[idx] = best_perm
        self.hands = comb(52 - n, 4)

    def __len__(self):
        return len(self.boards)

    def place(self, board, hands):
        """(stored board id, place of each hand in its row) for a real board and hands avoiding it."""
        board = np.sort(np.asarray(board, np.int64))
        i = colex(board[None])[0]
        p = PERMS[self.perm[i]]
        b = np.sort((board & ~3) | p[board & 3])
        h = np.sort((np.asarray(hands, np.int64) & ~3) | p[np.asarray(hands, np.int64) & 3], axis=1)
        live_rank = h - (h[..., None] > b).sum(-1)              # place among the live cards
        return int(self.canon[i]), colex(live_rank)


def build_row(board, groups_b=B, seed=SEED):
    """Groups of every live hand of one stored board, in row order."""
    from plo import groups
    hands, feats = groups.features(board)
    labels = groups.cluster(hands, feats, groups_b, seed)
    live_rank = hands - (hands[..., None] > np.asarray(board)).sum(-1)
    row = np.empty(len(hands), np.uint8)
    row[colex(live_rank)] = labels
    return row


def _work(args):
    i, board = args
    return i, build_row(board)


def paths(street):
    return FOLDER / f"{street}-b{B}.npy", FOLDER / f"{street}-b{B}.done.npy", FOLDER / f"{street}-b{B}.json"


def build(street, workers=8, threads=3, log=print):
    import multiprocessing as mp
    bd = Boards(street)
    table_path, done_path, meta_path = paths(street)
    FOLDER.mkdir(parents=True, exist_ok=True)
    if table_path.exists():
        table = np.lib.format.open_memmap(table_path, mode="r+")
        done = np.load(done_path)
    else:
        table = np.lib.format.open_memmap(table_path, mode="w+", dtype=np.uint8, shape=(len(bd), bd.hands))
        done = np.zeros(len(bd), bool)
    todo = [(int(i), bd.boards[i]) for i in np.flatnonzero(~done)]
    log(f"{street}: {len(bd)} boards x {bd.hands} hands, {len(todo)} to build, {workers} workers")
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ[var] = str(threads)                 # read by the workers when they start
    t0, k = time.time(), 0
    with mp.get_context("spawn").Pool(workers) as pool:
        for i, row in pool.imap_unordered(_work, todo, chunksize=1):
            table[i] = row
            done[i] = True
            k += 1
            if k % 50 == 0 or k == len(todo):
                table.flush()
                np.save(done_path, done)
                rate = k / (time.time() - t0)
                log(f"  {done.sum()}/{len(bd)} boards, {rate:.2f}/s, about {(len(todo) - k) / rate / 60:.0f} min left")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    meta_path.write_text(json.dumps(dict(street=street, B=B, seed=SEED, boards=len(bd), hands=bd.hands,
                                         complete=bool(done.all()), commit=commit,
                                         seconds_last_run=time.time() - t0), indent=1))
    return table


def load(street):
    """(Boards, table) for a finished street; the table is read fully into memory."""
    table_path, done_path, _ = paths(street)
    assert np.load(done_path).all(), f"{street} table is not finished"
    return Boards(street), np.load(table_path)


def line_data(ranges, flop, turn):
    """The `line` part of kernel.card_data, from the two ranges and the flop and turn (Boards, table) pairs."""
    combs = np.array([[comb(c, k) for k in range(5)] for c in range(53)], np.int64)
    (fb, ft), (tb, tt) = flop, turn
    return (np.ascontiguousarray(ranges, np.float64), fb.canon, fb.perm, ft, tb.canon, tb.perm, tt, PERMS, combs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("street", choices=list(STREETS))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--threads", type=int, default=3)
    args = ap.parse_args()
    build(args.street, args.workers, args.threads, log=lambda m: print(m, flush=True))


if __name__ == "__main__":
    main()
