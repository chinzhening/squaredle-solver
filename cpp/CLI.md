# Command line

The solver is a single executable, `cpp/build/main`, run as a subprocess by
`python/squaredle/solver.py`.

```
main <letters> <size> [--stats]
```

| Argument  | Meaning                                                                                                      |
| --------- | ------------------------------------------------------------------------------------------------------------ |
| `letters` | The board, row by row, `size * size` characters. Each is `A`-`Z`, or `_` for a blanked cell. Uppercase only. |
| `size`    | Side length, an integer from 3 to 10. The whole argument must be a number: `4x` is an error.                 |
| `--stats` | Print search counters on stderr. Diagnostic only; never time a run with it on.                               |

There are no other options. An unrecognised `--flag` is treated as a positional
argument, so it ends in "Too many positional arguments" and exit status 1.

## Output

stdout carries the answer and nothing else:

- one word per line, `\n` line endings;
- uppercase ASCII, sorted in byte order, no duplicates;
- every word is at least four letters, because the word lists drop shorter ones;
- empty when the board has no words. That is a success, not an error.

stderr carries everything else: `Error: ...` messages, the usage line, the
`--stats` counters and the artifact-fallback warning (below).

## Exit status

| Code | Meaning                                                                                                                                                                                                         |
| ---- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | The board was solved. stdout holds its words, possibly none.                                                                                                                                                    |
| 1    | Anything else: wrong argument count, bad size, `letters` not matching `size`, a letter outside `A`-`Z` and `_`, or no usable word source (below). A message starting `Error:` is on stderr and stdout is empty. |

## Loading the word trie

The program loads a prebuilt trie, the _artifact_, produced by `build_trie`
(`make build` runs it). If the artifact cannot be used, it builds the trie from
the word lists instead and says so:

```
warning: <reason>; building from word lists
```

on stderr, with exit status 0. A missing, truncated, corrupt, wrong-version or
wrong-type artifact all take this path. If the word lists are missing as well,
the run fails with exit status 1 and a single `Error:` line naming both causes.

The word lists are licensed and are not in this repository; see
`cpp/data/README.md`.

## Environment

| Variable                 | Used by                     | Default                                                                                                      |
| ------------------------ | --------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `SQUAREDLE_WORDLIST_DIR` | `main`, `build_trie`, tests | The folder compiled in at build time (`SQUAREDLE_DATA_DIR`; in a checkout, `cpp/data/wordlists`).            |
| `SQUAREDLE_TRIE_PATH`    | `main`, tests               | The artifact compiled in at build time (`SQUAREDLE_TRIE_PATH`, by default `words.trie` in the build folder). |
| `SQUAREDLE_BOARD_DIR`    | `bench` only                | The compiled-in `tests/boards`.                                                                              |

These are also configurable at build time with `-DSQUAREDLE_DATA_DIR` and
`-DSQUAREDLE_TRIE_PATH`.
