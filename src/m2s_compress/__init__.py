"""Bit-exact multivariate floating-point compression."""

from .pipeline import M2SCompressor, make_c3_static_mcc

__all__ = ["M2SCompressor", "make_c3_static_mcc"]
