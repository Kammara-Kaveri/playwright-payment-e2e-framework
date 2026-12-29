# Fintech Payment Gateway - Playwright E2E Automation Framework

A complete fintech payment testing project with UI, API, and database
verification, built and tested end-to-end.

This is not only UI automation. The application under test, API, database,
test design, automation framework, reporting, and verification logic are
all part of this project.

**Total Tests: 27 | UI + API + DB Verification | Playwright + Pytest + Allure**

---

## 1. Work Covered in This Project

### Functional Testing
- Designed payment scenarios: UPI happy path, Card happy path, dashboard success
- Negative testing: invalid UPI, invalid card, expired card, zero/negative amount
- Boundary testing: card digit limits, insufficient funds above Rs.10000
- Business rules: refund only on SUCCESS, double refund blocked,
  original row stays SUCCESS and refund creates a new REFUNDED row
- Anomaly thinking: forgery, silent success, data loss, phantom record,
  double-click, amount tampering, tab switching

### Automation Testing
- Playwright with Pytest, Python
- Dynamic test data: random UPI handles, random card number, CVV,
  future/expired expiry generated from system calendar
- Markers for selective execution: smoke, sanity, regression, e2e and more
- Allure reporting: epic, feature, story, severity, steps, attachments
- HTML report: self-contained `report.html`
- Network mocking: `page.route()` to simulate gateway drop, slow bank,
  and silent success
- Failure artifacts: screenshot and Playwright trace attached to Allure

### Page Object Model
- `pages/payment_page.py`: locators and page actions, assertions stay in tests
- `pages/base_page.py`: common navigation, keyboard, hover, scroll,
  expect helpers, and screenshot methods for all page objects
- Locator strategy: role, label, placeholder, text, alt text, title,
  and test id. CSS ID is used only for dynamic Pay buttons
- Locator chaining: section to form to input, and history table to
  row filtered by TXN ID to cell inside that row
- Keyboard actions: `press_sequentially()` for card counter input
  events, Enter key form submission
- Download handling: `expect_download()`, `save_as()`, and
  `suggested_filename` verification
- Async waiting: `wait_for_function()` for final status, history load,
  and dropdown option load. Playwright `expect()` with auto-retry is
  used for UI verification in tests

### SDET Practices
- Built the application under test: HTML UI in `ui_mock/demo_payment.html`
- Built Flask API in `api/payment_api.py` with Flask-CORS
- Built SQLite database layer in `db/database.py` and `db/schema.sql`
- Direct DB verification in tests using SQL queries, not UI-only assertions
- API verification using `requests` library
- CSV bank statement export verification: UI download, API response,
  server `exports/` copy, and DB must all match
- Framework structure ready for GitHub Actions CI

**Core idea of this project: UI can lie, API can lie, DB should never lie.**
Every important flow is verified in UI, API, and DB wherever applicable.

---

## 2. Application Features Built and Tested

- UPI payment with authorized handles: `@oksbi`, `@icici`, `@ybl`, `@paytm`,
  `@hdfcbank`, `@axl`
- Card payment with 16-digit validation, expiry validation, CVV
- Amount validation: zero and negative amount blocked
- Insufficient funds: amount above Rs.10000 declined
- Double-click protection and amount tampering detection
- Refund lifecycle: refund success, double refund blocked
- Transaction History: filter by UPI/Card, balance box, Balance After column,
  Date column in `YYYY-MM-DD` format
- Bank Statement Export: filtered CSV download, filename based on selected UPI,
  server copy saved in `exports/` folder
- Network handling: gateway timeout, network drop with retry, slow gateway
- Balance logic: starting balance Rs.10000, pay Rs.500 = Rs.9500,
  refund Rs.500 = Rs.10000

CSV columns:
`TXN ID, UPI / Card, Date, Amount, Status, Balance After`

---

## 3. Project Structure

```text
playwright-payment-e2e-framework/
    .github/workflows/        GitHub Actions CI workflow
    api/
        payment_api.py        Flask API server
    db/
        database.py           SQLite DB functions
        schema.sql            Database schema
        view_db.py            Utility to view DB records
        payments.db           Generated DB, ignored by Git
    docs/
        screenshots/          README showcase screenshots
    pages/
        base_page.py          Common page helpers
        payment_page.py       Payment page locators and actions
    tests/
        conftest.py           Fixtures, Flask/DB setup, failure artifacts
        test_payment_e2e.py           13 tests
        test_fintech_anomaly_matrix.py 4 tests
        test_refunds.py               2 tests
        test_upi_timeout.py           2 tests
        test_transaction_history.py   4 tests
        test_bulk_export.py           1 test
        test_e2e_journey.py           1 test
    ui_mock/
        demo_payment.html     Payment gateway UI
    exports/                  Generated CSV statements, ignored by Git
    downloads/                Downloaded statements in tests, ignored by Git
    test-artifacts/           Failure screenshots/traces, ignored by Git
    allure-results/           Generated Allure results, ignored by Git
    report.html               Generated HTML report, ignored by Git
    .gitignore
    pytest.ini
    requirements.txt
    README.md
```

