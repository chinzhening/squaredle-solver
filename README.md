<h1 align="center">squaredle-solver</h1>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.1.0-de7979" alt="version 0.1.0">
  <img src="https://img.shields.io/badge/status-experimental-7c1f1f" alt="status: experimental">
  <a href="https://github.com/chinzhening/squaredle-solver/actions/workflows/ci.yml">
    <img src="https://github.com/chinzhening/squaredle-solver/actions/workflows/ci.yml/badge.svg?branch=main" alt="ci">
  </a>
</p>
<p align="center">
  <img src="https://img.shields.io/badge/C%2B%2B-23-00599C?logo=cplusplus&logoColor=white" alt="C++ 23">
  <img src="https://img.shields.io/badge/python-3.13%2B-3776AB?logo=python&logoColor=white" alt="Python 3.13+">
</p>

Solves [Squaredle](https://squaredle.app/). Client and solver are separated: the Python client
scrapes the board and plays the game, while the C++ solver is a standalone executable that solves
the board using a backtracking algorithm routed through a character automaton (Trie).

![The solver playing today's puzzle, terminal on the left and the browser on the right](https://github.com/user-attachments/assets/c3f4a2dd-898d-4e6a-9252-90c3d0f786f7)

## requirements

- Linux
- [uv](https://docs.astral.sh/uv/) (installs Python 3.13+ and its dependencies)
- g++ with C++23 support, CMake 3.20+ and make

## setup

Install system dependencies. On other distros, install the tools listed under requirements with
your package manager.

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

Run `make` to list all commands.

```bash
make run                                           # play today's puzzle
ENABLE_MONGO_WRITER=false HEADLESS=false make run  # visible play without saving
```

Settings come from the environment or `python/.env`, and `python/.env.example` lists
them all. `HEADLESS=false` shows the browser window. Results are written to MongoDB
when `ENABLE_MONGO_WRITER` is on.

The solver is a standalone executable documented in [`cpp/CLI.md`](cpp/CLI.md) and can
be run via the command line:

```bash
cpp/build/main QUAIHMTNCEIMSSCR 4
```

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
`-DBUILD_BENCHMARKS=ON`, so a normal build needs no network and pulls in no
dependencies. The history of these timings, one point per commit, is at
[squaredle-perf.chinzhening.dev](https://squaredle-perf.chinzhening.dev).

```bash
make bench                                            # run the whole benchmark suite
make bench ARGS="--benchmark_list_tests=true"         # lists the names
make bench ARGS="--benchmark_filter='^load_and_solve/sparse/'"
```

Benchmarks follow the naming convention `<what>/<solver>[/<board>]`, for
`load_and_solve/sparse/<board>`, which loads the artifact and solves, as
production does. Anchor filters with `^`.

### diagnostic counters

DFS recursion and backtrack counts are a separate runtime flag, deliberately kept
out of the timed path.

```bash
cpp/build/main QUAIHMTNCEIMSSCR 4 --stats
```

## project structure

```
.
├── CONTIRBUTING.md
├── LICENSE
├── Makefile
├── README.md
├── cpp
│   ├── CLI.md
│   ├── CMakeLists.txt
│   ├── bench
│   │   ├── bench_main.cpp
│   │   └── README.md
│   ├── data
│   │   └── README.md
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
│   ├── pyproject.toml
│   ├── uv.lock
│   └── .env.example
└── tests
    └── boards
```
