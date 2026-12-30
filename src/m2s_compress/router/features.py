"""Bounded strided sketches and binary64 features."""

from typing import NamedTuple

import numpy as np

from ..codecs.native_bridge import extract_chunk_features_native

SKETCH_SIZE = 64
_SIGN = 1 << 63
_MASK = (1 << 64) - 1
_POWERS = 10.0 ** np.arange(16)


class Features(NamedTuple):
    decimal_fit_rate: float
    est_decimal_exp: int
    repeat_rate: float
    xor_lz_ratio: float
    diff_bitwidth: float
    byte_entropy: float


def strided_sketch(values, size=SKETCH_SIZE):
    n = len(values)
    count = min(n, size)
    return values[np.arange(count) * n // count] if count else values[:0]


def decimal_fit(sample):
    sample = np.ascontiguousarray(sample, dtype=np.float64)
    raw = sample.view(np.uint64)
    exponent = (raw >> 52) & 2047
    eligible = (exponent != 2047) & ((exponent != 0) | (raw == 0))
    cleaned = np.where(eligible, sample, 0.0)
    best_hits, best_exp = 0, 0
    for e, scale in enumerate(_POWERS):
        with np.errstate(over="ignore", under="ignore"):
            integer = np.rint(cleaned * scale)
            rebuilt = integer / scale
        matches = eligible & (integer >= -2.0**63) & (integer < 2.0**63)
        matches &= rebuilt.view(np.uint64) == raw
        hits = np.count_nonzero(matches)
        if hits > best_hits:
            best_hits, best_exp = hits, e
        if hits == sample.size:
            break
    return best_hits / max(1, sample.size), best_exp


def first_difference_width(sample, fit_rate, exponent):
    if sample.size < 2:
        return 0
    if fit_rate == 1:
        scaled = np.rint(sample * _POWERS[exponent]).astype(np.int64)
        diffs = np.diff(scaled)
        max_abs = int(np.max(np.abs(diffs)))
        return min(64, (2 * max_abs).bit_length()) if max_abs else 0
    raw = sample.view(np.uint64)
    sign_mask = np.uint64(_SIGN)
    full_mask = np.uint64(_MASK)
    ordered = np.where((raw & sign_mask) == 0, raw ^ sign_mask, raw ^ full_mask)
    diffs = np.diff(ordered).astype(np.int64)
    zz = (diffs.astype(np.uint64) << np.uint64(1)) ^ (diffs >> np.int64(63)).astype(np.uint64)
    max_zz = int(np.max(zz))
    return max_zz.bit_length() if max_zz else 0


def extract_features(values, *, sampled=False):
    sample = np.ascontiguousarray(values if sampled else strided_sketch(values), dtype=np.float64)
    if not sample.size:
        return Features(0., 0, 0., 0., 0., 0.)
    raw = sample.view(np.uint64)
    pairs = raw[:-1] ^ raw[1:]
    repeat = float(np.mean(pairs == 0)) if pairs.size else 0.
    if pairs.size:
        # Vectorized approximate leading-zero ratio via float64 exponent of uint64 pairs
        nonzero = pairs[pairs > 0]
        if nonzero.size:
            # Exact bit length for uint64 using numpy frexp on float64 is accurate up to 53 bits;
            # compute exact bit_length cleanly on the tiny <=63-element nonzero array.
            lz_sum = int(pairs.size - nonzero.size) * 64 + sum(64 - int(w).bit_length() for w in nonzero.tolist())
            lz = lz_sum / (64.0 * pairs.size)
        else:
            lz = 1.0
    else:
        lz = 0.0
    fit, exponent = decimal_fit(sample)
    counts = np.bincount(sample.view(np.uint8), minlength=256)
    nz_counts = counts[counts > 0]
    probabilities = nz_counts / (8.0 * sample.size)
    entropy = float(-np.sum(probabilities * np.log2(probabilities)))
    return Features(fit, exponent, repeat, lz, first_difference_width(sample, fit, exponent), entropy)


def extract_chunk_features(chunk):
    """Return the six sketch features as a feature-by-channel float64 array."""
    return extract_chunk_features_native(chunk)
