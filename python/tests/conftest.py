"""Shared test setup: the licensed word lists, which some tests and CI need."""

import os

import pytest

from squaredle.config import wordlist_dir

WORDLIST_DIR = wordlist_dir()
HAS_WORDLISTS = (WORDLIST_DIR / "NWL2023.txt").is_file() and (
    WORDLIST_DIR / "long_words.txt"
).is_file()


def pytest_sessionstart(session: pytest.Session) -> None:
    """CI sets REQUIRE_WORDLIST=1: a missing list must fail the run, not skip."""
    if os.environ.get("REQUIRE_WORDLIST") == "1" and not HAS_WORDLISTS:
        pytest.exit(
            f"REQUIRE_WORDLIST=1 but no word list in {WORDLIST_DIR}", returncode=1
        )


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip tests marked needs_wordlist when the lists are absent."""
    if HAS_WORDLISTS:
        return
    skip = pytest.mark.skip(reason=f"no word list in {WORDLIST_DIR}")
    for item in items:
        if "needs_wordlist" in item.keywords:
            item.add_marker(skip)
