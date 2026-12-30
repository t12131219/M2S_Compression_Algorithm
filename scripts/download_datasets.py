#!/usr/bin/env python3
"""Download and validate real-world multivariate floating-point time-series datasets."""

from __future__ import annotations

import argparse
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Download real-world multivariate time-series datasets.")
    parser.add_argument(
        "--datasets",
        nargs="*",
        default=list(DATASETS.keys()),
        help="Subset of dataset names to download.",
    )
    parser.add_argument("--force", action="store_true", help="Re-download even if file already exists.")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    succeeded, failed = [], []

    for name in args.datasets:
        if name not in DATASETS:
            print(f"[WARN] Unknown dataset '{name}', skipping.")
            continue
        meta = DATASETS[name]
        dest = RAW_DIR / str(meta["filename"])
        print(f"[{name}] {meta['description']}")
        if dest.exists() and dest.stat().st_size > 1024 and not args.force:
            print(f"  -> Already exists ({dest.stat().st_size / (1024 * 1024):.2f} MB), skipping.")
            succeeded.append(name)
            continue
        ok = download_file(list(meta["urls"]), dest)  # type: ignore[arg-type]
        if ok:
            succeeded.append(name)
        else:
            failed.append(name)

    print(f"\nSummary: {len(succeeded)} ready ({', '.join(succeeded)}); {len(failed)} failed ({', '.join(failed)}).")
    return 0 if succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
