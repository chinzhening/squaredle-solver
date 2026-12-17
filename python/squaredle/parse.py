"""Extract a board from a scraped Squaredle page."""

import logging
import math

from bs4 import BeautifulSoup
from bs4.element import Tag

from squaredle.board import MAX_BOARD_SIZE, MIN_BOARD_SIZE, BoardInfo


def parse_board(html: str) -> BoardInfo:
    """Extract a board from a scraped page."""
    soup = BeautifulSoup(html, "html.parser")

    board = soup.find("div", class_="board")
    if not board:
        raise ValueError("Board not found in the page source.")

    rating = _extract_rating(soup)
    letters = _extract_letters(board)

    try:
        board_size = _extract_board_size(len(letters))
    except ValueError as e:
        logging.exception(e)
        raise

    logging.info(f"Rating: {rating}")
    logging.info(f"Board: {letters}")
    logging.info(f"Boardsize: {board_size}")

    return BoardInfo(rating=rating, letters=letters, board_size=board_size)


def _parse_star(star: Tag) -> float:
    classes = star.get_attribute_list("class")
    styles = star.get_attribute_list("style")
    logging.debug(f"Star classes: {classes}, styles: {styles}")

    if classes and "halfStar" in classes:
        return 0.5
    elif styles and "fill: none;" in styles:
        return 0

    return 1


def _extract_rating(soup: BeautifulSoup) -> float:
    difficulty_note = soup.find("div", class_="p difficultyNote")
    if not difficulty_note:
        raise ValueError("Difficulty note not found in the page source.")
    stars = difficulty_note.find_all("svg")
    return sum(_parse_star(star) for star in stars)


def _extract_letters(board: Tag) -> str:
    letters: list[str] = []
    for t in board.find_all("div", class_="letter"):
        unnecessary_wrapper = t.find(class_="unnecessaryWrapper")
        if unnecessary_wrapper and unnecessary_wrapper.contents:
            letter = unnecessary_wrapper.contents[0].text
            if letter == " ":
                letter = "_"
            letters.append(letter)
    return "".join(letters)


def _extract_board_size(count: int) -> int:
    board_size = math.isqrt(count)
    if (
        board_size * board_size != count
        or not MIN_BOARD_SIZE <= board_size <= MAX_BOARD_SIZE
    ):
        raise ValueError(f"Unable to determine board size: {count} spaces found")
    return board_size
