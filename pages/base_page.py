from playwright.sync_api import Page

class BasePage:
    """
    BasePage is the parent class for all Page Object classes.
    It provides common helper methods to interact with the browser.
    Page-specific locators and actions belong in child classes.
    """

    def __init__(self, page: Page):
        self.page = page

    def navigate_to(self, url: str):
        """Navigate to a URL (local file or web URL)."""
        self.page.goto(url)

    def get_title(self) -> str:
        """Return the current page title."""
        return self.page.title()

    def get_current_url(self) -> str:
        """Return the current page URL."""
        return self.page.url

    def wait_for_visible(self, selector: str, timeout: int = 10000):
        """Wait until an element is visible."""
        self.page.locator(selector).wait_for(state="visible", timeout=timeout)

    def click(self, selector: str):
        """Click an element by selector."""
        self.page.locator(selector).click()

    def fill(self, selector: str, value: str):
        """Fill an input element by selector."""
        self.page.locator(selector).fill(str(value))

    def get_text(self, selector: str) -> str:
        """Return visible text of an element by selector."""
        return self.page.locator(selector).inner_text().strip()

    def take_screenshot(self, path: str):
        """Save a full-page screenshot to the given path."""
        self.page.screenshot(path=path, full_page=True)