---

## 4. Test Coverage - 27 Tests

| File | Tests | Coverage |
| --- | --- | --- |
| test_payment_e2e.py | 13 | UPI/Card happy path, negative validation, double-click, tampering, tab switching, zero/negative amount, insufficient funds |
| test_fintech_anomaly_matrix.py | 4 | Forgery protection, silent success, UI success missing in DB, phantom DB record |
| test_refunds.py | 2 | Refund success, double refund blocked |
| test_upi_timeout.py | 2 | Network drop with retry, slow gateway 3 sec delay |
| test_transaction_history.py | 4 | History smoke, UPI history, Card history, filter/balance/date |
| test_bulk_export.py | 1 | Filtered bank statement CSV download, UI/API/DB proof |
| test_e2e_journey.py | 1 | Complete journey: UPI pay, Card pay, refund, history filter, export, DB proof |
| Total | 27 |  |

### Anomaly Matrix Explained
1. **Forgery Protection:** Wrong UPI via direct API attack must never become SUCCESS in DB
2. **Silent Success:** API SUCCESS must show in UI, otherwise double-charge risk
3. **Data Loss:** UI success must have DB record with same Txn ID, amount, balance_after
4. **Phantom Record:** No Pay click must create no DB record

---

## 5. Workflow / Test Flow

### Overall Flow
```text
User Action in UI
        |
        v
Flask API  (/process-payment, /transactions, /balance, /export)
        |
        v
SQLite DB  (transactions table)
        |
        v
Test Verification
  UI status and Txn ID
  API response status, amount, original_txn_id
  DB record status, amount, balance_after
  CSV rows and filename, for export tests
```

### Payment Workflow
```text
Open payment page -> Enter UPI/Card details and amount -> Click Pay
-> UI validation first: invalid UPI/card, expired card, invalid amount
-> API validation again on server, frontend bypass must not create SUCCESS
-> If valid and balance sufficient: SUCCESS, Txn ID shown, DB record created
-> If amount above Rs.10000: Insufficient funds, no Payment Successful
-> Balance check: start 10000, pay 500, balance_after 9500 in DB
```

### Refund Workflow
```text
Pay successfully -> Copy Txn ID -> Go to Refund tab -> Enter Txn ID
-> Click Refund -> Refund Successful with new Refund Txn ID
-> Original payment row stays SUCCESS in History and DB
-> New refund row is created with status REFUNDED
-> Refund row stores original_txn_id linking back to payment row
-> Balance check: refund 500, balance_after back to 10000
-> Refund same Txn ID again -> Refund Failed, double refund blocked
```
Current refund behaviour: full amount paid for that Txn ID is refunded.
Partial refund is listed under Enhancements.

### Transaction History Workflow
```text
Pay and/or refund -> Go to History tab -> Refresh history
-> History table loads from API /transactions
-> Select UPI/Card in filter dropdown
-> Only selected UPI/Card rows must show, no other rows leak
-> Balance box shows selected UPI and final balance
-> Each row verified: Txn ID, UPI/Card, Date, Amount, Status, Balance After
-> Same Txn ID verified in API response and direct DB query
```

### Bank Statement Export Workflow
```text
Pay + refund with unique UPI -> Go to History -> Filter by that UPI
-> Verify UI shows exactly 2 rows, pay and refund
-> Click Download Bank Statement
-> Browser downloads statement_<upi>.csv, not statement_all.csv
-> Test reads downloaded CSV and verifies header, rows, date,
   amount, status, and Balance After
-> API /export for same UPI must contain same Txn IDs
-> Server copy must exist in exports/ folder
-> DB proof for pay SUCCESS 9500 and refund REFUNDED 10000
```

### Network / Timeout Workflow
```text
Network drop: mock abort /process-payment -> Pay -> UI shows Network error
-> Pay button re-enabled -> DB must have no record, backend never got request
-> Remove mock, retry same payment -> SUCCESS, DB record created

Slow gateway: mock delay /process-payment by 3 seconds -> Pay
-> UI waits, finally shows Payment Successful
-> DB record must match UI Txn ID, amount, balance_after
```

### End-to-End Journey Workflow
```text
Pay Rs.500 via UPI -> SUCCESS, balance_after 9500
Pay Rs.500 via Card -> SUCCESS, balance_after 9500
Refund UPI payment -> REFUNDED, balance_after 10000
History filter by UPI -> only 2 rows, pay and refund, card row must not leak
Download statement -> CSV contains only filtered UPI rows
DB proof -> UPI, Card, and Refund records all correct
```

