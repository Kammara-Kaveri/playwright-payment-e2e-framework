import pytest
import random
import datetime
import allure
from playwright.sync_api import Page, expect

# FIXED: Use Flask server, NOT file:// - file:// cannot call /process-payment API
URL = "http://127.0.0.1:5000"

# --- Dynamic Data Generators ---

def generate_random_card():
    """Generates a random valid 16-digit numeric string"""
    return "".join([str(random.randint(0, 9)) for _ in range(16)])

def generate_random_cvv():
    """Generates a random 3-digit numeric string"""
    return "".join([str(random.randint(0, 9)) for _ in range(3)])

def generate_valid_expiry():
    """Dynamically generates a future expiry date based on the real-time system calendar"""
    now = datetime.datetime.now()
    future_year = now.year + random.randint(1, 4)
    future_month = random.randint(1, 12)
    return f"{future_month:02d}/{str(future_year)[-2:]}"

def generate_expired_expiry():
    """Dynamically generates an expired past expiry date based on the real-time system calendar"""
    now = datetime.datetime.now()
    past_year = now.year - random.randint(1, 3)
    past_month = random.randint(1, 12)
    return f"{past_month:02d}/{str(past_year)[-2:]}"

def fill_card_amount(page, amount="500"):
    """Card only: fill amount-card and mark as intentional, not tampering."""
    page.fill("#amount-card", amount)
    page.locator("#amount-card").evaluate("el => el.dataset.original = el.value")

# --- Core Test Suite ---

@allure.epic("Fintech Payment Gateway")
@allure.feature("Core Payments & Validations")
class TestPaymentCoreFlows:

    @pytest.mark.smoke
    @pytest.mark.upi
    @allure.story("Dynamic UPI Happy Path")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_dynamic_upi_happy_path(self, page: Page):
        """Verifies successful UPI transfer using a dynamically randomized authorized handle."""
        with allure.step("1. Open payment page and enter dynamic valid UPI with Rs.500"):
            page.goto(URL)
            handles = ["@oksbi", "@icici", "@ybl", "@paytm", "@hdfcbank", "@axl"]
            selected_handle = f"user_{random.randint(1000,9999)}{random.choice(handles)}"
            page.fill("#upi-id", selected_handle)
            page.fill("#amount-upi", "500")
        with allure.step("2. Click Pay via UPI"):
            page.click("#pay-upi")
        with allure.step("3. Verify Payment Successful and Reset button visible"):
            expect(page.locator("#status")).to_contain_text("Payment Successful")
            expect(page.locator("#reset")).to_be_visible()

    @pytest.mark.sanity
    @pytest.mark.upi
    @allure.story("Dashboard / Success State Integration")
    @allure.severity(allure.severity_level.NORMAL)
    def test_dashboard_success_state_integration(self, page: Page):
        """Verifies that transaction IDs and details properly render upon completion."""
        with allure.step("1. Open payment page and enter valid UPI with Rs.500"):
            page.goto(URL)
            page.fill("#upi-id", "dashboard_test@oksbi")
            page.fill("#amount-upi", "500")
        with allure.step("2. Click Pay via UPI"):
            page.click("#pay-upi")
        with allure.step("3. Verify Payment Successful with Txn ID in status box"):
            status_box = page.locator("#status")
            expect(status_box).to_contain_text("Payment Successful")
            expect(status_box).to_contain_text("Txn: TXN")

    @pytest.mark.smoke
    @pytest.mark.card
    @allure.story("Dynamic Visa / Card Happy Path")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_dynamic_card_happy_path(self, page: Page):
        """Enters fully randomized valid card credentials, future expiry, and CVV; expects success."""
        with allure.step("1. Open payment page, go to Card tab, enter dynamic valid card details"):
            page.goto(URL)
            page.click("#tab-card")
            page.fill("#card-num", generate_random_card())
            page.fill("#expiry", generate_valid_expiry())
            page.fill("#cvv", generate_random_cvv())
            fill_card_amount(page, "500")
        with allure.step("2. Click Pay via Card"):
            page.click("#pay-card")
        with allure.step("3. Verify Payment Successful and Reset button visible"):
            expect(page.locator("#status")).to_contain_text("Payment Successful")
            expect(page.locator("#reset")).to_be_visible()

    @pytest.mark.sanity
    @pytest.mark.negative
    @pytest.mark.card
    @allure.story("Negative Card Validation (Digit Limits & Counters)")
    @allure.severity(allure.severity_level.NORMAL)
    def test_card_number_digit_boundary_and_chars(self, page: Page):
        """Tests input sanitization against letters/symbols and enforces 16-digit limits."""
        with allure.step("1. Open Card tab and enter card number with letters"):
            page.goto(URL)
            page.click("#tab-card")
            page.fill("#card-num", "4111ABCD11112222")
        with allure.step("2. Verify counter shows 12/16 digits, enter expiry, CVV and amount"):
            expect(page.locator("#card-counter")).to_contain_text("12/16 digits")
            page.fill("#expiry", generate_valid_expiry())
            page.fill("#cvv", "123")
            fill_card_amount(page, "500")
        with allure.step("3. Click Pay and verify Invalid card number"):
            page.click("#pay-card")
            expect(page.locator("#status")).to_contain_text("Invalid card number")

    @pytest.mark.regression
    @pytest.mark.negative
    @pytest.mark.card
    @allure.story("Negative Card Expiry Validation")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_card_expired_date_validation(self, page: Page):
        """Tests that a dynamically calculated past expiry date is caught and rejected."""
        with allure.step("1. Open Card tab and enter card with expired expiry date"):
            page.goto(URL)
            page.click("#tab-card")
            page.fill("#card-num", generate_random_card())
            page.fill("#expiry", generate_expired_expiry())
            page.fill("#cvv", "123")
            fill_card_amount(page, "500")
        with allure.step("2. Click Pay via Card"):
            page.click("#pay-card")
        with allure.step("3. Verify Card expired error"):
            expect(page.locator("#status")).to_contain_text("Card expired")

    @pytest.mark.sanity
    @pytest.mark.negative
    @pytest.mark.upi
    @allure.story("Negative UPI Validation (Malformed Handles)")
    @allure.severity(allure.severity_level.NORMAL)
    def test_negative_upi_validation(self, page: Page):
        """Malformed check for invalid UPI handles lacking authorized extensions."""
        with allure.step("1. Open payment page and enter malformed UPI handle with Rs.500"):
            page.goto(URL)
            page.fill("#upi-id", "malformed_handle_no_domain")
            page.fill("#amount-upi", "500")
        with allure.step("2. Click Pay via UPI"):
            page.click("#pay-upi")
        with allure.step("3. Verify Invalid UPI handle error"):
            expect(page.locator("#status")).to_contain_text("Invalid UPI handle")

