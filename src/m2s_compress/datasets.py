"""CSV datasets and the deterministic SyntheticDrift workload."""

import csv
from hashlib import sha256
from itertools import islice
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
RAW_FILES = {
    "ETTh1": "ETTh1.csv",
    "ETTm1": "ETTm1.csv",
    "ETTh2": "ETTh2.csv",
    "ETTm2": "ETTm2.csv",
    "Weather": "weather.csv",
    "ExchangeRate": "exchange_rate.csv",
    "NationalIllness": "national_illness.csv",
    "Electricity": "electricity.csv",
    "Traffic": "traffic.csv",
    "ElectricityLD": "../electricityloaddiagrams20112014/LD2011_2014.txt",
    "AppliancesEnergy": "energydata_complete.csv",
    "AirQualityUCI": "AirQualityUCI.csv",
    "BeijingAirQuality": "Beijing_air_quality_Aotizhongxin.csv",
    "JenaClimate": "jena_climate_2009_2016.csv",
    "UCIHydraulic": "uci_hydraulic.csv",
    "UCIGasDrift": "uci_gas_drift.csv",
    "UCIHARInertial": "uci_har_inertial.csv",
}
DATASETS = (*RAW_FILES, "SyntheticDrift")
PAPER_SUITE_DATASETS = (
    "PublicBI_MLB", "PublicBI_Arade", "PublicBI_Medicare1", "PublicBI_CMSprovider",
    "PublicBI_CommonGovernment", "UCIHouseholdPower", "UCIMetroPT3", "UCIGasDynamic",
)
# Standardized channel counts for the supplied datasets.
_CHANNEL_COUNTS = {
    "ETTh1": 7, "ETTm1": 7, "ETTh2": 7, "ETTm2": 7,
    "AppliancesEnergy": 28, "AirQualityUCI": 13, "BeijingAirQuality": 11,
    "JenaClimate": 14, "SyntheticDrift": 16, "Weather": 21, "ExchangeRate": 8,
    "UCIHydraulic": 17, "UCIGasDrift": 128, "UCIHARInertial": 9,
    "NationalIllness": 7, "Electricity": 321, "Traffic": 862, "ElectricityLD": 370,
}
_METADATA = {"", "date", "datetime", "time", "timestamp", "year", "month", "day",
             "hour", "minute", "second", "no", "index", "station", "wd"}


def _generate_drift(seed):
    rng = np.random.default_rng(seed)
    n, m = 4096, 16
    time = np.arange(n, dtype=np.float64)
    gains = np.linspace(0.75, 2.25, m)
    offsets = 3.0 * np.arange(m)

    trend = 32 + 6 * np.sin(time / 190) + np.cumsum(rng.normal(0, 0.025, n))
    industrial = np.round(trend[:, None] * gains + offsets + rng.normal(0, 0.012, (n, m)), 2)

    independent = np.cumsum(rng.normal(0, 0.25, (n, m)), axis=0) + offsets
    fault_at = 500 + 190 * np.arange(m)
    faults = (time[:, None] >= fault_at) * rng.uniform(-25, 25, m)
    decoupled = np.round(independent + faults, 2)

    noise = rng.standard_normal((n, m))

    carrier = np.sin(time / 37.1) + 0.17 * np.cos(time / 117.7)
    wave = carrier[:, None] * gains + 0.03 * np.cos(time[:, None] / 89.3 + offsets)
    return np.vstack((industrial, decoupled, noise, wave))


def synthetic_drift(seed=42, *, cache_dir=PROCESSED_DIR):
    if cache_dir is None:
        return _generate_drift(seed)
    cache_dir = Path(cache_dir)
    path = cache_dir / ("SyntheticDrift.npz" if seed == 42 else f"SyntheticDrift-{seed}.npz")
    if path.is_file():
        with np.load(path, allow_pickle=False) as cached:
            return np.ascontiguousarray(cached["values"], dtype=np.float64)
    result = _generate_drift(seed)
    cache_dir.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=cache_dir, suffix=".npz", delete=False) as temporary:
        temp_path = Path(temporary.name)
        try:
            np.savez_compressed(temporary, values=result)
            temporary.flush()
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)
    return result


