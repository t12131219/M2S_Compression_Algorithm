"""Baseline policies for selecting the codec of an independent column."""

import math

import numpy as np

from ..codecs.base import as_float64
from ..codecs.general_codecs import get_codec
from .adaptive_router import CANDIDATES
from .features import extract_chunk_features

_ARM_INDEX = {name: i for i, name in enumerate(CANDIDATES)}


class _BaselineRouter:
    def shadow_candidate(self, chosen):
        return None

    def update(self, name, features, enc_time_s, comp_bytes, raw_bytes):
        pass

    def set_bandwidth_mbps(self, bandwidth_mbps):
        pass


class AdaEdgeMABRouter(_BaselineRouter):
    """Discounted UCB for cost minimization with no feature or codec priors."""

    def __init__(self, objective="e2e", bandwidth_mbps=10.0, gamma=0.95, c=0.4):
        if objective not in {"cr", "e2e"}:
            raise ValueError("objective must be cr or e2e")
        if not 0 < gamma <= 1 or not math.isfinite(c) or c < 0:
            raise ValueError("invalid bandit parameters")
        self.objective, self.gamma, self.c = objective, gamma, c
        self.set_bandwidth_mbps(bandwidth_mbps)
        self._counts = np.zeros(len(CANDIDATES))
        # Store the two terms separately so past observations can be priced
        # at the current bandwidth without resetting the discounted history.
        self._size = np.zeros(len(CANDIDATES))
        self._cpu = np.zeros(len(CANDIDATES))

    def set_bandwidth_mbps(self, bandwidth_mbps):
        bytes_per_sec = bandwidth_mbps * 125_000
        if not math.isfinite(bytes_per_sec) or bytes_per_sec <= 0:
            raise ValueError("bandwidth_mbps must be positive and finite")
        self.bandwidth_bytes_per_sec = bytes_per_sec

    def select(self, features):
        unseen = np.flatnonzero(self._counts == 0)
        if unseen.size:
            return CANDIDATES[unseen[0]]
        costs = self._size
        if self.objective == "e2e":
            costs = costs + self._cpu * self.bandwidth_bytes_per_sec
        bonus = self.c * np.sqrt(2 * np.log(max(1.0, self._counts.sum())) / self._counts)
        return CANDIDATES[np.argmin(costs / self._counts - bonus)]

    def update(self, name, features, enc_time_s, comp_bytes, raw_bytes):
        i = _ARM_INDEX[name]
        self._counts *= self.gamma
        self._size *= self.gamma
        self._cpu *= self.gamma
        self._counts[i] += 1
        self._size[i] += comp_bytes / raw_bytes
        self._cpu[i] += enc_time_s / raw_bytes


def _smallest_codec(values, codecs):
    return min(codecs, key=lambda name: len(codecs[name].encode(values)))


class BtrBlocksSamplerRouter(_BaselineRouter):
    """Try the shared candidate pool on the supplied 64-point sketch."""

    def __init__(self):
        self._codecs = {name: get_codec(name) for name in CANDIDATES}

    def select(self, features, values_sketch=None):
        if values_sketch is None:
            raise ValueError("BtrBlocks requires a column sketch")
        return _smallest_codec(np.ascontiguousarray(values_sketch), self._codecs)


class IoTDBStaticTreeRouter(_BaselineRouter):
    """Choose a codec from the six sketch features using an offline tree."""

    def __init__(self, tree):
        self.tree = tree
        # Cache tree arrays to avoid sklearn's per-sample validation overhead.
        self._nodes = tree.tree_
        self._classes = tree.classes_[self._nodes.value[:, 0].argmax(axis=1)]

    def select(self, features):
        node = 0
        while self._nodes.children_left[node] != -1:
            feature = self._nodes.feature[node]
            # sklearn casts inputs to float32 before comparing thresholds.
            if np.float32(features[feature]) <= self._nodes.threshold[node]:
                node = self._nodes.children_left[node]
            else:
                node = self._nodes.children_right[node]
        return str(self._classes[node])


def _training_rows(chunks):
    codecs = {name: get_codec(name) for name in CANDIDATES}
    features, labels = [], []
    for chunk in chunks:
        chunk = as_float64(chunk)
        if len(chunk) and chunk.shape[1]:
            features.append(extract_chunk_features(chunk).T)
            labels.extend(_smallest_codec(column, codecs) for column in np.ascontiguousarray(chunk.T))
    return features, labels


def _fit_training_rows(tables):
    from sklearn.tree import DecisionTreeClassifier

    features, labels = [], []
    for dataset_features, dataset_labels in tables:
        features.extend(dataset_features)
        labels.extend(dataset_labels)
    if not labels:
        raise ValueError("IoTDB tree needs training columns from a non-target dataset")
    return DecisionTreeClassifier(max_depth=5, random_state=42).fit(np.concatenate(features), labels)


def fit_iotdb_tree(training_chunks_or_matrices):
    """Fit on the sketch features and full-column winning codecs of the input."""
    chunks = training_chunks_or_matrices
    if isinstance(chunks, np.ndarray) and chunks.ndim == 2:
        chunks = (chunks,)
    return _fit_training_rows((_training_rows(chunks),))


def build_iotdb_training_table(datasets, chunk_size=1024, max_chunks=4):
    """Label up to four evenly spaced chunks per dataset once for all folds."""
    table = {}
    for name, values in datasets.items():
        offsets = range(0, len(values), chunk_size)
        sampled = np.linspace(0, len(offsets) - 1, min(max_chunks, len(offsets)), dtype=int)
        table[name] = _training_rows(values[offsets[i]:offsets[i] + chunk_size] for i in sampled)
    return table


def fit_iotdb_tree_lodo(training_table, excluded_datasets):
    """Fit a fresh tree after excluding every held-out source dataset."""
    if isinstance(excluded_datasets, str):
        excluded_datasets = (excluded_datasets,)
    excluded = set(excluded_datasets)
    return _fit_training_rows(rows for name, rows in training_table.items() if name not in excluded)
