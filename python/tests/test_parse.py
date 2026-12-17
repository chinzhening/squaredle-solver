"""Tests for parse_board, against pages built to the structure it reads."""

from pathlib import Path

import pytest

from squaredle.board import BoardInfo
from squaredle.parse import parse_board

STARS = {
    "full": '<svg class="star"></svg>',
    "half": '<svg class="star halfStar"></svg>',
    "empty": '<svg class="star" style="fill: none;"></svg>',
}


def cell(letter: str) -> str:
    return (
        '<div class="letter"><div class="unnecessaryWrapper">'
        f"<span>{letter}</span></div></div>"
    )


def page(
    letters: str, stars: tuple[str, ...] = ("full",), *, rated: bool = True
) -> str:
    """A page with a difficulty note and a board; "_" is a blanked cell."""
    cells = "".join(cell(" " if c == "_" else c) for c in letters)
    note = ""
    if rated:
        note = (
            '<div class="p difficultyNote">'
            + "".join(STARS[s] for s in stars)
            + "</div>"
        )
    return f'<html><body>{note}<div class="board">{cells}</div></body></html>'


def test_reads_rating_letters_and_size() -> None:
    html = page("DROEBPMEL", ("full", "full", "half", "empty", "empty"))
    assert parse_board(html) == BoardInfo(rating=2.5, letters="DROEBPMEL", board_size=3)


def test_a_blank_cell_becomes_an_underscore() -> None:
    assert parse_board(page("DRO_BPMEL")).letters == "DRO_BPMEL"


def test_size_follows_the_cell_count() -> None:
    assert parse_board(page("A" * 16)).board_size == 4


def test_page_without_a_board() -> None:
    with pytest.raises(ValueError, match="Board not found"):
        parse_board("<html><body></body></html>")


def test_page_without_a_difficulty_note() -> None:
    with pytest.raises(ValueError, match="Difficulty note"):
        parse_board(page("DROEBPMEL", rated=False))


@pytest.mark.parametrize("count", [4, 8, 121])
def test_cell_count_that_is_no_board(count: int) -> None:
    with pytest.raises(ValueError, match="Unable to determine board size"):
        parse_board(page("A" * count))


def test_unexpected_characters_are_rejected() -> None:
    with pytest.raises(ValueError, match="A-Z"):
        parse_board(page("droebpmel"))


# puzzle-page.html was captured 2026-12-17.
def test_a_real_page_snippet_parses() -> None:
    html = (Path(__file__).parent / "data" / "puzzle-page.html").read_text(
        encoding="utf-8"
    )
    board = parse_board(html)
    assert 3 <= board.board_size <= 10
    assert board.rating >= 0
