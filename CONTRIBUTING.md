# Contributing

## Setup

Run `make setup`, then `make test`. See the README for requirements.

The word lists are licensed and not in this repo so some tests are skipped
without them. See `cpp/data/README.md`. To add a word list, create an issue
about it and tag me so that yours truly can validate it.

## General

Before opening a PR, make sure your code passes `make lint` (ruff and mypy for
Python, clang-format for C++). `make format` fixes most issues.

To add a feature, check whether there's an issue for it, and open one if not.
New behavior needs tests. Add board fixtures with `make fixture` or
`make genboard`.

PRs are reviewed when I'm available. Pings are welcome but may be ignored.

## Benchmarking

Run `make bench`. On Linux, pin with `taskset` when comparing numbers.

## AI policy

Don't use AI to write issue or PR descriptions, or in comments and replies to
other contributors. I don't mind AI-written code, but make sure you understand
what you commit.
