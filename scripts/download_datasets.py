#!/usr/bin/env python3
"""Download and validate real-world multivariate floating-point time-series datasets."""

from __future__ import annotations

import argparse
import csv
from io import BytesIO
import shutil
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

import numpy as np

from m2s_compress.datasets import RAW_FILES, synthetic_drift
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

DATASETS: dict[str, dict[str, object]] = {
    "ETTh1": {
        "filename": "ETTh1.csv",
        "urls": [
            "https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTh1.csv",
        ],
        "description": "Electricity Transformer Temperature (hourly, 7 float channels, strong industrial load/thermal correlation)",
    },
    "ETTm1": {
        "filename": "ETTm1.csv",
        "urls": [
            "https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTm1.csv",
        ],
        "description": "Electricity Transformer Temperature (15-min, 7 float channels, 69k rows)",
    },
    "AppliancesEnergy": {
        "filename": "energydata_complete.csv",
        "urls": [
            "https://raw.githubusercontent.com/LuisM78/Appliances-energy-prediction-data/master/energydata_complete.csv",
        ],
        "description": "UCI Appliances Energy Prediction (28 IoT indoor/outdoor temperature, humidity & power channels)",
    },
    "AirQualityUCI": {
        "filename": "AirQualityUCI.csv",
        "urls": [
            "https://raw.githubusercontent.com/JasonFreeberg/PythonTutorials/master/AirQualityUCI.csv",
        ],
        "description": "UCI Chemical Multi-Sensor Air Quality (13 sensor & meteorological float channels, mixed precision)",
    },
    "BeijingAirQuality": {
        "filename": "Beijing_air_quality_Aotizhongxin.csv",
        "urls": [
            "https://raw.githubusercontent.com/marcopeix/TimeSeriesForecastingInPython/master/data/Beijing_air_quality_Aotizhongxin.csv",
        ],
        "description": "Beijing Multi-Site Air Quality - Aotizhongxin station (11 pollutant & weather float channels)",
    },
    "JenaClimate": {
        "filename": "jena_climate_2009_2016.csv",
        "urls": [
            "https://huggingface.co/datasets/sayanroy058/Jena-Climate/resolve/main/jena_climate_2009_2016.csv",
        ],
        "description": "Max Planck Institute Jena Climate (14 physical weather channels, 420k rows, ~43MB)",
    },
}


ETT = "https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/"
FORECAST = {
    "Weather": "weather.csv", "ExchangeRate": "exchange_rate.csv",
    "NationalIllness": "national_illness.csv", "Electricity": "electricity.csv", "Traffic": "traffic.csv",
}
# LTSF-Linear publishes the Informer/Autoformer benchmark archive.
FORECAST_URL = "https://drive.usercontent.google.com/download?id=1ZO3GMpCZpJZxE1S0lJVw1NO_tQIzxSD_&export=download&confirm=t"
UCI = "https://archive.ics.uci.edu/static/public/"
ARCHIVES = {
    "ElectricityLD": UCI + "321/electricityloaddiagrams20112014.zip",
    "UCIHydraulic": UCI + "447/condition+monitoring+of+hydraulic+systems.zip",
    "UCIGasDrift": UCI + "224/gas+sensor+array+drift+dataset.zip",
    "UCIHARInertial": UCI + "240/human+activity+recognition+using+smartphones.zip",
}
for name in ("ETTh2", "ETTm2"):
    filename = RAW_FILES[name]
    DATASETS[name] = dict(filename=filename, urls=[ETT + filename], description="ETDataset ETT-small")


def member(archive, suffix):
    matches = [name for name in archive.namelist() if name == suffix or name.endswith("/" + suffix)]
    if len(matches) != 1:
        raise ValueError(f"expected one archive member named {suffix}: {matches}")
    return archive.open(matches[0])


def extract_archive(path, name, destination):
    with ZipFile(path) as outer:
        nested = [item for item in outer.namelist() if item.endswith(".zip") and "__MACOSX" not in item]
        if nested and name in ARCHIVES:
            if len(nested) != 1:
                raise ValueError(f"ambiguous nested archive for {name}: {nested}")
            with ZipFile(BytesIO(outer.read(nested[0]))) as archive:
                extract(archive, name, destination)
        else:
            extract(outer, name, destination)


