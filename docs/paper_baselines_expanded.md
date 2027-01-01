# Expanded paper baselines

Build the independent native library from the staged, pinned repositories. The
FastLanes archive must be a PIC build. Commit IDs and dataset hashes are in
[paper_suite_manifest.json](../configs/paper_suite_manifest.json).

```sh
make -C src/m2s_compress/codecs/native -f Makefile.paper_baselines -j6
export PYTHONPATH=src
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
/home/fzg/miniconda3/envs/compress/bin/python scripts/eval_paper_baselines_expanded.py
/home/fzg/miniconda3/envs/compress/bin/python -m pytest -q
/home/fzg/miniconda3/envs/compress/bin/python scripts/verify_datasets.py --verify
/home/fzg/miniconda3/envs/compress/bin/python scripts/verify_readme_numbers.py
```

Use `--resume` to continue the same benchmark invocation from its flushed trial
CSV with the same code, data, and environment. For a smoke run use `--dataset`
with a separate `--output-dir`.

The FastLanes build shim adds an in-memory table input and lets the upstream
writer open an empty Linux memfd. The resulting payload is a complete
inline-footer FastLanes file. Floating-point columns containing negative zero,
non-finite values, or subnormals use FastLanes' signed integer path with the
original IEEE-754 words and a column name suffix stored in the existing footer.
The suite records the number of affected column and row-group pairs for each run.
The other baselines use the framing described in the report.

The eight new inputs are the staged normalized matrices. The manifest records
the Public BI table URLs, UCI dataset records, input archives and binary64
digests. C3, btrblocks, NeaTS, LeCo and ebi are recorded as staged references.

The expanded trial process loaded paper-library SHA-256
`26a435d66a645ec29747da20cc03107da83be2a15253492247e9660a49037282`.
The tested final build changed FastLanes table access to use an existing friend
declaration and corrected Camel's first-value conversion for exactly
`-2147483648.0`. That value did not occur at a Camel block start in any of
the 26 input matrices. The final paper-library SHA-256 is
`111926be8af750a1cabac7b8750be554ceaf206cb7b3b6c69c0ac856f9460e60`.
