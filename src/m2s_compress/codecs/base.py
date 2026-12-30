"""Common interface and exact binary64 comparison."""

from abc import ABC, abstractmethod

import numpy as np


def as_float64(values):
    array = np.asarray(values)
    if array.dtype.kind != "f" or array.dtype.itemsize != 8:
        raise TypeError("expected binary64 values")
    return np.require(array, dtype=np.float64, requirements=["C", "A"])


def verify_lossless(orig, dec):
    orig, dec = np.asarray(orig), np.asarray(dec)
    if orig.shape != dec.shape:
        return False
    if any(a.dtype.kind != "f" or a.dtype.itemsize != 8 for a in (orig, dec)):
        return False
    return np.array_equal(as_float64(orig).view(np.uint64), as_float64(dec).view(np.uint64))


class Codec(ABC):
    @abstractmethod
    def encode(self, values):
        """Encode a stream of float64 values into bytes."""

    @abstractmethod
    def decode(self, payload, count=None):
        """Decode a stream into a one-dimensional float64 array."""