def _load_csv(path, name, max_rows):
    errors = "replace" if name == "Weather" else "strict"
    with path.open(encoding="utf-8-sig", errors=errors, newline="") as source:
        header = source.readline()
    delimiter = ";" if header.count(";") > header.count(",") else ","
    header_names = next(csv.reader([header], delimiter=delimiter), [])
    decimal = "," if name == "AirQualityUCI" and delimiter == ";" else "."
    frame = pd.read_csv(path, sep=delimiter, decimal=decimal, nrows=max_rows,
                        encoding="utf-8-sig", encoding_errors=errors, skipinitialspace=True)
    channels = {}
    for index, column in enumerate(frame.columns):
        label = header_names[index] if index < len(header_names) else column
        normalized = re.sub(r"[^a-z0-9]", "", label.lower())
        if normalized in _METADATA or normalized.startswith(("datetime", "timestamp", "unnamed")):
            continue
        series = frame[column]
        if not pd.api.types.is_numeric_dtype(series):
            strings = series.astype("string").str.strip()
            if decimal == "," or name == "AirQualityUCI":
                strings = strings.str.replace(",", ".", regex=False)
            converted = pd.to_numeric(strings, errors="coerce")
            if (strings.notna() & converted.isna()).any():
                continue
            series = converted
        if series.notna().any():
            channels[column] = series
    if not channels:
        if frame.empty:
            # Infer a stable schema even when the caller requests zero rows.
            if max_rows == 0:
                return _load_csv(path, name, 1)[:0]
        raise ValueError(f"no numeric sensor channels in {path}")
    numeric = pd.DataFrame(channels).dropna(how="all")
    return np.ascontiguousarray(numeric.to_numpy(dtype=np.float64))


def _load_electricity_ld(path, max_rows):
    with path.open(encoding="utf-8-sig") as source:
        columns = len(next(csv.reader([source.readline()], delimiter=";"))) - 1

        def cells():
            for line in islice(source, max_rows):
                _, separator, sensors = line.partition(";")
                values = sensors.rstrip().split(";")
                if not separator or len(values) != columns:
                    raise ValueError(f"invalid ElectricityLD record in {path}")
                yield from (float(value.replace(",", ".")) for value in values)

        return np.fromiter(cells(), dtype=np.float64).reshape(-1, columns)


def benchmark_row_limit(name, config):
    """Return the benchmark row cap, aligned to chunks when the cell budget binds."""
    limit = config.get("max_rows_per_dataset")
    cells = config.get("max_cells_per_dataset")
    if cells is None:
        return limit
    chunk = config["chunk_size"]
    minimum = config.get("min_rows_per_dataset", chunk)
    whole_chunks = max((minimum + chunk - 1) // chunk, cells // (_CHANNEL_COUNTS[name] * chunk))
    budget_rows = whole_chunks * chunk
    return budget_rows if limit is None else min(limit, budget_rows)


def load_paper_suite_dataset(name, *, raw_dir=RAW_DIR):
    """Memory-map a staged, normalized binary64 paper dataset read-only."""
    if name not in PAPER_SUITE_DATASETS:
        raise KeyError(name)
    path = Path(raw_dir) / "paper_suite_clean" / f"{name}.npy"
    values = np.load(path, mmap_mode="r", allow_pickle=False)
    if values.ndim != 2 or values.dtype != np.dtype("<f8") or not values.flags.c_contiguous:
        raise ValueError(f"invalid paper suite matrix in {path}")
    return values


def load_dataset(name, *, raw_dir=RAW_DIR, cache_dir=PROCESSED_DIR, seed=42, max_rows=None):
    if max_rows is not None and max_rows < 0:
        raise ValueError("max_rows must be nonnegative")
    if name == "SyntheticDrift":
        return synthetic_drift(seed, cache_dir=cache_dir)[:max_rows]
    if name in PAPER_SUITE_DATASETS:
        return load_paper_suite_dataset(name, raw_dir=raw_dir)[:max_rows]
    path = Path(raw_dir) / RAW_FILES[name]
    if name == "ElectricityLD" and not path.is_file():
        unpacked = Path(raw_dir).parent / "tmp" / "electricityloaddiagrams20112014" / path.name
        if unpacked.is_file():
            path = unpacked
        elif Path(raw_dir) == RAW_DIR:
            staged = ROOT.parent / "datasets" / "tmp" / "electricityloaddiagrams20112014" / path.name
            if staged.is_file():
                path = staged
    loader = _load_electricity_ld if name == "ElectricityLD" else (
        lambda source, limit: _load_csv(source, name, limit)
    )
    if cache_dir is None:
        return loader(path, max_rows)

    stat = path.stat()
    key = repr((1, str(path.resolve()), stat.st_size, stat.st_mtime_ns, max_rows))
    digest = sha256(key.encode()).hexdigest()[:20]
    cache_dir = Path(cache_dir)
    cached_path = cache_dir / f"{name}-{digest}.npz"
    if cached_path.is_file():
        with np.load(cached_path, allow_pickle=False) as cached:
            return cached["values"]
    result = loader(path, max_rows)
    cache_dir.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=cache_dir, suffix=".npz", delete=False) as temporary:
        temp_path = Path(temporary.name)
        try:
            np.savez(temporary, values=result)
            temporary.flush()
            temp_path.replace(cached_path)
        finally:
            temp_path.unlink(missing_ok=True)
    return result
