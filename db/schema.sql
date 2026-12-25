-- SQLite Schema for Payment Gateway Verification
-- This replicates the backend table where successful banking transactions are audited.
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id TEXT PRIMARY KEY,
    upi_id TEXT NOT NULL,
    amount REAL NOT NULL,
    status TEXT NOT NULL,
    balance_after REAL,
    original_txn_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BALANCE TABLE - Simple bank balance per UPI
CREATE TABLE IF NOT EXISTS balances (
    upi_id TEXT PRIMARY KEY,
    balance REAL NOT NULL DEFAULT 10000
);