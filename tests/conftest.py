import os
import pytest
import sqlite3
import sys
import subprocess, time, socket, signal, json, platform
from playwright.sync_api import Page
from pages.payment_page import PaymentPage

# FIX: db folder is at project root, not in tests/
# tests/conftest.py -> .. = project root -> ../db
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DB_DIR = os.path.join(PROJECT_ROOT, 'db')
API_DIR = os.path.join(PROJECT_ROOT, 'api')
for p in [PROJECT_ROOT, DB_DIR, API_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

from database import init_db, DB_PATH

def wait_for_server(host="127.0.0.1", port=5000, timeout=10):
    """Wait until Flask server is responding on port 5000."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except Exception:
            time.sleep(0.5)
    return False

@pytest.fixture(scope="session", autouse=True)
def start_flask_server():
    """
    Auto-start Flask API before tests, stop it after tests.
    If Flask already running manually, use it and do not stop it.
    """
    if wait_for_server():
        print("\n[INFO] Flask already running, using it")
        yield
        return
    print("\n[INFO] Auto-starting Flask API...")
    proc = subprocess.Popen(
        [sys.executable, os.path.join(PROJECT_ROOT, "api", "payment_api.py")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    assert wait_for_server(), "Flask failed to start!"
    print("[INFO] Flask started on http://127.0.0.1:5000")
    yield
    # Kill full process tree on Windows, not only parent.
    # Flask child process can survive and block port 5000 as ghost PID.
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    print("\n[INFO] Flask stopped")

@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Initialize DB and audit_logs table once per test session."""
    print("\n[INFO] Initializing Test Database Session...")
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            txn_id TEXT,
            method TEXT,
            amount REAL,
            status TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    yield
    print("\n[INFO] Test session completed. Closing database audit hooks.")

@pytest.fixture(scope="session", autouse=True)
def allure_report_metadata():
    """
    Generate Allure Categories and Environment files.
    --clean-alluredir deletes allure-results before run,
    so these files must be created fresh every session.
    Categories only show failed/broken tests. Empty when all pass is correct.
    """
    results_dir = os.path.join(PROJECT_ROOT, "allure-results")
    os.makedirs(results_dir, exist_ok=True)

    categories = [
        {
            "name": "Product defects",
            "matchedStatuses": ["failed"]
        },
        {
            "name": "Test defects",
            "matchedStatuses": ["broken"]
        }
    ]
    with open(os.path.join(results_dir, "categories.json"), "w") as f:
        json.dump(categories, f, indent=2)

    with open(os.path.join(results_dir, "environment.properties"), "w") as f:
        f.write("Browser=Chromium\n")
        f.write("Base.URL=http://127.0.0.1:5000\n")
        f.write(f"Python.Version={platform.python_version()}\n")
        f.write(f"Operating.System={platform.system()} {platform.release()}\n")
        f.write("Framework=Pytest + Playwright\n")
        f.write("Database=SQLite\n")
    yield

@pytest.fixture
def page(browser):
    """Open payment page before each test, close after test."""
    pg = browser.new_page()
    pg.goto("http://127.0.0.1:5000")
    yield pg
    pg.close()

@pytest.fixture
def payment_page(page: Page) -> PaymentPage:
    """Payment Page Object for POM tests."""
    return PaymentPage(page)

@pytest.fixture
def cleanup_upi():
    """Helper to delete old transactions for a UPI before test."""
    from database import delete_transactions_by_upi
    return delete_transactions_by_upi

def pytest_collection_modifyitems(items):
    """Run tests in real user flow order, not alphabetical order.
    Pay -> Refund -> Timeout -> Anomaly -> History -> Export -> E2E Journey
    E2E complete journey runs last.
    """
    file_order = [
        "test_payment_e2e.py",
        "test_refunds.py",
        "test_upi_timeout.py",
        "test_fintech_anomaly_matrix.py",
        "test_transaction_history.py",
        "test_bulk_export.py",
        "test_e2e_journey.py",
    ]

    def get_order(item):
        file_name = os.path.basename(str(item.fspath))
        if file_name in file_order:
            return file_order.index(file_name)
        return len(file_order)

    items.sort(key=get_order)