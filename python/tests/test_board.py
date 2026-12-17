"""Tests for BoardInfo: validation and the fixture text format."""

import dataclasses

import pytest

from squaredle.board import MAX_BOARD_SIZE, MIN_BOARD_SIZE, BoardInfo
from squaredle.fixtures import fixture_names, fixture_paths


@pytest.mark.parametrize("name", fixture_names())
def test_fixture_text_round_trips(name: str) -> None:
    in_path, _ = fixture_paths(name)
    text = in_path.read_text(encoding="utf-8").strip()
    assert BoardInfo.from_text(text).to_text() == text


def test_valid_board_with_blank() -> None:
    board = BoardInfo(rating=1.5, letters="AB_DEFGHI", board_size=3)
    assert board.letters.count("_") == 1


@pytest.mark.parametrize("size", [MIN_BOARD_SIZE - 1, MAX_BOARD_SIZE + 1])
def test_size_out_of_range(size: int) -> None:
    with pytest.raises(ValueError, match="board_size"):
        BoardInfo(rating=0, letters="A" * size * size, board_size=size)


def test_letter_count_must_match_size() -> None:
    with pytest.raises(ValueError, match="letters must have"):
        BoardInfo(rating=0, letters="ABCDEFGH", board_size=3)


def test_letters_must_be_uppercase_or_blank() -> None:
    with pytest.raises(ValueError, match="A-Z"):
        BoardInfo(rating=0, letters="abcdefghi", board_size=3)


def test_board_is_immutable() -> None:
    board = BoardInfo(rating=0, letters="ABCDEFGHI", board_size=3)
    with pytest.raises(dataclasses.FrozenInstanceError):
        board.rating = 1  # type: ignore[misc]


@pytest.mark.parametrize(("rating", "shown"), [(2, "2"), (2.5, "2.5")])
def test_to_text_rating(rating: float, shown: str) -> None:
    board = BoardInfo(rating=rating, letters="ABCDEFGHI", board_size=3)
    assert board.to_text() == f"{shown} ABCDEFGHI 3"


@pytest.mark.parametrize("text", ["2 ABCDEFGHI", "2 ABCDEFGHI 3 extra"])
def test_from_text_needs_three_fields(text: str) -> None:
    with pytest.raises(ValueError, match="fields"):
        BoardInfo.from_text(text)


@pytest.mark.parametrize("text", ["x ABCDEFGHI 3", "2 ABCDEFGHI three"])
def test_from_text_rejects_non_numbers(text: str) -> None:
    with pytest.raises(ValueError, match="numbers"):
        BoardInfo.from_text(text)


def test_from_text_validates_the_board() -> None:
    with pytest.raises(ValueError, match="letters must have"):
        BoardInfo.from_text("2 ABCDEFGH 3")
