# ==============================================================================
# END-TO-END JOURNEY TEST SUITE
# One Long Journey Only (UI vs. History vs. CSV vs. API vs. DB)
#
# Journey:
# UPI pay -> Card pay -> Refund UPI -> History filter -> Export statement -> DB proof
#
# Features in this file:
# 1. Dedicated E2E file - this is the only file with e2e marker.
#    No other test is marked e2e.
# 2. Allure Report -> @allure.epic, @allure.feature, @allure.step
# 3. SQLite DB Check -> UPI, Card and Refund records must all match UI
#
# Main Idea / DB Idea:
# Each feature alone can pass, but full journey can still break in between.
# History filter and Export must show only filtered UPI rows,
# Card row must not leak into UPI statement.
# Unique UPI and unique card, start balance 10000 each.
# UPI: pay 500 = 9500, refund 500 = 10000. Card: pay 500 = 9500.
# ==============================================================================

import csv
import os
import re
import sys
import random
import datetime
import sqlite3
import requests
import pytest
import allure
from playwright.sync_api import Page, expect

# Add db folder to path for direct DB check
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'db'))
from database import DB_PATH, delete_transactions_by_upi

URL = "http://127.0.0.1:5000"

def _extract_txn(page: Page) -> str:
    """Extract Txn ID from Payment Successful message in UI."""
    status_text = page.locator("#status").inner_text()
    assert "Payment Successful" in status_text
    match = re.search(r"TXN_[A-F0-9]+", status_text)
    assert match, f"Txn ID not found in UI: {status_text}"
    return match.group(0)

def _get_db_record(txn_id: str):
    """Fetch one DB record by Txn ID. Returns dict or None."""
    assert os.path.exists(DB_PATH), f"DB file not found: {DB_PATH}"
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM transactions WHERE transaction_id = ?", (txn_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def _generate_valid_expiry():
    """Dynamically generates a future expiry date, same as Payment tests."""
    now = datetime.datetime.now()
    future_year = now.year + random.randint(1, 4)
    future_month = random.randint(1, 12)
    return f"{future_month:02d}/{str(future_year)[-2:]}"

