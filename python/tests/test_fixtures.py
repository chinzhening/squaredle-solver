"""Tests for fixture storage."""

from pathlib import Path

import pytest

from squaredle.board import MAX_BOARD_SIZE, MIN_BOARD_SIZE, BoardInfo
from squaredle.fixtures import (
    fixture_names,
    fixture_paths,
    read_board,
    read_words,
    write_fixture,
)

BOARD = BoardInfo(rating=2.5, letters="DROEBPMEL", board_size=3)


def test_every_board_size_has_a_fixture() -> None:
    """Also guards an empty glob, which would otherwise pass the suite silently."""
    sizes = {read_board(name).board_size for name in fixture_names()}
    assert sizes >= set(range(MIN_BOARD_SIZE, MAX_BOARD_SIZE + 1))


@pytest.mark.parametrize("name", fixture_names())
def test_every_board_has_an_expected_output(name: str) -> None:
    assert fixture_paths(name)[1].exists(), f"{name}.out is missing"


def test_write_then_read_round_trips(tmp_path: Path) -> None:
    write_fixture("demo", BOARD, ["ABLE", "BAKE"], directory=tmp_path)
    assert read_board("demo", tmp_path) == BOARD
    assert read_words("demo", tmp_path) == ["ABLE", "BAKE"]


def test_file_formats(tmp_path: Path) -> None:
    in_path, out_path = write_fixture("demo", BOARD, ["ABLE"], directory=tmp_path)
    assert in_path.read_text(encoding="utf-8") == "2.5 DROEBPMEL 3"  # no newline
    assert out_path.read_text(encoding="utf-8") == "ABLE\n"


def test_no_words_gives_an_empty_output_file(tmp_path: Path) -> None:
    _, out_path = write_fixture("quiet", BOARD, [], directory=tmp_path)
    assert out_path.read_text(encoding="utf-8") == ""
    assert read_words("quiet", tmp_path) == []


def test_refuses_to_overwrite_and_leaves_the_files_alone(tmp_path: Path) -> None:
    write_fixture("demo", BOARD, ["ABLE"], directory=tmp_path)
    with pytest.raises(FileExistsError, match="demo.in"):
        write_fixture("demo", BOARD, ["OTHER"], directory=tmp_path)
    assert read_words("demo", tmp_path) == ["ABLE"]


def test_force_overwrites(tmp_path: Path) -> None:
    write_fixture("demo", BOARD, ["ABLE"], directory=tmp_path)
    write_fixture("demo", BOARD, ["OTHER"], force=True, directory=tmp_path)
    assert read_words("demo", tmp_path) == ["OTHER"]


@pytest.mark.parametrize("name", ["", "../escape", "a/b", ".hidden", "sp ace"])
def test_rejects_unsafe_names(name: str, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="name"):
        write_fixture(name, BOARD, [], directory=tmp_path)


def test_a_bad_board_file_is_named_in_the_error(tmp_path: Path) -> None:
    (tmp_path / "bad.in").write_text("2 ABC 3", encoding="utf-8")
    with pytest.raises(ValueError, match="bad.in"):
        read_board("bad", tmp_path)
