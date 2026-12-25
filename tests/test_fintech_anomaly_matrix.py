import pytest
import sqlite3
import os
import re
import random
import requests
import allure
import json
import sys
# Add db folder to Python path so we can import database.py directly
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'db'))
from database import DB_PATH, delete_transactions_by_upi, count_success_by_upi

URL = "http://127.0.0.1:5000"

# ==============================================================================
# FINTECH ANOMALY & STATE-CONSISTENCY TEST SUITE
# Testing UI vs. API vs. Database Discrepancies (The 4 Nightmares)
#
# Features in this file:
# 1. Direct API Attack -> requests.post() like a hacker bypassing UI
# 2. Mock Network -> page.route() to control API response for UI tests
# 3. Allure Report -> @allure.epic, @allure.feature, @allure.step, DB JSON attached as proof
# 4. SQLite DB Check -> UI can lie, API can lie, DB should NEVER lie
#
# Main Idea / DB Idea:
# This file is directly linked to SQLite DB through SQL queries.
# Other payment tests are UI only. History tests are UI + API.
# This file is UI + API + Direct DB SQL. That is its separation.
# Only VALID + SUCCESSFUL payments should become SUCCESS in DB.
# If wrong UPI shows SUCCESS for some reason, it should NOT be SUCCESS in DB.
# This stops forgery / fake SUCCESS records.
# ==============================================================================

