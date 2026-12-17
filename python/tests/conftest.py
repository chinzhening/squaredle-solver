"""Shared test setup: the licensed word lists, which some tests and CI need."""

import os

import pytest

from squaredle.config import wordlist_dir, wordlist_files

WORDLIST_DIR = wordlist_dir()
MISSING_WORDLISTS = [path.name for path in wordlist_files() if not path.is_file()]
HAS_WORDLIST = not MISSING_WORDLISTS
WORDLIST_PROBLEM = (
    f"word lists missing from {WORDLIST_DIR}: {', '.join(MISSING_WORDLISTS)}"
)


def pytest_sessionstart(session: pytest.Session) -> None:
    """CI sets REQUIRE_WORDLIST=1: a missing list must fail the run, not skip."""
    if os.environ.get("REQUIRE_WORDLIST") == "1" and not HAS_WORDLIST:
        pytest.exit(f"REQUIRE_WORDLIST=1 but {WORDLIST_PROBLEM}", returncode=1)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip tests marked needs_wordlist when the lists are absent."""
    if HAS_WORDLIST:
        return
    skip = pytest.mark.skip(reason=WORDLIST_PROBLEM)
    for item in items:
        if "needs_wordlist" in item.keywords:
            item.add_marker(skip)
