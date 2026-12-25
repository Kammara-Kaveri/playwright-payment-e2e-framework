# ==============================================================================
# TRANSACTION HISTORY TEST SUITE
# Testing History Rows Match Everywhere (UI vs. API vs. DB)
#
# Features in this file:
# 1. History Smoke -> Tab opens, filter dropdown and balance box load
# 2. UPI History -> Pay + refund rows match in UI, API and DB
# 3. Card History -> Pay + refund rows match in UI, API and DB,
#    card stored as card:4111... in DB
# 4. Filter + Balance -> Filter shows only selected UPI rows, balance box,
#    Balance After column, Date column order and format
# 5. Allure Report -> @allure.epic, @allure.feature, @allure.step
# 6. SQLite DB Check -> UI and API can lie, DB is final proof
#
# Main Idea / DB Idea:
# Original payment row stays SUCCESS, refund is a new REFUNDED row
# linked by original_txn_id. History must show both rows correctly.
# Filter must not leak other UPI rows.
# Unique UPI in filter test, start balance 10000, pay 500 = 9500, refund 500 = 10000.
# ==============================================================================

import os
import re
import sys
import random
import datetime
import sqlite3
import requests
import pytest
import allure
from playwright.sync_api import expect

# Add db folder to path for direct DB check, same as anomaly tests
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'db'))
from database import DB_PATH

URL = "http://127.0.0.1:5000"

def _extract_txn(page):
    """Extract Txn ID from Payment Successful message in UI."""
    status_text = page.locator("#status").inner_text()
    assert "Payment Successful" in status_text
    m = re.search(r"TXN_[A-F0-9]+", status_text)
    assert m, f"TXN ID not found in UI: {status_text}"
    return m.group(0)

def _check_history_ui(page, txn_id, expected_status):
    """Check History table UI row for this Txn ID shows expected status."""
    page.click("#tab-main-history")
    page.wait_for_selector("#history-table table", timeout=5000)
    page.click("#refresh-history-btn")
    page.wait_for_timeout(1000)
    rows = page.locator("#history-table tr").all_inner_texts()
    my_row = [r for r in rows if txn_id in r]
    assert my_row, f"TXN {txn_id} not in History UI"
    assert expected_status in my_row[0], f"Expected {expected_status} in row, got: {my_row[0]}"
    return my_row[0]

def _check_history_api(txn_id, expected_status, expected_amount=500):
    """Check /transactions API row for this Txn ID, status and amount."""
    api_data = requests.get(f"{URL}/transactions").json()
    api_row = [t for t in api_data if t["transaction_id"] == txn_id][0]
    assert api_row["status"] == expected_status
    assert api_row["amount"] == expected_amount
    return api_row

def _check_history_db(txn_id, expected_status, expected_amount=500):
    """Direct DB check. UI and API can lie, DB is final proof."""
    assert os.path.exists(DB_PATH), f"DB file not found: {DB_PATH}"
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM transactions WHERE transaction_id = ?", (txn_id,))
    row = cur.fetchone()
    conn.close()
    assert row is not None, f"TXN {txn_id} not in DB"
    db_row = dict(row)
    assert db_row["status"] == expected_status
    assert db_row["amount"] == expected_amount
    return db_row

def _do_refund_ui(page, txn_id):
    """Refund via UI and return new Refund Txn ID."""
    page.click("#tab-main-refund")
    page.fill("#refund-txn-id", txn_id)
    page.click("#refund-btn")
    # Wait for final text, not only visible - box first shows "Processing refund..."
    expect(page.locator("#refund-status")).to_contain_text("Refund Successful", timeout=5000)
    refund_text = page.locator("#refund-status").inner_text()
    m = re.search(r"Refund Txn:\s*(TXN_[A-F0-9]+)", refund_text)
    assert m, f"Refund TXN ID not found in UI: {refund_text}"
    return m.group(1)

def _generate_valid_expiry():
    """Dynamically generates a future expiry date, same as Payment tests."""
    now = datetime.datetime.now()
    future_year = now.year + random.randint(1, 4)
    future_month = random.randint(1, 12)
    return f"{future_month:02d}/{str(future_year)[-2:]}"

