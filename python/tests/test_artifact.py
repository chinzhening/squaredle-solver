"""Tests for the trie artifact: building it, loading it, and falling back."""

import os
import struct
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from squaredle.board import BoardInfo
from squaredle.config import PROJECT_ROOT, get_config

FIXTURE_DIR = PROJECT_ROOT / "tests" / "boards"
FIXTURES = sorted(FIXTURE_DIR.glob("*.in"))

SOLVER = get_config().SOLVER_PATH
BUILD_TRIE = SOLVER.with_name("build_trie")

WORDLIST_DIR = Path(
    os.environ.get("SQUAREDLE_WORDLIST_DIR")
    or PROJECT_ROOT / "cpp" / "data" / "wordlists"
)
HAS_WORDLIST = (WORDLIST_DIR / "NWL2023.txt").is_file()
needs_wordlist = pytest.mark.skipif(
    not HAS_WORDLIST, reason=f"no word list in {WORDLIST_DIR}"
)

HEADER_SIZE = 32
MAGIC = b"\x89SQTR\r\n\x1a"
BOARD = BoardInfo(rating=2, letters="DROEBPMEL", board_size=3)


def run_main(
    board: BoardInfo, trie_path: Path, **env: str
) -> subprocess.CompletedProcess[str]:
    """Run the solver with SQUAREDLE_TRIE_PATH pointing at `trie_path`."""
    return subprocess.run(
        [str(SOLVER), board.letters, str(board.board_size)],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "SQUAREDLE_TRIE_PATH": str(trie_path), **env},
    )


def build_artifact(path: Path) -> None:
    subprocess.run([str(BUILD_TRIE), str(path)], check=True, capture_output=True)


@pytest.fixture(scope="session")
def artifact(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One artifact built from the real word lists, shared by the tests."""
    if not HAS_WORDLIST:
        pytest.skip(f"no word list in {WORDLIST_DIR}")
    if not BUILD_TRIE.exists():
        pytest.fail(f"build_trie not found at {BUILD_TRIE}; run `make build`")
    path = tmp_path_factory.mktemp("artifact") / "words.trie"
    build_artifact(path)
    return path


def _patch(data: bytes, offset: int, new: bytes) -> bytes:
    return data[:offset] + new + data[offset + len(new) :]


# name -> (how to damage a good artifact, what the warning must say).
# Offsets: version at 8, trie type at 10, payload from 32.
CORRUPTIONS: dict[str, tuple[Callable[[bytes], bytes], str]] = {
    "empty": (lambda b: b"", "truncated"),
    "shorter-than-header": (lambda b: b[:20], "truncated"),
    "payload-cut": (lambda b: b[:100], "checksum mismatch"),
    "bad-magic": (lambda b: b"x" + b[1:], "Not a trie artifact"),
    "wrong-version": (lambda b: _patch(b, 8, b"\x09"), "does not match this build"),
    "wrong-type": (lambda b: _patch(b, 10, b"\x07"), "Unsupported trie type"),
    "flipped-byte": (
        lambda b: _patch(b, 1000, bytes([b[1000] ^ 0xFF])),
        "checksum mismatch",
    ),
}


@needs_wordlist
def test_build_trie_output_is_well_formed_and_deterministic(tmp_path: Path) -> None:
    first, second = tmp_path / "a.trie", tmp_path / "b.trie"
    build_artifact(first)
    build_artifact(second)

    data = first.read_bytes()
    assert data == second.read_bytes()
    assert data[:8] == MAGIC

    # The payload starts with a node count, 8 bytes per node follow.
    (nodes,) = struct.unpack_from("<I", data, HEADER_SIZE)
    assert len(data) == HEADER_SIZE + 4 + 8 * nodes


@needs_wordlist
@pytest.mark.parametrize("in_path", FIXTURES, ids=lambda p: p.stem)
def test_artifact_and_fallback_agree(
    in_path: Path, artifact: Path, tmp_path: Path
) -> None:
    board = BoardInfo.from_text(in_path.read_text(encoding="utf-8"))

    loaded = run_main(board, artifact)
    fallback = run_main(board, tmp_path / "missing.trie")

    assert loaded.returncode == 0
    assert loaded.stderr == ""  # nothing to warn about
    assert fallback.returncode == 0
    assert "warning:" in fallback.stderr
    assert loaded.stdout == fallback.stdout


@needs_wordlist
@pytest.mark.parametrize("name", CORRUPTIONS)
def test_broken_artifact_falls_back_with_warning(
    name: str, artifact: Path, tmp_path: Path
) -> None:
    damage, expected = CORRUPTIONS[name]
    broken = tmp_path / "broken.trie"
    broken.write_bytes(damage(artifact.read_bytes()))

    good = run_main(BOARD, artifact)
    result = run_main(BOARD, broken)

    assert result.returncode == 0
    assert "warning:" in result.stderr
    assert expected in result.stderr
    assert result.stdout == good.stdout


def test_error_when_neither_artifact_nor_word_lists(tmp_path: Path) -> None:
    result = run_main(
        BOARD,
        tmp_path / "missing.trie",
        SQUAREDLE_WORDLIST_DIR=str(tmp_path / "no-lists"),
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert "trie artifact" in result.stderr  # both causes are reported
    assert "word list" in result.stderr
