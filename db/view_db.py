# viewdb.py - Manual database audit tool. Run: python db/viewdb.py
from database import get_db_connection

GREEN = "\033[92m"
RED = "\033[91m"
BLUE = "\033[94m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

def view_transactions():
    conn = get_db_connection()
    cursor = conn.cursor()

    print(f"\n{BOLD}{CYAN}{'='*78}{RESET}")
    print(f"{BOLD}{CYAN} 📊  DATABASE AUDIT TRAIL  (SQLite: payments.db){RESET}")
    print(f"{BOLD}{CYAN}{'='*78}{RESET}")

    cursor.execute("SELECT * FROM transactions ORDER BY rowid;")
    rows = cursor.fetchall()

    total = len(rows)
    succ = sum(1 for r in rows if r['status'] == 'SUCCESS')
    ref = sum(1 for r in rows if r['status'] == 'REFUNDED')
    fail = sum(1 for r in rows if r['status'] == 'FAILED')

    print(f"\n{BOLD} SUMMARY:  Total: {total}  |  {GREEN}✅ SUCCESS: {succ}{RESET}  |  {BLUE}↩️ REFUNDED: {ref}{RESET}  |  {RED}❌ FAILED: {fail}{RESET}")
    print(f"{'-'*78}")
    print(f"{BOLD}{'TXN ID':<18} {'UPI / CARD':<24} {'AMOUNT':<10} {'STATUS':<12} {'TIME'}{RESET}")
    print(f"{'-'*78}")

    for row in rows:
        txn_id = row['transaction_id']
        identifier = row['upi_id'] if row['upi_id'] else ""
        amount = row['amount']
        status = row['status']
        time = row['created_at']
        if status == "SUCCESS":
            s = f"{GREEN}✅ SUCCESS{RESET}"
        elif status == "REFUNDED":
            s = f"{BLUE}↩️ REFUNDED{RESET}"
        else:
            s = f"{RED}❌ FAILED{RESET}"
        print(f"{txn_id:<18} {identifier:<24} ₹{amount:<9} {s:<20} {time}")

    print(f"\n{BOLD}{YELLOW}{'='*78}{RESET}")
    print(f"{BOLD}{YELLOW} 💰  BALANCES:{RESET}")
    print(f"{BOLD}{YELLOW}{'='*78}{RESET}")

    cursor.execute("SELECT * FROM balances ORDER BY upi_id;")
    brows = cursor.fetchall()
    print(f"{BOLD}{'TYPE':<8} {'UPI / CARD':<24} {'BALANCE'}{RESET}")
    print(f"{'-'*78}")
    for r in brows:
        bal_id = r['upi_id']
        balance = r['balance']
        label = "UPI"
        if str(bal_id).startswith("card:"):
            label = "CARD"
        icon = "💳" if label == "CARD" else "📱"
        color = GREEN if balance >= 5000 else YELLOW if balance >= 1000 else RED
        print(f"{icon} {label:<6} {str(bal_id):<24} {color}₹{balance}{RESET}")

    print(f"{BOLD}{CYAN}{'='*78}{RESET}\n")
    conn.close()

if __name__ == "__main__":
    view_transactions()