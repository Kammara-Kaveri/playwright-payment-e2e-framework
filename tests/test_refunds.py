# Refund flow test cases
# Refunds & Lifecycle File:
# This handles refund success and double-refund blocking covering transaction lifecycle reversals.
import re
import pytest
import allure
from playwright.sync_api import Page, expect

URL = "http://127.0.0.1:5000"

def _pay_and_get_txn_id(page: Page, upi_id: str) -> str:
    """Pay Rs.500 via UPI and return Txn ID from success message."""
    page.goto(URL)
    page.fill("#upi-id", upi_id)
    page.fill("#amount-upi", "500")
    page.click("#pay-upi")
    expect(page.locator("#status")).to_contain_text("Payment Successful")
    status_text = page.locator("#status").inner_text()
    match = re.search(r"TXN_[A-Z0-9]+", status_text)
    assert match, f"Txn ID not found in status: {status_text}"
    return match.group(0)

@pytest.mark.sanity
@pytest.mark.refund
@pytest.mark.upi
@allure.epic("Fintech Payment Gateway")
@allure.feature("Lifecycle & Reversals")
@allure.story("Refund Success on Completed Transaction")
@allure.severity(allure.severity_level.CRITICAL)
def test_refund_success(page: Page):
    """Sanity: Refund on a SUCCESS transaction should succeed."""
    with allure.step("1. Pay Rs.500 through UPI and get Txn ID"):
        txn_id = _pay_and_get_txn_id(page, "refund_sanity@oksbi")
        print(f"\nPaid TXN for refund sanity: {txn_id}")

    with allure.step("2. Refund the completed transaction"):
        page.click("#tab-main-refund")
        page.fill("#refund-txn-id", txn_id)
        page.click("#refund-btn")

    with allure.step("3. Verify Refund Successful with Refund Txn ID"):
        expect(page.locator("#refund-status")).to_contain_text("Refund Successful")
        expect(page.locator("#refund-status")).to_contain_text("Refund Txn:")
        print(f"Refund Successful for {txn_id} - PASS")

@pytest.mark.regression
@pytest.mark.refund
@pytest.mark.negative
@pytest.mark.upi
@allure.epic("Fintech Payment Gateway")
@allure.feature("Lifecycle & Reversals")
@allure.story("Refund Processing Matrix: Success and Double Refund Blocked")
@allure.severity(allure.severity_level.CRITICAL)
def test_refund_lifecycle_rules(page: Page):
    """Regression E2E: Full refund lifecycle, double refund must be blocked."""
    with allure.step("1. Pay Rs.500 through UPI and get Txn ID"):
        txn_id = _pay_and_get_txn_id(page, "refund_test@oksbi")
        print(f"\nPaid TXN for refund: {txn_id}")

    with allure.step("2. Refund on completed / SUCCESS transaction should succeed"):
        # Refund on completed / SUCCESS transaction should succeed
        page.click("#tab-main-refund")
        page.fill("#refund-txn-id", txn_id)
        page.click("#refund-btn")
        expect(page.locator("#refund-status")).to_contain_text("Refund Successful")
        expect(page.locator("#refund-status")).to_contain_text("Refund Txn:")
        print(f"Refund Successful for {txn_id} - PASS")

    with allure.step("3. Refund again on same transaction should be rejected - double refund blocked"):
        # Refund again on same transaction should be rejected - double refund blocked
        page.click("#refund-btn")
        expect(page.locator("#refund-status")).to_contain_text("Refund Failed")
        print(f"Double refund blocked for {txn_id} - PASS")