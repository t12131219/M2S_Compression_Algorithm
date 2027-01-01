import json
from hashlib import sha256

import numpy as np
import pytest

from m2s_compress.codecs import paper_baselines_bridge as bridge
from m2s_compress.datasets import DATASETS, PAPER_SUITE_DATASETS, ROOT, load_dataset, load_paper_suite_dataset

BASELINES = [
    ("fastlanes", 1), ("fastlanes", 64), ("ndzip1d", 1), ("ndzip2d", 1),
    ("fpc", 1), ("spdp", 1), ("camel", 1),
]
pytestmark = pytest.mark.skipif(not bridge._LIBRARY.is_file(), reason="paper native library has not been built")


def round_trip(method, vectors, values):
    encoded = bridge.encode(method, values, vectors=vectors)
    decoded = bridge.decode(method, encoded.payload, values.shape, vectors=vectors)
    np.testing.assert_array_equal(decoded.view(np.uint64), values.view(np.uint64))
    assert len(encoded) == len(encoded.payload)
    return encoded


@pytest.mark.parametrize("method,vectors", BASELINES)
@pytest.mark.parametrize("rows,columns", [(1, 1), (1031, 17), (65537, 2)])
def test_ieee_words_and_tails(method, vectors, rows, columns):
    rng = np.random.default_rng(51)
    ieee = np.array([
        0x8000000000000000, 0, 0x7FF8123456789ABC, 0xFFF8000000001234,
        0x7FF0000000000123, 0x7FF0000000000000, 0xFFF0000000000000,
        1, 0x8000000000000001, 0x7FEFFFFFFFFFFFFF, 0xFFEFFFFFFFFFFFFF,
    ], dtype=np.uint64)
    normal = np.array([1.125, -6.179, 3.141592653589793, 2**53, -2**51, 65536.5, 20.0])
    values = np.resize(np.concatenate((ieee, normal.view(np.uint64))), (rows, columns))
    if rows > 1:
        values[1::7] = rng.bit_generator.random_raw(values[1::7].shape)
    round_trip(method, vectors, values.view(np.float64))


@pytest.mark.parametrize("method,vectors", BASELINES)
@pytest.mark.parametrize("dataset", ["PublicBI_MLB", "UCIMetroPT3", "UCIGasDynamic", "ETTh1"])
def test_real_slices(method, vectors, dataset):
    try:
        values = load_dataset(dataset, max_rows=2049, cache_dir=None)
    except FileNotFoundError:
        pytest.skip(f"{dataset} is not staged locally")
    round_trip(method, vectors, values)


def test_camel_escape_count():
    data = np.array([1., 1.25, 1.125, -0., np.inf, np.nan, 0.123456789,
                     70000., 70001., -4.25, -4.5]).reshape(-1, 1)
    encoded = round_trip("camel", 1, data)
    assert encoded.escape_count == 6


def test_camel_decimal_coding():
    values = np.arange(-999, 1000, dtype=np.float64).reshape(-1, 1) / 1000
    encoded = round_trip("camel", 1, values)
    assert encoded.escape_count == 0



def test_camel_java_first_value_saturation():
    data = np.array([-2147483648., -2147483647.]).reshape(-1, 1)
    assert round_trip("camel", 1, data).escape_count == 1


def test_ndzip2d_multiple_full_hypercubes_and_border():
    values = np.random.default_rng(23).bit_generator.random_raw((131, 129)).view(np.float64)
    round_trip("ndzip2d", 1, values)


def test_spdp_large_column_blocks():
    values = np.random.default_rng(24).uniform(size=((1 << 20) + 1, 1))
    round_trip("spdp", 1, values)


def test_fastlanes_uses_binary64_columns_for_normal_values():
    values = np.arange(1031, dtype=np.float64).reshape(-1, 1) / 10
    assert round_trip("fastlanes", 1, values).ieee_columns == 0


def test_staged_manifest():
    records = json.loads((ROOT / "configs/paper_suite_manifest.json").read_text())["datasets"]
    assert list(records) == list(PAPER_SUITE_DATASETS)
    assert len(DATASETS) == 18 and set(DATASETS).isdisjoint(records)
    for name, record in records.items():
        if not (ROOT / record["path"]).exists():
            continue
        values = load_paper_suite_dataset(name)
        assert list(values.shape) == record["shape"]
        assert values.dtype.str == record["dtype"]
        assert values.nbytes == record["raw_bytes"]
        assert sha256(memoryview(values).cast("B")).hexdigest() == record["sha256"]
