"""Exact solver and exact best response for a heads-up postflop subgame (plo/subgame.py). M1 reference.

Full-width, range against range: every hand of both players and all 42 boards are covered on every
iteration, so values and best responses are exact (up to float32 rounding in the showdown sums).
Discounted CFR (alpha 1.5, beta 0, gamma 2), alternating updates.

Tables use the kernel's layout, so a sampled solve and this one can be compared cell by cell: a node on
street s with chance state k (flop 0; turn t; river board b = t * 6 + r) keeps hand h in column h * K + k,
with K = 1, 7, 42 for flop, turn, river. Each node is processed for all its chance states at once.

Values are in bb for the player, from the start of the hand: chips collected minus chips put in.

With `groups` (M2), each player plays one strategy per hand group: regrets are pooled over the group's hands
(weighted by how likely each hand is) before regret matching, and the average strategy is pooled the same way
(`grouped`). Best responses stay per hand, so `nash_conv(grouped())` is what a lossless counter-strategy wins
against the grouped strategy.
"""
import numpy as np

from plo import subgame as sg

K_OF = (1, sg.TURNS, sg.BOARDS)


class Exact:
    def __init__(self, f, sub, dcfr=(1.5, 0.0, 2.0), groups=None):
        """`groups`: per player, per street (flop, turn, river), an int array (K, H) of group ids."""
        self.f, self.sub, self.dcfr = f, sub, dcfr
        self.H = H = sub.size
        self.regret = np.zeros((f.n_actions, f.n_columns))
        self.strat = np.zeros((f.n_actions, f.n_columns))
        self.iterations = 0
        self.w = sub.weights
        self.V = sub.valid
        self.Z = float(self.w[0] @ self.V.astype(np.float64) @ self.w[1])
        # Showdown sign matrices (player 0's view: +1 win, 0 tie or impossible pair, -1 lose): per river board,
        # and averaged over the boards still to come for all-ins on the turn (per turn card) or the flop.
        # One board at a time: all 42 at once in int64 took about 12 GB with 2,000 hands each.
        self.S_river = [np.sign(sub.scores[0][:, None, b] - sub.scores[1][None, :, b]).astype(np.float32) * self.V
                        for b in range(sg.BOARDS)]
        self.S_turn = [sum(self.S_river[t * sg.RIVERS:(t + 1) * sg.RIVERS]) / sg.RIVERS for t in range(sg.TURNS)]
        self.S_flop = sum(self.S_turn) / sg.TURNS
        n_nodes = len(f.node_nact)
        self.round = f.node_use2.astype(int)
        self.term_round = np.zeros(len(f.term_kind), int)
        for node in range(n_nodes):
            for j in range(f.node_nact[node]):
                ch = f.act_child[f.node_first[node] + j]
                if ch < 0:
                    self.term_round[-ch - 1] = self.round[node]
        self.groups = None
        if groups is not None:
            # per player and street: flat (k, group) index of every (k, hand) cell, and the number of such indices
            self.groups = [[(np.arange(K_OF[r])[:, None] * (g.max() + 1) + g).ravel() for r, g in enumerate(gp)]
                           for gp in groups]
            self.n_groups = [[K_OF[r] * (g.max() + 1) for r, g in enumerate(gp)] for gp in groups]

    def _pool(self, x, q, rnd, weight):
        """Replace each cell of x (actions, K, H) by its group's weighted mean (weight per hand, or None for
        the plain sum)."""
        idx, m = self.groups[q][rnd], self.n_groups[q][rnd]
        n, K, H = x.shape
        w = np.broadcast_to(self.w[q] if weight else np.ones(H), (K, H)).ravel()
        den = np.bincount(idx, weights=w, minlength=m)
        for a in range(n):
            num = np.bincount(idx, weights=w * x[a].ravel(), minlength=m)
            pooled = (num / np.where(den > 0, den, 1.0) if weight else num)[idx].reshape(K, H)
            x[a] = np.where(den[idx].reshape(K, H) > 0, pooled, x[a]) if weight else pooled

    def grouped(self, table=None):
        """Copy of `table` (default: the average) where every hand plays its group's pooled strategy."""
        out = (self.strat if table is None else table).copy()
        if self.groups is not None:
            for node in range(len(self.f.node_nact)):
                self._pool(self._view(out, node), self.f.node_player[node], self.round[node], weight=False)
        return out

    def _view(self, table, node):
        """(actions, K, H) view of a node's cells."""
        off, n, K = self.f.node_first[node], self.f.node_nact[node], K_OF[self.round[node]]
        return table[off:off + n, :self.H * K].reshape(n, self.H, K).transpose(0, 2, 1)

    def _sigma(self, table, node, normalize):
        x = self._view(table, node)
        if not normalize:
            x = np.maximum(x, 0.0)
        tot = x.sum(axis=0)
        n = x.shape[0]
        return np.where(tot > 0, x / np.where(tot > 0, tot, 1.0), 1.0 / n)

    def _pass(self, p, table, normalize, mode, weight=0.0):
        """mode "cfr": update p's regrets and average with this strategy; "br": p best-responds; "eval": p plays
        the strategy. Returns p's counterfactual values at the root, shape (H,)."""
        f, H, o = self.f, self.H, 1 - p
        n_nodes = len(f.node_nact)
        reach, sig, treach = [None] * n_nodes, [None] * n_nodes, {}
        reach[0] = self.w[:, None, :].copy()                          # (2 players, K states, H)
        for node in range(n_nodes):                                   # parents come before children
            s = sig[node] = self._sigma(table, node, normalize)
            q = f.node_player[node]
            off = f.node_first[node]
            for j in range(f.node_nact[node]):
                r = reach[node].copy()
                r[q] *= s[j]
                ch = f.act_child[off + j]
                if ch < 0:
                    treach[-ch - 1] = r
                    continue
                mult = K_OF[self.round[ch]] // K_OF[self.round[node]]
                reach[ch] = np.repeat(r, mult, axis=1) / mult if mult > 1 else r
        # terminal values for p: one product with the valid-pair matrix for everything, then showdowns by board
        terms = sorted(treach)
        cols = np.concatenate([treach[t][o] for t in terms], axis=0).astype(np.float32)   # (sum of K, H)
        VR = ((self.V if p == 0 else self.V.T) @ cols.T).T.astype(np.float64)
        sgn = 1.0 if p == 0 else -1.0
        SR = {}
        for rnd, mats in ((2, self.S_river), (1, self.S_turn), (0, [self.S_flop])):
            ts = [t for t in terms if f.term_kind[t] == 1 and self.term_round[t] == rnd]
            if not ts:
                continue
            for k, S in enumerate(mats):
                R = np.stack([treach[t][o][k] for t in ts], axis=1).astype(np.float32)   # (H, T)
                out = (S @ R) if p == 0 else (S.T @ R)
                for i, t in enumerate(ts):
                    SR.setdefault(t, np.zeros((len(mats), H)))[k] = sgn * out[:, i]
        val = {}
        start = 0
        for t in terms:
            K = treach[t].shape[1]
            vr = VR[start:start + K]
            start += K
            pot, inv = f.term_pot[t], f.term_inv[t, p]
            if f.term_kind[t] == 0:
                val[-t - 1] = ((pot if f.term_live[t, p] else 0.0) - inv) * vr
            else:
                val[-t - 1] = (pot / 2 - inv) * vr + (pot / 2) * SR[t]
        for node in range(n_nodes - 1, -1, -1):                       # children come after parents
            off, n, q = f.node_first[node], f.node_nact[node], f.node_player[node]
            K = K_OF[self.round[node]]
            acts = np.empty((n, K, H))
            for j in range(n):
                ch = f.act_child[off + j]
                v = val[ch] if ch < 0 else val[ch]
                if v.shape[0] != K:
                    v = v.reshape(K, -1, H).sum(axis=1)
                acts[j] = v
            if q != p:
                val[node] = acts.sum(axis=0)
            elif mode == "br":
                val[node] = acts.max(axis=0)
            else:
                s = sig[node]
                v = (s * acts).sum(axis=0)
                val[node] = v
                if mode == "cfr":
                    r = self._view(self.regret, node)
                    r += acts - v
                    if self.groups is not None:
                        self._pool(r, p, self.round[node], weight=True)
                    self._view(self.strat, node)[...] += weight * reach[node][p] * s
        return val[0][0]

    def run(self, iterations):
        a, b, g = self.dcfr
        for _ in range(iterations):
            t = self.iterations + 1
            for p in (0, 1):
                self._pass(p, self.regret, False, "cfr", weight=t ** g)
            pa, pb = t ** a, t ** b
            self.regret *= np.where(self.regret > 0, pa / (pa + 1), pb / (pb + 1))
            self.iterations = t

    def value(self, p, table, normalize=True):
        """p's expected result (bb) when both play `table`."""
        return float(self.w[p] @ self._pass(p, table, normalize, "eval")) / self.Z

    def best_response(self, p, table, normalize=True):
        """Exact expected result (bb) of p's best response against the other player's strategy in `table`."""
        return float(self.w[p] @ self._pass(p, table, normalize, "br")) / self.Z

    def nash_conv(self, table=None, normalize=True):
        """What a best response gains against `table` (default: the average), per player and summed, in bb."""
        table = self.strat if table is None else table
        gains = [self.best_response(p, table, normalize) - self.value(p, table, normalize) for p in (0, 1)]
        return sum(gains), gains