### Demo Website
![Payment Gateway UI](docs/screenshots/payment-ui.png)

### Allure Report
![Allure Report Dashboard](docs/screenshots/allure-report.png)

---

## 6. Tech Stack

- Python
- Playwright 1.42.0
- Pytest 8.1.1
- pytest-playwright 0.4.4
- pytest-html 4.1.1
- allure-pytest 2.13.5
- Flask 3.1.3
- flask-cors 6.0.5
- requests 2.31.0
- SQLite, built-in `sqlite3` module
- HTML, CSS, JavaScript for payment UI

---

## 7. Setup and How to Run

### Step 1: Create and activate virtual environment
```powershell
python -m venv venv
venv\Scripts\activate
```

### Step 2: Install dependencies
```powershell
pip install -r requirements.txt
playwright install chromium
```

### Step 3: Run tests
Flask server is auto-started by `tests/conftest.py` if not already running,
and stopped after the session. Manual start is optional, only for viewing
the UI in a browser:
```powershell
python api/payment_api.py
# UI at http://127.0.0.1:5000
```

Run full suite:
```powershell
pytest
```

Run by marker:
```powershell
pytest -m smoke
pytest -m sanity
pytest -m regression
pytest -m e2e
pytest -m anomaly
pytest -m refund
pytest -m history
pytest -m export
pytest -m "upi and not negative"
```

Run single file:
```powershell
pytest tests/test_payment_e2e.py
pytest tests/test_fintech_anomaly_matrix.py
pytest tests/test_e2e_journey.py
```

---

## 8. Markers

| Marker | Meaning |
| --- | --- |
| smoke | Basic critical tests, run first |
| sanity | Slightly bigger check after smoke |
| regression | Remaining tests |
| e2e | Long journey covering UI, API and DB |
| anomaly | Fintech anomaly and data-integrity tests |
| negative | Invalid input and validation tests |
| history | Transaction history and filter tests |
| refund | Refund lifecycle tests |
| network | Gateway timeout and network resiliency tests |
| card | Card payment tests |
| upi | UPI payment tests |
| export | Bank statement export tests |

Markers are registered in `pytest.ini` with `--strict-markers`,
so a wrong marker name fails fast instead of being silently ignored.
Import paths for `pages`, `db`, and `api` are configured with
`pythonpath` in `pytest.ini`, no sys.path manipulation in conftest.

---

## 9. Reports

### HTML Report
Generated automatically after every run:
```text
report.html
```

### Allure Report
Results are generated in `allure-results/` automatically.
To view Allure report, Allure commandline must be installed:
```powershell
allure serve allure-results
```

Allure structure used in every test file:
- Epic: Fintech Payment Gateway
- Feature: module name, example Core Payments, Transaction History
- Story: specific scenario name
- Severity: BLOCKER, CRITICAL, NORMAL
- Steps: numbered steps 1, 2, 3 for clear failure point
- Attachments: DB JSON proof and API response where applicable

### Failure Artifacts
On test failure, `tests/conftest.py` captures a full-page screenshot
and a Playwright trace, attaches both to Allure, and saves them locally
in `test-artifacts/`, which is ignored by Git.
Open a trace with:
```powershell
playwright show-trace test-artifacts/traces/<test_name>.zip
```

---

## 10. Database Verification Approach

- Real DB file: `db/payments.db`, generated at runtime and ignored by Git
- Tests import DB path and helper functions from `db/database.py`
- Unique UPI/Card data is used in DB-sensitive tests to avoid old data clash
- Balance math is verified exactly, example pay 500 from 10000 = 9500
- Refund record is verified with `original_txn_id` linking to payment record

For a clean final run:
```powershell
# Stop Flask server first, delete generated DB, run full suite
# conftest auto-starts Flask and initializes DB
Remove-Item db\payments.db
pytest
```

---

## 11. What Is Not Uploaded to GitHub

`.gitignore` excludes generated and local files:
- `venv/`, `__pycache__/`, `.pytest_cache/`
- `*.db`, `exports/`, `downloads/`
- `report.html`, `allure-results/`, `allure-report/`, `test-artifacts/`

Only source code, tests, configuration, documentation, and selected
showcase screenshots in `docs/screenshots/` are uploaded.

---

## 12. Enhancements

- Partial refund: currently full amount paid for a Txn ID is refunded.
  Enhancement is to allow desired refund amount, example pay Rs.500 and
  refund Rs.200, with balance_after and remaining refundable amount
  verified in UI, API, History, Export, and DB.
- Parametrized test data for more UPI handles and card types
- Cross-browser execution: Chromium, Firefox, WebKit
- API verification using Playwright APIRequestContext in addition to requests

---

## Author

Built as a learning and portfolio project to demonstrate end-to-end
quality engineering: test design, automation framework development,
API and database verification, and system-level understanding across
functional testing, automation testing, and SDET practices.