from pathlib import Path
from playwright.sync_api import Page, Locator, expect

class BasePage:
    """
    BasePage is the parent class for all Page Object classes.
    It provides common helper methods to interact with the browser.
    Page-specific locators and actions belong in child classes.
    """

    def __init__(self, page: Page) -> None:
        self.page: Page = page

    # ---------- Navigation ----------
    def navigate_to(self, url: str, wait_until: str = "domcontentloaded") -> None:
        """Navigate to a URL and wait for DOM to load."""
        self.page.goto(url, wait_until=wait_until)

    def reload_page(self) -> None:
        self.page.reload(wait_until="domcontentloaded")

    def go_back(self) -> None:
        self.page.go_back(wait_until="domcontentloaded")

    def go_forward(self) -> None:
        self.page.go_forward(wait_until="domcontentloaded")

    def get_title(self) -> str:
        """Return the current page title."""
        return self.page.title()

    def get_current_url(self) -> str:
        """Return the current page URL."""
        return self.page.url

    def wait_for_url(self, url: str, timeout: int = 10000) -> None:
        self.page.wait_for_url(url, timeout=timeout)

    def wait_for_load_state(self, state: str = "networkidle", timeout: int = 10000) -> None:
        self.page.wait_for_load_state(state, timeout=timeout)

    # ---------- Locator helper ----------
    def _to_locator(self, locator_or_selector: Locator | str) -> Locator:
        """Accept Playwright Locator as main way, selector string for old tests."""
        if isinstance(locator_or_selector, str):
            return self.page.locator(locator_or_selector)
        return locator_or_selector

    # ---------- Actions, Locator based ----------
    def wait_for_visible(self, locator_or_selector: Locator | str, timeout: int = 10000) -> None:
        """Wait until an element is visible."""
        self._to_locator(locator_or_selector).wait_for(state="visible", timeout=timeout)

    def wait_for_hidden(self, locator_or_selector: Locator | str, timeout: int = 10000) -> None:
        self._to_locator(locator_or_selector).wait_for(state="hidden", timeout=timeout)

    def click(self, locator_or_selector: Locator | str) -> None:
        """Click an element by Locator, selector string kept for old tests."""
        self._to_locator(locator_or_selector).click()

    def fill(self, locator_or_selector: Locator | str, value: str | int | float) -> None:
        """Fill an input element by Locator, selector string kept for old tests."""
        self._to_locator(locator_or_selector).fill(str(value))

    def type_text(self, locator_or_selector: Locator | str, value: str) -> None:
        """Type key by key, use when input events or counter must update."""
        self._to_locator(locator_or_selector).press_sequentially(value)

    def press_key(self, locator_or_selector: Locator | str, key: str) -> None:
        """Keyboard concept: Enter, Tab, Escape, etc."""
        self._to_locator(locator_or_selector).press(key)

    def hover(self, locator_or_selector: Locator | str) -> None:
        self._to_locator(locator_or_selector).hover()

    def scroll_into_view(self, locator_or_selector: Locator | str) -> None:
        self._to_locator(locator_or_selector).scroll_into_view_if_needed()

    def get_text(self, locator_or_selector: Locator | str) -> str:
        """Return visible text of an element by Locator."""
        return self._to_locator(locator_or_selector).inner_text().strip()

    def get_input_value(self, locator_or_selector: Locator | str) -> str:
        return self._to_locator(locator_or_selector).input_value()

    def is_visible(self, locator_or_selector: Locator | str) -> bool:
        return self._to_locator(locator_or_selector).is_visible()

    def is_enabled(self, locator_or_selector: Locator | str) -> bool:
        return self._to_locator(locator_or_selector).is_enabled()

    # ---------- Expect helpers, auto-retry ----------
    def expect_visible(self, locator: Locator, timeout: int = 10000) -> None:
        expect(locator).to_be_visible(timeout=timeout)

    def expect_hidden(self, locator: Locator, timeout: int = 10000) -> None:
        expect(locator).to_be_hidden(timeout=timeout)

    def expect_text_contains(self, locator: Locator, text: str, timeout: int = 10000) -> None:
        expect(locator).to_contain_text(text, timeout=timeout)

    def expect_enabled(self, locator: Locator, timeout: int = 10000) -> None:
        expect(locator).to_be_enabled(timeout=timeout)

    def expect_disabled(self, locator: Locator, timeout: int = 10000) -> None:
        expect(locator).to_be_disabled(timeout=timeout)

    # ---------- Screenshot ----------
    def take_screenshot(self, path: str | Path) -> Path:
        """Save a full-page screenshot, create folder if missing, return path."""
        screenshot_path = Path(path)
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=str(screenshot_path), full_page=True)
        return screenshot_path

    def take_element_screenshot(self, locator: Locator, path: str | Path) -> Path:
        screenshot_path = Path(path)
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        locator.screenshot(path=str(screenshot_path))
        return screenshot_path