# ==============================================================================
# NETWORK RESILIENCY & TIMEOUT TEST SUITE
# Testing Gateway Drop and Slow Bank Handling (UI vs. DB)
#
# Features in this file:
# 1. Mock Network -> page.route() to abort or delay /process-payment request
# 2. Allure Report -> @allure.epic, @allure.feature, @allure.step
# 3. SQLite DB Check -> Network drop must create no DB record,
#    retry / slow success must create SUCCESS record with correct balance_after
#
# Main Idea / DB Idea:
# Test 1: Network drops, backend never receives request, so DB must be empty.
#         UI must show Network error and allow retry, not hang on Processing.
# Test 2: Gateway is slow by 3 sec, UI must wait and finally show success.
#         DB record must match UI Txn ID, amount and balance_after.
# Mock is used to control network, real backend is used after retry in Test 1
# and after delay in Test 2, so DB check is valid.
# ==============================================================================

import os
import re
import sys
import random
import sqlite3
import pytest
import allure
from playwright.sync_api import Page, expect

# Add db folder to path for direct DB check
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'db'))
from database import DB_PATH, delete_transactions_by_upi

# Use Flask server URL, not file:// - because file:// cannot do fetch()
URL = "http://127.0.0.1:5000"

def get_db_record_by_upi(upi_id):
    """Find latest DB record for UPI. Returns dict or None if no record."""
    assert os.path.exists(DB_PATH), f"DB file not found: {DB_PATH}"
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM transactions WHERE upi_id = ? ORDER BY rowid DESC LIMIT 1", (upi_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

@allure.epic("Fintech Payment Gateway")
@allure.feature("Network Resiliency & Timeouts")
class TestNetworkResiliency:
    """Network drop and slow gateway handling tests."""

    @pytest.mark.regression
    @pytest.mark.network
    @pytest.mark.upi
    @allure.story("Gateway Timeout & Network Drop Simulation")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_gateway_timeout_and_network_drop(self, page: Page):
        """
        Simulates network drop - API fails, UI must show Network error,
        not hang on Processing. DB must have no record because backend
        never received request. After network returns, retry must succeed.
        """
        upi_id = f"timeout_{random.randint(100000, 999999)}@oksbi"
        delete_transactions_by_upi(upi_id)
        page.goto(URL)

        with allure.step("1. Mock Network - Abort /process-payment request"):
            page.route("**/process-payment", lambda route: route.abort("failed"))

        with allure.step("2. User pays Rs.500, network drops"):
            page.fill("#upi-id", upi_id)
            page.fill("#amount-upi", "500")
            page.click("#pay-upi")

        with allure.step("3. UI shows Network error, button re-enabled for retry"):
            expect(page.locator("#status")).to_contain_text("Network error", timeout=5000)
            expect(page.locator("#pay-upi")).to_have_text("Pay Now", timeout=5000)
            assert page.locator("#pay-upi").is_enabled() == True
            assert get_db_record_by_upi(upi_id) is None, "DB record created even though network dropped"

        with allure.step("4. Network returns, user retries same payment"):
            page.unroute("**/process-payment")
            page.click("#pay-upi")
            expect(page.locator("#status")).to_contain_text("Payment Successful", timeout=5000)
            db_record = get_db_record_by_upi(upi_id)
            assert db_record is not None and db_record["status"] == "SUCCESS"
            assert db_record["amount"] == 500 and db_record["balance_after"] == 9500
            print(f"\nNetwork drop no DB record, retry SUCCESS {db_record['transaction_id']} - PASS")

    @pytest.mark.regression
    @pytest.mark.network
    @pytest.mark.upi
    @allure.story("Gateway Slow / Timeout - 3 sec delay")
    @allure.severity(allure.severity_level.NORMAL)
    def test_gateway_slow_response(self, page: Page):
        """
        Simulates slow bank - API takes 3 sec, UI should still handle it
        and finally show Payment Successful. DB must have SUCCESS record.
        Unique UPI, start balance 10000, pay 500, balance_after 9500.
        """
        upi_id = f"slow_{random.randint(100000, 999999)}@oksbi"
        delete_transactions_by_upi(upi_id)
        page.goto(URL)

        with allure.step("1. Mock Network - Delay /process-payment by 3 sec"):
            def slow_route(route):
                page.wait_for_timeout(3000)
                route.continue_()
            page.route("**/process-payment", slow_route)

        with allure.step("2. User pays Rs.500, gateway is slow"):
            page.fill("#upi-id", upi_id)
            page.fill("#amount-upi", "500")
            page.click("#pay-upi")

        with allure.step("3. UI finally shows success, DB record matches"):
            expect(page.locator("#status")).to_contain_text("Payment Successful", timeout=10000)
            status_text = page.locator("#status").inner_text()
            match = re.search(r"TXN_[A-F0-9]+", status_text)
            assert match, f"Txn ID not found in UI: {status_text}"
            db_record = get_db_record_by_upi(upi_id)
            assert db_record is not None, "Slow payment success in UI but no DB record"
            assert db_record["transaction_id"] == match.group(0)
            assert db_record["status"] == "SUCCESS"
            assert db_record["amount"] == 500 and db_record["balance_after"] == 9500
            print(f"\nSlow gateway SUCCESS UI TXN == DB TXN {match.group(0)} - PASS")