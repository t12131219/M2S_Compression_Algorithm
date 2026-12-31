#!/usr/bin/env python3
"""Rebuild and audit the working tree in an isolated directory with staged inputs."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import yaml

from m2s_compress import M2SCompressor
from m2s_compress.datasets import load_dataset
from verify_datasets import CONFIG, NATIVE, ROOT, environment, source_digest

ROOM = Path("/tmp/m2s_clean_room_check")
LIBRARY = "libm2s_codecs.so"
EXPECTED_RAW = 760_210_408
EXPECTED_COMPRESSED = 170_619_382


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def git(directory, *args):
    return subprocess.check_output(["git", "-C", str(directory), *args], text=True).strip()


def refresh_manifest():
    path = CONFIG / "environment_manifest.json"
    previous = json.loads(path.read_text())
    manifest = environment()
    if manifest["third_party"] != previous["third_party"]:
        raise RuntimeError("Staged third-party commits differ from the pinned commits")
    manifest["dataset_manifest_sha256"] = digest(CONFIG / "dataset_manifest.json")
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def reencode():
    config = yaml.safe_load((CONFIG / "benchmark_config.yaml").read_text())
    table = pd.read_csv(ROOT / "results/benchmark_summary.csv")
    published = table[table.method.eq("M2S-CR")].set_index("dataset")
    assert len(published) == len(config["datasets"]) == 18
    raw = compressed = 0
    for name in config["datasets"]:
        values = load_dataset(name, seed=config["seed"], cache_dir=None)
        codec = M2SCompressor(chunk_size=1024)
        payload = codec.encode(values)
        expected = int(published.loc[name, "compressed_bytes"])
        if len(payload) != expected or not np.array_equal(codec.decode(payload).view("u8"), values.view("u8")):
            raise RuntimeError(f"{name} mismatched published size {expected:,} or decoded bits")
        raw += values.nbytes
        compressed += len(payload)
        print(f"{name}: {values.nbytes:,} B raw, {len(payload):,} B compressed, "
              f"bit exact, SHA-256 {sha256(payload).hexdigest()}", flush=True)
    assert (raw, compressed) == (EXPECTED_RAW, EXPECTED_COMPRESSED)
    print(f"18/18 datasets, {raw:,} B raw → {compressed:,} B compressed")


def audit():
    log = ["# Round 4 clean-room reproduction", "",
           f"Started {datetime.now(timezone.utc).isoformat()}.",
           "The isolated worktree mirrors the current working tree, including unpublished changes. "
           "It links staged data and uses the existing compress interpreter and locally staged upstream "
           "source trees. External downloads and fresh dependency installation are outside this run.", ""]
    created = False
    env = {**os.environ, "PYTHONPATH": str(ROOM / "src"), "OPENBLAS_NUM_THREADS": "1",
           "OMP_NUM_THREADS": "1", "MPLCONFIGDIR": str(ROOM / ".matplotlib")}

    def run(*args, cwd=ROOM):
        log.extend(["", f"### `{shlex.join(map(str, args))}`", "", "```text"])
        try:
            with subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True) as process:
                for line in process.stdout:
                    log.append(line.rstrip("\n"))
                    print(line, end="", flush=True)
                status = process.wait()
        finally:
            log.append("```")
        log.extend(["", f"Exit status {status}."])
        if status:
            raise subprocess.CalledProcessError(status, args)

    try:
        ROOM.mkdir()
        created = True
        run("make", "-C", str(NATIVE), cwd=ROOT)
        manifest = refresh_manifest()
        log.extend([f"- Base commit `{manifest['base_commit']}` (dirty={manifest['dirty']}).",
                    f"- Python `{manifest['python_executable']}` {manifest['python']}.",
                    f"- C++ compiler `{manifest['gcc']}`.",
                    f"- Source snapshot SHA-256 `{manifest['source_snapshot_sha256']}`.",
                    f"- Workspace native SHA-256 `{manifest['native_so_sha256']}`.",
                    f"- Benchmark config SHA-256 `{manifest['benchmark_config_sha256']}`.",
                    f"- Dataset manifest SHA-256 `{manifest['dataset_manifest_sha256']}`.",
                    *[f"- {name} commit `{commit}`." for name, commit in manifest["third_party"].items()]])
        ignore = shutil.ignore_patterns(".git", ".agents", ".codex", ".aws", "data", "__pycache__",
                                       ".pytest_cache", ".fpzip_build", "*.so", "*.o", "*.a", "*.pyc",
                                       "clean_room_repro_log.md")
        for name in ("src", "scripts", "tests", "configs", "results", "docs"):
            shutil.copytree(ROOT / name, ROOM / name, ignore=ignore)
        for name in ("README.md", "pyproject.toml"):
            shutil.copy2(ROOT / name, ROOM / name)
        (ROOM / "data").symlink_to((ROOT / "data").resolve(), target_is_directory=True)
        for name in manifest["third_party"]:
            source = ROOT / "third_party" / name
            files = [file for file in git(source, "ls-files", "-z").split("\0") if file]
            if git(source, "status", "--porcelain", "--untracked-files=no"):
                raise RuntimeError(f"Staged third-party tree {name} differs from its pinned commit")
            for file in files:
                path = source / file
                if path.suffix in {".so", ".a", ".o", ".pyc"} or "__pycache__" in path.parts:
                    continue
                target = ROOM / "third_party" / name / file
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target, follow_symlinks=False)
        if source_digest(ROOM) != manifest["source_snapshot_sha256"]:
            raise RuntimeError("Isolated source snapshot differs from the workspace")
        native = ROOM / NATIVE.relative_to(ROOT)
        run("make", "-C", str(native))
        rebuilt = digest(native / LIBRARY)
        log.extend(["", f"Rebuilt native SHA-256 `{rebuilt}`."])
        if rebuilt != manifest["native_so_sha256"]:
            raise RuntimeError("Rebuilt native library hash differs from the workspace library")
        run(sys.executable, "-m", "pytest", "-q")
        run(sys.executable, "scripts/verify_datasets.py", "--verify")
        run(sys.executable, "scripts/verify_readme_numbers.py")
        run(sys.executable, "scripts/run_clean_room_repro.py", "--reencode-only")
        run(sys.executable, "scripts/eval_granularity_tradeoff.py", "--datasets", "Weather",
            "--lengths", "1024", "65536", "--output-dir", str(ROOM / "granularity_smoke"))
        log.extend(["", "**PASS**"])
    except Exception as error:
        log.extend(["", f"**FAIL** {error}"])
        raise
    finally:
        if created:
            shutil.rmtree(ROOM)
            log.extend(["", f"Removed `{ROOM}`."])
        log.extend(["", f"Finished {datetime.now(timezone.utc).isoformat()}."])
        (ROOT / "results/clean_room_repro_log.md").write_text("\n".join(log) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reencode-only", action="store_true")
    mode.add_argument("--manifest-only", action="store_true")
    args = parser.parse_args()
    if args.reencode_only:
        reencode()
    elif args.manifest_only:
        refresh_manifest()
    else:
        audit()


if __name__ == "__main__":
    main()
