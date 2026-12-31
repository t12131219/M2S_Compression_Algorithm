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


def first_difference_width(sample, fit_rate, exponent, following=None):
    if following is None:
        sample, following = sample[:-1], sample[1:]
    if not sample.size:
        return 0
    if fit_rate == 1:
        pair_values = np.concatenate((sample, following))
        raw = pair_values.view(np.uint64)
        exponent_bits = (raw >> 52) & 2047
        eligible = (exponent_bits != 2047) & ((exponent_bits != 0) | (raw == 0))
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            scale = _POWERS[exponent]
            integers = np.rint(pair_values * scale)
            rebuilt = integers / scale
        if (eligible & (integers >= -2.0**63) & (integers < 2.0**63)
                & (rebuilt.view(np.uint64) == raw)).all():
            left, right = np.split(integers.astype(np.int64), 2)
            return min(64, (2 * max(abs(int(b) - int(a)) for a, b in zip(left, right))).bit_length())
    sign_mask = np.uint64(_SIGN)
    full_mask = np.uint64(_MASK)

    def ordered(values):
        raw = values.view(np.uint64)
        return np.where((raw & sign_mask) == 0, raw ^ sign_mask, raw ^ full_mask)

    diffs = (ordered(following) - ordered(sample)).view(np.int64)
    zz = (diffs.astype(np.uint64) << np.uint64(1)) ^ (diffs >> np.int64(63)).astype(np.uint64)
    return int(np.max(zz)).bit_length()


def extract_features(values, *, sampled=False):
    values = np.asarray(values, dtype=np.float64)
    sample = np.ascontiguousarray(values if sampled else strided_sketch(values))
    if not sample.size:
        return Features(0., 0, 0., 0., 0., 0.)
    if sampled:
        left, right = sample[:-1], sample[1:]
    else:
        count = min(len(values) - 1, SKETCH_SIZE)
        span = len(values) - 1
        offsets = (np.arange(count) * span + span // 2) // max(1, count)
        left, right = values[offsets], values[offsets + 1]
    pairs = left.view(np.uint64) ^ right.view(np.uint64)
    repeat = float(np.mean(pairs == 0)) if pairs.size else 0.
    lz = sum(64 - int(word).bit_length() for word in pairs) / (64. * pairs.size) if pairs.size else 0.
    fit, exponent = decimal_fit(sample)
    counts = np.bincount(sample.view(np.uint8), minlength=256)
    nz_counts = counts[counts > 0]
    probabilities = nz_counts / (8.0 * sample.size)
    entropy = float(-np.sum(probabilities * np.log2(probabilities)))
    return Features(fit, exponent, repeat, lz, first_difference_width(left, fit, exponent, right), entropy)


def extract_chunk_features(chunk):
    """Return the six sketch features as a feature-by-channel float64 array."""
    return extract_chunk_features_native(chunk)
