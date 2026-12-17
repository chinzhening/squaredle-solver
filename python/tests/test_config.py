"""Tests for the word list directory lookup."""

from pathlib import Path

import pytest
from pydantic_settings import SettingsConfigDict

from squaredle.config import (
    DEFAULT_WORDLIST_DIR,
    WORDLIST_FILES,
    Config,
    wordlist_dir,
    wordlist_files,
)


class IsolatedConfig(Config):
    """Config that ignores python/.env, so a developer's own file cannot leak into a
    test."""

    model_config = SettingsConfigDict(env_file=None)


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


def test_wordlist_files_follow_the_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SQUAREDLE_WORDLIST_DIR", str(tmp_path))
    assert wordlist_files() == [tmp_path / name for name in WORDLIST_FILES]


def test_browser_is_headless_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HEADLESS", raising=False)
    assert IsolatedConfig().HEADLESS is True


def test_headless_can_be_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HEADLESS", "false")
    assert IsolatedConfig().HEADLESS is False
