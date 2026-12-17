# squaredle-solver

Solves [Squaredle](https://squaredle.app/). Client and solver are separated: the Python client scrapes the board and plays the game,
while the C++ solver is a standalone executable that solves the board using a backtracking algorithm routed through a character automaton (Trie).

## requirements

- Linux
- [uv](https://docs.astral.sh/uv/) (installs Python and its dependencies)
- g++ with C++23 support, CMake 3.20+ and make

## setup

Install system dependencies. On other distros, install the tools listed under requirements with your package manager.

```bash
# Arch
sudo pacman -S --needed base-devel cmake uv
# optional, for editor support
sudo pacman -S --needed clang
```

Clone repo, set up and test

```bash
git clone https://github.com/chinzhening/squaredle-solver.git
cd squaredle-solver
make setup
make test
```

On Ubuntu or Debian, if Chromium fails to launch, install its system libraries:

```bash
sudo python/.venv/bin/playwright install-deps chromium
```

## usage

Run `make` to list all commands. `make run` plays today's puzzle without saving.

## result schema

One MongoDB document per puzzle, upserted on `(url, puzzle_date)` enforced by
a partial unique index over documents whose `puzzle_date` is a real date.

```js
{
  url, rating, letters, board_size,   // the board, as scraped
  words, word_count,                  // what the solver submitted
  share_text,                         // raw share popup text
  puzzle_date,                        // datetime at midnight UTC; BSON no date
  puzzle_date_source,                 // "share_text" | "inferred" (backfill only)
  solved_at,                          // when the run happened
  schema_version: 2,
  outcomes: {                         // null when not measured
    accepted, bonus, rejected,        // submitted words by what Squaredle credited
    accepted_count, bonus_count, rejected_count,
    total_credited_words,             // Squaredle's tally, all credited words
    non_word_count,                   // Squaredle's tally, rejections
    solution_key                      // its localStorage key, verbatim
  }
}
```

`outcomes` comes from the solution blob Squaredle keeps in localStorage, read
once after word input.

`schema_version` marks what a document carries

- unversioned predates `puzzle_date`
- version 1 predates `outcomes`.

A null `outcomes` means the run measured nothing, not nothing rejected.

`puzzle_date` is derived from the share text.

## benchmarking

Timings come from [Google Benchmark](https://github.com/google/benchmark), pinned to
`v1.9.5` and fetched automatically on first use. It is gated behind
`-DBUILD_BENCHMARKS=ON`, so `make bench` needs no network and pulls in no
dependencies.

```bash
# Build and run the whole suite; optionally forward Google Benchmark arguments
make bench
make bench ARGS="--benchmark_filter=BM_SolveBoard"

# Use cpp/build/bench to run the build binary directly
cpp/build/bench --benchmark_filter="BM_LoadWordTrie|BM_EndToEnd"
cpp/build/bench --benchmark_list_tests=true
```

Registered benchmarks: `BM_LoadWordTrie`, `BM_SolveBoard/{3x3,4x4,5x5}` and
`BM_EndToEnd/4x4`. Boards are transcribed from `tests/boards`.

### diagnostic counters

DFS recursion and backtrack counts are a separate runtime flag, deliberately kept
out of the timed path.

```bash
cpp/build/main QUAIHMTNCEIMSSCR 4 --stats
```

## project structure

```
.
├── LICENSE
├── Makefile
├── README.md
├── cpp
│   ├── CMakeLists.txt
│   ├── bench
│   │   ├── bench_main.cpp
│   │   └── README.md
│   ├── data
│   └── src
├── python
│   ├── squaredle
│   │   ├── __main__.py
│   │   ├── board.py
│   │   ├── cli.py
│   │   ├── client.py
│   │   ├── config.py
│   │   ├── daily.py
│   │   ├── fixtures.py
│   │   ├── generate.py
│   │   ├── parse.py
│   │   ├── results.py
│   │   ├── share.py
│   │   ├── solver.py
│   │   └── writers.py
│   ├── tests
│   │   ├── conftest.py
│   │   ├── test_artifact.py
│   │   ├── test_board.py
│   │   ├── test_cli.py
│   │   ├── test_config.py
│   │   ├── test_fixtures.py
│   │   ├── test_generate.py
│   │   ├── test_parse.py
│   │   ├── test_results.py
│   │   ├── test_share.py
│   │   └── test_solver.py
│   ├── pyproject.toml
│   ├── uv.lock
│   └── .env.example
└── tests
    └── boards
```
