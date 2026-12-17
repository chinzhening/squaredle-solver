"""Seeded random boards: workloads for tests and benchmarks, not Squaredle puzzles.

Letters are drawn with the frequencies found in the word lists, optionally with
some cells blanked out.
"""

import random
from collections import Counter
from collections.abc import Mapping

from squaredle.board import BLANK, MAX_BOARD_SIZE, MIN_BOARD_SIZE, BoardInfo
from squaredle.config import wordlist_dir

WORD_LISTS = ("NWL2023.txt", "long_words.txt")
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# The C++ drops words of three letters or fewer when it reads these lists
# (cpp/src/io.cpp), so only longer ones can be found.
MIN_WORD_LENGTH = 4


def letter_weights() -> dict[str, int]:
    """How often each letter occurs in the words the solver can find."""
    counts: Counter[str] = Counter()
    for name in WORD_LISTS:
        for word in (wordlist_dir() / name).read_text(encoding="utf-8").split():
            if len(word) >= MIN_WORD_LENGTH:
                counts.update(word)
    return {c: counts[c] for c in ALPHABET if counts[c]}


def generated_name(size: int, seed: int, blanks: int) -> str:
    """The fixture name for a generated board: generated-8x8[-b20]-s1."""
    blank_part = f"-b{blanks}" if blanks else ""
    return f"generated-{size}x{size}{blank_part}-s{seed}"


def generate(
    size: int,
    seed: int,
    blanks: int,
    weights: Mapping[str, int] | None = None,
) -> BoardInfo:
    """A random board of `size`, with `blanks` cells blanked."""
    if not MIN_BOARD_SIZE <= size <= MAX_BOARD_SIZE:
        raise ValueError(
            f"size must be between {MIN_BOARD_SIZE} and {MAX_BOARD_SIZE}, got {size}"
        )
    cells = size * size
    if not 0 <= blanks < cells:
        raise ValueError(f"blanks must be between 0 and {cells - 1}, got {blanks}")

    if weights is None:
        weights = letter_weights()
    rng = random.Random(seed)
    letters = rng.choices(list(weights), weights=list(weights.values()), k=cells)
    for i in rng.sample(range(cells), blanks):
        letters[i] = BLANK
    return BoardInfo(rating=0, letters="".join(letters), board_size=size)
