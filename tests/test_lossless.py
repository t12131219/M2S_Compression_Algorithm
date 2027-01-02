from collections import Counter
import io
import os
from itertools import product
from pathlib import Path

import numpy as np
import pytest
import zstandard

from m2s_compress import M2SCompressor, make_c3_static_mcc
from m2s_compress.codecs.base import verify_lossless
from m2s_compress.codecs.general_codecs import CODEC_REGISTRY, get_codec
from m2s_compress.codecs.native_bridge import (
    decode_const_rle, decode_mv_a, decode_mv_b, encode_mv_a, encode_mv_b, try_const_rle_encode,
    NativeFileQueryStream, NativeQueryStream, NativeRawColumns, encode_parallel,
    alp_stateful_decode_chunks, alp_stateful_encode_chunks,
)
from m2s_compress.datasets import load_dataset, synthetic_drift
from m2s_compress.multivariate.correlation_graph import build_correlation_graph
from m2s_compress.multivariate.residual_transform import PATH_A, PATH_B, decode_residual, encode_residual
from m2s_compress.pipeline import _CHUNK, _CODEC_IDS, _COLUMN, _DIRECTORY, _HEADER, _ROWS
from m2s_compress.router.adaptive_router import CANDIDATES, HybridBanditRouter
from m2s_compress.router.baseline_routers import (
    AdaEdgeMABRouter, BtrBlocksSamplerRouter, IoTDBStaticTreeRouter,
    build_iotdb_training_table, fit_iotdb_tree, fit_iotdb_tree_lodo,
)
from m2s_compress.router.features import extract_chunk_features, extract_features, strided_sketch


SPECIAL_WORDS = np.array([
    0x0000000000000000, 0x8000000000000000,
    0x0000000000000001, 0x8000000000000001,
    0x000FFFFFFFFFFFFF, 0x800FFFFFFFFFFFFF,
    0x0010000000000000, 0x8010000000000000,
    0x7FEFFFFFFFFFFFFF, 0xFFEFFFFFFFFFFFFF,
    0x7FF0000000000000, 0xFFF0000000000000,
    0x7FF8000000000001, 0xFFF800000000BEEF,
    0x7FF0000000000055, 0xFFF0000000000055, 0x7FF8000000000000,
], dtype=np.uint64)


def _equal(original, decoded):
    assert verify_lossless(original, decoded)
    assert np.array_equal(original.view(np.uint64), decoded.view(np.uint64))


def _signals():
    rng = np.random.default_rng(123)
    t = np.arange(1025)
    return {
        "empty": np.empty(0),
        "singleton": SPECIAL_WORDS[12:13].view(np.float64),
        "special": np.resize(SPECIAL_WORDS, 321).view(np.float64),
        "zeros": np.resize(SPECIAL_WORDS[:2], 513).view(np.float64),
        "constant": np.full(520, -23.125),
        "industrial": np.round(32 + 8 * np.sin(t / 75.34), 2),
        "wave": np.sin(t / 7.33) + 0.1234567890123 * np.cos(t / 18.127),
        "noise": rng.standard_normal(t.size),
        "arbitrary_bits": rng.integers(0, 2**64, t.size, dtype=np.uint64).view(np.float64),
    }


def test_canonical_codec_order():
    assert tuple(CODEC_REGISTRY) == _CODEC_IDS == (
        "gorilla", "chimp", "chimp128", "patas", "elf", "alp",
        "fpzip", "zstd", "lz4", "shuffle_zstd", "shuffle_lz4", "delta_shuffle_zstd",
    )
    assert CANDIDATES == (
        "alp", "chimp128", "patas", "elf", "gorilla", "zstd", "lz4", "shuffle_lz4", "shuffle_zstd",
    )


@pytest.mark.parametrize("name", CODEC_REGISTRY)
@pytest.mark.parametrize("case,values", _signals().items(), ids=list(_signals()))
def test_univariate_bit_exact(name, case, values):
    codec = get_codec(name)
    _equal(values, codec.decode(codec.encode(values), values.size))


@pytest.mark.parametrize("name", CODEC_REGISTRY)
@pytest.mark.parametrize("size", [1, 17, 1023, 1024, 1025, 2500])
def test_univariate_partial_blocks(name, size):
    values = (np.arange(size, dtype=np.float64) % 47 - 23) / 100
    injected = SPECIAL_WORDS[:min(size, len(SPECIAL_WORDS))]
    values.view(np.uint64)[-len(injected):] = injected
    codec = get_codec(name)
    _equal(values, codec.decode(codec.encode(values), size))


@pytest.mark.parametrize("name", ["gorilla", "chimp", "chimp128", "patas", "elf", "alp"])
def test_native_block_boundary(name):
    values = np.resize(np.linspace(-4, 4, 81).round(2), 65538)
    values.view(np.uint64)[[0, 65535, 65536, 65537]] = SPECIAL_WORDS[[1, 12, 14, 3]]
    codec = get_codec(name)
    _equal(values, codec.decode(codec.encode(values)))


def test_gorilla_window_edges_and_chimp_ring():
    words = np.array([0, 1, 3, 1 << 63 | 2, 3, 7, 7, 7 | 1 << 60], dtype=np.uint64)
    values = words.view(np.float64)
    codec = get_codec("gorilla")
    _equal(values, codec.decode(codec.encode(values)))
    # A repeated 128-row history exercises ring references across slot wraparound.
    words = np.tile(np.arange(128, dtype=np.uint64) | (np.uint64(0x3FF) << np.uint64(52)), 4)
    values = words.view(np.float64)
    codec = get_codec("chimp128")
    _equal(values, codec.decode(codec.encode(values)))


@pytest.mark.parametrize("name,stream_bytes", [
    ("gorilla", 276), ("chimp", 276), ("chimp128", 1172), ("patas", 2070),
])
def test_upstream_xor_serializes_all_buffers(name, stream_bytes):
    values = np.zeros(1025)
    codec = get_codec(name)
    payload = codec.encode(values)
    assert len(payload) == 8 + stream_bytes
    _equal(values, codec.decode(payload))


def test_elf_first_value_and_identical_window_wire_bits():
    # Un-erased +0 uses 10 and a 7-bit trailing count of 64.
    # Its repetition uses 10 and the XOR window flag 01.
    codec = get_codec("elf")
    values = np.zeros(2)
    payload = codec.encode(values)
    assert payload[8:] == bytes.fromhex("a048")
    _equal(values, codec.decode(payload))


def test_alp_selects_nonzero_factor():
    codec = get_codec("alp")
    values = (np.arange(1024, dtype=np.float64) % 50) / 10.
    payload = codec.encode(values)
    mode, exp, factor = payload[8:11]
    assert mode == 1 and 0 < factor <= exp
    _equal(values, codec.decode(payload))


@pytest.mark.parametrize("size", [1000, 1024, 1025])
def test_alp_rd_full_dictionary_with_special_exceptions(size):
    rng = np.random.default_rng(271)
    prefixes = np.arange(size, dtype=np.uint64) // 32 % 8 * 16 + 0x3F80
    words = (prefixes << 48) | rng.integers(0, 2**48, size, dtype=np.uint64)
    words[1::37] = 0x7FF0000000000055
    values = words.view(np.float64)
    codec = get_codec("alp")
    payload = codec.encode(values)
    mode, right_width, left_width, dictionary_size = payload[8:12]
    assert (mode, right_width, left_width, dictionary_size) == (2, 48, 3, 8)
    assert int.from_bytes(payload[12:14], "little") > 0
    _equal(values, codec.decode(payload))


