import re
from pathlib import Path
from pages.base_page import BasePage
from playwright.sync_api import Page, Locator, expect

class PaymentPage(BasePage):
    """Page Object for demo_payment.html: Pay (UPI/Card), Refund, and History."""

    def __init__(self, page: Page) -> None:
        super().__init__(page)

        # Alt text, Title: Logo and heading, one locator each
        self.logo: Locator = page.get_by_alt_text("Secure Payment Logo")
        self.heading: Locator = page.get_by_title("Secure Checkout")

        # Role tab: Main tabs, aria-label is exact and unique
        self.tab_main_pay: Locator = page.get_by_role("tab", name="Pay", exact=True)
        self.tab_main_refund: Locator = page.get_by_role("tab", name="Refund", exact=True)
        self.tab_main_history: Locator = page.get_by_role("tab", name="History", exact=True)

        # Chaining parent sections
        self.pay_section: Locator = page.get_by_test_id("pay-section")
        self.upi_form: Locator = self.pay_section.get_by_test_id("upi-form")
        self.card_form: Locator = self.pay_section.get_by_test_id("card-form")
        self.refund_section: Locator = page.get_by_test_id("refund-section")
        self.history_section: Locator = page.get_by_test_id("history-section")

        # Role tab chained in pay section: Pay sub-tabs
        self.tab_upi: Locator = self.pay_section.get_by_role("tab", name="UPI", exact=True)
        self.tab_card: Locator = self.pay_section.get_by_role("tab", name="Card", exact=True)

        # Label exact chained in UPI form, CSS ID for dynamic Pay button
        self.upi_input: Locator = self.upi_form.get_by_label("UPI ID", exact=True)
        self.amount_input: Locator = self.upi_form.get_by_label("UPI Amount INR", exact=True)
        self.pay_button: Locator = self.upi_form.locator("#pay-upi")

        # Label exact chained in card form, CSS ID for dynamic Pay button, Test ID
        self.card_num_input: Locator = self.card_form.get_by_label("Card Number", exact=True)
        self.expiry_input: Locator = self.card_form.get_by_label("Expiry MM/YY", exact=True)
        self.cvv_input: Locator = self.card_form.get_by_label("CVV", exact=True)
        self.amount_card_input: Locator = self.card_form.get_by_label("Card Amount INR", exact=True)
        self.pay_card_button: Locator = self.card_form.locator("#pay-card")
        self.card_counter: Locator = self.card_form.get_by_test_id("card-counter")

        # Test ID and Role chained in pay section
        self.status_message: Locator = self.pay_section.get_by_test_id("status-message")
        self.reset_button: Locator = self.pay_section.get_by_role("button", name="New Payment")

        # Placeholder only here, Role, Test ID chained in refund section
        self.refund_txn_input: Locator = self.refund_section.get_by_placeholder("Paste TXN_... from success message")
        self.refund_button: Locator = self.refund_section.get_by_role("button", name="Request Refund")
        self.refund_status: Locator = self.refund_section.get_by_test_id("refund-status")

        # Text, Combobox Role, Test ID, Role chained in history section
        self.history_heading: Locator = self.history_section.get_by_text("Transaction History", exact=True)
        self.upi_filter: Locator = self.history_section.get_by_role("combobox", name="Filter by UPI / Card")
        self.upi_balance_box: Locator = self.history_section.get_by_test_id("upi-balance-box")
        self.refresh_history_button: Locator = self.history_section.get_by_role("button", name="Refresh History")
        self.download_button: Locator = self.history_section.get_by_role("button", name="Download Bank Statement")
        self.history_table: Locator = self.history_section.get_by_test_id("history-table")
        self.history_status: Locator = self.history_section.get_by_test_id("history-status")

    # ---------- Page load and screenshot ----------
    def is_loaded(self) -> bool:
        return self.logo.is_visible() and self.heading.is_visible()

    def take_payment_screenshot(self, path: str | Path) -> Path:
        screenshot_path = Path(path)
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        self.take_screenshot(str(screenshot_path))
        return screenshot_path

    # ---------- Navigation ----------
    def open_pay_tab(self) -> None:
        self.tab_main_pay.click()

    def open_refund_tab(self) -> None:
        self.tab_main_refund.click()

    def open_history_tab(self) -> None:
        self.tab_main_history.click()

    def open_upi_tab(self) -> None:
        self.open_pay_tab()
        self.tab_upi.click()

    def open_card_tab(self) -> None:
        self.open_pay_tab()
        self.tab_card.click()

    # ---------- UPI payment ----------
    def enter_upi(self, upi_id: str) -> None:
        self.upi_input.fill(upi_id)

    def enter_amount(self, amount: int | float | str) -> None:
        self.amount_input.fill(str(amount))

    def click_pay_button(self) -> None:
        self.pay_button.click()

    def pay_upi(self, upi_id: str, amount: int | float | str) -> str:
        self.open_upi_tab()
        self.enter_upi(upi_id)
        self.enter_amount(amount)
        self.click_pay_button()
        return self.get_status_text()

    def pay_upi_by_enter_key(self, upi_id: str, amount: int | float | str) -> str:
        """Keyboard concept: submit UPI form by Enter key instead of button click."""
        self.open_upi_tab()
        self.enter_upi(upi_id)
        self.enter_amount(amount)
        self.amount_input.press("Enter")
        return self.get_status_text()

    # ---------- Card payment, consistent with UPI ----------
    def enter_card_number(self, card_num: str) -> None:
        self.card_num_input.fill(card_num)

    def type_card_number(self, card_num: str) -> None:
        """Keyboard concept: type key by key so card counter updates on each input."""
        self.card_num_input.press_sequentially(card_num)

    def enter_expiry(self, expiry: str) -> None:
        self.expiry_input.fill(expiry)

    def enter_cvv(self, cvv: str) -> None:
        self.cvv_input.fill(cvv)

    def enter_card_amount(self, amount: int | float | str) -> None:
        self.amount_card_input.fill(str(amount))

    def click_pay_card_button(self) -> None:
        self.pay_card_button.click()

    def pay_card(self, card_num: str, expiry: str, cvv: str, amount: int | float | str) -> str:
        self.open_card_tab()
        self.enter_card_number(card_num)
        self.enter_expiry(expiry)
        self.enter_cvv(cvv)
        self.enter_card_amount(amount)
        self.click_pay_card_button()
        return self.get_status_text()

    # ---------- Status ----------
    def get_status_text(self, timeout: int = 10000) -> str:
        """Sync API waiting for async UI status to reach final result."""
        self.page.wait_for_function(
            """() => {
                const el = document.querySelector('[data-testid="status-message"]');
                if (!el) return false;
                const t = el.innerText.trim();
                return t.length > 0 && !/processing|please wait/i.test(t);
            }""",
            timeout=timeout,
        )
        return self.status_message.inner_text().strip()

    def expect_status_contains(self, text: str, timeout: int = 10000) -> None:
        """Playwright expect with auto-retry, tests use this for UI verification."""
        expect(self.status_message).to_contain_text(text, timeout=timeout)

    @staticmethod
    def extract_txn_id(text: str) -> str | None:
        match = re.search(r"TXN_[A-Z0-9]+", text or "")
        return match.group(0) if match else None

    def click_new_payment(self) -> None:
        self.reset_button.click()

    # ---------- Refund ----------
    def request_refund(self, txn_id: str) -> str:
        self.open_refund_tab()
        self.refund_txn_input.fill(txn_id)
        # Evaluate kept: clear old result so wait does not return previous status
        self.refund_status.evaluate("el => { el.innerText = ''; }")
        self.refund_button.click()
        self.page.wait_for_function(
            """() => {
                const el = document.querySelector('[data-testid="refund-status"]');
                if (!el) return false;
                const t = el.innerText.trim();
                return t.length > 0 && !/processing/i.test(t);
            }""",
            timeout=10000,
        )
        return self.refund_status.inner_text().strip()

    # ---------- History ----------
    def refresh_history(self) -> None:
        self.open_history_tab()
        self.refresh_history_button.click()
        self.wait_for_history_loaded()

    def filter_history_by_upi(self, upi_id: str) -> None:
        self.open_history_tab()
        self.wait_for_history_loaded()
        self.page.wait_for_function(
            """(upi) => {
                const sel = document.querySelector('#upi-filter');
                return sel && Array.from(sel.options).some(o => o.value === upi);
            }""",
            arg=upi_id,
            timeout=10000,
        )
        # Option label equals value in HTML, label simulates user selection
        self.upi_filter.select_option(label=upi_id)
        self.wait_for_history_loaded()

    def wait_for_history_loaded(self, timeout: int = 10000) -> None:
        self.page.wait_for_function(
            """() => {
                const el = document.querySelector('[data-testid="history-table"]');
                if (!el) return false;
                const t = el.innerText.trim();
                return t.length > 0 && t !== 'Loading...';
            }""",
            timeout=timeout,
        )

    def get_history_text(self) -> str:
        self.wait_for_history_loaded()
        return self.history_table.inner_text().strip()

    def get_balance_box_text(self, expected_upi: str | None = None, timeout: int = 10000) -> str:
        if expected_upi:
            self.page.wait_for_function(
                """(upi) => {
                    const el = document.querySelector('[data-testid="upi-balance-box"]');
                    return el && el.innerText.includes(upi);
                }""",
                arg=expected_upi,
                timeout=timeout,
            )
        else:
            self.upi_balance_box.wait_for(state="visible")
        return self.upi_balance_box.inner_text().strip()

    def get_history_cell(self, name: str) -> Locator:
        """Chained role cell, use unique name like TXN ID in tests."""
        return self.history_table.get_by_role("cell", name=name)

    def get_history_row(self, txn_id: str) -> Locator:
        """Row filter solves duplicate cell text like SUCCESS."""
        return self.history_table.get_by_role("row").filter(has_text=txn_id)

    def get_history_row_cell(self, txn_id: str, cell_name: str) -> Locator:
        """Advanced chaining: table -> row by TXN -> cell inside that row."""
        return self.get_history_row(txn_id).get_by_role("cell", name=cell_name)

    def download_statement(self, save_path: str | Path | None = None) -> tuple[str, Path]:
        """Download, save file, return suggested filename and saved path."""
        # Do not reopen history if already visible, selected filter must be preserved
        if not self.history_section.is_visible():
            self.open_history_tab()
            self.wait_for_history_loaded()
        with self.page.expect_download() as download_info:
            self.download_button.click()
        download = download_info.value
        path = Path(save_path) if save_path else Path("downloads") / download.suggested_filename
        path.parent.mkdir(parents=True, exist_ok=True)
        download.save_as(path)
        return download.suggested_filename, path