@pytest.mark.smoke
@pytest.mark.history
@allure.epic("Fintech Payment Gateway")
@allure.feature("Transaction History")
@allure.story("History Smoke: Tab Opens, Filter and Balance Box Load")
@allure.severity(allure.severity_level.NORMAL)
def test_history_open_and_filter_smoke(page):
    """Smoke: History tab opens, filter dropdown and balance box load."""
    with allure.step("1. Open History tab and refresh"):
        page.goto(URL)
        page.click("#tab-main-history")
        expect(page.locator("#upi-filter")).to_be_visible()
        expect(page.locator("#upi-balance-box")).to_be_visible()
        page.click("#refresh-history-btn")
        page.wait_for_timeout(1000)

    with allure.step("2. If any UPI exists, selecting it updates balance box"):
        # If any UPI exists in dropdown, selecting it must update balance box
        options = page.locator("#upi-filter option").all()
        values = [o.get_attribute("value") for o in options if o.get_attribute("value")]
        if values:
            page.select_option("#upi-filter", values[0])
            page.wait_for_timeout(1000)
            expect(page.locator("#upi-balance-box")).to_contain_text(values[0])
            print(f"\nHistory smoke PASS, filter selected: {values[0]}")
        else:
            print("\nHistory smoke PASS, no UPI in dropdown yet")

@pytest.mark.sanity
@pytest.mark.history
@pytest.mark.upi
@pytest.mark.refund
@allure.epic("Fintech Payment Gateway")
@allure.feature("Transaction History")
@allure.story("UPI History: Pay and Refund Match in UI, API and DB")
@allure.severity(allure.severity_level.CRITICAL)
def test_transaction_history_upi(page):
    """UPI pay + refund history must match in UI, API and DB."""
    with allure.step("1. Pay Rs.500 through UPI"):
        page.goto(URL)
        page.fill("#upi-id", "test@oksbi")
        page.fill("#amount-upi", "500")
        page.click("#pay-upi")
        page.wait_for_selector("#status", state="visible", timeout=5000)
        txn_id = _extract_txn(page)
        print(f"\nUPI Paid TXN: {txn_id}")

    with allure.step("2. History UI and API show SUCCESS"):
        _check_history_ui(page, txn_id, "SUCCESS")
        api_row = _check_history_api(txn_id, "SUCCESS")
        assert api_row["upi_id"] == "test@oksbi"
        print("UPI History UI == API SUCCESS - PASS")

    with allure.step("3. Refund and verify new REFUNDED row in UI, API and DB"):
        refund_txn_id = _do_refund_ui(page, txn_id)
        print(f"UPI Refund TXN: {refund_txn_id}")
        # Step-5 design: original row stays SUCCESS, refund is a new REFUNDED row
        _check_history_ui(page, txn_id, "SUCCESS")
        _check_history_api(txn_id, "SUCCESS")
        _check_history_ui(page, refund_txn_id, "REFUNDED")
        refund_api_row = _check_history_api(refund_txn_id, "REFUNDED")
        assert refund_api_row["original_txn_id"] == txn_id
        # DB proof, no duplicate UI/API check, only DB link check
        refund_db_row = _check_history_db(refund_txn_id, "REFUNDED")
        assert refund_db_row["original_txn_id"] == txn_id
        assert refund_db_row["upi_id"] == "test@oksbi"
        print("UPI History UI == API == DB REFUNDED new row, original SUCCESS - PASS")

@pytest.mark.sanity
@pytest.mark.history
@pytest.mark.card
@pytest.mark.refund
@allure.epic("Fintech Payment Gateway")
@allure.feature("Transaction History")
@allure.story("Card History: Pay and Refund Match in UI, API and DB")
@allure.severity(allure.severity_level.CRITICAL)
def test_transaction_history_card(page):
    """Card pay + refund history must match in UI, API and DB."""
    with allure.step("1. Pay Rs.500 through Card"):
        page.goto(URL)
        # Switch to Card tab
        page.click("#tab-card")
        page.fill("#card-num", "4111111111111111")
        page.fill("#expiry", _generate_valid_expiry())
        page.fill("#cvv", "123")
        page.fill("#amount-card", "500")
        page.click("#pay-card")
        page.wait_for_selector("#status", state="visible", timeout=5000)
        txn_id = _extract_txn(page)
        print(f"\nCARD Paid TXN: {txn_id}")

    with allure.step("2. History UI and API show SUCCESS"):
        # History should show Card TXN as SUCCESS
        _check_history_ui(page, txn_id, "SUCCESS")
        api_row = _check_history_api(txn_id, "SUCCESS")
        # Card is stored as card:4111... in DB
        assert api_row["upi_id"] == "card:4111111111111111", f"Got {api_row['upi_id']}"
        print(f"CARD History UI == API SUCCESS - PASS, stored as {api_row['upi_id']}")

    with allure.step("3. Refund and verify new REFUNDED row in UI, API and DB"):
        refund_txn_id = _do_refund_ui(page, txn_id)
        print(f"CARD Refund TXN: {refund_txn_id}")
        # Step-5 design: original row stays SUCCESS, refund is a new REFUNDED row
        _check_history_ui(page, txn_id, "SUCCESS")
        _check_history_api(txn_id, "SUCCESS")
        _check_history_ui(page, refund_txn_id, "REFUNDED")
        refund_api_row = _check_history_api(refund_txn_id, "REFUNDED")
        assert refund_api_row["original_txn_id"] == txn_id
        refund_db_row = _check_history_db(refund_txn_id, "REFUNDED")
        assert refund_db_row["original_txn_id"] == txn_id
        assert refund_db_row["upi_id"] == "card:4111111111111111"
        print("CARD History UI == API == DB REFUNDED new row, original SUCCESS - PASS")