@pytest.mark.e2e
@pytest.mark.upi
@pytest.mark.card
@pytest.mark.refund
@pytest.mark.history
@pytest.mark.export
@allure.epic("Fintech Payment Gateway")
@allure.feature("End-to-End Journey")
@allure.story("Complete Journey: UPI Pay, Card Pay, Refund, History Filter, Export Statement, DB Proof")
@allure.severity(allure.severity_level.BLOCKER)
def test_complete_payment_journey(page: Page):
    """
    Dedicated E2E journey, nothing else:
    1. Pay through UPI in UI
    2. Pay through Card in UI
    3. Refund the UPI payment
    4. Go to Transaction History, filter by UPI, verify rows
    5. Download bank statement for filtered UPI, verify CSV rows
    6. Verify all records reached DB correctly
    Unique UPI and unique card, start balance 10000 each.
    UPI: pay 500 = 9500, refund 500 = 10000. Card: pay 500 = 9500.
    """
    upi_id = f"e2e_{random.randint(100000, 999999)}@oksbi"
    card_num = "".join(str(random.randint(0, 9)) for _ in range(16))
    delete_transactions_by_upi(upi_id)
    delete_transactions_by_upi(f"card:{card_num}")

    with allure.step("1. Pay Rs.500 through UPI"):
        page.goto(URL)
        page.fill("#upi-id", upi_id)
        page.fill("#amount-upi", "500")
        page.click("#pay-upi")
        expect(page.locator("#status")).to_contain_text("Payment Successful", timeout=5000)
        upi_txn_id = _extract_txn(page)
        print(f"\nE2E UPI Paid TXN: {upi_txn_id} for {upi_id}")

    with allure.step("2. Pay Rs.500 through Card"):
        page.goto(URL)
        page.click("#tab-card")
        page.fill("#card-num", card_num)
        page.fill("#expiry", _generate_valid_expiry())
        page.fill("#cvv", "123")
        page.fill("#amount-card", "500")
        page.locator("#amount-card").evaluate("el => el.dataset.original = el.value")
        page.click("#pay-card")
        expect(page.locator("#status")).to_contain_text("Payment Successful", timeout=5000)
        card_txn_id = _extract_txn(page)
        print(f"E2E Card Paid TXN: {card_txn_id} for card:{card_num}")

    with allure.step("3. Refund the UPI payment"):
        page.click("#tab-main-refund")
        page.fill("#refund-txn-id", upi_txn_id)
        page.click("#refund-btn")
        expect(page.locator("#refund-status")).to_contain_text("Refund Successful", timeout=5000)
        refund_text = page.locator("#refund-status").inner_text()
        match = re.search(r"Refund Txn:\s*(TXN_[A-F0-9]+)", refund_text)
        assert match, f"Refund TXN ID not found in UI: {refund_text}"
        refund_txn_id = match.group(1)
        print(f"E2E UPI Refund TXN: {refund_txn_id}")

    with allure.step("4. History filter by UPI, verify pay and refund rows"):
        page.click("#tab-main-history")
        page.wait_for_selector("#history-table table", timeout=5000)
        page.click("#refresh-history-btn")
        page.wait_for_timeout(1000)
        page.select_option("#upi-filter", upi_id)
        page.wait_for_timeout(1000)

        expect(page.locator("#upi-balance-box")).to_contain_text(upi_id)
        expect(page.locator("#upi-balance-box")).to_contain_text("10000")

        rows = page.locator("#history-table tr").all_inner_texts()[1:]
        assert len(rows) == 2, f"Expected 2 rows for {upi_id}, got {rows}"
        assert all(upi_id in r for r in rows), f"Filter leaked other rows: {rows}"
        pay_row = [r for r in rows if upi_txn_id in r][0]
        refund_row = [r for r in rows if refund_txn_id in r][0]
        assert "SUCCESS" in pay_row and "₹9500" in pay_row, pay_row
        assert "REFUNDED" in refund_row and "₹10000" in refund_row, refund_row
        print("E2E History filter verified: SUCCESS 9500, REFUNDED 10000 - PASS")

    with allure.step("5. Download bank statement for filtered UPI, verify CSV"):
        # Filter is still selected from step 4, statement must contain only this UPI
        with page.expect_download(timeout=5000) as download_info:
            page.click("#export-statement-btn")
        download = download_info.value

        # File name must be for selected UPI only, not statement_all.csv
        safe_upi = re.sub(r'[^A-Za-z0-9]+', '_', upi_id).strip('_')
        expected_filename = f"statement_{safe_upi}.csv"
        assert download.suggested_filename == expected_filename, download.suggested_filename

        # Read downloaded CSV
        download_path = download.path()
        assert download_path and os.path.exists(download_path)
        with open(download_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == ["TXN ID", "UPI / Card", "Date", "Amount", "Status", "Balance After"], reader.fieldnames
            csv_rows = list(reader)

        # CSV proof: only this UPI, exactly 2 rows pay + refund, card row must not leak
        assert len(csv_rows) == 2, f"Expected 2 CSV rows for {upi_id}, got {csv_rows}"
        assert all(r["UPI / Card"] == upi_id for r in csv_rows), csv_rows
        assert card_txn_id not in [r["TXN ID"] for r in csv_rows], csv_rows

        pay_csv = [r for r in csv_rows if r["TXN ID"] == upi_txn_id][0]
        refund_csv = [r for r in csv_rows if r["TXN ID"] == refund_txn_id][0]

        for row in [pay_csv, refund_csv]:
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["Date"]), row
            assert float(row["Amount"]) == 500, row
        assert pay_csv["Status"] == "SUCCESS" and float(pay_csv["Balance After"]) == 9500, pay_csv
        assert refund_csv["Status"] == "REFUNDED" and float(refund_csv["Balance After"]) == 10000, refund_csv

        # API proof: /export for same UPI must match downloaded CSV txn IDs
        api_csv = requests.get(f"{URL}/export", params={"upi_id": upi_id}).text
        assert upi_txn_id in api_csv and refund_txn_id in api_csv, api_csv

        # Server copy proof: same file must exist in project exports/ folder
        exports_file = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'exports', expected_filename))
        assert os.path.exists(exports_file), f"Exports copy not found: {exports_file}"
        print("E2E Export statement verified: CSV == History UI == API, exports/ copy - PASS")

    with allure.step("6. DB proof for UPI pay, Card pay, and Refund"):
        upi_db = _get_db_record(upi_txn_id)
        assert upi_db is not None, "UPI payment not in DB"
        assert upi_db["upi_id"] == upi_id
        assert upi_db["status"] == "SUCCESS"
        assert upi_db["amount"] == 500 and upi_db["balance_after"] == 9500

        card_db = _get_db_record(card_txn_id)
        assert card_db is not None, "Card payment not in DB"
        assert card_db["upi_id"] == f"card:{card_num}"
        assert card_db["status"] == "SUCCESS"
        assert card_db["amount"] == 500 and card_db["balance_after"] == 9500

        refund_db = _get_db_record(refund_txn_id)
        assert refund_db is not None, "Refund not in DB"
        assert refund_db["upi_id"] == upi_id
        assert refund_db["status"] == "REFUNDED"
        assert refund_db["original_txn_id"] == upi_txn_id
        assert refund_db["amount"] == 500 and refund_db["balance_after"] == 10000
        print("E2E DB proof verified: UPI, Card, Refund all correct - PASS")