"""Fixture tests for the C++ solver binary."""

import pytest

from squaredle.fixtures import fixture_names, read_board, read_words
from squaredle.solver import solve


@pytest.mark.needs_wordlist
@pytest.mark.parametrize("name", fixture_names())
def test_fixture(name: str) -> None:
    """Run the solver on a fixture and assert that the output is expected."""
    assert solve(read_board(name)) == read_words(name)
