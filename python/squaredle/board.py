from dataclasses import dataclass
from typing import Self

MAX_BOARD_SIZE = 10
MIN_BOARD_SIZE = 3
BLANK = "_"


@dataclass(frozen=True)
class BoardInfo:
    """A puzzle board: its difficulty rating, letters, and side length.

    Deliberately free of scraping concerns: HTML parsing lives in client.py,
    so importing a board does not drag BeautifulSoup in behind it.
    """

    rating: float
    letters: str
    board_size: int

    def __post_init__(self) -> None:
        if not MIN_BOARD_SIZE <= self.board_size <= MAX_BOARD_SIZE:
            raise ValueError(
                f"board_size must be between {MIN_BOARD_SIZE} and "
                f"{MAX_BOARD_SIZE}, got {self.board_size}"
            )

        cells = self.board_size * self.board_size
        if len(self.letters) != cells:
            raise ValueError(
                f"letters must have {cells} characters for a "
                f"{self.board_size}x{self.board_size} board, got {len(self.letters)}"
            )

        bad = sorted({c for c in self.letters if not ("A" <= c <= "Z" or c == BLANK)})
        if bad:
            raise ValueError(f"letters must be A-Z or '{BLANK}', found: {bad}")

    @classmethod
    def from_text(cls, text: str) -> Self:
        """Parse the `<rating> <letters> <size>` fixture format."""
        fields = text.split()
        if len(fields) != 3:
            raise ValueError(
                f"expected '<rating> <letters> <size>', got {len(fields)} fields"
            )
        rating, letters, board_size = fields
        try:
            rating_value = float(rating)
            size_value = int(board_size)
        except ValueError as e:
            raise ValueError(f"rating and size must be numbers: {text!r}") from e

        return cls(rating=rating_value, letters=letters, board_size=size_value)

    def to_text(self) -> str:
        "Fixture format. Whole ratings (e.g. 2) are written without decimal point."
        display_rating = (
            str(int(self.rating)) if self.rating.is_integer() else str(self.rating)
        )
        return f"{display_rating} {self.letters} {self.board_size}"
