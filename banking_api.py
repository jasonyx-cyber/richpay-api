from pathlib import Path
import importlib.util
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Load banking app
MODULE_PATH = Path(__file__).parent / "simple_banking_app_0_2.py"
spec = importlib.util.spec_from_file_location("simple_banking", str(MODULE_PATH))
simple_banking = importlib.util.module_from_spec(spec)
spec.loader.exec_module(simple_banking)

app = FastAPI(title="Aurum API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

db_manager = simple_banking.DatabaseManager()
bank = simple_banking.Bank("Aurum API", db_manager)


# --- MODELS ---
class RegisterRequest(BaseModel):
    full_name: str
    phone: str
    email: str
    password: str
    confirm_password: str
    panic_password: str
    confirm_panic: str

class LoginRequest(BaseModel):
    phone: str
    password: str

class AmountRequest(BaseModel):
    amount: float

class TransferRequest(BaseModel):
    recipient: str
    amount: float

class BillRequest(BaseModel):
    biller: str
    amount: float

class AirtimeRequest(BaseModel):
    operator: str
    amount: float


# --- ROUTES ---
@app.get("/")
def root():
    return {"message": "Aurum API is running"}


@app.post("/register")
def register(data: RegisterRequest):
    message = bank.signup(data.full_name, data.phone, data.email, data.password, data.confirm_password, data.panic_password, data.confirm_panic)
    if not message.startswith("✅"):
        raise HTTPException(status_code=400, detail=message)
    return {"success": True, "message": message}


@app.post("/login")
def login(data: LoginRequest):
    success, message, user = bank.login(data.phone, data.password)
    if not success:
        raise HTTPException(status_code=401, detail=message)
    # Return basic user info so the frontend can show the full name
    return {"success": True, "message": message, "full_name": user.full_name if user else data.phone, "phone": data.phone}


@app.get("/accounts/{username}/balance")
def get_balance(username: str, password: str):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    user_row = db_manager.fetch_one("SELECT password, panic_password FROM users WHERE username = ?", (username,))
    if not user_row:
        raise HTTPException(status_code=404, detail="User not found")
    stored_password, panic_password = user_row
    if password == stored_password:
        balance = account.balance
    elif password == panic_password:
        balance = round(account.balance * 0.05, 2)
    else:
        raise HTTPException(status_code=401, detail="Invalid password")
    return {"username": username, "balance": balance}


@app.get("/accounts/{username}/transactions")
def get_transactions(username: str, limit: int = 50):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    txns = account.get_transaction_history(limit)
    return {"username": username, "transactions": [str(t) for t in txns]}


@app.post("/accounts/{username}/deposit")
def deposit(username: str, data: AmountRequest):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    result = account.deposit(data.amount)
    if not result.startswith("✅"):
        raise HTTPException(status_code=400, detail=result)
    return {"success": True, "message": result}


@app.post("/accounts/{username}/withdraw")
def withdraw(username: str, data: AmountRequest):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    result = account.withdraw(data.amount)
    if not result.startswith("✅"):
        raise HTTPException(status_code=400, detail=result)
    return {"success": True, "message": result}


@app.post("/accounts/{username}/transfer")
def transfer(username: str, data: TransferRequest):
    result = bank.transfer_money(username, data.recipient, data.amount)
    if not result.startswith("✅"):
        raise HTTPException(status_code=400, detail=result)
    return {"success": True, "message": result}


@app.post("/accounts/{username}/pay-bill")
def pay_bill(username: str, data: BillRequest):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    result = account.pay_bill(data.amount, data.biller)
    if not result.startswith("✅"):
        raise HTTPException(status_code=400, detail=result)
    return {"success": True, "message": result}


@app.post("/accounts/{username}/airtime")
def buy_airtime(username: str, data: AirtimeRequest):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    result = account.buy_airtime(data.amount, data.operator)
    if not result.startswith("✅"):
        raise HTTPException(status_code=400, detail=result)
    return {"success": True, "message": result}


@app.post("/accounts/{username}/lock-card")
def lock_card(username: str):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    result = account.lock_card()
    return {"success": True, "message": result}


@app.post("/accounts/{username}/unlock-card")
def unlock_card(username: str):
    account = bank.get_account(username)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    result = account.unlock_card()
    return {"success": True, "message": result}