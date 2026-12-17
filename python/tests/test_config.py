"""Tests for the word list directory lookup."""

from pathlib import Path

import pytest

from squaredle.config import DEFAULT_WORDLIST_DIR, wordlist_dir


def test_defaults_to_the_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SQUAREDLE_WORDLIST_DIR", raising=False)
    assert wordlist_dir() == DEFAULT_WORDLIST_DIR


def test_follows_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SQUAREDLE_WORDLIST_DIR", str(tmp_path))
    assert wordlist_dir() == tmp_path


def test_empty_value_counts_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SQUAREDLE_WORDLIST_DIR", "")
    assert wordlist_dir() == DEFAULT_WORDLIST_DIR
