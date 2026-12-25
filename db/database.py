import sqlite3
import os

# DB file will be created here: db/payments.db
DB_PATH = os.path.join(os.path.dirname(__file__), "payments.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    if os.path.exists(schema_path):
        with open(schema_path, "r") as f:
            conn.executescript(f.read())
    else:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                upi_id TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                balance_after REAL,
                original_txn_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS balances (
                upi_id TEXT PRIMARY KEY,
                balance REAL NOT NULL DEFAULT 10000
            )
        """)
    # Migration for old payments.db which already exists without balance_after
    try:
        conn.execute("ALTER TABLE transactions ADD COLUMN balance_after REAL")
    except sqlite3.OperationalError:
        pass  # column already exists, ignore
    # Migration for original_txn_id
    try:
        conn.execute("ALTER TABLE transactions ADD COLUMN original_txn_id TEXT")
    except sqlite3.OperationalError:
        pass  # column already exists, ignore
    conn.commit()
    conn.close()

def insert_mock_transaction(transaction_id, upi_id, amount, status, balance_after=None, original_txn_id=None):
    """balance_after optional, old calls without it will still work. original_txn_id for refund row."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO transactions (transaction_id, upi_id, amount, status, balance_after, original_txn_id) VALUES (?, ?, ?, ?, ?, ?)",
        (transaction_id, upi_id, amount, status, balance_after, original_txn_id)
    )
    conn.commit()
    conn.close()

def get_transaction_by_id(transaction_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM transactions WHERE transaction_id = ?", (transaction_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_transaction_by_upi(upi_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM transactions WHERE upi_id = ? ORDER BY rowid DESC LIMIT 1",
        (upi_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_all_transactions_by_upi(upi_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM transactions WHERE upi_id = ? ORDER BY rowid", (upi_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def delete_transactions_by_upi(upi_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM transactions WHERE upi_id = ?", (upi_id,))
    cursor.execute("DELETE FROM balances WHERE upi_id = ?", (upi_id,))
    conn.commit()
    conn.close()

def count_success_by_upi(upi_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) as cnt FROM transactions WHERE upi_id = ? AND status = 'SUCCESS'",
        (upi_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return row["cnt"] if row else 0

def update_transaction_status(transaction_id, new_status, balance_after=None):
    """balance_after optional for refund."""
    conn = get_db_connection()
    cursor = conn.cursor()
    if balance_after is None:
        cursor.execute(
            "UPDATE transactions SET status = ? WHERE transaction_id = ?",
            (new_status, transaction_id)
        )
    else:
        cursor.execute(
            "UPDATE transactions SET status = ?, balance_after = ? WHERE transaction_id = ?",
            (new_status, balance_after, transaction_id)
        )
    conn.commit()
    conn.close()
    return True

def get_balance(upi_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM balances WHERE upi_id = ?", (upi_id,))
    row = cursor.fetchone()
    if row is None:
        cursor.execute("INSERT INTO balances (upi_id, balance) VALUES (?, ?)", (upi_id, 10000))
        conn.commit()
        conn.close()
        return 10000
    conn.close()
    return row["balance"]

def update_balance(upi_id, new_balance):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO balances (upi_id, balance) VALUES (?, ?)",
        (upi_id, new_balance)
    )
    conn.commit()
    conn.close()
    return True

def get_all_upis():
    """Return unique UPIs from transactions + balances, for History dropdown."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT upi_id FROM transactions
        UNION
        SELECT upi_id FROM balances
        ORDER BY upi_id
    """)
    rows = cursor.fetchall()
    conn.close()
    return [r["upi_id"] for r in rows]

def get_refund_by_original_id(original_txn_id):
    """Return refund row if already refunded, else None. Used to block double refund."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM transactions WHERE original_txn_id = ? AND status = 'REFUNDED'",
        (original_txn_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None