@pytest.mark.regression
@pytest.mark.history
@pytest.mark.refund
@pytest.mark.upi
@allure.epic("Fintech Payment Gateway")
@allure.feature("Transaction History")
@allure.story("History Filter, Balance Box, Balance After and Date")
@allure.severity(allure.severity_level.CRITICAL)
def test_history_filter_balance_and_date(page):
    """
    One test for small History features together:
    Filter dropdown shows only selected UPI rows, balance box is correct,
    Balance After column sums correctly, Date column is before Amount and date only.
    Unique UPI, start balance 10000, pay 500 = 9500, refund 500 = 10000.
    """
    upi_id = f"filter_{random.randint(100000, 999999)}@oksbi"

    with allure.step("1. Pay Rs.500 through unique UPI"):
        page.goto(URL)
        page.fill("#upi-id", upi_id)
        page.fill("#amount-upi", "500")
        page.click("#pay-upi")
        expect(page.locator("#status")).to_contain_text("Payment Successful", timeout=5000)
        txn_id = _extract_txn(page)

    with allure.step("2. Refund the UPI payment"):
        refund_txn_id = _do_refund_ui(page, txn_id)
        print(f"\nFilter UPI: {upi_id}, Paid: {txn_id}, Refund: {refund_txn_id}")

    with allure.step("3. History filter by UPI and verify balance box"):
        # Go to History and select this UPI in filter dropdown
        page.click("#tab-main-history")
        page.wait_for_selector("#history-table table", timeout=5000)
        page.click("#refresh-history-btn")
        page.wait_for_timeout(1000)
        page.select_option("#upi-filter", upi_id)
        page.wait_for_timeout(1000)

        # Balance box must show correct final balance, UI == API == DB math
        expect(page.locator("#upi-balance-box")).to_contain_text(upi_id)
        expect(page.locator("#upi-balance-box")).to_contain_text("10000")
        api_balance = requests.get(f"{URL}/balance", params={"upi_id": upi_id}).json()
        assert api_balance["balance"] == 10000

    with allure.step("4. Verify header order, filter rows, date, amount and balance after"):
        # Header order: Date column before Amount column
        headers = page.locator("#history-table th").all_inner_texts()
        assert headers == ["TXN ID", "UPI / Card", "Date", "Amount", "Status", "Balance After"], headers

        # Filter check: only this UPI rows, exactly 2 rows pay + refund
        rows = page.locator("#history-table tr").all_inner_texts()[1:]  # skip header
        assert len(rows) == 2, f"Expected 2 rows for {upi_id}, got {rows}"
        assert all(upi_id in r for r in rows), f"Filter leaked other UPI rows: {rows}"

        # Row-wise check: date only, amount, status, balance_after
        pay_row = [r for r in rows if txn_id in r][0]
        refund_row = [r for r in rows if refund_txn_id in r][0]
        for row in [pay_row, refund_row]:
            cells = [c.strip() for c in row.split("\t")]
            # cells: TXN, UPI, Date, Amount, Status, Balance After
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[2]), f"Date should be YYYY-MM-DD only, got {cells[2]}"
            assert cells[3] == "₹500", cells
        assert "SUCCESS" in pay_row and "₹9500" in pay_row, pay_row
        assert "REFUNDED" in refund_row and "₹10000" in refund_row, refund_row

    with allure.step("5. DB proof for balance_after math"):
        # DB proof for balance_after math, no duplicate test needed
        assert _check_history_db(txn_id, "SUCCESS")["balance_after"] == 9500
        assert _check_history_db(refund_txn_id, "REFUNDED")["balance_after"] == 10000
        print("Filter + Balance Box + Balance After + Date + Amount UI/API/DB - PASS")