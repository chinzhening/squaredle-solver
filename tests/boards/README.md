# Board fixtures

Each board is two files `<name>.in` and `<name>.out`.

## `<name>.in`

Three space-separated fields on one line with no trailing newline:

    <rating> <letters> <size>

- **rating**: Squaredle's difficulty in stars (`2`, `2.5`); `0` for generated
  boards.
- **letters**: `size * size` characters, row by row. `A`-`Z`, or `_` for a
  blanked cell.
- **size**: side length, 3 to 10.

Python reads and writes this with `BoardInfo.from_text` and `to_text`
(`python/squaredle/board.py`). `cpp/bench/bench_main.cpp` parses it separately,
so change the two together.

## `<name>.out`

The words the solver finds today, one per line, sorted; an empty file means a
board with no words. This is a snapshot of our solver, not Squaredle's answer
list: a difference means behaviour changed, not that either side is right. Read
it before committing.

## Names

- A real puzzle is named after its link's `?puzzle=` value, or the name given
  with `--name`.
- `generated-<N>x<N>[-b<K>]-s<seed>` is a seeded random board of side `N`, with
  `K` blanks when `-b` is present. These are workloads and not puzzles: keep
  them apart from real boards when drawing conclusions. The `.in` file is the
  source of truth; the seed is provenance only, because Python does not promise
  the same board for the same seed across versions.

A board's name is also its benchmark series: renaming a file renames the series.

## Adding a board

    make fixture URL="<puzzle link>" [NAME=<name>]     # a real puzzle
    make genboard SIZE=8 SEED=1 [BLANKS=20]            # a generated one

Both refuse to overwrite an existing board unless given `ARGS=--force`. They
wrap `python -m squaredle fixture add` and `fixture generate`, which take the
same options directly.
