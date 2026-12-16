# Benchmarks

`bench_main.cpp` is the in-process Google Benchmark suite. It links the same
solver sources as the shipped binary, so what it times is what runs in
production. Results over time live in the `squaredle-perf` repo, not here: a
number written into this folder goes stale the next time the code changes.

## Running

```
make bench                                        # everything (a few minutes)
make bench ARGS="--benchmark_list_tests=true"     # just the names
make bench ARGS="--benchmark_filter='^solve/sparse/'"
```

The word lists are required (see `../data/README.md`). Boards are the `*.in`
fixtures in `tests/boards`; `SQUAREDLE_BOARD_DIR` points the suite at another
folder. New boards come from `python -m squaredle.fixture <url>` (a real
puzzle) or `python -m squaredle.genboard SIZE --seed N` (a generated one).

For numbers you intend to compare, pin the process and quiet the machine:

```
taskset -c 2 ./cpp/build/bench --benchmark_repetitions=5 --benchmark_report_aggregates_only=true
```

Anchor filters with `^`. An unanchored `solve/` also matches `build_and_solve/`.

## Keys

A benchmark is named `<what>/<solver>[/<board>]`: lowercase, `/`-separated.
Solvers are `pointer`, `flat`, `sparse` and `linear`. A board is its fixture's
file name without `.in`, so renaming a fixture starts a new series.

| Key                                          | Measures                                       |
| -------------------------------------------- | ---------------------------------------------- |
| `read_words`                                 | read the word lists from disk                  |
| `build/<solver>`                             | words in memory to trie                        |
| `serialize/<solver>`, `deserialize/<solver>` | trie to bytes and back                         |
| `load_artifact/sparse`                       | read the artifact file, check it, deserialize  |
| `solve/<solver>/<board>`                     | search only (linear: its whole scan)           |
| `build_and_solve/<solver>/<board>`           | read lists, build, solve (linear: lists, scan) |
| `load_and_solve/sparse/<board>`              | what production does: load the artifact, solve |
| `footprint/<solver>`                         | counters only; the time is meaningless         |

`build_and_solve` and `load_and_solve` run on one board per size, listed in
`kBuildAndSolveBoards`. "End-to-end" is reserved for the perf repo's
measurements of the whole process through the command line.

**A key is permanent.** Never reuse one for a different measurement; give a
changed measurement a new key. Never put a per-benchmark setting on a
registration (`Iterations`, `MinTime`, `Repetitions`): Google Benchmark appends
it to the name and the key changes with it.

## What a result carries

- Context: `harness_version` and `wordlist_hash`. Bump `kHarnessVersion` when a
  key's meaning or its timed region changes, so results from before and after
  are never compared as one series. The Windows-era results are version 0.
- Label, on every board benchmark: `board=<hash>`, a hash of the board's
  letters. An edited fixture changes it.
- Counters, on every board benchmark: `size`, `blanks`, and `cells`
  (non-blank cells).
- Each row has its own `time_unit`, and it differs by benchmark. Convert by that
  field; `--benchmark_time_unit` only sets the default for benchmarks that
  register no unit.

## Reading the numbers

- `solve/pointer/...` moves by up to about 15% whenever the bench binary is
  rebuilt, with no change to the timed loop. The pointer trie's speed depends on
  where its nodes land and how the DFS is placed in the binary. `flat` and
  `sparse` do not show this. Compare pointer figures only within one build.
- `load_artifact` and `load_and_solve` are warm-cache. A cold read from disk is
  measured by the perf repo, which starts a fresh process.
- Production always uses the sparse trie. `pointer`, `flat` and `linear` exist
  as references and for these comparisons.
