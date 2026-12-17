"""Invoke the C++ solver binary and return the words found."""

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path

from squaredle.board import BoardInfo
from squaredle.config import get_config


class SolverError(RuntimeError):
    """The solver binary failed or could not be run."""


def run_solver(
    board: BoardInfo,
    *,
    solver_path: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the solver binary on a board and return the finished process."""
    binary = solver_path or get_config().SOLVER_PATH
    if not binary.exists():
        raise SolverError(f"Solver binary not found at {binary}")

    # The binary takes letters and board size as arguments and writes the words
    # it finds to stdout, one per line, sorted.
    return subprocess.run(
        [str(binary), board.letters, str(board.board_size)],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, **env} if env else None,
    )


def solve(board: BoardInfo, solver_path: Path | None = None) -> list[str]:
    """Run the solver on a board and return the words it found, sorted.

    The binary sorts its own output, so the order returned is the binary's.
    """
    result = run_solver(board, solver_path=solver_path)

    if result.returncode != 0:
        raise SolverError(
            f"Solver binary failed with exit code {result.returncode}: "
            f"{result.stderr.strip()}"
        )

    # .split() and not .split("\n") so empty solutions output [], not [""].
    return result.stdout.split()