def extract(archive, name, destination):
    if name in FORECAST or name == "ElectricityLD":
        filename = FORECAST[name] if name in FORECAST else "LD2011_2014.txt"
        with member(archive, filename) as source, destination.open("wb") as output:
            shutil.copyfileobj(source, output)
        return
    with destination.open("w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        if name == "UCIHydraulic":
            channels = "PS1 PS2 PS3 PS4 PS5 PS6 EPS1 FS1 FS2 TS1 TS2 TS3 TS4 VS1 CE CP SE".split()
            columns = []
            for channel in channels:
                with member(archive, channel + ".txt") as source:
                    # Align each physical channel to 60 uniformly spaced samples per cycle.
                    samples = np.loadtxt(source)
                    if samples.shape[1] % 60:
                        raise ValueError(f"unexpected cycle length for {channel}: {samples.shape}")
                    columns.append(samples[:, ::samples.shape[1] // 60].ravel())
            writer.writerow(channels)
            writer.writerows(zip(*columns, strict=True))
        elif name == "UCIGasDrift":
            writer.writerow(f"S{i}" for i in range(1, 129))
            for batch in range(1, 11):
                with member(archive, f"batch{batch}.dat") as source:
                    for line in source:
                        fields = line.decode("ascii").split()[1:]
                        if len(fields) != 128:
                            raise ValueError(f"unexpected feature count in gas batch {batch}")
                        indexed = [item.split(":", 1) for item in fields]
                        if [int(i) for i, _ in indexed] != list(range(1, 129)):
                            raise ValueError(f"unexpected feature numbering in gas batch {batch}")
                        writer.writerow(value for _, value in indexed)
        elif name == "UCIHARInertial":
            channels = [f"{signal}_{axis}" for signal in ("body_acc", "total_acc", "body_gyro")
                        for axis in "xyz"]
            writer.writerow(channels)
            for split in ("train", "test"):
                columns = []
                for channel in channels:
                    with member(archive, f"{split}/Inertial Signals/{channel}_{split}.txt") as source:
                        # The original 128-point windows overlap by 64 samples.
                        columns.append(np.loadtxt(source)[:, :64].ravel())
                writer.writerows(zip(*columns, strict=True))
        else:
            raise ValueError(f"no extractor for {name}")


def download_file(urls: list[str], dest: Path, timeout: int = 45) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    headers = {"User-Agent": "M2S-Compress-DatasetFetcher/1.0"}
    for url in urls:
        print(f"  -> Fetching {url}")
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if getattr(resp, "status", 200) != 200:
                    print(f"     HTTP status {resp.status}, skipping")
                    continue
                total = 0
                with open(tmp_path, "wb") as f:
                    while True:
                        chunk = resp.read(1024 * 256)
                        if not chunk:
                            break
                        f.write(chunk)
                        total += len(chunk)
            if total < 1024:
                print(f"     Downloaded file too small ({total} bytes), skipping")
                tmp_path.unlink(missing_ok=True)
                continue
            os.replace(tmp_path, dest)
            print(f"     Saved {dest.name} ({total / (1024 * 1024):.2f} MB)")
            return True
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"     Failed: {exc}")
            tmp_path.unlink(missing_ok=True)
    return False


def main():
    """Download or transform all sources into their benchmark input layout."""
    names = [*DATASETS, *FORECAST, *ARCHIVES, "SyntheticDrift"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=names, default=names)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--forecast-archive", type=Path, help="Local Informer/Autoformer benchmark ZIP")
    parser.add_argument("--archive-dir", type=Path, help="Reuse local UCI ZIPs named <dataset>.zip")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.raw_dir.absolute() == RAW_DIR and not RAW_DIR.resolve().is_relative_to(RAW_DIR.parents[1]):
        parser.error("the default data directory is linked outside the checkout; specify --raw-dir")
    failed = []
    # Verify source equivalence after extraction with verify_datasets.py --verify.
    for name in args.datasets:
        print(f"[{name}]", flush=True)
        if name == "SyntheticDrift":
            synthetic_drift(42, cache_dir=None)
            continue
        destination = args.raw_dir / RAW_FILES[name]
        if destination.is_file() and not args.force:
            print(f"  Reusing {destination}")
            continue
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if name in DATASETS:
                if not download_file(DATASETS[name]["urls"], destination):
                    raise OSError("all sources failed")
                continue
            # Keep the archive and partial extraction outside the published path.
            with TemporaryDirectory(dir=destination.parent) as tmp:
                temporary = Path(tmp) / destination.name
                if name in FORECAST:
                    archive = args.forecast_archive or args.raw_dir / ".forecast-benchmark.zip"
                    if not archive.is_file() and (args.forecast_archive or
                                                   not download_file([FORECAST_URL], archive)):
                        raise OSError("forecast archive unavailable; supply --forecast-archive")
                else:
                    archive = args.archive_dir / f"{name}.zip" if args.archive_dir else Path(tmp) / "source.zip"
                    if not archive.is_file() and (args.archive_dir or
                                                   not download_file([ARCHIVES[name]], archive)):
                        raise OSError(f"archive unavailable: {archive}")
                extract_archive(archive, name, temporary)
                temporary.replace(destination)
        except (OSError, ValueError, KeyError, RuntimeError, BadZipFile) as error:
            print(f"  FAILED: {error}", file=sys.stderr)
            failed.append(name)
    print(f"{len(args.datasets) - len(failed)}/{len(args.datasets)} datasets ready")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
