"""Generate a seeded random board fixture.

    uv run --directory python python -m squaredle.genboard 8 --seed 1
    uv run --directory python python -m squaredle.genboard 10 --seed 2 --blanks 20

Letters are drawn with the frequencies found in the word lists, optionally
with some cells blanked out.

Writes tests/boards/generated-<size>x<size>[-b<blanks>]-s<seed>.in

and the solver's current output as .out. Generated boards are workloads, not
Squaredle puzzles: keep them apart from real boards when drawing conclusions.
"""

import argparse
import logging
import os
import random
import sys
from collections import Counter
from pathlib import Path

from squaredle.board import MAX_BOARD_SIZE, MIN_BOARD_SIZE, BoardInfo
from squaredle.config import PROJECT_ROOT
from squaredle.fixture import write_fixture

WORD_LISTS = ("NWL2023.txt", "long_words.txt")
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def letter_weights() -> dict[str, int]:
    """How often each letter occurs in the word lists (words of 4+ letters)."""
    wordlist_dir = Path(
        os.environ.get("SQUAREDLE_WORDLIST_DIR")
        or PROJECT_ROOT / "cpp" / "data" / "wordlists"
    )
    counts: Counter[str] = Counter()
    for name in WORD_LISTS:
        for word in (wordlist_dir / name).read_text(encoding="utf-8").split():
            if len(word) > 3:
                counts.update(word)
    return {c: counts[c] for c in ALPHABET if counts[c]}


def generate(size: int, seed: int, blanks: int) -> BoardInfo:
    cells = size * size
    if not MIN_BOARD_SIZE <= size <= MAX_BOARD_SIZE:
        raise ValueError(
            f"size must be in [{MIN_BOARD_SIZE},{MAX_BOARD_SIZE}], got {size}"
        )
    if not 0 <= blanks < cells:
        raise ValueError(f"blanks must be between 0 and {cells - 1}, got {blanks}")

    rng = random.Random(seed)
    weights = letter_weights()
    letters = rng.choices(list(weights), weights=list(weights.values()), k=cells)
    for i in rng.sample(range(cells), blanks):
        letters[i] = "_"
    return BoardInfo(rating=0, letters="".join(letters), board_size=size)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a seeded random board fixture."
    )
    parser.add_argument("size", type=int, help="board side length, 3 to 10")
    parser.add_argument("--seed", type=int, required=True, help="random seed")
    parser.add_argument("--blanks", type=int, default=0, help="cells to blank out")
    parser.add_argument("--force", action="store_true", help="overwrite existing")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    blank_part = f"-b{args.blanks}" if args.blanks else ""
    name = f"generated-{args.size}x{args.size}{blank_part}-s{args.seed}"

    try:
        board = generate(args.size, args.seed, args.blanks)
        in_path, out_path = write_fixture(board, name, args.force)
    except Exception as e:
        logging.error(f"error: {e}")
        return 1

    words = len(out_path.read_text(encoding="utf-8").split())
    print(f"{in_path.relative_to(PROJECT_ROOT)}: {board.to_text()}")
    print(f"{out_path.relative_to(PROJECT_ROOT)}: {words} words")
    return 0


if __name__ == "__main__":
    sys.exit(main())
