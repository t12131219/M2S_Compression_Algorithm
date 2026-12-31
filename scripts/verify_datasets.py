#!/usr/bin/env python3
"""Record or verify the normalized, uncapped benchmark inputs."""

import argparse
import ctypes
from ctypes.util import find_library
from hashlib import sha256
from importlib.metadata import distributions, version
import json
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import yaml

from fetch_sdrbench import SPECS
from m2s_compress.datasets import RAW_DIR, ROOT, load_dataset

CONFIG = ROOT / "configs"
NATIVE = ROOT / "src/m2s_compress/codecs/native"


def normalized_record(values):
    values = np.ascontiguousarray(values, dtype="<f8")
    return {"shape": list(values.shape), "dtype": values.dtype.str,
            "raw_bytes": values.nbytes, "sha256": sha256(memoryview(values).cast("B")).hexdigest()}


def source_digest(root):
    manifest = []
    for directory in ("src", "scripts", "tests"):
        for path in sorted((root / directory).rglob("*")):
            if path.is_file() and (path.suffix in {".py", ".sh", ".cpp", ".hpp"} or path.name == "Makefile"):
                if ".fpzip_build" not in path.parts:
                    manifest.append((path.relative_to(root).as_posix(), sha256(path.read_bytes()).hexdigest()))
    manifest.append(("pyproject.toml", sha256((root / "pyproject.toml").read_bytes()).hexdigest()))
    return sha256(json.dumps(manifest).encode()).hexdigest()


def environment():
    def command(*args):
        return subprocess.check_output(args, text=True).strip()

    def library_version(name, symbol):
        function = getattr(ctypes.CDLL(find_library(name)), symbol)
        function.restype = ctypes.c_char_p
        return function().decode()

    cpu = Path("/proc/cpuinfo").read_text().splitlines()
    return {
        "os": platform.platform(),
        "distribution": platform.freedesktop_os_release().get("PRETTY_NAME"),
        "cpu": next(line.split(":", 1)[1].strip() for line in cpu if line.startswith("model name")),
        "gcc": command("g++", "--version").splitlines()[0],
        "native_binary_compiler": command("readelf", "-p", ".comment", str(NATIVE / "libm2s_codecs.so")),
        "CXXFLAGS": next(line.split(":=", 1)[1].strip() for line in
                         (NATIVE / "Makefile").read_text().splitlines() if line.startswith("CXXFLAGS :=")),
        "python": platform.python_version(),
        "packages": {package: version(package) for package in
                     ("numpy", "scipy", "pandas", "scikit-learn", "zstandard", "lz4",
                      "pyarrow", "blosc2", "brotli", "PyYAML", "matplotlib", "Pillow", "pytest")},
        "libzstd": library_version("zstd", "ZSTD_versionString"),
        "liblz4": library_version("lz4", "LZ4_versionString"),
        "base_commit": command("git", "-C", str(ROOT), "rev-parse", "HEAD"),
        "dirty": bool(command("git", "-C", str(ROOT), "status", "--porcelain")),
        "source_snapshot_sha256": source_digest(ROOT),
        "native_so_sha256": sha256((NATIVE / "libm2s_codecs.so").read_bytes()).hexdigest(),
        "python_executable": sys.executable,
        "python_environment": dict(sorted(
            (package.metadata["Name"], package.version) for package in distributions()
        )),
        "benchmark_config_sha256": sha256((CONFIG / "benchmark_config.yaml").read_bytes()).hexdigest(),
        "third_party": {name: command("git", "-C", str(ROOT / "third_party" / name), "rev-parse", "HEAD")
                        for name in ("ALP", "fpzip", "elf", "chimp")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--record", action="store_true")
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--sdrbench-dir", type=Path)
    args = parser.parse_args()
    manifest = CONFIG / "dataset_manifest.json"
    config = yaml.safe_load((CONFIG / "benchmark_config.yaml").read_text())
    expected = json.loads(manifest.read_text()) if args.verify else {}
    actual = {}
    failures = 0
    for section, names in (("main", config["datasets"]), ("sdrbench", SPECS)):
        actual[section] = {}
        for name in names:
            try:
                if section == "main":
                    values = load_dataset(name, raw_dir=args.raw_dir, cache_dir=None, seed=config["seed"])
                else:
                    directory = args.sdrbench_dir or args.raw_dir / "high_precision"
                    with np.load(directory / f"SDRBench_{name}.npz", allow_pickle=False) as archive:
                        values = archive["data"]
                    if values.shape != SPECS[name][0] or values.dtype != np.dtype("<f8"):
                        raise ValueError("unexpected SDRBench shape or dtype")
                record = normalized_record(values)
                actual[section][name] = record
                if args.verify and record != expected.get(section, {}).get(name):
                    raise ValueError(f"expected {expected.get(section, {}).get(name)}, got {record}")
                print(f"{name}: PASS {record['shape']} {record['sha256']}", flush=True)
            except (OSError, KeyError, ValueError) as error:
                failures += 1
                print(f"{name}: FAIL {error}", flush=True)
    total = len(config["datasets"]) + len(SPECS)
    print(f"{total - failures}/{total} datasets passed", flush=True)
    if args.verify and expected != actual:
        return 1
    if failures:
        return 1
    if args.record:
        env = environment()
        manifest.write_text(json.dumps(actual, indent=2) + "\n")
        env["dataset_manifest_sha256"] = sha256(manifest.read_bytes()).hexdigest()
        (CONFIG / "environment_manifest.json").write_text(json.dumps(env, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
