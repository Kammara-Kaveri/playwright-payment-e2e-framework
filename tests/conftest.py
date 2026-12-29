import os
import sys
import json
import time
import socket
import sqlite3
import platform
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import pytest
import allure
from playwright.sync_api import Page, Browser, BrowserContext

from pages.payment_page import PaymentPage
from database import init_db, DB_PATH

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000")
ARTIFACTS_DIR = PROJECT_ROOT / "test-artifacts"

def wait_for_server(timeout: int = 10) -> bool:
    """Wait until Flask server is responding on BASE_URL host and port."""
    parsed = urlparse(BASE_URL)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 5000
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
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
        [sys.executable, str(PROJECT_ROOT / "api" / "payment_api.py")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    assert wait_for_server(), "Flask failed to start!"
    print(f"[INFO] Flask started on {BASE_URL}")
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
    except subprocess.TimeoutExpired:
        proc.kill()
    print("\n[INFO] Flask stopped")

@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Initialize DB and audit_logs table once per test session."""
    print("\n[INFO] Initializing Test Database Session...")
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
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
    results_dir = PROJECT_ROOT / "allure-results"
    results_dir.mkdir(parents=True, exist_ok=True)

    categories = [
        {"name": "Product defects", "matchedStatuses": ["failed"]},
        {"name": "Test defects", "matchedStatuses": ["broken"]},
    ]
    (results_dir / "categories.json").write_text(json.dumps(categories, indent=2))

    (results_dir / "environment.properties").write_text(
        "Browser=Chromium\n"
        f"Base.URL={BASE_URL}\n"
        f"Python.Version={platform.python_version()}\n"
        f"Operating.System={platform.system()} {platform.release()}\n"
        "Framework=Pytest + Playwright\n"
        "Database=SQLite\n"
    )
    yield

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Store test result on item so page fixture can capture artifacts on failure."""
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)

@pytest.fixture
def browser_context(browser: Browser) -> BrowserContext:
    """Isolated browser context per test with fixed viewport."""
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    yield ctx
    ctx.close()

@pytest.fixture
def page(browser_context: BrowserContext, request) -> Page:
    """Open payment page before each test, capture screenshot and trace on failure."""
    browser_context.tracing.start(screenshots=True, snapshots=True, sources=True)
    pg = browser_context.new_page()
    pg.goto(BASE_URL, wait_until="domcontentloaded")
    yield pg

    test_failed = getattr(request.node, "rep_call", None) and request.node.rep_call.failed
    test_name = request.node.name

    if test_failed:
        screenshot_dir = ARTIFACTS_DIR / "screenshots"
        trace_dir = ARTIFACTS_DIR / "traces"
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        trace_dir.mkdir(parents=True, exist_ok=True)

        screenshot_path = screenshot_dir / f"{test_name}.png"
        pg.screenshot(path=str(screenshot_path), full_page=True)
        allure.attach.file(str(screenshot_path), name="Failure Screenshot",
                           attachment_type=allure.attachment_type.PNG)

        trace_path = trace_dir / f"{test_name}.zip"
        browser_context.tracing.stop(path=str(trace_path))
        allure.attach.file(str(trace_path), name="Playwright Trace",
                           attachment_type=allure.attachment_type.ZIP)
    else:
        browser_context.tracing.stop()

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
        file_name = item.path.name
        if file_name in file_order:
            return file_order.index(file_name)
        return len(file_order)

    items.sort(key=get_order)