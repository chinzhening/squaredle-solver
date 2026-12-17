"""Board fixtures: the boards in tests/boards and the solver's output for each.

A fixture is two files, `<name>.in` and `<name>.out`; tests/boards/README.md
describes them. This module is responsible for reading and writing fixtures.
"""

import re
from pathlib import Path

from squaredle.board import BoardInfo
from squaredle.config import PROJECT_ROOT

FIXTURE_DIR = PROJECT_ROOT / "tests" / "boards"

# A name becomes a file name and can come from a URL: no separators, and no
# leading dot.
_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def fixture_paths(name: str, directory: Path = FIXTURE_DIR) -> tuple[Path, Path]:
    """The `.in` and `.out` paths for a fixture name."""
    return directory / f"{name}.in", directory / f"{name}.out"


def fixture_names(directory: Path = FIXTURE_DIR) -> list[str]:
    """Every fixture that has an `.in` file, sorted."""
    return sorted(path.stem for path in directory.glob("*.in"))


def read_board(name: str, directory: Path = FIXTURE_DIR) -> BoardInfo:
    in_path, _ = fixture_paths(name, directory)
    try:
        return BoardInfo.from_text(in_path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"{in_path}: {e}") from e


def read_words(name: str, directory: Path = FIXTURE_DIR) -> list[str]:
    """The expected words, one per line in the file; empty for an empty file."""
    _, out_path = fixture_paths(name, directory)
    return out_path.read_text(encoding="utf-8").split()


def write_fixture(
    name: str,
    board: BoardInfo,
    words: list[str],
    *,
    force: bool = False,
    directory: Path = FIXTURE_DIR,
) -> tuple[Path, Path]:
    """Write `<name>.in` and `<name>.out`, refusing to replace either unless forced.

    The caller solves the board and passes the words, so a solver failure
    happens before anything is written and leaves no half fixture.
    """
    if not _NAME_RE.match(name):
        raise ValueError(
            f"fixture name must be letters, digits, '.', '_' or '-', got {name!r}"
        )

    in_path, out_path = fixture_paths(name, directory)
    if not force:
        existing = [p for p in (in_path, out_path) if p.exists()]
        if existing:
            raise FileExistsError(
                f"{', '.join(p.name for p in existing)} already exists; "
                "pass --force to overwrite"
            )

    in_path.write_text(board.to_text(), encoding="utf-8")
    out_path.write_text("".join(f"{w}\n" for w in words), encoding="utf-8")
    return in_path, out_path
