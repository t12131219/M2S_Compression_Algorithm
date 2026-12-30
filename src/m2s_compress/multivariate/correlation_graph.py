"""Correlation forests and residual cost hysteresis."""

import math

import numpy as np

from ..codecs.native_bridge import (
    build_corr_forest_native, build_forest_from_weights_native, normalize_max_depth,
)
from ..router.features import Features, extract_features
from .residual_transform import PATH_A, encode_residual, select_path


def pearson_matrix(sketch):
    columns = sketch.shape[1]
    if not len(sketch):
        return np.zeros((columns, columns))
    # Scale each channel before centering to keep finite extremes in range.
    valid = np.isfinite(sketch)
    clean = np.where(valid, sketch, 0.)
    scales = np.max(np.abs(clean), axis=0)
    normalized = clean / np.where(scales > 0, scales, 1.)
    if valid.all():
        centered = normalized - normalized.mean(axis=0)
        norms = np.linalg.norm(centered, axis=0)
        unit = centered / np.where(norms > 0, norms, 1.)
        return np.clip(unit.T @ unit, -1., 1.)

    result = np.zeros((columns, columns))
    for left in range(columns):
        for right in range(left, columns):
            shared = valid[:, left] & valid[:, right]
            if shared.sum() < 2:
                continue
            x, y = normalized[shared, left], normalized[shared, right]
            x, y = x - x.mean(), y - y.mean()
            denom = np.linalg.norm(x) * np.linalg.norm(y)
            if denom:
                result[left, right] = result[right, left] = np.clip(x @ y / denom, -1., 1.)
    return result


def _residual_cost(sketch, anchor, target, path, rows):
    _, payload = encode_residual(sketch[:, anchor], sketch[:, target], path)
    # The affine coefficients and FOR base/width are fixed per chunk.
    header_bits = 128 + 64 + 7
    if path == PATH_A:
        header_bits += 8 + (len(sketch) - 1).bit_length() + 1
    data_bits = max(0, len(payload) * 8 - header_bits)
    return data_bits / len(sketch) + (header_bits + 8 * 9) / rows


def build_correlation_graph(chunk, corr_threshold=0.75, delta=0.03, *,
                            enable_fallback=True, previous_parents=None,
                            sketch=None, features=None, max_depth=1):
    """Return a parent index for each non-root, with 0 or None allowing unlimited depth."""
    max_depth = normalize_max_depth(max_depth)
    rows, columns = chunk.shape
    parents = np.full(columns, -1, dtype=np.int32)
    if rows < 2 or columns < 2:
        return parents
    if sketch is None:
        if features is not None and enable_fallback and not isinstance(features, np.ndarray):
            features = np.asarray(features, dtype=np.float64).T
        return build_corr_forest_native(
            np.asarray(chunk, dtype=np.float64), corr_threshold, delta,
            enable_fallback=enable_fallback, previous_parents=previous_parents, features=features,
            max_depth=max_depth,
        )
    if isinstance(features, np.ndarray):
        # Explicit sketches retain the Python reference path and accept batch features.
        if features.shape == (6, columns):
            features = [Features(*column) for column in features.T]
    if features is None and enable_fallback:
        features = [extract_features(sketch[:, j], sampled=True) for j in range(columns)]
    weights = np.abs(pearson_matrix(sketch))
    np.fill_diagonal(weights, 0.)
    eligible = (weights >= corr_threshold) & (weights > 0)
    # Score complete stars before assigning channels to a center.
    neighbors = [set(np.flatnonzero(eligible[anchor])) for anchor in range(columns)]
    if enable_fallback:
        for anchor, targets in enumerate(neighbors):
            for target in tuple(targets):
                feat_t = features[target]
                # Compare against both temporal 1st-diff width and byte-level entropy bound
                # (prevents activating MV residuals when univariate Zstd/ALP already packs tightly)
                ent_bits = feat_t.byte_entropy * 8.0 * 0.85
                baseline = min(feat_t.diff_bitwidth, ent_bits) if feat_t.diff_bitwidth > 0 else 0.0
                if feat_t.decimal_fit_rate >= 0.95:
                    # Decimal-friendly channel: ALP encodes roughly in range-width bits
                    baseline = min(baseline, feat_t.diff_bitwidth)
                retained = previous_parents is not None and previous_parents[target] == anchor
                margin = delta if previous_parents is None or retained else min(1., 1.5 * delta)
                path = select_path(features[anchor].decimal_fit_rate, feat_t.decimal_fit_rate)
                if not baseline or _residual_cost(sketch, anchor, target, path, rows) >= baseline * (1. - margin):
                    targets.remove(target)

    if max_depth != 1:
        eligible_weights = np.zeros_like(weights)
        for anchor, targets in enumerate(neighbors):
            for target in targets:
                eligible_weights[anchor, target] = weights[anchor, target]
        return build_forest_from_weights_native(eligible_weights, delta, previous_parents, max_depth)

    remaining = set(range(columns))

    def star_score(anchor):
        targets = neighbors[anchor] & remaining
        weight = math.fsum(weights[anchor, target] for target in targets)
        retained = 0
        if previous_parents is not None:
            retained = sum(previous_parents[target] == anchor for target in targets)
        return weight, retained, -anchor

    while remaining:
        anchor = max(remaining, key=star_score)
        targets = neighbors[anchor] & remaining
        if not targets:
            break
        for target in targets:
            parents[target] = anchor
        remaining.difference_update(targets)
        remaining.remove(anchor)
    return parents
