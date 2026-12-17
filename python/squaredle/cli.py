"""Command line for the squaredle package.

    python -m squaredle                    play today's puzzle (same as `run`)
    python -m squaredle fixture add URL    scrape a puzzle link into tests/boards
    python -m squaredle fixture generate SIZE --seed N
                                           make a seeded random board there

`make run`, `make fixture` and `make genboard` wrap these. The browser client is
imported only by the commands that need it, so generating a board starts no
browser and needs no Playwright install.
"""

import argparse
import asyncio
import logging
from collections.abc import Callable
from urllib.parse import parse_qs, urlparse

from squaredle import fixtures
from squaredle.board import BoardInfo
from squaredle.config import PROJECT_ROOT
from squaredle.generate import generate, generated_name
from squaredle.solver import solve

Handler = Callable[[argparse.Namespace], int]


def name_from_url(url: str) -> str:
    """Return the `puzzle` query parameter, e.g. ?puzzle=foo -> foo."""
    names = parse_qs(urlparse(url).query).get("puzzle")
    if not names or not names[0]:
        raise ValueError(f"No ?puzzle=<name> in {url}; pass --name instead")
    return names[0]


def _store(name: str, board: BoardInfo, force: bool) -> None:
    """Solve a board, write it as a fixture and report what was written."""
    # Solve before writing anything, so a solver failure leaves no half fixture.
    words = solve(board)
    in_path, out_path = fixtures.write_fixture(name, board, words, force=force)
    print(f"{in_path.relative_to(PROJECT_ROOT)}: {board.to_text()}")
    print(f"{out_path.relative_to(PROJECT_ROOT)}: {len(words)} words")


def _run(args: argparse.Namespace) -> int:
    from squaredle.daily import run  # imports the browser client

    # Root logger setup belongs to the entry point, not an imported module.
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
    return 0


def _fixture_add(args: argparse.Namespace) -> int:
    from squaredle.client import fetch_board  # imports the browser client

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        name = args.name or name_from_url(args.url)
        _store(name, asyncio.run(fetch_board(args.url)), args.force)
    except Exception as e:
        logging.error(f"error: {e}")
        return 1
    return 0


def _fixture_generate(args: argparse.Namespace) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        board = generate(args.size, args.seed, args.blanks)
        _store(generated_name(args.size, args.seed, args.blanks), board, args.force)
    except Exception as e:
        logging.error(f"error: {e}")
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="squaredle",
        description="Solve Squaredle puzzles and manage the board fixtures.",
    )
    commands = parser.add_subparsers(dest="command", metavar="command")

    run = commands.add_parser("run", help="play today's puzzle (the default)")
    run.set_defaults(handler=_run)

    fixture = commands.add_parser("fixture", help="add boards to tests/boards")
    actions = fixture.add_subparsers(dest="action", metavar="action", required=True)

    add = actions.add_parser("add", help="scrape a puzzle link into a fixture")
    add.add_argument("url", help="Squaredle puzzle link")
    add.add_argument("--name", help="fixture name (default: the ?puzzle= value)")
    add.add_argument("--force", action="store_true", help="overwrite existing")
    add.set_defaults(handler=_fixture_add)

    gen = actions.add_parser("generate", help="make a seeded random board")
    gen.add_argument("size", type=int, help="board side length, 3 to 10")
    gen.add_argument("--seed", type=int, required=True, help="random seed")
    gen.add_argument("--blanks", type=int, default=0, help="cells to blank out")
    gen.add_argument("--force", action="store_true", help="overwrite existing")
    gen.set_defaults(handler=_fixture_generate)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # No command given: play today's puzzle, as `python -m squaredle` always has.
    handler: Handler = getattr(args, "handler", _run)
    return handler(args)
