"""Tests for the command line: its arguments and where each command goes."""

import argparse

import pytest

from squaredle import cli


def record_runs(monkeypatch: pytest.MonkeyPatch) -> list[argparse.Namespace]:
    """Replace the daily run with one that records the arguments it was given."""
    calls: list[argparse.Namespace] = []

    def fake_run(args: argparse.Namespace) -> int:
        calls.append(args)
        return 0

    monkeypatch.setattr(cli, "_run", fake_run)
    return calls


def test_no_command_plays_the_daily_puzzle(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = record_runs(monkeypatch)

    assert cli.main([]) == 0
    assert len(calls) == 1


def test_run_is_the_same_command(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = record_runs(monkeypatch)

    assert cli.main(["run"]) == 0
    assert len(calls) == 1


def test_fixture_add_arguments() -> None:
    args = cli.build_parser().parse_args(
        ["fixture", "add", "https://squaredle.app/?puzzle=a", "--name", "b", "--force"]
    )
    assert (args.url, args.name, args.force) == (
        "https://squaredle.app/?puzzle=a",
        "b",
        True,
    )


def test_fixture_generate_arguments() -> None:
    args = cli.build_parser().parse_args(
        ["fixture", "generate", "8", "--seed", "1", "--blanks", "3"]
    )
    assert (args.size, args.seed, args.blanks, args.force) == (8, 1, 3, False)


@pytest.mark.parametrize(
    "argv",
    [["fixture"], ["fixture", "generate", "8"], ["fixture", "add"], ["nonsense"]],
)
def test_incomplete_commands_are_usage_errors(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(argv)
    assert exc.value.code == 2


def test_name_comes_from_the_puzzle_parameter() -> None:
    assert cli.name_from_url("https://squaredle.app/?puzzle=foo") == "foo"


@pytest.mark.parametrize(
    "url", ["https://squaredle.app/", "https://squaredle.app/?puzzle="]
)
def test_url_without_a_puzzle_needs_a_name(url: str) -> None:
    with pytest.raises(ValueError, match="puzzle"):
        cli.name_from_url(url)