# --- Security Anomalies, Tampering, Race Conditions, Tab State ---

@allure.epic("Fintech Payment Gateway")
@allure.feature("Security Anomalies & Edge Cases")
class TestFintechAnomalyMatrix:

    @pytest.mark.regression
    @pytest.mark.anomaly
    @pytest.mark.card
    @allure.story("Double-Click Protection & Race Conditions")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_double_click_protection(self, page: Page):
        """Clicks the 'Pay' button rapidly twice; ensures button locking prevents duplicate transactions."""
        with allure.step("1. Open Card tab and enter dynamic valid card details"):
            page.goto(URL)
            page.click("#tab-card")
            page.fill("#card-num", generate_random_card())
            page.fill("#expiry", generate_valid_expiry())
            page.fill("#cvv", generate_random_cvv())
            fill_card_amount(page, "500")
        with allure.step("2. Click Pay rapidly twice, second click via JS"):
            pay_btn = page.locator("#pay-card")
            pay_btn.click()
            # Second rapid click via JS - normal click() waits 30s for hidden/locked button
            pay_btn.evaluate("el => el.click()")
        with allure.step("3. Verify single Payment Successful, Reset visible, Pay button hidden"):
            expect(page.locator("#status")).to_contain_text("Payment Successful")
            expect(page.locator("#reset")).to_be_visible()
            expect(pay_btn).not_to_be_visible()

    @pytest.mark.regression
    @pytest.mark.anomaly
    @pytest.mark.card
    @allure.story("Amount Tampering Detection Matrix")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_amount_tampering_anomaly(self, page: Page):
        """Alters the hidden amount attribute via script; expects interception with a tampering error."""
        with allure.step("1. Open Card tab and tamper amount to Rs.1 via script"):
            page.goto(URL)
            page.click("#tab-card")
            # Simulate malicious script changing the checkout amount
            page.evaluate("document.getElementById('amount-card').value = '1'")
        with allure.step("2. Enter dynamic valid card details and click Pay"):
            page.fill("#card-num", generate_random_card())
            page.fill("#expiry", generate_valid_expiry())
            page.fill("#cvv", generate_random_cvv())
            page.click("#pay-card")
        with allure.step("3. Verify Amount tampering detected error"):
            expect(page.locator("#status")).to_contain_text("Amount tampering detected")

    @pytest.mark.regression
    @pytest.mark.anomaly
    @allure.story("Tab Switching & State Reset Integrity")
    @allure.severity(allure.severity_level.NORMAL)
    def test_tab_switching_and_state_reset(self, page: Page):
        """Verifies cross-tab isolation, input clearing, and state synchronization upon resetting."""
        with allure.step("1. Enter UPI, switch to Card tab, verify card field is empty"):
            page.goto(URL)
            page.fill("#upi-id", "test@paytm")
            page.click("#tab-card")
            expect(page.locator("#card-num")).to_have_value("")
        with allure.step("2. Enter valid card details and pay Rs.500"):
            page.fill("#card-num", generate_random_card())
            page.fill("#expiry", generate_valid_expiry())
            page.fill("#cvv", "123")
            fill_card_amount(page, "500")
            page.click("#pay-card")
            expect(page.locator("#status")).to_contain_text("Payment Successful")
        with allure.step("3. Click Reset and verify status hidden and card field cleared"):
            page.click("#reset")
            expect(page.locator("#status")).not_to_be_visible()
            expect(page.locator("#card-num")).to_have_value("")

    @pytest.mark.sanity
    @pytest.mark.anomaly
    @pytest.mark.negative
    @pytest.mark.upi
    @allure.story("Zero / Negative Amount Boundary Validation")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_zero_or_negative_amount_blocked(self, page: Page):
        """Enters randomized zero / negative amounts; expects system to block with Invalid amount."""
        with allure.step("1. Open payment page and enter dynamic UPI with zero / negative amount"):
            page.goto(URL)
            invalid_amount = random.choice(["0", f"-{random.randint(1, 999)}", f"-{random.randint(1, 999)}.50"])
            random_handle = f"user_{random.randint(1000,9999)}{random.choice(['@oksbi', '@icici', '@ybl', '@paytm'])}"
            page.fill("#upi-id", random_handle)
            page.fill("#amount-upi", invalid_amount)
        with allure.step("2. Click Pay via UPI"):
            page.click("#pay-upi")
        with allure.step("3. Verify Invalid amount and no Payment Successful"):
            status_box = page.locator("#status")
            expect(status_box).to_be_visible()
            expect(status_box).to_contain_text("Invalid amount")
            expect(status_box).not_to_contain_text("Payment Successful")

    @pytest.mark.regression
    @pytest.mark.anomaly
    @pytest.mark.negative
    @pytest.mark.card
    @allure.story("Zero / Negative Amount - Card Flow")
    @allure.severity(allure.severity_level.NORMAL)
    def test_zero_amount_card_flow(self, page: Page):
        """Card flow with randomized negative amount - tampering handling is Card only."""
        with allure.step("1. Open Card tab and enter valid card with negative amount"):
            page.goto(URL)
            page.click("#tab-card")
            invalid_amount = f"-{random.randint(1, 5000)}"
            page.fill("#card-num", generate_random_card())
            page.fill("#expiry", generate_valid_expiry())
            page.fill("#cvv", generate_random_cvv())
            fill_card_amount(page, invalid_amount)
        with allure.step("2. Click Pay via Card"):
            page.click("#pay-card")
        with allure.step("3. Verify Invalid amount error"):
            expect(page.locator("#status")).to_contain_text("Invalid amount")

    @pytest.mark.regression
    @pytest.mark.anomaly
    @pytest.mark.negative
    @pytest.mark.upi
    @allure.story("Insufficient Funds / Declined Gateway Response")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_declined_gateway_response_shows_failed(self, page: Page):
        """Mocks declined response via randomized high amount; verifies UI shows FAILED not SUCCESS."""
        with allure.step("1. Open payment page and enter dynamic UPI with high amount above Rs.10000"):
            page.goto(URL)
            high_amount = str(random.randint(10001, 99999))
            random_handle = f"user_{random.randint(1000,9999)}{random.choice(['@oksbi', '@icici', '@ybl'])}"
            page.fill("#upi-id", random_handle)
            page.fill("#amount-upi", high_amount)
        with allure.step("2. Click Pay via UPI"):
            page.click("#pay-upi")
        with allure.step("3. Verify Insufficient funds and no Payment Successful"):
            status_box = page.locator("#status")
            expect(status_box).to_be_visible()
            expect(status_box).to_contain_text("Insufficient funds")
            expect(status_box).not_to_contain_text("Payment Successful")

    @pytest.mark.sanity
    @pytest.mark.anomaly
    @pytest.mark.negative
    @pytest.mark.card
    @allure.story("Insufficient Funds - Card Flow High Amount")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_declined_high_amount_card_flow(self, page: Page):
        """Card with randomized high amount (>10000) should decline."""
        with allure.step("1. Open Card tab and enter valid card with high amount above Rs.10000"):
            page.goto(URL)
            page.click("#tab-card")
            high_amount = str(random.randint(10001, 99999))
            page.fill("#card-num", generate_random_card())
            page.fill("#expiry", generate_valid_expiry())
            page.fill("#cvv", generate_random_cvv())
            fill_card_amount(page, high_amount)
        with allure.step("2. Click Pay via Card"):
            page.click("#pay-card")
        with allure.step("3. Verify Insufficient funds and no Payment Successful"):
            expect(page.locator("#status")).to_contain_text("Insufficient funds")
            expect(page.locator("#status")).not_to_contain_text("Payment Successful")