def get_db_connection():
    """Open SQLite DB connection. Fail loudly if DB file is missing, no fake pass."""
    assert os.path.exists(DB_PATH), f"DB file not found: {DB_PATH}"
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_transaction_by_upi(upi_id):
    """Find latest transaction for a given UPI ID. Returns dict or None if not found."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM transactions WHERE upi_id = ? ORDER BY rowid DESC LIMIT 1", (upi_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def get_transaction_by_id(txn_id):
    """Find transaction by exact Txn ID. Used to match UI Txn ID with DB row."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM transactions WHERE transaction_id = ?", (txn_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def get_transaction_count():
    """Get total count of transactions in DB. Used in Test 4 for phantom records."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM transactions")
    count = cur.fetchone()[0]
    conn.close()
    return count

def cleanup_upi(upi_id):
    """Delete old test data for this UPI before test, so previous run does not affect result."""
    delete_transactions_by_upi(upi_id)

def attach_db_proof(name, data):
    """Attach DB record to Allure report as JSON proof of what DB actually had."""
    allure.attach(
        json.dumps(data, indent=2, default=str),
        name=name,
        attachment_type=allure.attachment_type.JSON
    )

# ------------------------------------------------------------------------------
# TEST CASE 1 - NIGHTMARE 1: WRONG UPI BUT DB SHOWS SUCCESS
# ------------------------------------------------------------------------------
@pytest.mark.regression
@pytest.mark.anomaly
@pytest.mark.negative
@pytest.mark.upi
@allure.epic("Fintech Payment Gateway")
@allure.feature("Fintech Anomaly Matrix")
@allure.story("Anomaly 1 - Forgery Protection: Wrong UPI must never become SUCCESS in DB, even via direct API attack")
@allure.severity(allure.severity_level.CRITICAL)
def test_anomaly_1_wrong_upi_no_success_in_db(payment_page, page):
    """
    Nightmare 1: Wrong UPI format, but hacker bypasses UI and calls API directly.
    Risk: Hacker can create forgery - fake SUCCESS without valid payment.
    Expected: Backend must REJECT this, even without frontend validation.
    DB should have FAILED record for audit, never SUCCESS.
    Mock is NOT used here because mock bypasses backend and DB, test would always pass.
    """
    bad_upi = "invalidwithoutat"
    cleanup_upi(bad_upi)

    with allure.step("1. Hacker direct API POST, no UI, invalid UPI"):
        res = requests.post(f"{URL}/process-payment", json={
            "upi_id": bad_upi, "amount": "500", "payment_method": "UPI"
        })
        data = res.json()
        allure.attach(json.dumps(data, indent=2), name="API Response", attachment_type=allure.attachment_type.JSON)
        assert data["status"] == "FAILED", f"CRITICAL BUG: Invalid UPI accepted by backend: {data}"
        assert "Invalid UPI" in data["message"]

    with allure.step("2. Verify DB - FAILED record only, SUCCESS count zero"):
        db_record = get_transaction_by_upi(bad_upi)
        attach_db_proof("DB Record After Invalid Payment", db_record or {"result": "No record"})
        assert db_record is not None, "Backend should record FAILED attempt for audit"
        assert db_record["status"] == "FAILED", f"CRITICAL BUG: Invalid UPI became {db_record['status']} in DB"
        assert count_success_by_upi(bad_upi) == 0, "Forgery possible: SUCCESS record exists for invalid UPI"

# ------------------------------------------------------------------------------
# TEST CASE 2 - NIGHTMARE 2: API SUCCESS, BUT UI SHOWS NOTHING
# ------------------------------------------------------------------------------
@pytest.mark.regression
@pytest.mark.anomaly
@pytest.mark.upi
@allure.epic("Fintech Payment Gateway")
@allure.feature("Fintech Anomaly Matrix")
@allure.story("Anomaly 2 - Silent Success: API SUCCESS response must show in UI, else double-charge risk")
@allure.severity(allure.severity_level.CRITICAL)
def test_anomaly_2_success_must_show_in_ui(payment_page, page):
    """
    Nightmare 2: Payment succeeds in backend, but UI freezes or shows nothing.
    Risk: User panics, thinks payment failed, clicks Pay again -> Double Charging.
    Expected: If API says SUCCESS, UI MUST show Payment Successful with Txn ID.
    Mock Network page.route() is used here to control API response.
    DB is NOT checked here because mock bypasses backend. DB check is in Test 3.
    """
    upi_id = "rajesh.sharma@oksbi"
    cleanup_upi(upi_id)

    with allure.step("1. Mock Network - Backend returns SUCCESS"):
        def backend_success_handler(route):
            route.fulfill(status=200, content_type="application/json",
                          body='{"status": "SUCCESS", "transactionId": "TXN_BUG_02", "balance": 9000}')
        page.route("**/process-payment", backend_success_handler)

    with allure.step("2. User enters valid UPI and pays Rs.1000"):
        payment_page.enter_upi(upi_id)
        payment_page.enter_amount("1000")
        payment_page.click_pay_button()
        page.wait_for_timeout(1500)

    with allure.step("3. Verify UI shows Payment Successful with Txn ID"):
        status_text = payment_page.get_status_text()
        allure.attach(status_text, name="UI Status Text", attachment_type=allure.attachment_type.TEXT)
        assert "Payment Successful" in status_text, \
            f"BUG: Silent Success - API success but UI showed: '{status_text}'. Double-charge risk!"
        assert "TXN_BUG_02" in status_text, f"Txn ID not shown in UI: {status_text}"

# ------------------------------------------------------------------------------
# TEST CASE 3 - NIGHTMARE 3: UI SHOWS SUCCESS, BUT DB HAS NO RECORD
# ------------------------------------------------------------------------------
@pytest.mark.regression
@pytest.mark.anomaly
@pytest.mark.upi
@allure.epic("Fintech Payment Gateway")
@allure.feature("Fintech Anomaly Matrix")
@allure.story("Anomaly 3 - Data Loss: UI success must have DB record with same Txn ID, amount and balance_after")
@allure.severity(allure.severity_level.CRITICAL)
def test_anomaly_3_ui_success_must_be_in_db(payment_page, page):
    """
    Nightmare 3: UI shows green success screen, but DB has no record.
    Risk: User refreshes page and money / history vanishes. No audit trail.
    Expected: If UI claims SUCCESS, DB MUST have same Txn ID, amount, status.
    Real API is used, NOT mock, because mock bypasses DB and would look like data loss.
    Unique UPI every run, starting balance 10000, pay 2500, balance_after must be 7500.
    """
    upi_id = f"priya_{random.randint(100000, 999999)}@icici"
    cleanup_upi(upi_id)

    with allure.step("1. Use REAL API - No mock, so API really writes to DB"):
        allure.attach(f"Real API -> {URL}/process-payment", name="Real Network", attachment_type=allure.attachment_type.TEXT)

    with allure.step("2. User enters valid unique UPI and pays Rs.2500"):
        payment_page.enter_upi(upi_id)
        payment_page.enter_amount("2500")
        payment_page.click_pay_button()
        page.wait_for_timeout(1500)

    with allure.step("3. Verify UI Txn ID, amount, status and balance_after match DB"):
        status_text = payment_page.get_status_text()
        assert "Payment Successful" in status_text, f"UI did not show success: {status_text}"
        match = re.search(r"TXN_[A-F0-9]+", status_text)
        assert match, f"Txn ID not found in UI: {status_text}"
        ui_txn_id = match.group(0)

        db_record = get_transaction_by_id(ui_txn_id)
        attach_db_proof("DB Record For UI Success", db_record or {"result": "No record - BUG"})
        assert db_record is not None, f"DATA LOSS BUG: UI success {ui_txn_id}, but DB has no record"
        assert db_record["upi_id"] == upi_id
        assert db_record["status"] == "SUCCESS"
        assert db_record["amount"] == 2500
        assert db_record["balance_after"] == 7500, f"Expected 10000-2500=7500, got {db_record['balance_after']}"
        print(f"\nUI TXN == DB TXN {ui_txn_id}, amount 2500, balance_after 7500 - PASS")

# ------------------------------------------------------------------------------
# TEST CASE 4 - NIGHTMARE 4: PHANTOM / GHOST DB RECORD WITHOUT PAYMENT
# ------------------------------------------------------------------------------
@pytest.mark.regression
@pytest.mark.anomaly
@allure.epic("Fintech Payment Gateway")
@allure.feature("Fintech Anomaly Matrix")
@allure.story("Anomaly 4 - Phantom Record: No Pay click = No DB record")
@allure.severity(allure.severity_level.NORMAL)
def test_anomaly_4_no_phantom_db_record(payment_page, page):
    """
    Nightmare 4: User opens payment page, enters nothing or reloads,
    but DB mysteriously creates a ghost record anyway.
    Risk: Inflated transaction counts and dirty financial reporting.
    Expected: No Pay click = No DB record. Total count should stay same.
    Ghost UPI that never paid must have no record in DB.
    """
    ghost_upi = f"ghost_{random.randint(100000, 999999)}@oksbi"
    cleanup_upi(ghost_upi)

    with allure.step("1. Record DB count before - User has not paid yet"):
        count_before = get_transaction_count()
        allure.attach(str(count_before), name="Count Before", attachment_type=allure.attachment_type.TEXT)

    with allure.step("2. User opens page, reloads - NO Pay click"):
        page.reload()
        page.wait_for_timeout(1000)

    with allure.step("3. Verify DB count same and ghost UPI has no record"):
        count_after = get_transaction_count()
        allure.attach(str(count_after), name="Count After", attachment_type=allure.attachment_type.TEXT)
        assert count_before == count_after, \
            f"PHANTOM RECORD BUG: DB count changed {count_before} -> {count_after} without payment"
        assert get_transaction_by_upi(ghost_upi) is None, "Ghost UPI record created without payment"