@pytest.mark.parametrize("size", [1, 17, 32, 1023, 1024, 1025, 2500])
@pytest.mark.parametrize("word", SPECIAL_WORDS)
def test_mixed_decimals_and_ieee_words(size, word):
    values = (np.arange(size, dtype=np.float64) % 47 - 23) / 100
    values.view(np.uint64)[size // 2] = word
    codec = get_codec("alp")
    payload = codec.encode(values)
    _equal(values, codec.decode(payload, size))
    if size >= 1023:
        assert payload[8] == 1
        assert len(payload) < values.nbytes


@pytest.mark.parametrize("encode,decode", [(encode_mv_a, decode_mv_a), (encode_mv_b, decode_mv_b)])
@pytest.mark.parametrize("case", ["empty", "singleton", "special", "constant", "industrial", "wave", "noise",
                                  "arbitrary_bits"])
def test_native_residual_paths(encode, decode, case):
    anchor = _signals()[case]
    target = np.roll(anchor, 1)
    if case == "industrial":
        target = (np.rint(anchor * 100) * -3 + 19) / 100
        target.view(np.uint64)[17:17 + len(SPECIAL_WORDS)] = SPECIAL_WORDS
    _equal(target, decode(anchor, encode(anchor, target)))


def test_residual_path_selection():
    anchors = [np.arange(256, dtype=np.float64) / 100, _signals()["wave"]]
    for path, anchor in zip((PATH_A, PATH_B), anchors):
        target = anchor.copy()
        selected, payload = encode_residual(anchor, target)
        assert selected == path
        _equal(target, decode_residual(anchor, payload, selected))


def _correlated():
    rng = np.random.default_rng(321)
    anchor = rng.integers(-3000, 3000, 1024)
    return np.column_stack([anchor, 3 * anchor + 76, -2 * anchor + 9, anchor - 342]) / 100


def test_graph_star_and_hysteresis_fallback():
    values = _correlated()
    parents = build_correlation_graph(values)
    assert np.count_nonzero(parents >= 0) == 3
    assert np.all(parents[parents[parents >= 0]] == -1)
    predictable = np.column_stack([np.arange(16, dtype=np.float64)] * 4)
    assert np.all(build_correlation_graph(predictable, previous_parents=parents) == -1)
    assert np.count_nonzero(build_correlation_graph(predictable, enable_fallback=False) >= 0) == 3


@pytest.mark.parametrize("mv,fallback,router", tuple(product((False, True), repeat=3)))
def test_m2s_flags_and_fresh_decoder(mv, fallback, router):
    values = _correlated()
    values[207:207 + len(SPECIAL_WORDS), 0].view(np.uint64)[:] = SPECIAL_WORDS
    values[707:707 + len(SPECIAL_WORDS), 2].view(np.uint64)[:] = SPECIAL_WORDS[::-1]
    values = values[:, ::-1]
    codec = M2SCompressor(enable_mv=mv, enable_fallback=fallback, enable_router=router,
                          fixed_codec="shuffle_zstd", chunk_size=256)
    _equal(values, M2SCompressor().decode(codec.encode(values)))
    assert sum(codec.stats["codec_selection_counts"].values()) == 16


@pytest.mark.parametrize("name", CODEC_REGISTRY)
def test_fixed_codec_through_pipeline(name):
    signals = _signals()
    values = np.column_stack([signals["industrial"], signals["wave"], signals["noise"]])
    values[:len(SPECIAL_WORDS), 0].view(np.uint64)[:] = SPECIAL_WORDS
    codec = M2SCompressor(enable_mv=False, enable_router=False, fixed_codec=name, chunk_size=129)
    _equal(values, codec.decode(codec.encode(values)))
    assert codec.stats["codec_selection_counts"] == {name: 24}


@pytest.mark.parametrize("objective,bandwidth", [("cr", 10), ("e2e", 1), ("e2e", 10), ("e2e", 100)])
def test_m2s_on_synthetic_drift(objective, bandwidth, tmp_path):
    values = synthetic_drift(cache_dir=tmp_path)
    assert values.shape == (16384, 16)
    _equal(values, synthetic_drift(cache_dir=tmp_path))
    codec = M2SCompressor(objective=objective, bandwidth_mbps=bandwidth)
    _equal(values, codec.decode(codec.encode(values)))


def test_m2s_path_b_in_stream():
    anchor = _signals()["wave"]
    matrix = np.column_stack([anchor, anchor * 2, -anchor])
    codec = M2SCompressor(enable_fallback=False, chunk_size=256)
    data = codec.encode(matrix)
    assert codec.stats["codec_selection_counts"]["mv_b"] > 0
    _equal(matrix, codec.decode(data))


@pytest.mark.parametrize("shape", [(0, 4), (0, 0), (13, 0)])
def test_empty_matrices(shape):
    values = np.empty(shape)
    codec = M2SCompressor(chunk_size=3)
    _equal(values, codec.decode(codec.encode(values)))


def test_streaming_and_truncated_input():
    values = _correlated()
    encoder = M2SCompressor(chunk_size=199)
    payload = b"".join(encoder.iter_encode((values[:300], values[300:]), columns=4))
    decoder = M2SCompressor()
    chunks = list(decoder.iter_decode(io.BytesIO(payload)))
    assert max(map(len, chunks)) <= 199
    _equal(values, np.concatenate(chunks))
    for invalid in (payload[:-1], payload + b"junk", b"bad!" + payload[4:]):
        with pytest.raises(ValueError):
            decoder.decode(invalid)


def test_router_objective_and_occasional_shadow_probe():
    features = extract_features(_signals()["industrial"])
    router = HybridBanditRouter(objective="e2e", bandwidth_mbps=1, probe_every=4)
    assert router.cost(.1, 125000, 1000000) == pytest.approx(1.1)
    shadows = []
    for _ in range(12):
        chosen = router.select(features)
        router.update(chosen, features, .01, 200, 4096)
        shadow = router.shadow_candidate(chosen)
        if shadow:
            assert shadow != chosen
            shadows.append(shadow)
            router.update(shadow, features, .002, 100, 4096)
    assert len(shadows) == 3


def test_live_bandwidth_switches_in_one_stream():
    values = synthetic_drift(cache_dir=None)
    chunks = [values[offset:offset + 1024] for offset in (0, 4096, 8192, 12288, 1024)]
    compressor = M2SCompressor(router=HybridBanditRouter(objective="e2e"))
    encoder = compressor.iter_encode(chunks, columns=values.shape[1])
    frames = [next(encoder)]
    assert compressor.last_chunk_stats is None
    counts = Counter()
    assert set(CANDIDATES) <= set(_CODEC_IDS)
    for chunk, bandwidth in zip(chunks, (.5, 10., 200., 1., 150.)):
        router = compressor.router
        steps = router.steps
        learned = router._size_arms.copy(), router._cpu_arms.copy()
        compressor.set_bandwidth_mbps(bandwidth)
        assert router.bandwidth_bytes_per_sec == bandwidth * 125_000
        assert router.cost(.001, 125_000, chunk.nbytes) == pytest.approx(.001 + 1 / bandwidth)
        assert router.steps == steps
        np.testing.assert_array_equal((router._size_arms, router._cpu_arms), learned)
        frames.append(next(encoder))
        assert router.steps > steps
        stats = compressor.last_chunk_stats
        chunk_counts = stats["codec_selection_counts"]
        assert sum(chunk_counts.values()) == chunk.shape[1]
        assert stats["mv_edge_activation_ratio"] == pytest.approx(
            (chunk_counts["mv_a"] + chunk_counts["mv_b"]) / (chunk.shape[1] - 1)
        )
        counts.update(chunk_counts)
    frames.extend(encoder)
    assert counts == compressor.stats["codec_selection_counts"]
    _equal(np.concatenate(chunks), M2SCompressor().decode(b"".join(frames)))


@pytest.mark.parametrize("invalid", (0, -1, float("nan"), float("inf")))
def test_invalid_live_bandwidth_preserves_state(invalid):
    router = HybridBanditRouter(objective="cr", bandwidth_mbps=10.)
    with pytest.raises(ValueError, match="bandwidth_mbps"):
        router.set_bandwidth_mbps(invalid)
    assert router.bandwidth_bytes_per_sec == 1_250_000
    router.set_bandwidth_mbps(200.)
    assert router.cost(.01, 100, 1000) == .1
    assert router.bandwidth_bytes_per_sec == 25_000_000


def test_dataset_csv_cleaning(tmp_path):
    (tmp_path / "AirQualityUCI.csv").write_text(
        "Date;Time;CO(GT);Temp;\n01/01/2004;18.00.00;2,6;-0,0;\n"
        "01/01/2004;19.00.00;1,1;18,0;\n;;;;\n",
        encoding="utf-8",
    )
    (tmp_path / "Beijing_air_quality_Aotizhongxin.csv").write_text(
        "No,year,month,day,hour,PM2.5,wd,WSPM,station\n1,2013,1,2,3,1.25,WNW,3.0,A\n"
        "2,2013,1,2,4,NA,N,2.0,A\n",
        encoding="utf-8",
    )
    air = load_dataset("AirQualityUCI", raw_dir=tmp_path, cache_dir=tmp_path)
    assert air.flags.c_contiguous
    _equal(np.array([[2.6, -0.0], [1.1, 18.0]]), air)
    beijing = load_dataset("BeijingAirQuality", raw_dir=tmp_path, cache_dir=tmp_path)
    np.testing.assert_equal(beijing, [[1.25, 3.0], [np.nan, 2.0]])


@pytest.mark.parametrize("rows", [0, 1, 37, 1031])
def test_native_batch_features_match_python(rows):
    rng = np.random.default_rng(993)
    values = np.empty((rows, 128))
    values[:, :32] = rng.integers(-1000, 1000, (rows, 32)) / 100.
    values[:, 32:64] = rng.normal(size=(rows, 32))
    values[:, 64:96] = rng.integers(0, 2**64, (rows, 32), dtype=np.uint64).view(np.float64)
    values[:, 96:] = np.resize(SPECIAL_WORDS, rows * 32).reshape(rows, 32).view(np.float64)
    values[:, -2] = 0.
    if rows >= 2:
        values[:, -1] = np.resize([-2.**63, 0.], rows)
    expected = np.asarray([extract_features(col) for col in values.T]).T
    actual = extract_chunk_features(values)
    _equal(expected[:5], actual[:5])
    np.testing.assert_allclose(actual[5], expected[5], rtol=0, atol=2e-14)
    _equal(expected[:, -2], actual[:, -2])
    _equal(actual, extract_chunk_features(values.copy(order="F")))


@pytest.mark.parametrize("fallback", [False, True])
def test_native_wide_star_forest_matches_reference(fallback):
    rng = np.random.default_rng(407)
    rows = 1031
    bases = rng.integers(-10000, 10000, (rows, 32))
    noise = rng.integers(-12, 12, (rows, 32, 4))
    values = ((bases[:, :, None] * [1, 2, -3, 4] + noise) / 100.).reshape(rows, 128)
    # Include a binary64 group with missing pairs to exercise Path B and
    # the shared-finite-samples correlation rule.
    values[:, -4:] *= np.pi
    indices = np.arange(64) * rows // 64
    values[indices[2], -4:].view(np.uint64)[:] = SPECIAL_WORDS[-4:]
    previous = np.full(128, -1, dtype=np.int32)
    previous[1::4] = np.arange(0, 128, 4)
    options = dict(corr_threshold=0.95, previous_parents=previous, enable_fallback=fallback)
    expected = build_correlation_graph(values, sketch=strided_sketch(values), **options)
    parents = build_correlation_graph(values, features=extract_chunk_features(values), **options)
    if fallback:
        # The native scorer can inspect adjacent samples outside the supplied sketch.
        leaves = np.flatnonzero(parents >= 0)
        np.testing.assert_array_equal(parents[leaves] // 4, leaves // 4)
    else:
        np.testing.assert_array_equal(parents, expected)
    assert np.count_nonzero(parents >= 0) >= 90
    assert np.all(parents[parents[parents >= 0]] == -1)
    codec = M2SCompressor(chunk_size=rows, enable_fallback=fallback, corr_threshold=0.95)
    payload = codec.encode(values)
    assert payload == M2SCompressor(
        chunk_size=rows, enable_fallback=fallback, corr_threshold=0.95,
    ).encode(values)
    _equal(values, M2SCompressor().decode(payload))


def test_native_wide_star_forest_limits_parent_candidates():
    rng = np.random.default_rng(15)
    # Correlation is exactly one for every pair, so channel index breaks ties.
    values = np.repeat(rng.integers(-10000, 10000, (1024, 1)).astype(float), 128, axis=1)
    previous = np.full(128, 127, dtype=np.int32)
    previous[-1] = -1
    options = dict(enable_fallback=False, previous_parents=previous)
    uncapped = build_correlation_graph(values, sketch=strided_sketch(values), **options)
    assert uncapped[0] == 127
    parents = build_correlation_graph(values, enable_fallback=False)
    assert parents[0] == -1
    np.testing.assert_array_equal(parents[1:], np.zeros(127, dtype=np.int32))
    # The previous edge is still considered when its parent misses the shortlist.
    np.testing.assert_array_equal(build_correlation_graph(values, **options), previous)


def test_sherman_morrison_matches_discounted_design():
    router = HybridBanditRouter(gamma=0.98, probe_every=0)
    design = np.eye(8)
    ridge = 1.
    rng = np.random.default_rng(831)
    for _ in range(200):
        features = tuple(rng.uniform(size=6) * [1, 15, 1, 1, 64, 8])
        router.begin_chunk()
        router.select(features)
        x, _ = router._context(features)
        if router.chunk_step > 1:
            design *= router.gamma
            ridge *= router.gamma
            if ridge < 0.25:
                design += (1. - ridge) * np.eye(8)
                ridge = 1.
        design += np.outer(x, x)
        router.update("alp", features, 0., 8, 64)
        np.testing.assert_allclose(router._A_inv[0] @ design, np.eye(8), atol=2e-13)


@pytest.mark.parametrize("size", [0, 1, 17, 1023, 1024, 1025, 2500, 3077])
@pytest.mark.parametrize("case", ["zero", "constant", "decimal", "precise", "subnormal", "special"])
def test_alp_vector_modes_and_tail(case, size):
    words = {
        "zero": np.zeros(1024),
        "constant": np.full(1024, -23.125),
        "decimal": np.arange(1024, dtype=np.float64) % 23 * 0.01,
        "precise": np.linspace(1, 1.01, 1024),
        "subnormal": SPECIAL_WORDS[2:6].view(np.float64),
        "special": SPECIAL_WORDS.view(np.float64),
    }[case]
    values = np.resize(words, size)
    codec = get_codec("alp")
    payload = codec.encode(values)
    _equal(values, codec.decode(payload, size))
    if size >= 1024:
        if case in {"zero", "constant", "decimal"}:
            assert payload[8] == 1
        elif case == "precise":
            assert payload[8] == 2
        with pytest.raises(ValueError):
            codec.decode(payload[:-1], size)


class _ReadCounter(io.BytesIO):
    bytes_read = 0

    def read(self, size=-1):
        data = super().read(size)
        self.bytes_read += len(data)
        return data


@pytest.mark.parametrize("case", ["correlated", "univariate", "drift"])
def test_decode_column_bit_exact_and_selective(case):
    if case == "drift":
        values = synthetic_drift(cache_dir=None)
    else:
        values = np.vstack((_correlated(), _correlated()[:73]))
    encoder = M2SCompressor(enable_mv=case != "univariate", enable_fallback=case != "correlated",
                            enable_router=False, fixed_codec="alp")
    payload = encoder.encode(values)
    decoder = M2SCompressor()
    amplifications = []
    decoded_columns = 0
    for col in range(values.shape[1]):
        source = _ReadCounter(payload)
        decoded, stats = decoder.decode_column_with_stats(source, col)
        _equal(values[:, col], decoded)
        _equal(values[:, col], decoder.decode_column(payload, col))
        assert stats["chunks"] == (len(values) + 1023) // 1024
        assert stats["read_amplification_factor"] == stats["columns_decoded"] / stats["chunks"]
        assert 1.0 <= stats["read_amplification_factor"] <= 2.0
        assert stats["bytes_read"] == source.bytes_read < stats["total_bytes"] == len(payload)
        assert stats["byte_read_ratio"] == source.bytes_read / len(payload)
        assert stats["decode_s"] > 0
        amplifications.append(stats["read_amplification_factor"])
        decoded_columns += stats["columns_decoded"]
    counts = encoder.stats["codec_selection_counts"]
    edges = counts["mv_a"] + counts["mv_b"]
    assert decoded_columns == stats["chunks"] * values.shape[1] + edges
    if case == "univariate":
        assert max(amplifications) == 1.0
    elif case == "correlated":
        assert max(amplifications) == 2.0
    else:
        assert 1.0 < max(amplifications) < 2.0


def test_decode_column_empty_bounds_and_truncation():
    codec = M2SCompressor()
    empty = codec.encode(np.empty((0, 2)))
    values, stats = codec.decode_column_with_stats(empty, 1)
    _equal(values, np.empty(0))
    assert stats["chunks"] == stats["columns_decoded"] == stats["read_amplification_factor"] == 0
    assert stats["bytes_read"] == stats["total_bytes"] == len(empty)
    for column in (-1, 2):
        with pytest.raises(IndexError):
            codec.decode_column(empty, column)
    payload = codec.encode(_correlated())
    for invalid in (payload[:-5], payload + b"junk"):
        with pytest.raises(ValueError):
            codec.decode_column(invalid, 0)


def test_electricity_ld_bounded_rows_and_cache(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    directory = tmp_path / "electricityloaddiagrams20112014"
    directory.mkdir()
    path = directory / "LD2011_2014.txt"
    path.write_text('"";"MT_001";"MT_002"\n"date";-0,0;1,25\ninvalid row\n', encoding="utf-8")
    cache = tmp_path / "cache"
    for _ in range(2):
        actual = load_dataset("ElectricityLD", raw_dir=raw, cache_dir=cache, max_rows=1)
        _equal(np.array([[-0.0, 1.25]]), actual)
    assert len(list(cache.glob("ElectricityLD-*.npz"))) == 1
    with pytest.raises(ValueError):
        load_dataset("ElectricityLD", raw_dir=raw, cache_dir=cache, max_rows=2)


def test_numeric_channel_names_and_no2_are_kept(tmp_path):
    (tmp_path / "exchange_rate.csv").write_text(
        "date,0,1,OT\n2020-01-01,1.25,2.5,5.0\n", encoding="utf-8",
    )
    (tmp_path / "Beijing_air_quality_Aotizhongxin.csv").write_text(
        "No,year,NO2,PM2.5\n1,2020,3.25,4.5\n", encoding="utf-8",
    )
    _equal(np.array([[1.25, 2.5, 5.0]]),
           load_dataset("ExchangeRate", raw_dir=tmp_path, cache_dir=None))
    _equal(np.array([[3.25, 4.5]]),
           load_dataset("BeijingAirQuality", raw_dir=tmp_path, cache_dir=None))


def test_fpzip_payload_modes_and_finite_edge_words():
    codec = get_codec("fpzip")
    finite = np.tile(np.arange(8, dtype=np.float64), 512)
    finite.view(np.uint64)[:10] = SPECIAL_WORDS[:10]
    official = codec.encode(finite)
    assert official[8] == 1
    _equal(finite, codec.decode(official))
    for malformed in (official[:9], official[:-1], official + b"extra"):
        with pytest.raises(ValueError):
            codec.decode(malformed)

    empty = codec.encode(np.empty(0))
    assert empty[8:] == b"\x00"
    _equal(np.empty(0), codec.decode(empty))
    words = np.repeat(SPECIAL_WORDS, 64).view(np.float64)
    payload = codec.encode(words)
    assert payload[8] == 1
    _equal(words, codec.decode(payload))


def test_delta_shuffle_zstd_word_order_and_wraparound():
    words = np.concatenate((SPECIAL_WORDS, SPECIAL_WORDS[::-1]))
    values = words.view(np.float64)
    codec = get_codec("delta_shuffle_zstd")
    payload = codec.encode(values)
    sign = 1 << 63
    mask = (1 << 64) - 1
    previous = 0
    deltas = []
    for word in map(int, words):
        ordered = (word ^ mask) if word & sign else (word ^ sign)
        deltas.append(((ordered - previous) & mask).to_bytes(8, "little"))
        previous = ordered
    expected = bytes(byte for lane in zip(*deltas) for byte in lane)
    assert zstandard.ZstdDecompressor().decompress(payload) == expected
    _equal(values, codec.decode(payload))
    with pytest.raises(ValueError, match="byte count"):
        codec.decode(payload, len(values) - 1)


def _frame_parents(frame, columns):
    offset = _CHUNK.size
    tags, parents = [], []
    for _ in range(columns):
        tag, _, _, parent, _, _ = _DIRECTORY.unpack_from(frame, offset)
        tags.append(tag)
        parents.append(parent)
        offset += _DIRECTORY.size
    return tags, parents


def test_c3_static_mcc_freezes_path_a_edges_across_drift():
    rng = np.random.default_rng(63)
    x = rng.integers(-100, 100, 128).astype(np.float64)
    z = (x + rng.uniform(-1, 1, len(x))) * 1e100
    first = np.column_stack((x, x, z, rng.normal(size=len(x))))
    second = np.column_stack((z[::-1], rng.normal(size=len(x)), x, x))
    second.view(np.uint64)[:len(SPECIAL_WORDS), 1] = SPECIAL_WORDS
    values = np.vstack((first, second))
    compressor = make_c3_static_mcc(chunk_size=len(first))
    frames = list(compressor.iter_encode((first, second), values.shape[1]))
    for frame in frames[1:-1]:
        tags, parents = _frame_parents(frame, values.shape[1])
        assert parents == [-1, 0, -1, -1]
        assert tags == [_CODEC_IDS.index("alp"), PATH_A, _CODEC_IDS.index("alp"), _CODEC_IDS.index("alp")]
    assert compressor.stats["codec_selection_counts"] == {"alp": 6, "mv_a": 2}

    payload = b"".join(frames)
    decoder = M2SCompressor()
    _equal(values, decoder.decode(payload))
    for col in range(values.shape[1]):
        decoded, stats = decoder.decode_column_with_stats(payload, col)
        _equal(values[:, col], decoded)
        assert stats["columns_decoded"] == (4 if col == 1 else 2)
    assert _frame_parents(list(compressor.iter_encode((second,), 4))[1], 4)[1] != [-1, 0, -1, -1]


@pytest.mark.parametrize("depth", [1, 2, 3, 0, None])
def test_tree_depth_round_trip_and_exact_ancestor_counts(depth):
    # Adjacent channels share one orthogonal component. Nonadjacent channels
    # have zero correlation, so an unbounded forest must form a long chain.
    rows = np.arange(64)
    signals = [1. - 2. * (rows & mask != 0) for mask in (1, 2, 4, 8, 16, 32)]
    signals.extend(signals[0] * signals[j] for j in range(1, 6))
    chunk = np.repeat(np.column_stack([a + b for a, b in zip(signals, signals[1:])]), 2, axis=0)
    chunk.view(np.uint64)[1:2 * len(SPECIAL_WORDS):2, 0] = SPECIAL_WORDS
    values = np.vstack((chunk, chunk))
    options = dict(corr_threshold=0.45, enable_fallback=False, max_depth=depth)
    compressor = M2SCompressor(chunk_size=len(chunk), enable_router=False, **options)
    frames = list(compressor.iter_encode((values,), values.shape[1]))
    decoder = M2SCompressor()
    payload = b"".join(frames)
    _equal(values, decoder.decode(payload))

    _, parents = _frame_parents(frames[1], values.shape[1])
    assert _frame_parents(frames[2], values.shape[1])[1] == parents
    reference = build_correlation_graph(chunk, sketch=strided_sketch(chunk), **options)
    np.testing.assert_array_equal(parents, reference)
    max_raf = 0
    for col in range(values.shape[1]):
        chain = {col}
        parent = parents[col]
        while parent != -1:
            assert 0 <= parent < len(parents) and parent not in chain
            chain.add(parent)
            parent = parents[parent]
        source = _ReadCounter(payload)
        decoded, stats = decoder.decode_column_with_stats(source, col)
        _equal(values[:, col], decoded)
        _equal(values[:, col], decoder.decode_column(payload, col))
        assert stats["columns_decoded"] == 2 * len(chain)
        assert stats["read_amplification_factor"] == len(chain)
        assert stats["bytes_read"] == source.bytes_read
        max_raf = max(max_raf, stats["read_amplification_factor"])
    if depth:
        assert max_raf == depth + 1
    else:
        assert max_raf > 4 and parents.count(-1) == 1


@pytest.mark.parametrize("first_parent,second_parent", [(0, -1), (1, 0), (2, -1)])
def test_decode_rejects_invalid_parent_chains(first_parent, second_parent):
    values = np.arange(24., dtype=np.float64).reshape(12, 2)
    compressor = M2SCompressor(enable_mv=False, enable_router=False)
    payload = bytearray(compressor.encode(values))
    offset = _HEADER.size + _CHUNK.size
    for parent in (first_parent, second_parent):
        tag, flags, reserved, _, start, size = _DIRECTORY.unpack_from(payload, offset)
        _DIRECTORY.pack_into(payload, offset, PATH_A if parent != -1 else tag, flags, reserved, parent, start, size)
        offset += _DIRECTORY.size
    with pytest.raises(ValueError, match="reference"):
        compressor.decode(payload)
    with pytest.raises(ValueError, match="reference"):
        compressor.decode_column(payload, 0)


def test_unbounded_mst_respects_directional_residual_gate(monkeypatch):
    from m2s_compress.multivariate import correlation_graph

    values = np.repeat(np.arange(64., dtype=np.float64)[:, None], 5, axis=1)

    def residual_cost(sketch, anchor, target, path, rows, allow_zstd_residual):
        return 0. if target == anchor - 1 else float("inf")

    monkeypatch.setattr(correlation_graph, "_residual_cost", residual_cost)
    parents = build_correlation_graph(values, sketch=values, max_depth=0, enable_fallback=True)
    np.testing.assert_array_equal(parents, [1, 2, 3, 4, -1])


def test_adaedge_live_bandwidth_round_trip():
    router = AdaEdgeMABRouter()
    compressor = M2SCompressor(router=router, chunk_size=128)
    signals = _signals()
    values = np.column_stack((signals["special"], signals["noise"][:321],
                              signals["industrial"][:321]))
    chunks = np.array_split(values, [128, 256])
    encoder = compressor.iter_encode(chunks, values.shape[1])
    frames = [next(encoder)]
    for bandwidth in (0.5, 200, 1):
        compressor.set_bandwidth_mbps(bandwidth)
        assert router.bandwidth_bytes_per_sec == bandwidth * 125_000
        frames.append(next(encoder))
    frames.extend(encoder)
    _equal(values, M2SCompressor().decode(b"".join(frames)))


def test_adaedge_reprices_discounted_observations():
    router = AdaEdgeMABRouter(gamma=0.95, c=0)
    for name in CANDIDATES:
        assert router.select(None) == name
        size, seconds = {"alp": (30, .001), "zstd": (80, .00001)}.get(name, (100, .001))
        router.update(name, None, seconds, size, 100)
    router.set_bandwidth_mbps(0.1)
    assert router.select(None) == "alp"
    router.set_bandwidth_mbps(100)
    assert router.select(None) == "zstd"


def test_btrblocks_sketch_round_trip():
    class RecordingSampler(BtrBlocksSamplerRouter):
        def select(self, features, *, sketch=None):
            seen.append(sketch.copy())
            return super().select(features, sketch)

    signals = _signals()
    values = np.column_stack((signals["special"], signals["noise"][:321]))
    seen = []
    compressor = M2SCompressor(router=RecordingSampler(), enable_mv=False)
    _equal(values, M2SCompressor().decode(compressor.encode(values)))
    for received, column in zip(seen, values.T, strict=True):
        _equal(strided_sketch(column), received)
    assert compressor.stats["route_s"] > 0


def test_iotdb_lodo_round_trip():
    signals = _signals()
    training = np.column_stack((signals["industrial"], signals["noise"], signals["wave"]))
    target = np.column_stack((signals["special"], signals["industrial"][:321]))
    table = build_iotdb_training_table({"train": training, "target": target}, chunk_size=len(training))
    tree = fit_iotdb_tree_lodo(table, "target")
    reference = fit_iotdb_tree(training)
    features = extract_chunk_features(target).T
    router = IoTDBStaticTreeRouter(tree)
    np.testing.assert_array_equal(tree.tree_.threshold, reference.tree_.threshold)
    np.testing.assert_array_equal([router.select(row) for row in features], reference.predict(features))
    compressor = M2SCompressor(router=router)
    _equal(target, M2SCompressor().decode(compressor.encode(target)))


def test_custom_router_single_argument_select():
    class LegacyRouter(BtrBlocksSamplerRouter):
        def select(self, features):
            return "lz4"

    values = _signals()["special"][:, None]
    compressor = M2SCompressor(router=LegacyRouter())
    _equal(values, M2SCompressor().decode(compressor.encode(values)))
    assert compressor.stats["codec_selection_counts"] == {"lz4": 1}


@pytest.mark.parametrize("word", [0, 1 << 63, 0x7ff8000000012345, 0xfff0000000000013])
def test_const_rle_constant_words(word):
    values = np.full(64, word, dtype=np.uint64).view(np.float64)
    payload = try_const_rle_encode(values)
    assert payload == b"\x00" + word.to_bytes(8, "little")
    _equal(values, decode_const_rle(payload, len(values)))
    compressor = M2SCompressor()
    frame = compressor.encode(values[:, None])
    assert compressor.stats["codec_selection_counts"] == {"const_rle": 1}
    _equal(values[:, None], M2SCompressor().decode(frame))
    _equal(values, M2SCompressor().decode_column(frame, 0))


def test_const_rle_runs_bypass_and_fixed_codec():
    words = np.array([0, 1 << 63, 1, 0x7ff0000000000000, 0x7ff8000000012345], dtype=np.uint64)
    values = np.repeat(words, [70000, 35, 19, 57, 32]).view(np.float64)
    payload = try_const_rle_encode(values)
    assert len(payload) == 61 and payload[0] == 1
    assert payload[1:3] == b"\xff\xff"
    _equal(values, decode_const_rle(payload, len(values)))
    for invalid in (payload[:-1], payload + bytes(10), b"\x03", b"\x01" + bytes(10)):
        with pytest.raises(ValueError):
            decode_const_rle(invalid, len(values))
    assert try_const_rle_encode(np.arange(128.)) is None
    assert try_const_rle_encode(np.repeat([1., 2.], 7)) is None
    assert len(try_const_rle_encode(np.repeat(np.arange(51.), [20] * 50 + [24]))) == 511
    assert try_const_rle_encode(np.repeat(np.arange(52.), [19] * 51 + [55])) is None
    for options in (dict(enable_const_rle=False), dict(enable_router=False, fixed_codec="alp")):
        compressor = M2SCompressor(**options)
        encoded = compressor.encode(values[:64, None])
        assert "const_rle" not in compressor.stats["codec_selection_counts"]
        _equal(values[:64, None], compressor.decode(encoded))


def test_true_adjacent_sketch_keeps_strided_global_distribution():
    values = np.repeat(np.arange(64., dtype=np.float64), 16)
    sampled = extract_features(strided_sketch(values), sampled=True)
    adjacent = extract_features(values)
    assert sampled.repeat_rate == 0 and sampled.diff_bitwidth == 2
    assert adjacent.repeat_rate == 1 and adjacent.diff_bitwidth == 0 and adjacent.xor_lz_ratio == 1
    assert adjacent[:2] == sampled[:2] and adjacent.byte_entropy == sampled.byte_entropy
    np.testing.assert_allclose(extract_chunk_features(values[:, None])[:, 0], adjacent, atol=1e-14)

    # Every 16th value is identical, but its immediate neighbor is distinct.
    steps = np.tile(np.arange(16.), 64)
    assert extract_features(strided_sketch(steps), sampled=True).repeat_rate == 1
    assert extract_features(steps).repeat_rate == 0
    assert extract_chunk_features(steps[:, None])[2, 0] == 0


@pytest.mark.parametrize("path,mode", [(PATH_A, 0), (PATH_A, 1), (PATH_A, 2), (PATH_A, 3),
                                       (PATH_B, 0), (PATH_B, 1), (PATH_B, 2),
                                       (PATH_B, 3), (PATH_B, 4)])
def test_mv_residual_sub_modes(path, mode):
    n = 1024
    row = np.arange(n)
    if mode == 0:
        offsets = row % 2 if path == PATH_A else np.zeros(n, dtype=np.int64)
    elif mode == 1:
        offsets = np.repeat([0, 512, 32768, -8192] * 2, 128)
    elif mode == 2 or mode == 4:
        offsets = row
    elif path == PATH_B:
        offsets = np.repeat([0, 512, 32768, -8192] * 2, 128)
    else:
        offsets = np.tile(np.random.default_rng(145).integers(-30000, 30000, 32), 32)
    anchor = np.zeros(n)
    target = (offsets.astype(np.float64) if path == PATH_A else
              (offsets.astype(np.uint64) + np.uint64(0x3ff0000000000000)).view(np.float64))
    header = 17 if path == PATH_A else 16
    _, payload = encode_residual(anchor, target, path, allow_zstd_residual=path == PATH_A or mode >= 3)
    assert payload[header] == mode
    _equal(target, decode_residual(anchor, payload, path))
    with pytest.raises(ValueError):
        decode_residual(anchor, payload[:header] + b"\xff" + payload[header + 1:], path)
    with pytest.raises(ValueError):
        decode_residual(anchor, payload[:-1], path)
    root = try_const_rle_encode(anchor)
    v4 = (_HEADER.pack(b"M2S\x04", 2) + _CHUNK.pack(n, len(root) + len(payload)) +
          _DIRECTORY.pack(12, 0, 0, -1, 0, len(root)) +
          _DIRECTORY.pack(path, 0, 0, 0, len(root), len(payload)) + root + payload + _ROWS.pack(0))
    decoder = M2SCompressor()
    _equal(np.column_stack((anchor, target)), decoder.decode(v4))
    _equal(target, decoder.decode_column(v4, 1))
    root = get_codec("alp").encode(anchor)
    v3 = (_HEADER.pack(b"M2S\x03", 2) + _ROWS.pack(n) +
          _COLUMN.pack(_CODEC_IDS.index("alp"), -1, len(root)) + root +
          _COLUMN.pack(path, 0, len(payload)) + payload + _ROWS.pack(0))
    _equal(np.column_stack((anchor, target)), decoder.decode(v3))
    _equal(target, decoder.decode_column(v3, 1))
    if mode == 0:
        root = get_codec("alp").encode(anchor)
        legacy = payload[:header] + payload[header + 1:]
        frame = (_HEADER.pack(b"M2S\x02", 2) + _ROWS.pack(n) +
                 _COLUMN.pack(_CODEC_IDS.index("alp"), -1, len(root)) + root +
                 _COLUMN.pack(path, 0, len(legacy)) + legacy + _ROWS.pack(0))
        decoder = M2SCompressor()
        _equal(np.column_stack((anchor, target)), decoder.decode(frame))
        _equal(target, decoder.decode_column(frame, 1))


@pytest.mark.parametrize("preset,alpha,gamma,cache,objective", [
    ("greedy", 0., 1., False, "cr"),
    ("slow_decay", .03, .995, False, "cr"),
    ("column_cache", .03, .99, True, "cr"),
    ("dual_cost", .03, .99, True, "e2e"),
])
def test_sprint_router_presets(preset, alpha, gamma, cache, objective):
    values = _correlated()
    compressor = M2SCompressor(router_mode=preset, chunk_size=128)
    router = compressor.router
    assert (router.alpha_ucb, router.gamma, router.probe_every, router.objective) == (alpha, gamma, 0, objective)
    assert (router.column_cache is not None) == cache
    _equal(values, compressor.decode(compressor.encode(values)))
    assert sum(compressor.stats["codec_selection_counts"].values()) == ((len(values) + 127) // 128) * values.shape[1]


def test_chunk_decay_is_independent_of_column_count():
    features = (1., 1, .1, .5, 16., 4.)
    routers = [HybridBanditRouter(enable_column_cache=False) for _ in range(2)]
    for router, channels in zip(routers, (7, 862)):
        for _ in range(4):
            router.begin_chunk()
            router.update("alp", features, 1e-5, 200, 4096)
            for _ in range(channels):
                router.select(features)
                router.update("zstd", features, 1e-5, 200, 4096)
    narrow, wide = routers
    assert narrow.steps != wide.steps
    assert narrow.chunk_step == wide.chunk_step == 4
    np.testing.assert_array_equal(narrow._A_inv[0], wide._A_inv[0])
    np.testing.assert_array_equal(narrow._size_arms[0], wide._size_arms[0])
    np.testing.assert_array_equal(narrow._cpu_arms[0], wide._cpu_arms[0])


def test_column_cache_checks_feature_drift_and_live_bandwidth(monkeypatch):
    features = (1., 1, .1, .5, 16., 4.)
    router = HybridBanditRouter()
    router.begin_chunk()
    router.update("elf", features, 1e-5, 200, 4096, column=0)
    original = router._context
    calls = []

    def record(features):
        calls.append(features)
        return original(features)

    monkeypatch.setattr(router, "_context", record)
    assert router.select(features, column=0) == "elf" and not calls
    router.select(features, column=1)
    assert len(calls) == 1
    router.select((.8, *features[1:]), column=0)
    assert len(calls) == 2
    router.set_bandwidth_mbps(14.1)
    router.select(features, column=0)
    assert len(calls) == 3


def test_dual_cost_reprices_above_100_mbps_and_cr_ignores_cpu():
    features = (1., 0, 0., 0., 0., 0.)
    router = HybridBanditRouter(objective="e2e", alpha_ucb=0, enable_column_cache=False)
    for name in CANDIDATES:
        for _ in range(40):
            size, cpu = (.2, .009) if name == "alp" else (.4, .001) if name == "lz4" else (.9, .003)
            router.update(name, features, cpu, size * 1e6, 1e6)
    for bandwidth, expected in ((.1, "alp"), (100., "alp"), (1000., "lz4"), (10_000., "lz4")):
        router.set_bandwidth_mbps(bandwidth)
        assert router.select(features) == expected
        assert router.cost(.001, 125_000, 1_000_000) == pytest.approx(.001 + 1 / bandwidth)
    router.objective = "cr"
    assert router.select(features) == "alp"


def test_gain_forest_keeps_high_repeat_and_constant_channels_independent():
    base = np.repeat(np.random.default_rng(161).integers(-100, 100, 64), 16).astype(float)
    repeated = 2. * base
    constant = np.full(len(base), 0x7ff8000000012345, dtype=np.uint64).view(np.float64)
    values = np.column_stack((base, repeated, constant))
    parents = build_correlation_graph(values, corr_threshold=.99)
    np.testing.assert_array_equal(parents, [-1, -1, -1])
    compressor = M2SCompressor(corr_threshold=.99)
    _equal(values, compressor.decode(compressor.encode(values)))
    assert compressor.stats["codec_selection_counts"]["const_rle"] == 1


@pytest.mark.parametrize("name", _CODEC_IDS)
def test_v4_native_fixed_codecs_on_arbitrary_words(name):
    rng = np.random.default_rng(738)
    words = rng.integers(0, 2**64, size=(137, 5), dtype=np.uint64)
    words[:len(SPECIAL_WORDS), 0] = SPECIAL_WORDS
    values = words.view(np.float64)
    codec = M2SCompressor(enable_mv=False, enable_router=False, fixed_codec=name, chunk_size=129)
    payload = codec.encode(values)
    assert payload[:4] == b"M2S\x04"
    _equal(values, codec.decode(payload))
    for j in range(values.shape[1]):
        _equal(values[:, j], codec.decode_column(payload, j))
        source = _ReadCounter(payload)
        column, stats = codec.decode_column_with_stats(source, j)
        _equal(values[:, j], column)
        assert stats["columns_decoded"] == 2 and stats["bytes_read"] == source.bytes_read


def test_v4_selective_decode_does_not_touch_unrelated_entries():
    values = np.broadcast_to(np.arange(8192, dtype=np.float64), (32, 8192)).copy()
    compressor = M2SCompressor(enable_mv=False)
    payload = bytearray(compressor.encode(values))
    directory = _HEADER.size + _CHUNK.size
    selected = 6103
    _, _, _, _, _, length = _DIRECTORY.unpack_from(payload, directory + selected * _DIRECTORY.size)
    payload[directory] = 255
    with pytest.raises(ValueError):
        compressor.decode(payload)
    expected_read = _HEADER.size + _CHUNK.size + _DIRECTORY.size + length + _ROWS.size
    for source in (payload, _ReadCounter(payload)):
        actual, stats = compressor.decode_column_with_stats(source, selected)
        _equal(values[:, selected], actual)
        assert stats["columns_decoded"] == 1
        assert stats["bytes_read"] == expected_read
        if hasattr(source, "bytes_read"):
            assert source.bytes_read == expected_read


def test_native_path_a_residual_gate_after_live_bandwidth_switch():
    anchor = np.repeat(np.arange(32) * 100_000., 32)
    residual = np.tile(np.random.default_rng(834).integers(-30_000, 30_000, 32), 32)
    values = np.column_stack((anchor, anchor + residual))
    codec = M2SCompressor(objective="e2e", enable_fallback=False, path_a_only=True,
                          enable_mv_bypass=False)
    stream = codec.iter_encode((values, values), 2)
    frames = [next(stream)]
    for bandwidth in (50, 100):
        codec.set_bandwidth_mbps(bandwidth)
        frame = next(stream)
        frames.append(frame)
        tag, _, _, parent, offset, _ = _DIRECTORY.unpack_from(frame, _CHUNK.size + _DIRECTORY.size)
        assert (tag, parent) == (PATH_A, 0)
        assert (frame[_CHUNK.size + 2 * _DIRECTORY.size + offset + 17] == 3) == (bandwidth == 50)
    frames.extend(stream)
    payload = b"".join(frames)
    _equal(np.vstack((values, values)), codec.decode(payload))
    _equal(np.tile(values[:, 1], 2), codec.decode_column(payload, 1))
    assert all(codec.stats[name] > 0 for name in ("graph_s", "fit_s", "pack_s"))
    assert sum(codec.stats[name] for name in ("graph_s", "fit_s", "pack_s")) <= codec.stats["mv_s"]


@pytest.mark.parametrize("depth", [1, None], ids=["star", "mst"])
def test_native_query_operators_on_special_words(depth):
    rows = np.arange(64)
    signals = [1. - 2. * (rows & mask != 0) for mask in (1, 2, 4, 8, 16, 32)]
    signals.extend(signals[0] * signals[j] for j in range(1, 6))
    chunk = np.repeat(np.column_stack([a + b for a, b in zip(signals, signals[1:])]), 2, axis=0)
    chunk.view(np.uint64)[1:2 * len(SPECIAL_WORDS):2, 0] = SPECIAL_WORDS
    values = np.vstack((chunk, chunk, chunk[:9]))
    values = np.column_stack((values, np.repeat([0., 1., 0.], [len(chunk), len(chunk), 9])))
    compressor = M2SCompressor(chunk_size=len(chunk), corr_threshold=0.45,
                               enable_fallback=False, max_depth=depth)
    stream = NativeQueryStream(compressor.encode(values))
    raw = NativeRawColumns(values, len(chunk))
    columns = np.arange(values.shape[1])

    shared = independent = max_depth = 0
    for i in range(stream.num_chunks):
        _, _, parents = stream.chunk_info(i, parents=True)
        for column in columns:
            chain_depth = 0
            while parents[column] >= 0:
                column = parents[column]
                chain_depth += 1
            max_depth = max(max_depth, chain_depth)
            independent += chain_depth + 1
        shared += len(columns)
    if depth == 1:
        assert max_depth == 1
    else:
        assert max_depth >= 4
    for reuse, expected_count in [(True, shared), (False, independent)]:
        actual, stats = stream.scan_cols(columns, reuse_anchors=reuse)
        _equal(actual, values.T)
        assert stats.cols_decoded == expected_count
        assert stats.cycles > 0 and stats.wall_s > 0
        actual, _ = stream.scan_cols([0, 3], 1, 3, reuse_anchors=reuse)
        _equal(actual, values[len(chunk):, [0, 3]].T)
        sums, sum_stats = stream.sum_cols(columns, reuse_anchors=reuse)
        _equal(sums, raw.sum_cols(columns)[0])
        assert sum_stats.cols_decoded == expected_count
        assert sum_stats.bytes_read == stats.bytes_read

    predicate, target = values.shape[1] - 1, 3
    for op, compare in enumerate((np.greater, np.greater_equal, np.less, np.less_equal)):
        mask = compare(values[:, predicate], 1 if op % 2 else .5)
        threshold = 1 if op % 2 else .5
        result, stats = stream.filter_sum(predicate, target, threshold, op)
        assert result == values[mask, target].sum()
        assert stats.rows_matched == mask.sum()
        assert stats.chunks_skipped == sum(
            not mask[start:start + len(chunk)].any() for start in range(0, len(values), len(chunk))
        )
    _, no_match = stream.filter_sum(predicate, target, 2.)
    _, filter_only = stream.scan_cols([predicate])
    assert no_match.chunks_skipped == 3 and no_match.rows_matched == 0
    assert no_match.cols_decoded == filter_only.cols_decoded
    assert no_match.bytes_read == filter_only.bytes_read
    same, same_stats = stream.filter_sum(predicate, predicate, .5)
    assert same == len(chunk)
    assert same_stats.cols_decoded == filter_only.cols_decoded
    assert same_stats.bytes_read == filter_only.bytes_read
    special, _ = stream.filter_sum(predicate, 0, .5)
    assert np.isnan(special)

    point_rows = np.r_[np.arange(len(chunk)), len(chunk), len(values) - 1]
    point_cols = np.r_[np.zeros(len(chunk), dtype=int), 4, 5]
    _equal(stream.point_batch(point_rows, point_cols)[0], values[point_rows, point_cols])
    _equal(raw.point_batch(point_rows, point_cols)[0], values[point_rows, point_cols])
    _equal(stream.slice(1, len(values) - 3, 0)[0], values[1:-3, 0])
    _equal(raw.slice(1, len(values) - 3, 0)[0], values[1:-3, 0])
    assert stream.slice(len(values), len(values), 0)[0].size == 0


@pytest.mark.parametrize("codec", ["alp", "fpzip", "zstd", "routed"])
def test_native_parallel_losslessness_and_ordered_sums(codec):
    rng = np.random.default_rng(42)
    values = rng.integers(-10000, 10001, (1029, 8)).astype(np.float64) / 8
    values[:, 1] = values[:, 0] + 1.25
    values.view(np.uint64)[::19, 7] = np.resize(SPECIAL_WORDS, len(values[::19]))
    options = {} if codec == "routed" else dict(fixed_codec=codec, enable_router=False, enable_mv=False)
    compressor = M2SCompressor(chunk_size=128, **options)
    sequential = compressor.encode(values)
    baseline = NativeQueryStream(sequential)
    raw = NativeRawColumns(values, 128)
    for threads in (1, 2, 4):
        payload, encode_stats = encode_parallel(values, compressor, threads)
        if threads == 1:
            assert payload == sequential
        stream = NativeQueryStream(payload)
        restored, decode_stats = stream.decode_parallel(threads)
        _equal(restored, values)
        assert encode_stats.cycles > 0 and decode_stats.cycles > 0
        assert decode_stats.cols_decoded == stream.num_chunks * values.shape[1]
        for columns in (np.arange(values.shape[1]), [1, 3, 6]):
            expected, _ = baseline.sum_cols(columns)
            _equal(stream.sum_parallel(columns, threads)[0], expected)
            _equal(raw.sum_parallel(columns, threads)[0], expected)
        _equal(raw.scan_parallel(threads=threads)[0], values.T)


def test_native_query_index_rejects_bad_framing():
    stream = M2SCompressor(chunk_size=4).encode(np.zeros((5, 2)))
    for invalid in (stream[:8], stream[:-1], stream + b"\0", b"M2S\x03" + stream[4:]):
        with pytest.raises(ValueError, match="invalid native query stream"):
            NativeQueryStream(invalid)


def test_path_b_modular_special_values():
    words = np.resize(SPECIAL_WORDS, 1024)
    anchor = np.roll(words, 1).view(np.float64)
    target = words.view(np.float64)
    for allow_zstd in (False, True):
        payload = encode_mv_b(anchor, target, allow_zstd_residual=allow_zstd)
        assert (payload[16] >= 3) == allow_zstd
        _equal(target, decode_mv_b(anchor, payload))


@pytest.mark.parametrize("dataset", ["SDRBench_S3D_11ch", "SDRBench_Miranda_16ch"])
def test_path_b_sdrbench_slice(dataset):
    file = Path(__file__).resolve().parents[1] / "data/raw/high_precision" / f"{dataset}.npz"
    if not file.is_file():
        pytest.skip(f"{dataset} unavailable")
    with np.load(file, allow_pickle=False) as archive:
        values = archive["data"][:1024]
    for j in range(1, values.shape[1]):
        for allow_zstd in (False, True):
            anchor, target = values[:, 0], values[:, j]
            payload = encode_mv_b(anchor, target, allow_zstd_residual=allow_zstd)
            _equal(target, decode_mv_b(anchor, payload))
    codec = M2SCompressor()
    _equal(values, codec.decode(codec.encode(values)))


@pytest.mark.parametrize("python_router", [False, True])
def test_chunk_mv_bypass_and_bandwidth_drop(python_router):
    base = np.random.default_rng(61).integers(0, 100000, 1024).astype(np.float64)
    values = base[:, None] + 3. * np.arange(128)
    router = HybridBanditRouter(objective="e2e") if python_router else None
    codec = M2SCompressor(objective="e2e", enable_mv_bypass=True, router=router)
    rates = [1000.] * 16 + [1.] * 4
    stream = codec.iter_encode([values] * len(rates), values.shape[1])
    frames = [next(stream)]
    bypassed = []
    for rate in rates:
        codec.set_bandwidth_mbps(rate)
        graph_before = codec.stats["graph_s"]
        frames.append(next(stream))
        stats = codec.last_chunk_stats
        bypassed.append(stats["mv_bypassed"])
        if stats["mv_bypassed"]:
            assert stats["mv_edge_activation_ratio"] == 0
            assert codec.stats["graph_s"] == graph_before
    assert bypassed[:2] == [0, 1]
    assert bypassed[16] == 0
    assert codec.last_chunk_stats["mv_edge_activation_ratio"] > 0
    frames.extend(stream)
    for chunk in codec.iter_decode(b"".join(frames)):
        _equal(values, chunk)


def test_low_bandwidth_mv_gate_skips_expensive_initial_probe():
    # Use measured cost injection so process preemption cannot trigger the probe.
    router = HybridBanditRouter(objective="e2e")
    codec = M2SCompressor(objective="e2e", router=router)
    features = np.zeros(6)
    codec._mode_costs[0] = (.1, .001, 1, features, 1.)
    codec._gate_chunk = 2
    assert not codec._should_bypass(features, 10.)
    assert codec._should_bypass(features, 20.)


@pytest.mark.parametrize("mode", range(5))
def test_path_b_modes_on_correlated_float64(mode):
    rows = np.arange(1024)
    anchor = 20. + (rows % 3) / 1024
    blocks = np.repeat([0, 512, 32768, -8192] * 2, 128)
    offsets = (np.zeros_like(rows), blocks, rows, blocks, rows)[mode]
    target = (anchor.view(np.uint64) + offsets.astype(np.uint64)).view(np.float64)
    payload = encode_mv_b(anchor, target, allow_zstd_residual=mode >= 3)
    assert payload[16] == mode
    _equal(target, decode_mv_b(anchor, payload))


@pytest.mark.parametrize("python_router", [False, True])
def test_path_b_residual_gate_after_live_bandwidth_switch(python_router):
    rows = np.arange(1024, dtype=np.uint64)
    anchor = np.sin(rows / 100.)
    target = (anchor.view(np.uint64) + rows).view(np.float64)
    values = np.column_stack((anchor, target))
    router = HybridBanditRouter(objective="e2e") if python_router else None
    codec = M2SCompressor(objective="e2e", router=router, enable_fallback=False,
                          enable_mv_bypass=False)
    stream = codec.iter_encode((values, values), 2)
    frames = [next(stream)]
    for rate, mode in ((50, 4), (100, 2)):
        codec.set_bandwidth_mbps(rate)
        frame = next(stream)
        frames.append(frame)
        tag, _, _, parent, offset, _ = _DIRECTORY.unpack_from(frame, _CHUNK.size + _DIRECTORY.size)
        assert (tag, parent) == (PATH_B, 0)
        assert frame[_CHUNK.size + 2 * _DIRECTORY.size + offset + 16] == mode
    frames.extend(stream)
    _equal(np.vstack((values, values)), codec.decode(b"".join(frames)))


@pytest.mark.parametrize("python_router", [False, True])
def test_zone_map_roundtrip_and_zero_decode(python_router):
    n = 32
    values = np.zeros((5 * n, 2))
    values[:, 1] = np.arange(len(values))
    values[:n, 0] = np.nextafter(1., 2.)
    values[n:2*n, 0] = np.finfo(float).max
    values[2*n:3*n, 0] = 0.
    values[2*n, 0] = np.inf
    values[3*n:4*n, 0] = np.nextafter(0., 1.)
    values[3*n, 0] = -0.
    values[-len(SPECIAL_WORDS):, 0] = SPECIAL_WORDS.view(np.float64)
    router = HybridBanditRouter() if python_router else None
    codec = M2SCompressor(chunk_size=n, enable_zone_map=True, router=router)
    payload = codec.encode(values)
    assert payload.startswith(b"M2S\x05")
    _equal(codec.decode(payload), values)
    for source in (payload, io.BytesIO(payload)):
        _equal(codec.decode_column(source, 0), values[:, 0])
    stream = NativeQueryStream(payload)
    _equal(stream.scan_cols([0])[0][0], values[:, 0])
    _equal(stream.point_batch([0, 2*n, 3*n], [0, 0, 0])[0], values[[0, 2*n, 3*n], 0])
    _equal(stream.slice(n-2, n+4, 0)[0], values[n-2:n+4, 0])
    _equal(stream.decode_parallel(4)[0], values)
    for op, compare in enumerate((np.greater, np.greater_equal, np.less, np.less_equal)):
        for threshold in (0., 1., np.finfo(float).max, np.inf):
            with np.errstate(invalid="ignore"):
                expected = values[compare(values[:, 0], threshold), 1].sum()
            total, stats = stream.filter_sum(0, 1, threshold, op)
            assert total == expected
            assert stats.chunks_skipped == stats.chunks_skipped_target + stats.chunks_pruned_zonemap
    clean = NativeQueryStream(codec.encode(values[:n]))
    total, stats = clean.filter_sum(0, 1, 2.)
    assert total == 0 and stats.chunks_pruned_zonemap == 1 and stats.cols_decoded == 0
    assert stats.bytes_read == 8 and stats.chunks_skipped_target == 0


def test_alp_stateful_roundtrip_and_independent_frames():
    rng = np.random.default_rng(41)
    values = rng.integers(-10000, 10000, 103 * 1024 + 19).astype(float) / 100
    values[97*1024:99*1024] = rng.normal(size=2*1024)
    values.view(np.uint64)[99*1024:99*1024 + len(SPECIAL_WORDS)] = SPECIAL_WORDS
    for reuse in (False, True):
        payload = alp_stateful_encode_chunks(values, reuse=reuse)
        _equal(alp_stateful_decode_chunks(payload, len(values)), values)
        offset = 0
        for first in range(0, len(values), 1024):
            width = int.from_bytes(payload[offset:offset + 4], "little")
            frame = payload[offset:offset + 4 + width]
            expected = values[first:first + 1024]
            _equal(alp_stateful_decode_chunks(frame, len(expected)), expected)
            offset += len(frame)
        assert offset == len(payload)


def test_parallel_warm_start_preserves_correlated_cr():
    rng = np.random.default_rng(37)
    anchor = rng.integers(0, 10000, 48 * 1024) / 100.
    values = anchor[:, None] + np.arange(40)[None, :] * .25
    codec = M2SCompressor(enable_zone_map=True)
    baseline, _ = encode_parallel(values, codec, 1)
    for threads in (4, 8):
        payload, _ = encode_parallel(values, codec, threads)
        _equal(NativeQueryStream(payload).decode_parallel(threads)[0], values)
        assert abs(len(baseline) / len(payload) - 1) < .02


@pytest.mark.parametrize("layout", ["raw", "v4", "v5"])
def test_file_queries_bitexact_and_pread_counts(tmp_path, layout):
    n = 64
    values = np.column_stack((np.repeat([1., 3., 0.], n), np.arange(3*n, dtype=float)))[:-3]
    values[::31, 1] = -0.
    path = tmp_path / "columns.bin"
    raw = layout == "raw"
    if raw:
        data = b"".join(values[i:i+n].T.tobytes() for i in range(0, len(values), n))
    else:
        data = M2SCompressor(chunk_size=n, enable_zone_map=layout == "v5").encode(values)
    with path.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    file = NativeFileQueryStream(path, *values.shape, raw=raw, chunk_size=n)
    projected, stats = file.scan_cols([1, 0, 1], drop_page_cache=True)
    _equal(projected, values[:, [1, 0, 1]].T)
    assert stats.pread_calls > 0 and stats.pread_bytes == stats.bytes_read
    for op, compare in enumerate((np.greater, np.greater_equal, np.less, np.less_equal)):
        total, stats = file.filter_sum(0, 1, 2., op, drop_page_cache=True)
        assert total == values[compare(values[:, 0], 2.), 1].sum()
        assert stats.pread_calls > 0 and stats.pread_bytes == stats.bytes_read
    total, stats = file.filter_sum(0, 1, 4.)
    assert total == 0
    if layout == "v5":
        assert stats.chunks_pruned_zonemap == 3 and stats.cols_decoded == 0
        assert stats.pread_calls == 8 and stats.pread_bytes == 8 + 3*16 + 4
    else:
        assert stats.chunks_skipped_target == 3 and stats.chunks_pruned_zonemap == 0


@pytest.mark.parametrize("special", [False, True])
def test_fpzip2d_bitexact(special):
    from m2s_compress.codecs.native_bridge import fpzip2d_decode, fpzip2d_encode

    axis = np.arange(512, dtype=np.float64)
    values = (axis[:, None] + np.arange(8) / 8) / 32
    if special:
        values.view(np.uint64).flat[100:100 + len(SPECIAL_WORDS)] = SPECIAL_WORDS
    payload = fpzip2d_encode(values)
    assert payload[0] == 1
    _equal(values, fpzip2d_decode(payload, *values.shape))
    with pytest.raises(ValueError):
        fpzip2d_decode(payload, *values.shape[::-1])


def test_q5_empty_filter_with_decoded_target_ancestor(tmp_path):
    anchor = np.arange(64, dtype=float)
    values = np.column_stack((anchor, anchor * 2))
    codec = M2SCompressor(enable_fallback=False, enable_router=False)
    payload = codec.encode(values)
    stream = NativeQueryStream(payload)
    np.testing.assert_array_equal(stream.chunk_info(0, parents=True)[2], [-1, 0])
    path = tmp_path / "ancestor.m2s"
    path.write_bytes(payload)
    for source in (stream, NativeFileQueryStream(path, *values.shape)):
        for target in (0, 1):
            result, stats = source.filter_sum(1, target, 150.)
            assert result == 0
            assert stats.cols_decoded == 2
            assert stats.chunks_pruned_zonemap == 0
            assert stats.chunks_without_target_request == 1
            assert stats.chunks_target_already_decoded_as_ancestor == 1
            assert stats.chunks_target_payload_actually_avoided == 0


@pytest.mark.parametrize("options", [
    dict(enable_mv=False, enable_router=False, fixed_codec="alp"),
    dict(enable_mv=False, enable_router=False, fixed_codec="zstd"),
    dict(enable_mv=False),
    dict(max_depth=1),
    dict(max_depth=0),
], ids=["ALP", "Zstd", "Uni", "Star", "MST"])
def test_equivalent_zone_map_formats(tmp_path, options):
    n = 64
    axis = np.arange(4 * n, dtype=float)
    values = np.column_stack((axis, axis * 2, axis + .25))
    values[15, 2] = -0.
    codec = M2SCompressor(chunk_size=n, **options)
    plain = codec.encode(values)
    payload = M2SCompressor(chunk_size=n, enable_zone_map=True, **options).encode(values)
    assert payload[:4] == b"M2S\x05"
    assert len(payload) - len(plain) == 4 * values.shape[1] * 8
    path = tmp_path / "zones.m2s"
    path.write_bytes(payload)
    expected = sum(map(float, values[values[:, 1] > 280., 2]))
    for source in (NativeQueryStream(payload), NativeFileQueryStream(path, *values.shape)):
        _equal(values.T, source.scan_cols([0, 1, 2])[0])
        result, stats = source.filter_sum(1, 2, 280.)
        assert result == expected
        assert stats.chunks_pruned_zonemap == 2
        assert stats.chunks_without_target_request == 0


@pytest.mark.parametrize("top_k", [0, 8, 16, 32])
@pytest.mark.parametrize("reuse_forest", [0, 1, 2])
def test_native_causal_controls_lossless(top_k, reuse_forest):
    n = 64
    rng = np.random.default_rng(3)
    anchor = rng.integers(0, 3000, size=n) / 4
    chunk = anchor[:, None] + np.arange(40) * .5
    values = np.tile(chunk, (9, 1))
    codec = M2SCompressor(chunk_size=n, top_k=top_k, reuse_forest=reuse_forest, enable_fallback=False)
    payload = codec.encode(values)
    _equal(values, codec.decode(payload))
    reused, rebuilt = (codec.stats[k] for k in ("forest_reused_chunks", "forest_rebuilt_chunks"))
    assert reused + rebuilt == 9
    assert reused == (7 if reuse_forest == 1 else 0)
    for warm_start in (0, 1):
        parallel, _ = encode_parallel(values, codec, 4, warm_start=warm_start)
        _equal(values, NativeQueryStream(parallel).decode_parallel(4)[0])


@pytest.mark.parametrize(("name", "shape"), [
    ("UCIHydraulic", (132300, 17)),
    ("UCIGasDrift", (13910, 128)),
    ("UCIHARInertial", (659136, 9)),
])
def test_new_uci_full_dataset_roundtrip(name, shape):
    from m2s_compress.datasets import RAW_DIR, RAW_FILES, benchmark_row_limit

    if not (RAW_DIR / RAW_FILES[name]).is_file():
        pytest.skip("raw CSV is missing")
    assert benchmark_row_limit(name, dict(max_rows_per_dataset=None, max_cells_per_dataset=None)) is None
    values = load_dataset(name, cache_dir=None)
    assert values.shape == shape
    codec = M2SCompressor()
    _equal(values, NativeQueryStream(codec.encode(values)).decode_parallel(4)[0])


@pytest.mark.parametrize("chunksize", (1024, 2048, 4096, 16384, 65536))
def test_granularity_bit_exact(chunksize):
    rows = np.arange(chunksize + 17)
    trend = np.round(np.sin(rows / 89) * 100, 2)
    values = np.column_stack([trend, 3 * trend, (rows % 91) / 10, trend.copy()])
    values[-len(SPECIAL_WORDS):, -1].view(np.uint64)[:] = SPECIAL_WORDS
    codec = M2SCompressor(chunk_size=chunksize, enable_zone_map=True)
    payload = codec.encode(values)
    assert NativeQueryStream(payload).num_chunks == 2
    _equal(values, codec.decode(payload))


def test_sparse_large_chunk_sketch_rejects_spurious_step_regime_edges():
    rows = 16384
    shared_regime = 100 * np.sin(np.arange(rows) // 128 / 9)
    independent_load = np.random.default_rng(71).integers(-16, 17, size=(rows, 64))
    values = np.round(shared_regime[:, None] + independent_load, 2)
    codec = M2SCompressor(chunk_size=rows)
    payload = codec.encode(values)
    independent = M2SCompressor(chunk_size=rows, enable_mv=False).encode(values)
    _equal(values, codec.decode(payload))
    # The old singleton estimator activated over 90% of eligible MV edges.
    assert codec.stats["mv_edge_activation_ratio"] < 0.15
    assert len(payload) <= len(independent)


def test_native_parallel_queries_one_thread():
    rows = np.arange(4099, dtype=np.float64)
    values = np.column_stack([rows, 2 * rows, rows % 11])
    payload = M2SCompressor(chunk_size=1024).encode(values)
    stream = NativeQueryStream(payload)
    decoded, _ = stream.decode_parallel(threads=1)
    _equal(values, decoded)
    columns = [2, 0]
    totals, _ = stream.sum_parallel(columns, threads=1)
    np.testing.assert_array_equal(totals, values[:, columns].sum(axis=0))


@pytest.mark.parametrize("enable_zone_map", [False, True])
def test_single_ffi_stream_encode_decode_matches_iter_exactly(enable_zone_map):
    rng = np.random.default_rng(2026)
    rows = 413
    base = rng.integers(-5000, 5000, size=(rows, 4)) / 100.0
    values = np.column_stack([
        base[:, 0],
        base[:, 0] * 1.5 - 3.25 + rng.integers(-3, 4, size=rows) / 100.0,
        base[:, 1] * np.pi,
        base[:, 1] * np.pi * 2.0 + 1e-6,
        np.full(rows, 42.0),
        base[:, 2],
    ])
    values[:len(SPECIAL_WORDS), -1].view(np.uint64)[:] = SPECIAL_WORDS

    kwargs = dict(chunk_size=128, enable_zone_map=enable_zone_map)
    stream_enc = M2SCompressor(**kwargs)
    iter_enc = M2SCompressor(**kwargs)
    stream_payload = stream_enc.encode(values)
    iter_payload = b"".join(iter_enc.iter_encode((values,), values.shape[1]))

    assert stream_payload == iter_payload
    for key in ("codec_selection_counts", "forest_reused_chunks", "forest_rebuilt_chunks"):
        assert stream_enc.stats[key] == iter_enc.stats[key]
    assert stream_enc.stats["mv_edge_activation_ratio"] == pytest.approx(
        iter_enc.stats["mv_edge_activation_ratio"]
    )
    assert stream_enc.last_chunk_stats == iter_enc.last_chunk_stats
    assert stream_enc.stats["encode_s"] > 0.0

    dec = M2SCompressor()
    expected = np.concatenate(list(M2SCompressor().iter_decode(stream_payload)), axis=0)
    for buf in (stream_payload, bytearray(stream_payload), memoryview(stream_payload)):
        actual = dec.decode(buf)
        _equal(values, actual)
        _equal(expected, actual)
        assert dec.stats["decode_s"] >= 0.0

    for bad in (stream_payload[:-1], stream_payload + b"\x00", stream_payload[:4] + b"\xff\xff\xff\xff" + stream_payload[8:]):
        with pytest.raises(ValueError):
            dec.decode(bad)


@pytest.mark.parametrize("shape", [(0, 5), (10, 0), (0, 0)])
def test_single_ffi_empty_shapes(shape):
    values = np.empty(shape, dtype=np.float64)
    enc = M2SCompressor(chunk_size=128)
    payload = enc.encode(values)
    iter_payload = b"".join(M2SCompressor(chunk_size=128).iter_encode((values,), shape[1]))
    assert payload == iter_payload
    decoded = M2SCompressor().decode(payload)
    assert decoded.shape == shape
    assert decoded.dtype == np.float64


def test_phase1_mv_a_b_and_elf_avx2_edge_cases():
    import ctypes

    # 1. Negative slope with anchor==0, intercept==0 -> must decode +0.0 (not -0.0) for et==0 and et>0,
    #    including under FE_DOWNWARD rounding mode.
    for scale in (1.0, 100.0):
        anchor = np.array([0.0, 1.0, -2.0, 3.0, 0.0, 5.0, -1.0, 0.0, 4.0], dtype=np.float64) / scale
        target = -2.0 * anchor  # target[0] is -0.0 in float; force exact +0.0 at anchor==0
        target[anchor == 0.0] = 0.0
        payload = encode_mv_a(anchor, target)
        _equal(target, decode_mv_a(anchor, payload))
        # Also test with explicit -0.0 patch at index 4
        patched = target.copy()
        patched[4] = -0.0
        _equal(patched, decode_mv_a(anchor, encode_mv_a(anchor, patched)))

    # Directed rounding (FE_DOWNWARD) check on all-zero MV-A column (fast-path + tail) and explicit -0.0 patch
    libm = ctypes.CDLL("libm.so.6")
    libm.fegetround.restype = ctypes.c_int
    libm.fesetround.argtypes = [ctypes.c_int]
    libm.fesetround.restype = ctypes.c_int
    FE_DOWNWARD = 0x400
    saved_round = libm.fegetround()
    zero_anchor = np.zeros(9, dtype=np.float64)
    zero_target = np.zeros(9, dtype=np.float64)
    zero_payload = encode_mv_a(zero_anchor, zero_target)
    neg_zero_target = zero_target.copy()
    neg_zero_target[4] = -0.0
    neg_zero_payload = encode_mv_a(zero_anchor, neg_zero_target)
    try:
        assert libm.fesetround(FE_DOWNWARD) == 0
        _equal(zero_target, decode_mv_a(zero_anchor, zero_payload))
        _equal(neg_zero_target, decode_mv_a(zero_anchor, neg_zero_payload))
    finally:
        libm.fesetround(saved_round)

    # 2. Path A large-product (> 2^53) slow path, large-residual (> 2^50) slow path,
    #    patched DBL_MAX anchor (no Inf-Inf FE_INVALID), and NaN/-0.0 anchor fallback.
    rng = np.random.default_rng(77)
    # |x| up to ~2^44, slope=3 -> p=12288 -> |p|*|x| ~ 2^57 >> 2^53 (forces __int128_t slow path)
    huge_anchor = (rng.integers(-1 << 43, 1 << 43, size=37, dtype=np.int64)).astype(np.float64)
    huge_target = huge_anchor * 3.0 - 7.0
    _equal(huge_target, decode_mv_a(huge_anchor, encode_mv_a(huge_anchor, huge_target)))
    # Residuals exceeding 2^50 (forces scalar slow path via residuals_fit_50bit == false)
    wide_res_anchor = np.arange(1, 38, dtype=np.float64)
    wide_res_target = wide_res_anchor * 2.0 + np.where(np.arange(37) % 2 == 0, float(1 << 51), float(-(1 << 51)))
    _equal(wide_res_target, decode_mv_a(wide_res_anchor, encode_mv_a(wide_res_anchor, wide_res_target)))
    # Patched DBL_MAX anchor with nonzero decimal scale (must not raise FE_INVALID or corrupt patch)
    dblmax_anchor = np.arange(17, dtype=np.float64) / 100.0
    dblmax_target = dblmax_anchor * 2.0 + 0.5
    dblmax_anchor[3] = np.finfo(np.float64).max
    dblmax_target[3] = 42.25
    _equal(dblmax_target, decode_mv_a(dblmax_anchor, encode_mv_a(dblmax_anchor, dblmax_target)))
    nan_anchor = np.arange(37, dtype=np.float64) / 10.0
    nan_anchor[5] = np.nan
    nan_anchor[11] = -0.0
    nan_target = nan_anchor * 2.0 + 1.5
    nan_target[5] = 99.25
    nan_target[11] = -3.75
    _equal(nan_target, decode_mv_a(nan_anchor, encode_mv_a(nan_anchor, nan_target)))

    # 3. Path B AVX2 vector & tail across special IEEE-754 words + FMA-sensitive contraction case
    for n in (1, 3, 4, 7, 15, 17, 129):
        a = rng.normal(size=n)
        t = a * -1.7320508 + 0.123456789 + rng.normal(scale=1e-4, size=n)
        k = min(n, len(SPECIAL_WORDS))
        a[:k].view(np.uint64)[:] = SPECIAL_WORDS[:k]
        t[-k:].view(np.uint64)[:] = SPECIAL_WORDS[:k]
        _equal(t, decode_mv_b(a, encode_mv_b(a, t)))
    # Contraction-sensitive values: (1 + 2^-27) * (1 - 2^-27) + (-1) differs under FMA vs separate mul+add
    fma_a = np.full(13, 1.0 - 2.0 ** -27, dtype=np.float64)
    fma_a[0] = 0.0
    fma_t = (1.0 + 2.0 ** -27) * fma_a - 1.0
    _equal(fma_t, decode_mv_b(fma_a, encode_mv_b(fma_a, fma_t)))

    # 4. Elf FastMsbReader & decimal_position across exact powers of 10 and boundaries
    elf = get_codec("elf")
    powers = np.array([10.0 ** e for e in range(-22, 23)] + [-10.0 ** e for e in range(-12, 13)], dtype=np.float64)
    mixed = np.concatenate([
        powers,
        powers * (1.0 - 1e-15),
        powers * (1.0 + 1e-15),
        SPECIAL_WORDS.view(np.float64),
        rng.normal(size=257),
    ])
    for n in (1, 2, 7, 63, len(mixed)):
        sub = mixed[:n]
        _equal(sub, elf.decode(elf.encode(sub), n))

    # 5. AVX2 unshuffle8 across odd and block-boundary lengths
    for codec_name in ("shuffle_zstd", "delta_shuffle_zstd"):
        codec = get_codec(codec_name)
        for n in (1, 7, 15, 16, 17, 31, 32, 33, 257):
            sub = mixed[:n]
            _equal(sub, codec.decode(codec.encode(sub), n))

    # 6. Multi-child star anchor caching + QueryWorkspace reuse_anchors=True/False with topology & stats assertions
    rows = 1152
    root_int = rng.integers(-500000, 500000, size=rows)
    cols = [root_int / 100.0] + [(root_int * (k + 1) + rng.integers(-2, 3, size=rows)) / 100.0 for k in range(15)]
    mat = np.column_stack(cols)
    enc = M2SCompressor(chunk_size=512)
    stream_bytes = enc.encode(mat)
    assert enc.stats["codec_selection_counts"]["mv_a"] >= 40
    _equal(mat, M2SCompressor().decode(stream_bytes))
    qs = NativeQueryStream(stream_bytes)
    parents0 = qs.chunk_info(0, parents=True)[2]
    assert np.count_nonzero(parents0 >= 0) >= 12
    query_cols = [1, 3, 5, 7, 9, 11, 13, 15]
    scanned_reuse, stats_reuse = qs.scan_cols(query_cols, reuse_anchors=True)
    scanned_noreuse, stats_noreuse = qs.scan_cols(query_cols, reuse_anchors=False)
    _equal(mat[:, query_cols].T, scanned_reuse)
    _equal(mat[:, query_cols].T, scanned_noreuse)
    assert stats_reuse.cols_decoded < stats_noreuse.cols_decoded
    sum_cols = [2, 4, 6, 8, 10]
    expected_sum, _ = NativeRawColumns(mat, chunk_size=512).sum_cols(sum_cols)
    sum_reuse, sum_stats_reuse = qs.sum_cols(sum_cols, reuse_anchors=True)
    sum_noreuse, sum_stats_noreuse = qs.sum_cols(sum_cols, reuse_anchors=False)
    np.testing.assert_array_equal(sum_reuse, expected_sum)
    np.testing.assert_array_equal(sum_noreuse, expected_sum)
    assert sum_stats_reuse.cols_decoded < sum_stats_noreuse.cols_decoded


def test_phase2_gemm_forest_and_persistent_thread_pool():
    import ctypes

    rng = np.random.default_rng(2027)
    # 73 columns (exercises 32x32 tiles + non-multiple-of-32/4/2 tails, plus constant and sampled NaN columns)
    rows = 519
    cols = 73
    base = rng.integers(-200000, 200000, size=(rows, 8))
    mat = np.empty((rows, cols), dtype=np.float64)
    for j in range(cols):
        if j in (5, 37, 72):
            mat[:, j] = 12.34  # constant zero-variance column
        elif j in (11, 41):
            mat[:, j] = base[:, j % 8] / 100.0
            mat[0, j] = np.nan   # row 0 & row 8 are directly sampled in 256-row strided sketch (stride 4)
            mat[8, j] = np.inf
        else:
            mat[:, j] = (base[:, j % 8] * (1 + (j % 5)) + rng.integers(-3, 4, size=rows)) / 100.0

    # 1. Verify build_corr_forest (row-major) matches NativeChunkEngine (transposed + GEMM + lazy decimal)
    codec = M2SCompressor(chunk_size=256)
    payload = codec.encode(mat)
    _equal(mat, codec.decode(payload))
    qs = NativeQueryStream(payload)
    parents_engine = qs.chunk_info(0, parents=True)[2]
    chunk0 = mat[:256]
    parents_direct = build_correlation_graph(chunk0, features=extract_chunk_features(chunk0))
    np.testing.assert_array_equal(parents_engine, parents_direct)

    # 2. 49-row exact division regression (49 * (1/49) != 1.0 in IEEE-754, must use best / double(count))
    for n_rows in (48, 49, 50):
        alt = np.where(np.arange(n_rows) % 2 == 0, 1000.0, 1063.0)
        pair = np.column_stack([alt, alt])
        eng = M2SCompressor(chunk_size=n_rows, corr_threshold=0.9, delta=0.1, enable_fallback=True)
        p49 = eng.encode(pair)
        _equal(pair, eng.decode(p49))
        p_eng = NativeQueryStream(p49).chunk_info(0, parents=True)[2]
        p_row = build_correlation_graph(pair, features=extract_chunk_features(pair),
                                        corr_threshold=0.9, delta=0.1, enable_fallback=True)
        np.testing.assert_array_equal(p_eng, p_row)
        np.testing.assert_array_equal(p_eng, [-1, -1])

    # 3. Persistent ThreadPool determinism across varying thread counts (1, 2, 4, 8) + QueryStats stability
    expected_sum, _ = NativeRawColumns(mat, chunk_size=256).sum_cols([0, 5, 11, 36, 72])
    ref_bytes, ref_cols = None, None
    for threads in (4, 8, 2, 1, 4):
        ep, _ = encode_parallel(mat, M2SCompressor(chunk_size=256), threads, warm_start=True)
        pqs = NativeQueryStream(ep)
        dec, d_stats = pqs.decode_parallel(threads)
        _equal(mat, dec)
        s_out, s_stats = pqs.sum_parallel([0, 5, 11, 36, 72], threads)
        np.testing.assert_array_equal(s_out, expected_sum)
        if threads == 1:
            ref_bytes, ref_cols = d_stats.bytes_read, d_stats.cols_decoded
    _, d_stats_4 = qs.decode_parallel(4)
    _, d_stats_1 = qs.decode_parallel(1)
    assert d_stats_4.bytes_read == d_stats_1.bytes_read
    assert d_stats_4.cols_decoded == d_stats_1.cols_decoded

    # 4. Floating-point environment propagation across persistent workers (FE_UPWARD -> FE_TONEAREST)
    libm = ctypes.CDLL("libm.so.6")
    libm.fegetround.restype = ctypes.c_int
    libm.fesetround.argtypes = [ctypes.c_int]
    libm.fesetround.restype = ctypes.c_int
    FE_UPWARD = 0x800
    saved_round = libm.fegetround()
    dec_root = rng.integers(-50000, 50000, size=1024)
    dec_mat = np.column_stack([dec_root / 100.0] + [(dec_root * (k + 1) + rng.integers(-2, 3, size=1024)) / 100.0 for k in range(7)])
    dec_mat = np.tile(dec_mat, (4, 1))
    dec_stream = M2SCompressor(chunk_size=256).encode(dec_mat)
    dec_qs = NativeQueryStream(dec_stream)
    raw_qs = NativeRawColumns(dec_mat, chunk_size=256)
    try:
        assert libm.fesetround(FE_UPWARD) == 0
        # Exercise workers under FE_UPWARD (raw sum succeeds; MV-A roundtrip rejects directed rounding cleanly)
        raw_qs.sum_parallel([0, 1], 4)
        with pytest.raises(ValueError):
            dec_qs.decode_parallel(4)
    finally:
        libm.fesetround(saved_round)
    # After restoring FE_TONEAREST, parallel decode & sums MUST remain 100% bit-exact (no stale worker MXCSR)
    expected_raw_sum, _ = raw_qs.sum_parallel([0, 1], 1)
    for _ in range(3):
        out_par, _ = dec_qs.decode_parallel(4)
        _equal(dec_mat, out_par)
        sum_par, _ = raw_qs.sum_parallel([0, 1], 4)
        np.testing.assert_array_equal(sum_par, expected_raw_sum)

    # 5. Single-chunk parallel_dynamic edge case & fork() child non-deadlock check
    single_chunk = mat[:128]
    ep1, _ = encode_parallel(single_chunk, M2SCompressor(chunk_size=256), 4, warm_start=False)
    dec1, _ = NativeQueryStream(ep1).decode_parallel(4)
    _equal(single_chunk, dec1)
    if hasattr(os, "fork"):
        pid = os.fork()
        if pid == 0:
            try:
                child_dec, _ = dec_qs.decode_parallel(4)
                ok = np.array_equal(dec_mat.view(np.uint64), child_dec.view(np.uint64))
                os._exit(0 if ok else 2)
            except BaseException:
                os._exit(3)
        _, status = os.waitpid(pid, 0)
        assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0


def test_phase3_normalized_drift_alp_cache_and_zstd_pregate():
    rng = np.random.default_rng(3031)
    # 1. Normalized forest-reuse drift: diff_bitwidth shifts by >0.5 bits across chunks
    #    (which previously blocked reuse because raw drift > 0.12), while normalized drift << 0.12.
    rows_per_chunk = 256
    cols = 40
    chunks = []
    for c in range(6):
        scale = 10000 + c * 4000
        root = rng.integers(-scale, scale, size=rows_per_chunk)
        block = np.column_stack(
            [root / 100.0] + [(root * (1 + (j % 4)) + rng.integers(-2, 3, size=rows_per_chunk)) / 100.0
                              for j in range(1, cols)]
        )
        chunks.append(block)
    mat = np.vstack(chunks)
    enc = M2SCompressor(chunk_size=rows_per_chunk)
    payload = enc.encode(mat)
    _equal(mat, enc.decode(payload))
    assert enc.stats["forest_reused_chunks"] >= 3
    assert enc.stats["forest_rebuilt_chunks"] >= 1

    # 2. Live NativeChunkEngine stateful ALP cache reuse vs reset(), special-word DecimalFOR,
    #    partial tail, and refresh boundary (32 chunks).
    from m2s_compress.codecs.native_bridge import NativeChunkEngine
    col_a = (np.arange(1024, dtype=np.float64) % 101)[:, None]
    col_b = (np.arange(1024, dtype=np.float64) % 7)[:, None]
    eng_cfg = (1, 10.0, 0.75, 0.02, 1, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 16)
    live_eng = NativeChunkEngine(*eng_cfg)
    live_eng.encode(col_a)
    warm_b, _ = live_eng.encode(col_b)
    live_eng.reset()
    reset_b, _ = live_eng.encode(col_b)
    fresh_b, _ = NativeChunkEngine(*eng_cfg).encode(col_b)
    assert reset_b == fresh_b
    assert warm_b != reset_b  # confirms cached (exp=16, fac=16) was actually reused before reset()
    # Special words injected into DecimalFOR + partial tail + >32 chunk refresh cycle
    col_special = col_a.copy()
    col_special[3, 0] = -0.0
    col_special[17, 0] = np.nan
    col_special[29, 0] = np.inf
    alp_seq = np.vstack([col_a] * 33 + [col_special, col_b[:137]])
    alp_enc = M2SCompressor(chunk_size=1024, enable_mv=False, enable_router=False, fixed_codec="alp")
    alp_payload = alp_enc.encode(alp_seq)
    _equal(alp_seq, alp_enc.decode(alp_payload))

    # 3. Zstd pre-gate on repeating MV-A, noisy MV-A, and consecutive-word MV-B (candidate 3 skipped, mode 4 wins)
    a = rng.integers(-100000, 100000, size=512) / 100.0
    rep_noise = np.tile(np.array([0, 0, 1, 1, -1, -1, 2, 2], dtype=np.int64), 64) / 100.0
    noisy_res = rng.integers(-50000, 50000, size=512) / 100.0
    _equal(a * 2.0 + rep_noise, decode_mv_a(a, encode_mv_a(a, a * 2.0 + rep_noise)))
    _equal(a * 2.0 + noisy_res, decode_mv_a(a, encode_mv_a(a, a * 2.0 + noisy_res)))
    zero_anchor = np.zeros(1024, dtype=np.float64)
    consec_target = (0x3ff0000000000000 + np.arange(1024, dtype=np.uint64)).view(np.float64)
    mvb_payload = encode_mv_b(zero_anchor, consec_target)
    assert len(mvb_payload) < 120  # mode 4 delta+zstd succeeds even when candidate 3 is pre-gated
    _equal(consec_target, decode_mv_b(zero_anchor, mvb_payload))

