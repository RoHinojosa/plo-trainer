"""The 270,725 four-card hands, merged into 16,432 classes that differ only by suit labels."""
import itertools
from functools import cache

import numpy as np

PERMS = np.array(list(itertools.permutations(range(4))), dtype=np.int64)


def _keys(hands):
    """Smallest sorted-hand key over all 24 suit relabelings. hands: (n, 4) ints."""
    best = None
    for p in PERMS:
        h = np.sort((hands >> 2) * 4 + p[hands & 3], axis=1)
        k = ((h[:, 0] * 52 + h[:, 1]) * 52 + h[:, 2]) * 52 + h[:, 3]
        best = k if best is None else np.minimum(best, k)
    return best


@cache
def classes():
    """(reps, weights): reps[i] is the 4 cards of class i, weights[i] how many hands it stands for."""
    hands = np.array(list(itertools.combinations(range(52), 4)), dtype=np.int64)
    keys, weights = np.unique(_keys(hands), return_counts=True)
    reps = np.stack([keys // 52**3, keys // 52**2 % 52, keys // 52 % 52, keys % 52], axis=1)
    return reps.astype(np.int8), weights


@cache
def class_table():
    """Class index of every four cards, looked up by the sorted cards: ((c0*52+c1)*52+c2)*52+c3."""
    hands = np.array(list(itertools.combinations(range(52), 4)), dtype=np.int64)
    keys = np.unique(_keys(hands))
    table = np.zeros(52**4, dtype=np.int16)
    index = ((hands[:, 0] * 52 + hands[:, 1]) * 52 + hands[:, 2]) * 52 + hands[:, 3]
    table[index] = np.searchsorted(keys, _keys(hands))
    return table


def class_of(cards):
    """Class index of any four cards."""
    key = _keys(np.array([cards], dtype=np.int64))[0]
    reps = classes()[0].astype(np.int64)
    keys = ((reps[:, 0] * 52 + reps[:, 1]) * 52 + reps[:, 2]) * 52 + reps[:, 3]
    return int(np.searchsorted(keys, key))
