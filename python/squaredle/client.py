import contextlib
import json
import logging
from types import TracebackType
from typing import Protocol, Self

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    TimeoutError,
    async_playwright,
)

from squaredle.board import BoardInfo
from squaredle.parse import parse_board
from squaredle.results import SolutionState, WordOutcomes, classify, parse_solution

# Solution blobs for one board only. The mode is an argument rather than a
# field parsed back out later, and the two patterns are exact because
# "-solution" is a suffix of "-xp-solution" -- an endsWith would match both and
# reading the wrong board's blob marks every word rejected.
_READ_SOLUTIONS_JS = """
    (xp) => {
        const re = xp
            ? /^squaredle-\\d{4}\\/\\d{2}\\/\\d{2}-xp-solution$/
            : /^squaredle-\\d{4}\\/\\d{2}\\/\\d{2}-solution$/;
        return Object.keys(localStorage)
            .filter(k => re.test(k))
            .map(k => ({ key: k, value: localStorage.getItem(k) }));
    }
"""

# The raw stored solution for the current mode. This changes whenever a word
# is recorded.
_SOLUTION_SIGNATURE_JS = """
    (xp) => {
        const re = xp
            ? /^squaredle-\\d{4}\\/\\d{2}\\/\\d{2}-xp-solution$/
            : /^squaredle-\\d{4}\\/\\d{2}\\/\\d{2}-solution$/;
        return Object.keys(localStorage)
            .filter(k => re.test(k))
            .sort()
            .map(k => k + "=" + localStorage.getItem(k))
            .join("|");
    }
"""


class SquaredleClient(Protocol):
    async def start(self) -> None:
        """Start the client, e.g. launch browser."""
        ...

    async def get_board_html(self, url: str) -> str:
        """Navigate to URL, dismiss onboarding, return page HTML with board."""
        ...

    async def input_words(self, words: list[str]) -> WordOutcomes | None:
        """Type words into the board, dismissing any feedback popups and the
        explainer overlay as they appear, and report what each word did."""
        ...

    async def get_results(self) -> str:
        """Return the text of the results popup."""
        ...

    async def close(self) -> None:
        """Release browser resources."""
        ...


class PlaywrightSquaredleClient:
    def __init__(self, *, headless: bool = True) -> None:
        self._headless = headless
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    @property
    def page(self) -> Page:
        """The open page; raises when the client has not been started."""
        if self._page is None:
            raise RuntimeError("Playwright client not started. Call start() first.")
        return self._page

    async def __aenter__(self) -> Self:
        try:
            await self.start()
        except BaseException:
            # __aexit__ does not run when __aenter__ raises, and a failed
            # launch can leave the driver process behind.
            await self.close()
            raise
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()

    async def start(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self._headless)
        self._context = await self._browser.new_context(
            # visible window has a default fixed size: 1280x720
            # viewport overflows a smaller window and clips the board.
            no_viewport=not self._headless,
        )
        self._page = await self._context.new_page()

        self.page.set_default_timeout(5000)
        self.page.set_default_navigation_timeout(20_000)

    async def get_board_html(self, url: str) -> str:

        logging.info("Fetching HTML...")
        await self.page.goto(url, wait_until="networkidle")

        # Skip tutorial
        logging.info("Skipping tutorial...")
        try:
            await self.page.click(".skipTutorial")
            await self.page.click("#confirmAccept")
        except Exception:
            logging.info("Closing popup...")
            popups = await self.page.query_selector_all(".popup")
            for popup in popups:
                if await popup.is_visible():
                    close = await popup.query_selector(".closeBtn")
                    if close:
                        await close.click()

        await self.page.wait_for_selector(".board")
        return await self.page.content()

    async def input_words(self, words: list[str]) -> WordOutcomes | None:

        logging.info("Inputting found words...")
        is_xp = "level=xp" in self.page.url
        for word in words:
            before = await self.page.evaluate(_SOLUTION_SIGNATURE_JS, is_xp)
            await self.page.type("body", word)
            await self.page.keyboard.press("Enter")
            await self._wait_for_record(before, is_xp)

            await self._close_popups()
            await self._close_explainer()

        await self._close_explainer()

        # After every submission, so every write has landed: this is the only
        # read, and needs no baseline.
        state = await self._read_solution_state()
        if state is None:
            logging.warning("No solution state readable; outcomes not measured")
            return None

        outcomes = classify(words, state)
        logging.info(
            f"Submitted {len(words)}: {len(outcomes.accepted)} accepted, "
            f"{len(outcomes.bonus)} bonus, {len(outcomes.rejected)} rejected"
        )
        return outcomes

    async def _read_solution_state(self) -> SolutionState | None:
        """Squaredle's record of the board being played, snapshotted from localStorage.

        Requires exactly one stored solution for the current mode.
        """

        # The mode comes from the URL navigated to, so the client needs no
        # config to know which board it is on.
        is_xp = "level=xp" in self.page.url

        try:
            entries = await self.page.evaluate(_READ_SOLUTIONS_JS, is_xp)
        except Exception as e:
            logging.warning(f"Could not read localStorage: {e}")
            return None

        states = [
            state
            for entry in entries
            if (state := parse_solution(entry["key"], entry["value"])) is not None
        ]

        # A persistent profile can hold several days for the same mode, and
        # reading the wrong one marks every word rejected -- so refuse rather
        # than pick.
        if len(states) != 1:
            logging.warning(
                f"Expected one stored {'xp' if is_xp else 'normal'} solution, "
                f"found {len(states)}"
            )
            return None

        return states[0]

    async def _wait_for_record(self, before: str, is_xp: bool) -> None:
        """Wait until the game has recorded the word just entered."""
        with contextlib.suppress(TimeoutError):
            await self.page.wait_for_function(
                f"(xp) => ({_SOLUTION_SIGNATURE_JS})(xp) !== {json.dumps(before)}",
                arg=is_xp,
                timeout=50,
            )

    async def _close_popups(self) -> None:
        for popup in await self.page.query_selector_all(".popup"):
            if await popup.is_visible():
                close = await popup.query_selector(".closeBtn")
                if close:
                    await close.click()

    async def _close_explainer(self) -> None:

        for element_id in ["explainerPermaClose", "explainerClose"]:
            try:
                element = await self.page.query_selector(f"#{element_id}")
                if element and await element.is_visible():
                    await self.page.click(f"#{element_id}")
                    return
            except Exception as e:
                logging.error(f"Error closing explainer: {e}")
                continue

    async def get_results(self) -> str:

        try:
            await self.page.click(".sh4reBtn")

            share = self.page.locator("#shareContent")
            initial = await share.inner_text()

            await self.page.wait_for_function(
                """
                ({ initial }) => {
                    const el = document.querySelector("#shareContent");
                    return el && el.innerText !== initial;
                }
                """,
                arg={"initial": initial},
                timeout=10000,
            )

            result = await share.inner_text()

            logging.info("Fetching Results (success)")
            return result.strip()

        except TimeoutError as e:
            logging.warning(f"Fetching Results (timeout): {e}")

            share = self.page.locator("#shareContent")
            result = await share.inner_text()
            return result.strip()

        except Exception as e:
            logging.info(f"Fetching Results (error): {e}")

        return ""

    async def close(self) -> None:
        if self._page:
            await self.page.close()
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()


async def fetch_board(url: str) -> BoardInfo:
    """Open a puzzle page in a fresh browser and return its board."""
    async with PlaywrightSquaredleClient() as client:
        return parse_board(await client.get_board_html(url))
