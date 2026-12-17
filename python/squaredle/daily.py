"""Play today's puzzle: scrape it, solve it, type the words in, publish the result."""

import logging

from squaredle.client import PlaywrightSquaredleClient
from squaredle.config import get_config
from squaredle.parse import parse_board
from squaredle.solver import solve
from squaredle.writers import SolveResult, build_writer


async def run() -> None:
    config = get_config()

    # TODO: use c++ bindings instead of temp directory
    # reduce file i/o from python and cpp and creates more options for interoperability
    # qn: is there a way to speedup trie generation. serializing the trie
    #     directly instead of re-generating it from scratch each time.

    async with PlaywrightSquaredleClient() as client:
        board_info = parse_board(await client.get_board_html(config.URL))

        words = solve(board_info)
        logging.info(f"Words found: {len(words)}")

        outcomes = await client.input_words(words)

        share_text = await client.get_results()

        # TODO: telegram (bot) writer -> possible but probably won't deploy

        # set up run daily job on github actions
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
