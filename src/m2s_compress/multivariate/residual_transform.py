"""Select and dispatch the exact native multivariate residual paths."""

from ..codecs.native_bridge import decode_mv_a, decode_mv_b, encode_mv_a, encode_mv_b
from ..router.features import decimal_fit, strided_sketch

PATH_A, PATH_B = 1, 2
_ENCODERS = {PATH_A: encode_mv_a, PATH_B: encode_mv_b}
_DECODERS = {PATH_A: decode_mv_a, PATH_B: decode_mv_b}


def select_path(anchor_fit, target_fit, min_fit=0.85):
    return PATH_A if min(anchor_fit, target_fit) >= min_fit else PATH_B


def encode_residual(anchor, target, path=None, *, allow_zstd_residual=True):
    if path is None:
        path = select_path(decimal_fit(strided_sketch(anchor))[0], decimal_fit(strided_sketch(target))[0])
    return path, _ENCODERS[path](anchor, target, allow_zstd_residual=allow_zstd_residual)


def decode_residual(anchor, payload, path, *, legacy=False):
    return _DECODERS[path](anchor, payload, legacy=legacy)
