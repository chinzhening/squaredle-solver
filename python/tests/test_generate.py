"""Tests for the board generator."""

import pytest

from squaredle.board import MAX_BOARD_SIZE, MIN_BOARD_SIZE
from squaredle.generate import generate, generated_name, letter_weights

WEIGHTS = {"A": 3, "E": 2, "T": 1}


def test_same_seed_gives_the_same_board() -> None:
    assert generate(5, 1, 0, WEIGHTS) == generate(5, 1, 0, WEIGHTS)


def test_another_seed_gives_another_board() -> None:
    assert generate(5, 1, 0, WEIGHTS) != generate(5, 2, 0, WEIGHTS)


def test_blanks_are_placed() -> None:
    board = generate(6, 1, 7, WEIGHTS)
    assert board.letters.count("_") == 7


def test_letters_come_from_the_weights() -> None:
    board = generate(6, 1, 4, WEIGHTS)
    assert set(board.letters) <= set(WEIGHTS) | {"_"}


def test_a_generated_board_is_unrated() -> None:
    assert generate(3, 1, 0, WEIGHTS).rating == 0


@pytest.mark.parametrize("size", [MIN_BOARD_SIZE - 1, MAX_BOARD_SIZE + 1])
def test_size_is_limited(size: int) -> None:
    with pytest.raises(ValueError, match="size"):
        generate(size, 1, 0, WEIGHTS)


@pytest.mark.parametrize("blanks", [-1, 9])
def test_blanks_are_limited(blanks: int) -> None:
    with pytest.raises(ValueError, match="blanks"):
        generate(3, 1, blanks, WEIGHTS)


@pytest.mark.parametrize(
    ("size", "seed", "blanks", "name"),
    [(8, 1, 0, "generated-8x8-s1"), (10, 2, 20, "generated-10x10-b20-s2")],
)
def test_generated_names(size: int, seed: int, blanks: int, name: str) -> None:
    assert generated_name(size, seed, blanks) == name


@pytest.mark.needs_wordlist
def test_weights_from_the_real_lists() -> None:
    weights = letter_weights()
    assert set(weights) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    assert all(count > 0 for count in weights.values())
    assert weights["E"] > weights["Q"]
