# ==============================================================================
# BANK STATEMENT EXPORT TEST SUITE
# Testing Filtered Statement Download (UI vs. CSV vs. API vs. DB)
#
# Test:
# - Unique UPI pay + refund, select filter, download statement,
#   read CSV, verify rows match UI, API and DB.
#
# Feature built:
# - History tab button: Download Bank Statement
# - If UPI filter selected, statement contains only that UPI rows
# - If All selected, statement contains all transactions
# - CSV columns: TXN ID, UPI / Card, Date, Amount, Status, Balance After
# - Browser download goes to Downloads folder
# - Server also saves a copy in project exports/ folder
#
# Main Idea / DB Idea:
# Filter must not leak other UPI rows into CSV.
# CSV, UI and API can lie, DB is final proof for status and balance_after.
# Unique UPI, start balance 10000, pay 500 = 9500, refund 500 = 10000.
# ==============================================================================

import csv
import os
import re
import sys
import random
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

def _check_db(txn_id, expected_status, expected_amount=500):
    """Direct DB check. UI, API and CSV can lie, DB is final proof."""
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

@pytest.mark.sanity
@pytest.mark.history
@pytest.mark.upi
@pytest.mark.refund
@pytest.mark.export
@allure.epic("Fintech Payment Gateway")
@allure.feature("Bank Statement Export")
@allure.story("Filtered UPI Statement: Pay, Refund, History Filter, CSV Download, DB Proof")
@allure.severity(allure.severity_level.CRITICAL)
def test_bulk_export_statement_filtered_upi(page):
    """
    Unique UPI pay + refund, select filter in History, download statement.
    CSV must contain only this UPI, exactly 2 rows, matching UI, API and DB.
    Unique UPI, start balance 10000, pay 500 = 9500, refund 500 = 10000.
    """
    upi_id = f"export_{random.randint(100000, 999999)}@oksbi"

    with allure.step("1. Pay Rs.500 through unique UPI"):
        page.goto(URL)
        page.fill("#upi-id", upi_id)
        page.fill("#amount-upi", "500")
        page.click("#pay-upi")
        expect(page.locator("#status")).to_contain_text("Payment Successful", timeout=5000)
        txn_id = _extract_txn(page)
        print(f"\nExport UPI: {upi_id}, Paid: {txn_id}")

    with allure.step("2. Refund the UPI payment"):
        refund_txn_id = _do_refund_ui(page, txn_id)
        print(f"Export Refund TXN: {refund_txn_id}")

    with allure.step("3. History filter by UPI, verify UI rows"):
        # Go to History and select this UPI in filter dropdown
        page.click("#tab-main-history")
        page.wait_for_selector("#history-table table", timeout=5000)
        page.click("#refresh-history-btn")
        page.wait_for_timeout(1000)
        page.select_option("#upi-filter", upi_id)
        page.wait_for_timeout(1000)

        # UI proof before download: only this UPI, exactly 2 rows
        rows = page.locator("#history-table tr").all_inner_texts()[1:]  # skip header
        assert len(rows) == 2, f"Expected 2 UI rows for {upi_id}, got {rows}"
        assert all(upi_id in r for r in rows), f"Filter leaked other UPI rows: {rows}"

    with allure.step("4. Download bank statement and verify CSV"):
        # Download statement via UI button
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

        # CSV proof: only this UPI, exactly 2 rows pay + refund, no other UPI leak
        assert len(csv_rows) == 2, f"Expected 2 CSV rows for {upi_id}, got {csv_rows}"
        assert all(r["UPI / Card"] == upi_id for r in csv_rows), csv_rows

        pay_csv = [r for r in csv_rows if r["TXN ID"] == txn_id][0]
        refund_csv = [r for r in csv_rows if r["TXN ID"] == refund_txn_id][0]

        for row in [pay_csv, refund_csv]:
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["Date"]), row
            assert float(row["Amount"]) == 500, row
        assert pay_csv["Status"] == "SUCCESS" and float(pay_csv["Balance After"]) == 9500, pay_csv
        assert refund_csv["Status"] == "REFUNDED" and float(refund_csv["Balance After"]) == 10000, refund_csv

    with allure.step("5. API and exports folder proof"):
        # API proof: /export for same UPI must match downloaded CSV txn IDs
        api_csv = requests.get(f"{URL}/export", params={"upi_id": upi_id}).text
        assert txn_id in api_csv and refund_txn_id in api_csv, api_csv

        # Server copy proof: same file must exist in project exports/ folder
        exports_file = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'exports', expected_filename))
        assert os.path.exists(exports_file), f"Exports copy not found: {exports_file}"

    with allure.step("6. DB proof for pay and refund"):
        # DB proof for balance_after math, same as history filter test
        assert _check_db(txn_id, "SUCCESS")["balance_after"] == 9500
        assert _check_db(refund_txn_id, "REFUNDED")["balance_after"] == 10000
        print("Bulk Export CSV == UI == API == DB, exports/ copy - PASS")