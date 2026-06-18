
from pathlib import Path
import importlib.util
from flask import Flask, request, jsonify


# Dynamically load the existing CLI banking module so we reuse its DB and logic
MODULE_PATH = Path(__file__).parent / "simple banking app.py"
spec = importlib.util.spec_from_file_location("simple_banking", str(MODULE_PATH))
simple_banking = importlib.util.module_from_spec(spec)
spec.loader.exec_module(simple_banking)


app = Flask(__name__)

# Initialize DB manager and bank instance
db_manager = simple_banking.DatabaseManager()
bank = simple_banking.Bank("RichPay API", db_manager)


@app.route("/register", methods=["POST"])
def register():
	data = request.get_json() or {}
	full_name = data.get("full_name")
	phone = data.get("phone")
	email = data.get("email")
	password = data.get("password")
	confirm_password = data.get("confirm_password")
	panic_password = data.get("panic_password")
	confirm_panic = data.get("confirm_panic")

	message = bank.signup(
		full_name, phone, email, password, confirm_password, panic_password, confirm_panic
	)

	success = message.startswith("✅")
	status_code = 201 if success else 400
	return jsonify({"success": success, "message": message}), status_code


@app.route("/login", methods=["POST"])
def login():
	data = request.get_json() or {}
	phone = data.get("phone")
	password = data.get("password")
	success, message, user = bank.login(phone, password)
	return jsonify({"success": success, "message": message}), (200 if success else 401)


@app.route("/accounts/<username>/balance", methods=["GET"])
def get_balance(username):
	password = request.args.get("password", "")
	account = bank.get_account(username)
	if not account:
		return jsonify({"error": "Account not found"}), 404

	# Use User.get_balance behavior via login lookup
	user_row = db_manager.fetch_one("SELECT password, panic_password FROM users WHERE username = ?", (username,))
	if not user_row:
		return jsonify({"error": "User not found"}), 404
	stored_password, panic_password = user_row

	if password == stored_password:
		balance = account.balance
	elif password == panic_password:
		balance = round(account.balance * 0.05, 2)
	else:
		return jsonify({"error": "Invalid password"}), 401

	return jsonify({"username": username, "balance": balance})


@app.route("/accounts/<username>/transactions", methods=["GET"])
def get_transactions(username):
	limit = int(request.args.get("limit", 50))
	account = bank.get_account(username)
	if not account:
		return jsonify({"error": "Account not found"}), 404
	txns = account.get_transaction_history(limit)
	# Ensure all transactions are JSON-serializable (strings/dicts)
	try:
		serializable_txns = [str(t) for t in txns]
	except Exception:
		serializable_txns = [str(txns)]
	return jsonify({"username": username, "transactions": serializable_txns})


@app.route("/accounts/<username>/deposit", methods=["POST"])
def deposit(username):
	data = request.get_json() or {}
	try:
		amount = float(data.get("amount", 0))
	except Exception:
		return jsonify({"error": "Invalid amount"}), 400

	account = bank.get_account(username)
	if not account:
		return jsonify({"error": "Account not found"}), 404

	result = account.deposit(amount)
	success = result.startswith("✅")
	return jsonify({"success": success, "message": result}), (200 if success else 400)


@app.route("/accounts/<username>/withdraw", methods=["POST"])
def withdraw(username):
	data = request.get_json() or {}
	try:
		amount = float(data.get("amount", 0))
	except Exception:
		return jsonify({"error": "Invalid amount"}), 400

	account = bank.get_account(username)
	if not account:
		return jsonify({"error": "Account not found"}), 404

	result = account.withdraw(amount)
	success = result.startswith("✅")
	return jsonify({"success": success, "message": result}), (200 if success else 400)


@app.route("/accounts/<username>/transfer", methods=["POST"])
def transfer(username):
	data = request.get_json() or {}
	recipient = data.get("recipient")
	try:
		amount = float(data.get("amount", 0))
	except Exception:
		return jsonify({"error": "Invalid amount"}), 400

	if not recipient:
		return jsonify({"error": "Recipient required"}), 400

	result = bank.transfer_money(username, recipient, amount)
	success = result.startswith("✅")
	return jsonify({"success": success, "message": result}), (200 if success else 400)


@app.route("/accounts/<username>/pay-bill", methods=["POST"])
def pay_bill(username):
	data = request.get_json() or {}
	biller = data.get("biller") or data.get("biller_name")
	try:
		amount = float(data.get("amount", 0))
	except Exception:
		return jsonify({"error": "Invalid amount"}), 400

	if not biller:
		return jsonify({"error": "Biller name required"}), 400

	account = bank.get_account(username)
	if not account:
		return jsonify({"error": "Account not found"}), 404

	result = account.pay_bill(amount, biller)
	success = result.startswith("✅")
	return jsonify({"success": success, "message": result}), (200 if success else 400)


if __name__ == "__main__":
	app.run(host="0.0.0.0", port=5000, debug=True)

