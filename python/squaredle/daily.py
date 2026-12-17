"""Play today's puzzle: scrape it, solve it, type the words in, publish the result."""

import logging

from squaredle.client import PlaywrightSquaredleClient
from squaredle.config import get_config
from squaredle.parse import parse_board
from squaredle.solver import solve
from squaredle.writers import SolveResult, build_writer


async def run() -> None:
    config = get_config()

    async with PlaywrightSquaredleClient(headless=config.HEADLESS) as client:
        board_info = parse_board(await client.get_board_html(config.URL))

        words = solve(board_info)
        logging.info(f"Words found: {len(words)}")

        outcomes = await client.input_words(words)

        share_text = await client.get_results()

        # TODO: telegram (bot) writer -> possible but probably won't deploy
        async with build_writer(config) as writer:
            await writer.write(
                SolveResult(
                    url=config.URL,
                    board=board_info,
                    words=words,
                    share_text=share_text,
                    outcomes=outcomes,
                )
            )
