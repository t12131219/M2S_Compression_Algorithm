"""A domain-prior router with discounted linear UCB updates."""

import math

import numpy as np

CANDIDATES = ("alp", "chimp128", "patas", "elf", "gorilla", "zstd", "lz4", "shuffle_lz4", "shuffle_zstd")
_ARM_INDEX = {name: i for i, name in enumerate(CANDIDATES)}

# Relative CPU cost prior (normalized against 100 Mbps wire time per raw byte).
_CPU_PRIOR = {
    "lz4": 0.025,
    "shuffle_lz4": 0.065,
    "gorilla": 0.095,
    "patas": 0.025,
    "chimp128": 0.055,
    "elf": 0.160,
    "zstd": 0.055,
    "shuffle_zstd": 0.105,
    "alp": 0.050,
}
_CPU_OFFSETS = np.array([_CPU_PRIOR[name] for name in CANDIDATES])

# Keep the design well conditioned even when successive contexts are collinear.
# Refresh the discounted ridge in batches and expire sufficiently stale arms.
_MIN_RIDGE = 0.25
_MIN_IDLE_DECAY = 0.125


class HybridBanditRouter:
    def __init__(self, objective="cr", bandwidth_mbps=10., gamma=0.98, alpha_ucb=0.25,
                 probe_every=64):
        if objective not in {"cr", "e2e"}:
            raise ValueError("objective must be cr or e2e")
        if not 0 < gamma <= 1 or alpha_ucb < 0 or probe_every < 0:
            raise ValueError("invalid bandit parameters")
        self.objective = objective
        self.set_bandwidth_mbps(bandwidth_mbps)
        self.gamma, self.alpha_ucb = gamma, alpha_ucb
        self.probe_every = probe_every
        self.steps = 0
        self._identity = np.eye(8)
        self._A_inv = np.repeat(self._identity[None], len(CANDIDATES), axis=0)
        self._response = np.zeros((len(CANDIDATES), 8))
        self._updated = np.zeros(len(CANDIDATES), dtype=np.int64)
        self._ridge_at = np.zeros(len(CANDIDATES), dtype=np.int64)
        self._observed = np.zeros(len(CANDIDATES), dtype=bool)
        self._last_probe = 0

    def set_bandwidth_mbps(self, bandwidth_mbps: float) -> None:
        """Update the E2E context and cost while preserving learned arm state."""
        bytes_per_sec = bandwidth_mbps * 125_000
        if not math.isfinite(bytes_per_sec) or bytes_per_sec <= 0:
            raise ValueError("bandwidth_mbps must be positive and finite")
        self.bandwidth_bytes_per_sec = bytes_per_sec
        e2e = self.objective == "e2e"
        bandwidth_scale = self.bandwidth_bytes_per_sec / 12.5e6
        self._network = min(1., bandwidth_scale) if e2e else 0.
        self._cpu_offsets = _CPU_OFFSETS * (min(2., bandwidth_scale) if e2e else 0.)
        self._selected_features = None

    def cost(self, enc_time_s, comp_bytes, raw_bytes):
        if self.objective == "e2e":
            return enc_time_s + comp_bytes / self.bandwidth_bytes_per_sec
        return comp_bytes / max(1, raw_bytes)

    def _context(self, features):
        fit, exp, repeats, lz, diff, entropy = features
        exp /= 15.
        diff /= 64.
        entropy /= 8.
        x = np.array([1., fit, exp, repeats, lz, diff, entropy, self._network])
        priors = np.array([
            0.99 - 0.68 * fit + 0.14 * exp,
            1.03 - 0.56 * fit - 0.14 * (1.0 - diff),
            0.96 - 0.55 * lz - 0.22 * repeats,
            0.99 - 0.40 * fit - 0.27 * lz,
            1.01 - 0.41 * lz - 0.30 * repeats,
            0.88 - 0.48 * (1.0 - entropy) - 0.22 * repeats,
            0.95 - 0.34 * (1.0 - entropy) - 0.18 * repeats,
            0.97 - 0.30 * (1.0 - entropy),
            0.92 - 0.38 * (1.0 - entropy),
        ])
        priors += self._cpu_offsets
        return x, priors

    def select(self, features):
        self.steps += 1
        x, priors = self._context(features)
        if isinstance(features, tuple):
            self._selected_features = features
            self._selected_context = x, priors
        else:
            self._selected_features = None
        decay = np.power(self.gamma, self.steps - self._updated)
        fresh = ~self._observed | (decay < _MIN_IDLE_DECAY)
        # Discount A and b by the same factor. In b.T @ A_inv @ x the
        # factors cancel, while the confidence variance scales by 1 / decay.
        directions = self._A_inv @ x
        means = np.einsum("ij,ij->i", self._response, directions)
        means[fresh] = 0.
        variance = directions @ x / np.where(fresh, 1., decay)
        variance[fresh] = x @ x
        scores = priors + means - self.alpha_ucb * np.sqrt(np.maximum(0., variance))
        return CANDIDATES[int(scores.argmin())]

    def update(self, name, features, enc_time_s, comp_bytes, raw_bytes):
        if features is self._selected_features:
            x, priors = self._selected_context
        else:
            x, priors = self._context(features)
        i = _ARM_INDEX[name]
        cost = self.cost(enc_time_s, comp_bytes, raw_bytes)
        if self.objective == "e2e":
            cost *= self.bandwidth_bytes_per_sec / max(1, raw_bytes)
        decay = self.gamma ** (self.steps - int(self._updated[i]))
        if not self._observed[i] or decay < _MIN_IDLE_DECAY:
            self._A_inv[i] = self._identity
            self._response[i].fill(0.)
            self._ridge_at[i] = self.steps
        else:
            self._A_inv[i] /= decay
            self._response[i] *= decay
            ridge = self.gamma ** (self.steps - int(self._ridge_at[i]))
            if ridge < _MIN_RIDGE:
                # Add (1 - ridge) I by eight rank-one updates on the basis vectors.
                ridge_inverse = 1. / (1. - ridge)
                inverse = self._A_inv[i]
                for axis in range(inverse.shape[0]):
                    column = inverse[:, axis]
                    inverse -= np.outer(column, column) / (ridge_inverse + inverse[axis, axis])
                self._ridge_at[i] = self.steps
        inverse = self._A_inv[i]
        direction = inverse @ x
        # Sherman–Morrison for A + x x.T, exploiting the symmetry of A_inv.
        inverse -= np.outer(direction, direction) / (1. + x @ direction)
        self._response[i] += (cost - priors[i]) * x
        self._updated[i] = self.steps
        self._observed[i] = True

    def shadow_candidate(self, chosen):
        if not self.probe_every or self.steps - self._last_probe < self.probe_every:
            return None
        self._last_probe = self.steps
        return min((name for name in CANDIDATES if name != chosen),
                   key=lambda name: self._updated[_ARM_INDEX[name]])
