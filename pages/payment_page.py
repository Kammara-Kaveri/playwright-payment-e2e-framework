import re
from pages.base_page import BasePage
from playwright.sync_api import Page

class PaymentPage(BasePage):
    """Page Object for demo_payment.html: Pay (UPI/Card), Refund, and History."""

    def __init__(self, page: Page):
        super().__init__(page)

        # Main tabs
        self.tab_main_pay = page.locator("#tab-main-pay")
        self.tab_main_refund = page.locator("#tab-main-refund")
        self.tab_main_history = page.locator("#tab-main-history")

        # Pay sub-tabs
        self.tab_upi = page.locator("#tab-upi")
        self.tab_card = page.locator("#tab-card")

        # UPI form
        self.upi_input = page.locator("#upi-id")
        self.amount_input = page.locator("#amount-upi")
        self.pay_button = page.locator("#pay-upi")

        # Card form
        self.card_num_input = page.locator("#card-num")
        self.expiry_input = page.locator("#expiry")
        self.cvv_input = page.locator("#cvv")
        self.amount_card_input = page.locator("#amount-card")
        self.pay_card_button = page.locator("#pay-card")
        self.card_counter = page.locator("#card-counter")

        # Common pay result
        self.status_message = page.locator("#status")
        self.reset_button = page.locator("#reset")

        # Refund section
        self.refund_txn_input = page.locator("#refund-txn-id")
        self.refund_button = page.locator("#refund-btn")
        self.refund_status = page.locator("#refund-status")

        # History section
        self.upi_filter = page.locator("#upi-filter")
        self.upi_balance_box = page.locator("#upi-balance-box")
        self.refresh_history_button = page.locator("#refresh-history-btn")
        self.history_table = page.locator("#history-table")
        self.history_status = page.locator("#history-status")

    # ---------- Navigation ----------
    def open_pay_tab(self):
        self.tab_main_pay.click()

    def open_refund_tab(self):
        self.tab_main_refund.click()

    def open_history_tab(self):
        self.tab_main_history.click()

    def open_upi_tab(self):
        self.open_pay_tab()
        self.tab_upi.click()

    def open_card_tab(self):
        self.open_pay_tab()
        self.tab_card.click()

    # ---------- UPI payment ----------
    def enter_upi(self, upi_id: str):
        self.upi_input.fill(upi_id)

    def enter_amount(self, amount):
        self.amount_input.fill(str(amount))

    def click_pay_button(self):
        self.pay_button.click()

    def pay_upi(self, upi_id: str, amount) -> str:
        self.open_upi_tab()
        self.enter_upi(upi_id)
        self.enter_amount(amount)
        self.click_pay_button()
        return self.get_status_text()

    # ---------- Card payment ----------
    def pay_card(self, card_num: str, expiry: str, cvv: str, amount) -> str:
        self.open_card_tab()
        self.card_num_input.fill(card_num)
        self.expiry_input.fill(expiry)
        self.cvv_input.fill(cvv)
        self.amount_card_input.fill(str(amount))
        self.pay_card_button.click()
        return self.get_status_text()

    # ---------- Status ----------
    def get_status_text(self, timeout: int = 10000) -> str:
        """Wait until status shows a final result, then return its text."""
        self.page.wait_for_function(
            """() => {
                const el = document.querySelector('#status');
                if (!el) return false;
                const t = el.innerText.trim();
                return t.length > 0 && !/processing|please wait/i.test(t);
            }""",
            timeout=timeout,
        )
        return self.status_message.inner_text().strip()

    @staticmethod
    def extract_txn_id(text: str):
        match = re.search(r"TXN_[A-Z0-9]+", text or "")
        return match.group(0) if match else None

    def click_new_payment(self):
        self.reset_button.click()

    # ---------- Refund ----------
    def request_refund(self, txn_id: str) -> str:
        self.open_refund_tab()
        self.refund_txn_input.fill(txn_id)
        self.refund_button.click()
        self.page.wait_for_function(
            """() => {
                const el = document.querySelector('#refund-status');
                return el && el.innerText.trim().length > 0;
            }""",
            timeout=10000,
        )
        return self.refund_status.inner_text().strip()

    # ---------- History ----------
    def refresh_history(self):
        self.open_history_tab()
        self.refresh_history_button.click()

    def filter_history_by_upi(self, upi_id: str):
        self.open_history_tab()
        self.upi_filter.select_option(value=upi_id)

    def get_history_text(self) -> str:
        return self.history_table.inner_text().strip()

    def get_balance_box_text(self) -> str:
        return self.upi_balance_box.inner_text().strip()