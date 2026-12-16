"""Fixture tests for the C++ solver binary."""

import os
from pathlib import Path

import pytest

from squaredle.board import BoardInfo
from squaredle.config import PROJECT_ROOT
from squaredle.solver import solve

FIXTURE_DIR = PROJECT_ROOT / "tests" / "boards"
FIXTURES = sorted(FIXTURE_DIR.glob("*.in"))

WORDLIST_DIR = Path(
    os.environ.get("SQUAREDLE_WORDLIST_DIR")
    or PROJECT_ROOT / "cpp" / "data" / "wordlists"
)
HAS_WORDLIST = (WORDLIST_DIR / "NWL2023.txt").is_file()
REQUIRE_WORDLIST = os.environ.get("REQUIRE_WORDLIST") == "1"


def test_wordlist_present_when_required() -> None:
    """Fail, rather than skip, when CI says the word list must be there."""
    if REQUIRE_WORDLIST:
        assert HAS_WORDLIST, f"REQUIRE_WORDLIST=1 but no word list in {WORDLIST_DIR}"


def _case_id(path: Path) -> str:
    """Return the stem of the path as the test case ID.
    tests/boards/benchmark-4x4.in -> benchmark-4x4
    """
    return path.stem


def test_fixtures_discovered() -> None:
    """Guard against an empty parametrize silently passing the whole suite.

    If the glob matches nothing, pytest collects zero cases and reports green --
    the same class of bug as test.ps1's unconditional exit 0.
    """
    assert len(FIXTURES) == 15


@pytest.mark.skipif(not HAS_WORDLIST, reason=f"no word list in {WORDLIST_DIR}")
@pytest.mark.parametrize("in_path", FIXTURES, ids=_case_id)
def test_fixture(in_path: Path) -> None:
    """Run the solver on a fixture and assert that the output is expected."""
    out_path = in_path.with_suffix(".out")
    assert out_path.exists(), f"missing expected output for {in_path.name}"

    expected = out_path.read_text(encoding="utf-8").split()
    actual = solve(BoardInfo.from_text(in_path.read_text(encoding="utf-8")))

    assert actual == expected
