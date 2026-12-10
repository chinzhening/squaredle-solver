# Word lists

The solver requires the word lists to run, but they are not stored in this repo.
NWL2023 is a licensed and cannot be redistributed, so the lists are kept in a
private repo and fetched in CI.

## Files

| File             | Contents             |
| ---------------- | -------------------- |
| `NWL2023.txt`    | NASPA Word List 2023 |
| `long_words.txt` | Extra long words     |

Words of three letters or fewer are dropped when the lists are loaded.

## Local

If you have access to the private repository, clone it into `wordlists/`
here:

```bash
git clone git@github.com:chinzhening/squaredle-wordlists.git cpp/data/wordlists
```

Or create `cpp/data/wordlists/` yourself and put your own `NWL2023.txt` and
`long_words.txt` in it. The folder is gitignored, so it stays local.

## Where the solver looks

1. `SQUAREDLE_WORDLIST_DIR`, if it is set and not empty.
2. Otherwise the path CMake compiles in (`SQUAREDLE_DATA_DIR`, which defaults
   to `cpp/data/wordlists`).

## Tests

Board fixture tests are skipped on missing lists. In CI, `REQUIRE_WORDLIST=1`
instructs to error on a missing list, so a bad fetch fails the run instead of skipping.

CI checks the private repository out into `cpp/data/wordlists`, the same
layout as a local clone.

## Do not commit the lists

The wordlists were removed from the repository's history for licensing reasons.
Do not commit the word lists to this repository or to any public fork.
