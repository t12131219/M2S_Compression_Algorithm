from collections import Counter
import io
from itertools import product

import numpy as np
import pytest
import zstandard

from m2s_compress import M2SCompressor, make_c3_static_mcc
from m2s_compress.codecs.base import verify_lossless
from m2s_compress.codecs.general_codecs import CODEC_REGISTRY, get_codec
from m2s_compress.codecs.native_bridge import decode_mv_a, decode_mv_b, encode_mv_a, encode_mv_b
from m2s_compress.datasets import load_dataset, synthetic_drift
from m2s_compress.multivariate.correlation_graph import build_correlation_graph
from m2s_compress.multivariate.residual_transform import PATH_A, PATH_B, decode_residual, encode_residual
from m2s_compress.pipeline import _CODEC_IDS, _COLUMN, _HEADER, _ROWS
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
    compressor = M2SCompressor(objective="e2e")
    encoder = compressor.iter_encode(chunks, columns=values.shape[1])
    frames = [next(encoder)]
    assert compressor.last_chunk_stats is None
    counts = Counter()
    assert set(CANDIDATES) <= set(_CODEC_IDS)
    for chunk, bandwidth in zip(chunks, (.5, 10., 200., 1., 150.)):
        router = compressor.router
        steps = router.steps
        learned = router._response.copy()
        compressor.set_bandwidth_mbps(bandwidth)
        assert router.bandwidth_bytes_per_sec == bandwidth * 125_000
        assert router._network == min(1., bandwidth / 100)
        assert router.cost(.001, 125_000, chunk.nbytes) == pytest.approx(.001 + 1 / bandwidth)
        assert router.steps == steps
        np.testing.assert_array_equal(router._response, learned)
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
    assert router._network == 0.
    assert not router._cpu_offsets.any()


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
    parents = build_correlation_graph(values, **options)
    assert parents[0] == -1
    np.testing.assert_array_equal(parents[1:], np.zeros(127, dtype=np.int32))


def test_sherman_morrison_matches_discounted_design():
    router = HybridBanditRouter(gamma=0.98, probe_every=0)
    design = np.eye(8)
    ridge = 1.
    rng = np.random.default_rng(831)
    for _ in range(200):
        features = tuple(rng.uniform(size=6) * [1, 15, 1, 1, 64, 8])
        router.select(features)
        x, _ = router._context(features)
        if router.steps > 1:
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
    offset = _ROWS.size
    tags, parents = [], []
    for _ in range(columns):
        tag, parent, size = _COLUMN.unpack_from(frame, offset)
        tags.append(tag)
        parents.append(parent)
        offset += _COLUMN.size + size
    return tags, parents


def test_c3_static_mcc_freezes_path_a_edges_across_drift(monkeypatch):
    import m2s_compress.pipeline as pipeline

    rng = np.random.default_rng(63)
    x = rng.integers(-100, 100, 128).astype(np.float64)
    z = (x + rng.uniform(-1, 1, len(x))) * 1e100
    first = np.column_stack((x, x, z, rng.normal(size=len(x))))
    second = np.column_stack((z[::-1], rng.normal(size=len(x)), x, x))
    second.view(np.uint64)[:len(SPECIAL_WORDS), 1] = SPECIAL_WORDS
    values = np.vstack((first, second))
    compressor = make_c3_static_mcc(chunk_size=len(first))
    calls = []
    original = pipeline.build_correlation_graph

    def capture(chunk, *args, **kwargs):
        calls.append(chunk)
        return original(chunk, *args, **kwargs)

    monkeypatch.setattr(pipeline, "build_correlation_graph", capture)
    frames = list(compressor.iter_encode((first, second), values.shape[1]))
    assert len(calls) == 1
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
    compressor.encode(second)
    assert len(calls) == 2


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
    offset = _HEADER.size + _ROWS.size
    for parent in (first_parent, second_parent):
        tag, _, size = _COLUMN.unpack_from(payload, offset)
        _COLUMN.pack_into(payload, offset, PATH_A if parent != -1 else tag, parent, size)
        offset += _COLUMN.size + size
    with pytest.raises(ValueError, match="reference"):
        compressor.decode(payload)
    with pytest.raises(ValueError, match="reference"):
        compressor.decode_column(payload, 0)


def test_unbounded_mst_respects_directional_residual_gate(monkeypatch):
    from m2s_compress.multivariate import correlation_graph

    values = np.repeat(np.arange(64., dtype=np.float64)[:, None], 5, axis=1)

    def residual_cost(sketch, anchor, target, path, rows):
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
