"""Turn a Squaredle puzzle link into a board fixture.

    uv run --directory python python -m squaredle.fixture \\
        "https://squaredle.app/?puzzle=<name>" [--name NAME] [--force]

Scrapes the board, writes tests/boards/<name>.in in the
`<rating> <letters> <size>` format, runs the current solver binary on it and
writes its output to tests/boards/<name>.out.

The .out is a snapshot of what the solver finds today, not Squaredle's answer
list: it catches regressions, not wrong answers. Read it before committing.
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from squaredle.board import BoardInfo
from squaredle.client import PlaywrightSquaredleClient, parse_board
from squaredle.config import PROJECT_ROOT
from squaredle.solver import solve

FIXTURE_DIR = PROJECT_ROOT / "tests" / "boards"


def name_from_url(url: str) -> str:
    """Return the `puzzle` query parameter, e.g. ?puzzle=foo -> foo."""
    names = parse_qs(urlparse(url).query).get("puzzle")
    if not names or not names[0]:
        raise ValueError(f"No ?puzzle=<name> in {url}; pass --name instead")
    return names[0]


def format_rating(rating: float) -> str:
    """2.0 -> "2", 2.5 -> "2.5", matching the existing fixtures."""
    return str(int(rating)) if rating.is_integer() else str(rating)


def format_in(board: BoardInfo) -> str:
    return f"{format_rating(board.rating)} {board.letters} {board.board_size}"


async def scrape(url: str) -> BoardInfo:
    client = PlaywrightSquaredleClient()
    await client.start()
    try:
        return parse_board(await client.get_board_html(url))
    finally:
        await client.close()


def write_fixture(board: BoardInfo, name: str, force: bool) -> tuple[Path, Path]:
    in_path = FIXTURE_DIR / f"{name}.in"
    out_path = FIXTURE_DIR / f"{name}.out"

    if not force:
        existing = [p for p in (in_path, out_path) if p.exists()]
        if existing:
            raise FileExistsError(
                f"{', '.join(p.name for p in existing)} already exists; "
                "pass --force to overwrite"
            )

    # Solve before writing anything, so a solver failure leaves no half fixture.
    words = solve(board)

    # No trailing newline on .in, matching the existing fixtures.
    in_path.write_text(format_in(board), encoding="utf-8")
    out_path.write_text("".join(f"{w}\n" for w in words), encoding="utf-8")
    return in_path, out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Turn a Squaredle puzzle link into a board fixture."
    )
    parser.add_argument("url", help="Squaredle puzzle link")
    parser.add_argument("--name", help="fixture name (default: ?puzzle= value)")
    parser.add_argument("--force", action="store_true", help="overwrite existing")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    try:
        name = args.name or name_from_url(args.url)
        board = asyncio.run(scrape(args.url))
        in_path, out_path = write_fixture(board, name, args.force)
    except Exception as e:
        logging.error(f"error: {e}")
        return 1

    words = len(out_path.read_text(encoding="utf-8").split())
    print(f"{in_path.relative_to(PROJECT_ROOT)}: {format_in(board)}")
    print(f"{out_path.relative_to(PROJECT_ROOT)}: {words} words")
    return 0


if __name__ == "__main__":
    sys.exit(main())
