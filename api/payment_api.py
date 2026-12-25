from flask import Flask, request, jsonify, send_from_directory, Response
from flask_cors import CORS
import uuid
import os
import sys
import csv
import io
import re

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'db'))
from database import (
    init_db, insert_mock_transaction, get_transaction_by_id,
    update_transaction_status, get_balance, update_balance,
    get_all_upis,  # ADDED Step2
    get_refund_by_original_id  # ADDED Step5
)

app = Flask(__name__)
CORS(app)
init_db()

@app.route('/', methods=['GET'])
def home():
    ui_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'ui_mock'))
    if os.path.exists(os.path.join(ui_dir, 'demo_payment.html')):
        return send_from_directory(ui_dir, 'demo_payment.html')
    return jsonify({"message": "API is running. Use POST /process-payment and POST /refund"})

@app.route('/process-payment', methods=['POST'])
def process_payment():
    data = request.get_json() or {}
    upi = data.get('upi_id', '').strip()
    amount = data.get('amount', 0)
    payment_method = data.get('payment_method', 'UPI')

    try:
        amt = float(amount)
    except:
        amt = 0
    if amt <= 0:
        return jsonify({"status": "FAILED", "message": "Invalid amount - Amount must be greater than 0"}), 200

    if payment_method == 'UPI':
        valid = ['@oksbi', '@icici', '@ybl', '@paytm', '@hdfcbank', '@axl']
        if not any(upi.endswith(h) for h in valid):
            txn_id = f"TXN_{uuid.uuid4().hex[:12].upper()}"
            # ADDED: invalid UPI has no real account, so balance_after = None
            insert_mock_transaction(txn_id, upi, amt, "FAILED", balance_after=None)
            return jsonify({"status": "FAILED", "transactionId": txn_id, "message": "Invalid UPI handle"}), 200

    bal = get_balance(upi)
    if amt > bal:
        txn_id = f"TXN_{uuid.uuid4().hex[:12].upper()}"
        # ADDED Step2: FAILED, money not deducted, balance_after = bal
        insert_mock_transaction(txn_id, upi, amt, "FAILED", balance_after=bal)
        return jsonify({"status": "FAILED", "transactionId": txn_id, "message": f"Insufficient funds - Balance is Rs.{bal}, tried to pay Rs.{amt}", "balance": bal}), 200

    txn_id = f"TXN_{uuid.uuid4().hex[:12].upper()}"
    new_bal = bal - amt
    # ADDED Step2: SUCCESS, balance_after = new_bal
    insert_mock_transaction(txn_id, upi, amt, "SUCCESS", balance_after=new_bal)
    update_balance(upi, new_bal)
    return jsonify({"status": "SUCCESS", "transactionId": txn_id, "message": "Payment successful", "balance": new_bal}), 200

@app.route('/refund', methods=['POST'])
def refund():
    data = request.get_json() or {}
    txn_id = data.get('transactionId', '').strip()
    if not txn_id:
        return jsonify({"status": "FAILED", "message": "Enter Transaction ID"}), 200

    txn = get_transaction_by_id(txn_id)
    if not txn:
        return jsonify({"status": "FAILED", "message": "Transaction not found"}), 200
    if txn['status'] == 'REFUNDED':
        return jsonify({"status": "FAILED", "message": "Already refunded - Double refund blocked"}), 200
    if txn['status'] != 'SUCCESS':
        return jsonify({"status": "FAILED", "message": f"Cannot refund {txn['status']} transaction"}), 200
    # ADDED Step5: if refund row already exists for this original txn, block double refund
    if get_refund_by_original_id(txn_id):
        return jsonify({"status": "FAILED", "message": "Already refunded - Double refund blocked"}), 200

    bal = get_balance(txn['upi_id'])
    new_bal = bal + txn['amount']
    # ADDED Step5: insert NEW refund row, do NOT update original SUCCESS row
    refund_txn_id = f"TXN_{uuid.uuid4().hex[:12].upper()}"
    insert_mock_transaction(refund_txn_id, txn['upi_id'], txn['amount'], "REFUNDED", balance_after=new_bal, original_txn_id=txn_id)
    update_balance(txn['upi_id'], new_bal)
    return jsonify({"status": "REFUNDED", "message": "Refund successful", "balance": new_bal, "transactionId": txn_id, "refundTransactionId": refund_txn_id}), 200

@app.route('/balance', methods=['GET'])
def balance():
    upi = request.args.get('upi_id', '').strip()
    if not upi:
        return jsonify({"status": "FAILED", "message": "Enter upi_id"}), 200
    return jsonify({"upi_id": upi, "balance": get_balance(upi)}), 200

# ADDED Step2: new API for dropdown
@app.route('/upis', methods=['GET'])
def upis():
    return jsonify(get_all_upis()), 200

@app.route('/transactions', methods=['GET'])
def transactions():
    from database import get_db_connection
    # ADDED Step2: optional filter ?upi_id=test@oksbi for Step3
    upi = request.args.get('upi_id', '').strip()
    conn = get_db_connection()
    cur = conn.cursor()
    if upi:
        cur.execute("SELECT * FROM transactions WHERE upi_id = ? ORDER BY created_at DESC, rowid DESC", (upi,))
    else:
        cur.execute("SELECT * FROM transactions ORDER BY created_at DESC, rowid DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return jsonify(rows), 200

# ADDED: Bulk export - download bank statement CSV
# Filter selected: only that UPI rows, file statement_<upi>.csv
# All UPIs selected: all rows, file statement_all.csv
# CSV columns same as History table: TXN ID, UPI / Card, Date, Amount, Status, Balance After
# ADDED: Also save a copy inside project exports/ folder
# Browser download still goes to Downloads folder, that is normal browser behaviour
@app.route('/export', methods=['GET'])
def export_statement():
    from database import get_db_connection
    upi = request.args.get('upi_id', '').strip()
    conn = get_db_connection()
    cur = conn.cursor()
    if upi:
        cur.execute("SELECT * FROM transactions WHERE upi_id = ? ORDER BY created_at DESC, rowid DESC", (upi,))
    else:
        cur.execute("SELECT * FROM transactions ORDER BY created_at DESC, rowid DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['TXN ID', 'UPI / Card', 'Date', 'Amount', 'Status', 'Balance After'])
    for t in rows:
        writer.writerow([
            t['transaction_id'],
            t['upi_id'],
            (t['created_at'] or '')[:10],
            t['amount'],
            t['status'],
            '' if t['balance_after'] is None else t['balance_after']
        ])

    if upi:
        safe = re.sub(r'[^A-Za-z0-9]+', '_', upi).strip('_')
        filename = f"statement_{safe}.csv"
    else:
        filename = "statement_all.csv"

    csv_content = output.getvalue()

    # ADDED: Save copy in project exports/ folder, create folder if not exists
    exports_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'exports'))
    os.makedirs(exports_dir, exist_ok=True)
    with open(os.path.join(exports_dir, filename), 'w', newline='', encoding='utf-8') as f:
        f.write(csv_content)

    return Response(
        csv_content,
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )

if __name__ == '__main__':
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)