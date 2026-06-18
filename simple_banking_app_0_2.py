import random
import re
import sqlite3
from datetime import datetime
from typing import List, Optional, Tuple

DATABASE_FILE = "banking.db"


class DatabaseManager:
    """Manages database connections and operations."""

    def __init__(self, db_file: str = DATABASE_FILE):
        self.db_file = db_file
        self._create_tables()

    def _create_tables(self):
        """Create all necessary database tables."""
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()

            # Users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    password TEXT NOT NULL,
                    panic_password TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    email TEXT NOT NULL
                )
            ''')

            # Accounts table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS accounts (
                    username TEXT PRIMARY KEY,
                    balance REAL DEFAULT 0.0,
                    card_number TEXT NOT NULL,
                    card_locked INTEGER DEFAULT 0,
                    FOREIGN KEY (username) REFERENCES users (username)
                )
            ''')

            # Transactions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    type TEXT NOT NULL,
                    amount REAL NOT NULL,
                    description TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (username) REFERENCES users (username)
                )
            ''')

            conn.commit()

    def execute_query(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        """Execute a database query."""
        conn = None
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor
        except sqlite3.Error as e:
            print(f"Database error: {e}")
            raise
        finally:
            if conn is not None:
                conn.close()

    def fetch_one(self, query: str, params: tuple = ()) -> Optional[tuple]:
        """Fetch a single row from the database."""
        conn = None
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchone()
        except sqlite3.Error as e:
            print(f"Database error: {e}")
            raise
        finally:
            if conn is not None:
                conn.close()

    def fetch_all(self, query: str, params: tuple = ()) -> List[tuple]:
        """Fetch all rows from the database."""
        conn = None
        try:
            conn = sqlite3.connect(self.db_file)
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()
        except sqlite3.Error as e:
            print(f"Database error: {e}")
            raise
        finally:
            if conn is not None:
                conn.close()


class Transaction:
    """Represents a single transaction."""
    def __init__(self, transaction_type: str, amount: float, description: str, timestamp: Optional[str] = None):
        self.type = transaction_type  # "Deposit", "Withdrawal", "Transfer Sent", "Transfer Received", "Bill Payment", "Top-up"
        self.amount = amount
        self.description = description
        self.timestamp = timestamp or datetime.now().isoformat()

    def __str__(self) -> str:
        dt = datetime.fromisoformat(self.timestamp)
        return f"[{dt.strftime('%Y-%m-%d %H:%M')}] {self.type}: ${self.amount:,.2f} - {self.description}"

    def to_tuple(self, username: str) -> tuple:
        """Convert transaction to database tuple."""
        return (username, self.type, self.amount, self.description, self.timestamp)


class BankAccount:
    """
Represents a single bank account.
    """

    # --- CONSTRUCTOR --
    def __init__(self, username: str, db_manager: DatabaseManager, display_name: Optional[str] = None, initial_balance: float = 0.0):
        self.username = username
        self.display_name = display_name or username
        self.db_manager = db_manager
        self.__card_number = f"{self.display_name.upper()[:4]}-{5678}-{9012}-{3456}"  # Mock card
        self._ensure_account_exists(initial_balance)

    def _ensure_account_exists(self, initial_balance: float):
        """Ensure account exists in database."""
        account = self.db_manager.fetch_one("SELECT balance, card_locked FROM accounts WHERE username = ?", (self.username,))
        if not account:
            self.db_manager.execute_query(
                "INSERT INTO accounts (username, balance, card_number, card_locked) VALUES (?, ?, ?, 0)",
                (self.username, initial_balance, self.__card_number)
            )

    # --- PROPERTY (getter) ---
    @property
    def balance(self) -> float:
        account = self.db_manager.fetch_one("SELECT balance FROM accounts WHERE username = ?", (self.username,))
        return account[0] if account else 0.0

    @property
    def card_locked(self) -> bool:
        account = self.db_manager.fetch_one("SELECT card_locked FROM accounts WHERE username = ?", (self.username,))
        return bool(account[1]) if account else False

    # --- DEPOSIT METHOD ---
    def deposit(self, amount: float) -> str:
        try:
            if amount <= 0:
                return "❌ Deposit amount must be greater than zero."

            # Update balance
            self.db_manager.execute_query(
                "UPDATE accounts SET balance = balance + ? WHERE username = ?",
                (amount, self.username)
            )

            # Add transaction
            transaction = Transaction("Deposit", amount, "Cash deposit")
            self.db_manager.execute_query(
                "INSERT INTO transactions (username, type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                transaction.to_tuple(self.username)
            )

            return f"✅ Deposited ${amount:,.2f}. New balance: ${self.balance:,.2f}"
        except Exception as e:
            return f"❌ Error during deposit: {str(e)}"

    # --- WITHDRAW METHOD ---
    def withdraw(self, amount: float) -> str:
        try:
            if amount <= 0:
                return "❌ Withdrawal amount must be greater than zero."
            if amount > self.balance:
                return f"❌ Insufficient funds. Your balance is ${self.balance:,.2f}"

            # Update balance
            self.db_manager.execute_query(
                "UPDATE accounts SET balance = balance - ? WHERE username = ?",
                (amount, self.username)
            )

            # Add transaction
            transaction = Transaction("Withdrawal", amount, "Cash withdrawal")
            self.db_manager.execute_query(
                "INSERT INTO transactions (username, type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                transaction.to_tuple(self.username)
            )

            return f"✅ Withdrew ${amount:,.2f}. New balance: ${self.balance:,.2f}"
        except Exception as e:
            return f"❌ Error during withdrawal: {str(e)}"

    def transfer_out(self, amount: float, recipient: str) -> str:
        """Send money to another user."""
        try:
            if amount <= 0:
                return "❌ Transfer amount must be greater than zero."
            if amount > self.balance:
                return f"❌ Insufficient funds. Your balance is ${self.balance:,.2f}"

            # Update balance
            self.db_manager.execute_query(
                "UPDATE accounts SET balance = balance - ? WHERE username = ?",
                (amount, self.username)
            )

            # Add transaction
            transaction = Transaction("Transfer Sent", amount, f"Transfer to {recipient}")
            self.db_manager.execute_query(
                "INSERT INTO transactions (username, type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                transaction.to_tuple(self.username)
            )

            return f"✅ Transferred ${amount:,.2f} to {recipient}. New balance: ${self.balance:,.2f}"
        except Exception as e:
            return f"❌ Error during transfer: {str(e)}"

    def transfer_in(self, amount: float, sender: str) -> str:
        """Receive money from another user."""
        try:
            if amount <= 0:
                return "❌ Transfer amount must be greater than zero."

            # Update balance
            self.db_manager.execute_query(
                "UPDATE accounts SET balance = balance + ? WHERE username = ?",
                (amount, self.username)
            )

            # Add transaction
            transaction = Transaction("Transfer Received", amount, f"Transfer from {sender}")
            self.db_manager.execute_query(
                "INSERT INTO transactions (username, type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                transaction.to_tuple(self.username)
            )

            return f"✅ Received ${amount:,.2f} from {sender}. New balance: ${self.balance:,.2f}"
        except Exception as e:
            return f"❌ Error receiving transfer: {str(e)}"

    def pay_bill(self, amount: float, biller_name: str) -> str:
        """Pay a bill."""
        try:
            if amount <= 0:
                return "❌ Bill amount must be greater than zero."
            if amount > self.balance:
                return f"❌ Insufficient funds. Your balance is ${self.balance:,.2f}"

            # Update balance
            self.db_manager.execute_query(
                "UPDATE accounts SET balance = balance - ? WHERE username = ?",
                (amount, self.username)
            )

            # Add transaction
            transaction = Transaction("Bill Payment", amount, f"Payment to {biller_name}")
            self.db_manager.execute_query(
                "INSERT INTO transactions (username, type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                transaction.to_tuple(self.username)
            )

            return f"✅ Bill payment of ${amount:,.2f} to {biller_name} successful. New balance: ${self.balance:,.2f}"
        except Exception as e:
            return f"❌ Error during bill payment: {str(e)}"

    def buy_airtime(self, amount: float, operator: str) -> str:
        """Buy mobile airtime/top-up."""
        try:
            if amount <= 0:
                return "❌ Top-up amount must be greater than zero."
            if amount > self.balance:
                return f"❌ Insufficient funds. Your balance is ${self.balance:,.2f}"

            # Update balance
            self.db_manager.execute_query(
                "UPDATE accounts SET balance = balance - ? WHERE username = ?",
                (amount, self.username)
            )

            # Add transaction
            transaction = Transaction("Top-up", amount, f"Airtime for {operator}")
            self.db_manager.execute_query(
                "INSERT INTO transactions (username, type, amount, description, timestamp) VALUES (?, ?, ?, ?, ?)",
                transaction.to_tuple(self.username)
            )

            return f"✅ ${amount:,.2f} airtime credited. New balance: ${self.balance:,.2f}"
        except Exception as e:
            return f"❌ Error during top-up: {str(e)}"

    def get_transaction_history(self, limit: int = 10) -> List[str]:
        """Get recent transactions."""
        try:
            transactions = self.db_manager.fetch_all(
                "SELECT type, amount, description, timestamp FROM transactions WHERE username = ? ORDER BY timestamp DESC LIMIT ?",
                (self.username, limit)
            )

            if not transactions:
                return ["No transactions yet."]

            result = []
            for txn_type, amount, description, timestamp in transactions:
                txn = Transaction(txn_type, amount, description, timestamp)
                result.append(str(txn))

            return result
        except Exception as e:
            return [f"Error retrieving transactions: {str(e)}"]

    def get_mini_statement(self) -> str:
        """Get a mini statement summary."""
        try:
            recent_txns = self.get_transaction_history(5)
            transaction_count_row = self.db_manager.fetch_one(
                "SELECT COUNT(*) FROM transactions WHERE username = ?",
                (self.username,)
            )
            transaction_count = transaction_count_row[0] if transaction_count_row else 0

            statement = f"\n📊 MINI STATEMENT FOR {self.display_name.upper()}\n"
            statement += f"{'='*50}\n"
            statement += f"Current Balance: ${self.balance:,.2f}\n"
            statement += f"Total Transactions: {transaction_count}\n"
            statement += f"{'='*50}\n"
            statement += "Recent Transactions:\n"
            for txn in recent_txns:
                statement += f"  {txn}\n"
            return statement
        except Exception as e:
            return f"Error generating mini statement: {str(e)}"

    def get_card_details(self) -> str:
        """Get card details."""
        try:
            account = self.db_manager.fetch_one("SELECT card_number, card_locked FROM accounts WHERE username = ?", (self.username,))
            if account:
                card_number, locked = account
                status = "🔒 LOCKED" if locked else "✅ ACTIVE"
                return f"\n💳 CARD DETAILS\n{'='*50}\nCard Number: {card_number}\nStatus: {status}\nCard Holder: {self.display_name}\n"
            return "Card details not found."
        except Exception as e:
            return f"Error retrieving card details: {str(e)}"

    def lock_card(self) -> str:
        """Lock the card."""
        try:
            if self.card_locked:
                return "⚠️ Card is already locked."
            self.db_manager.execute_query("UPDATE accounts SET card_locked = 1 WHERE username = ?", (self.username,))
            return "✅ Card locked successfully."
        except Exception as e:
            return f"❌ Error locking card: {str(e)}"

    def unlock_card(self) -> str:
        """Unlock the card."""
        try:
            if not self.card_locked:
                return "⚠️ Card is already unlocked."
            self.db_manager.execute_query("UPDATE accounts SET card_locked = 0 WHERE username = ?", (self.username,))
            return "✅ Card unlocked successfully."
        except Exception as e:
            return f"❌ Error unlocking card: {str(e)}"

    # --- __str__ METHOD ---
    def __str__(self) -> str:
        return f"Account owner: {self.display_name} | Balance: ${self.balance:,.2f}"


# ============================================================
class User:
    """
    Represents a user with credentials and a bank account.
    """
    def __init__(self, username: str, password: str, panic_password: str, full_name: str, phone: str, email: str):
        self.username = username
        self.full_name = full_name
        self.phone = phone
        self.email = email
        self.__password = password  # private
        self.__panic_password = panic_password  # private
        self.account: BankAccount | None = None

    def verify_password(self, password: str) -> bool:
        """Check if provided password matches."""
        return self.__password == password

    def verify_panic_password(self, password: str) -> bool:
        """Check if provided password is the emergency password."""
        return self.__panic_password == password

    def get_balance(self, password: str) -> tuple[bool, float]:
        """
        Get balance based on the provided password.
        Returns full balance for the main password, and a hidden balance for the emergency password.
        """
        if self.verify_password(password):
            if self.account:
                return (True, self.account.balance)
            return (False, 0.0)

        if self.verify_panic_password(password):
            if self.account:
                return (True, self.account.balance * 0.05)
            return (False, 0.0)

        return (False, 0.0)


# ============================================================
class Bank:
    

    def __init__(self, name: str, db_manager: DatabaseManager):
        self.name = name
        self.db_manager = db_manager

    def signup(
        self,
        full_name: str,
        phone: str,
        email: str,
        password: str,
        confirm_password: str,
        panic_password: str,
        confirm_panic: str,
    ) -> str:
        """Create a new user account with a secure signup flow."""
        try:
            if not full_name or not phone or not email or not password or not confirm_password or not panic_password or not confirm_panic:
                return "❌ All fields are required."

            if len(full_name) < 3:
                return "❌ Full name must be at least 3 characters long."

            if not self.is_valid_phone(phone):
                return "❌ Phone number must contain only digits and be 10-14 characters long."

            if not self.is_valid_email(email):
                return "❌ Enter a valid email address."

            if len(password) < 4:
                return "❌ Password must be at least 4 characters long."

            if password != confirm_password:
                return "❌ Passwords do not match."

            if len(panic_password) < 4:
                return "❌ Emergency password must be at least 4 characters long."

            if panic_password != confirm_panic:
                return "❌ Emergency passwords do not match."

            if password == panic_password:
                return "❌ Emergency password cannot be the same as your main password."

            # Check if phone is already registered
            existing_user = self.db_manager.fetch_one("SELECT username FROM users WHERE username = ?", (phone,))
            if existing_user:
                return f"❌ Phone number '{phone}' is already registered."

            # Create new user in database
            self.db_manager.execute_query(
                "INSERT INTO users (username, password, panic_password, full_name, phone, email) VALUES (?, ?, ?, ?, ?, ?)",
                (phone, password, panic_password, full_name, phone, email)
            )

            # Create account for the user using username for storage and full name for display
            BankAccount(phone, self.db_manager, display_name=full_name, initial_balance=0.0)

            return f"✅ Account created successfully for '{full_name}'! Login with your phone number."

        except Exception as e:
            return f"❌ Error during signup: {str(e)}"

    def is_valid_email(self, email: str) -> bool:
        return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))

    def is_valid_phone(self, phone: str) -> bool:
        return phone.isdigit() and 10 <= len(phone) <= 14

    def login(self, phone: str, password: str) -> Tuple[bool, str, Optional[User]]:
        """
        Authenticate user by phone number.
        Returns: (success: bool, message: str, user: User | None)
        """
        try:
            if not phone or not password:
                return (False, "❌ Phone number and password cannot be empty.", None)

            # Get user from database
            user_data = self.db_manager.fetch_one(
                "SELECT password, panic_password, full_name, phone, email FROM users WHERE username = ?",
                (phone,)
            )

            if not user_data:
                return (False, f"❌ Phone number '{phone}' not found.", None)

            stored_password, panic_password, full_name, phone_num, email = user_data

            # Create User object
            user = User(phone, stored_password, panic_password, full_name, phone_num, email)
            user.account = BankAccount(phone, self.db_manager, display_name=full_name)

            # Check if password matches either normal or panic password
            if stored_password == password:
                return (True, f"✅ Login successful! Welcome back, {user.full_name}!", user)
            elif panic_password == password:
                return (True, f"⚠️ Emergency login successful! Welcome back, {user.full_name}!", user)
            else:
                return (False, "❌ Incorrect password.", None)

        except Exception as e:
            return (False, f"❌ Error during login: {str(e)}", None)

    def get_account(self, username: str) -> Optional[BankAccount]:
        """Get account for a user."""
        try:
            # Check if user exists
            user_data = self.db_manager.fetch_one("SELECT full_name FROM users WHERE username = ?", (username,))
            if user_data:
                full_name = user_data[0]
                existing_account = self.db_manager.fetch_one("SELECT 1 FROM accounts WHERE username = ?", (username,))
                if existing_account:
                    return BankAccount(username, self.db_manager, display_name=full_name)

                # If an old account was created using full_name instead of username, migrate it
                old_account = self.db_manager.fetch_one("SELECT balance, card_number, card_locked FROM accounts WHERE username = ?", (full_name,))
                if old_account:
                    self.db_manager.execute_query("UPDATE accounts SET username = ? WHERE username = ?", (username, full_name))
                    self.db_manager.execute_query("UPDATE transactions SET username = ? WHERE username = ?", (username, full_name))
                    return BankAccount(username, self.db_manager, display_name=full_name)

                return BankAccount(username, self.db_manager, display_name=full_name)
            return None
        except Exception:
            return None

    def list_accounts(self) -> List[str]:
        """List all accounts."""
        try:
            accounts = self.db_manager.fetch_all("SELECT username, balance FROM accounts")
            return [f"Account owner: {username} | Balance: ${balance:,.2f}" for username, balance in accounts]
        except Exception:
            return []

    def transfer_money(self, sender_username: str, recipient_username: str, amount: float) -> str:
        """Transfer money between two users."""
        try:
            if not sender_username or not recipient_username:
                return "❌ Both sender and recipient usernames must be provided."

            if sender_username == recipient_username:
                return "❌ Cannot transfer to the same account."

            # Check if recipient exists
            recipient_exists = self.db_manager.fetch_one("SELECT username FROM users WHERE username = ?", (recipient_username,))
            if not recipient_exists:
                return f"❌ Recipient '{recipient_username}' not found."

            sender_account = self.get_account(sender_username)
            recipient_account = self.get_account(recipient_username)

            if not sender_account or not recipient_account:
                return "❌ Account error."

            if amount <= 0:
                return "❌ Transfer amount must be greater than zero."

            if amount > sender_account.balance:
                return f"❌ Insufficient funds. Your balance is ${sender_account.balance:,.2f}"

            # Perform transfer
            sender_account.transfer_out(amount, recipient_username)
            recipient_account.transfer_in(amount, sender_username)

            return f"✅ Successfully transferred ${amount:,.2f} to {recipient_username}!"

        except Exception as e:
            return f"❌ Error during transfer: {str(e)}"

    def get_all_usernames(self) -> List[str]:
        """Get list of all registered usernames."""
        try:
            usernames = self.db_manager.fetch_all("SELECT username FROM users")
            return [row[0] for row in usernames]
        except Exception:
            return []


# ============================================================
#  Authentication Menu
# ============================================================

def auth_menu(bank: Bank) -> User | None:
    """
    Display login/signup menu and return authenticated user or None.
    """
    while True:
        print(f"\n{'='*50}")
        print(f"  Welcome to {bank.name}")
        print(f"{'='*50}")
        print("  1. Login")
        print("  2. Sign Up")
        print("  3. Exit")
        print(f"{'='*50}")
        
        choice = input("Select an option (1-3): ").strip()
        
        if choice == "1":
            print("\n  --- LOGIN ---")
            try:
                phone = input("  Enter phone number: ").strip()
                password = input("  Enter password: ").strip()

                success, message, user = bank.login(phone, password)
                print(f"  {message}")

                if success and user:
                    return user
            except Exception as e:
                print(f"  ❌ Login error: {str(e)}")

        elif choice == "2":
            print("\n  --- SIGN UP ---")
            try:
                print("  Create your account in 3 simple steps.")
                full_name = input("  Full Name: ").strip()
                phone = input("  Phone Number: ").strip()
                email = input("  Email Address: ").strip()
                password = input("  Create Password: ").strip()
                confirm_password = input("  Confirm Password: ").strip()
                panic_password = input("  Create Emergency Password: ").strip()
                confirm_panic = input("  Confirm Emergency Password: ").strip()

                verification_code = str(random.randint(100000, 999999))
                print(f"\n  ✅ Verification code sent to {phone}: {verification_code}")
                entered_code = input("  Enter verification code: ").strip()

                if verification_code != entered_code:
                    print("  ❌ Verification failed. Please try again.")
                    continue

                message = bank.signup(
                    full_name,
                    phone,
                    email,
                    password,
                    confirm_password,
                    panic_password,
                    confirm_panic,
                )
                print(f"  {message}")

                if message.startswith("✅"):
                    success, login_msg, user = bank.login(phone, password)
                    if success and user:
                        return user
            except Exception as e:
                print(f"  ❌ Signup error: {str(e)}")
        
        elif choice == "3":
            print(f"\n  👋 Thank you for visiting {bank.name}. Goodbye!")
            return None
        
        else:
            print("  ❌ Invalid option. Please choose 1-3.")


# ============================================================
#  Main menu 
# ============================================================

def banking_menu(bank: Bank, user: User, account: BankAccount):
    """Display the main banking menu."""
    while True:
        print(f"\n{'='*60}")
        print(f"  Welcome to {bank.name}, {user.username}!")
        print(f"  Balance: ${account.balance:,.2f}")
        print(f"{'='*60}")
        print("  📊 ACCOUNT")
        print("    1. Check Balance")
        print("    2. View Transaction History")
        print("    3. Mini Statement")
        print("\n  💳 CARDS & PAYMENTS")
        print("    4. Card Details")
        print("    5. Lock/Unlock Card")
        print("    6. Pay Bill")
        print("    7. Mobile Top-up (Airtime)")
        print("\n  💰 TRANSFERS & CASH")
        print("    8. Deposit")
        print("    9. Withdraw")
        print("   10. Send Money to User")
        print("\n  ⚙️ ACCOUNT")
        print("   11. Account Settings")
        print("   12. Logout")
        print(f"{'='*60}")

        choice = input("Select an option (1-12): ").strip()

        if choice == "1":
            try:
                password = input("  Enter password to view balance: ").strip()
                success, balance = user.get_balance(password)
                if success:
                    print(f"\n  💰 Your Balance: ${balance:,.2f}")
                else:
                    print("  ❌ Incorrect password.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "2":
            try:
                limit_str = input("  How many transactions to show? (default 10): ").strip()
                limit = int(limit_str) if limit_str else 10
                transactions = account.get_transaction_history(limit)
                print(f"\n📜 TRANSACTION HISTORY")
                for txn in transactions:
                    print(f"  {txn}")
            except ValueError:
                print("  ❌ Please enter a valid number.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "3":
            try:
                print(account.get_mini_statement())
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "4":
            try:
                print(account.get_card_details())
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "5":
            try:
                action = input("  Enter 'L' to lock or 'U' to unlock card: ").strip().upper()
                if action == "L":
                    print(f"  {account.lock_card()}")
                elif action == "U":
                    print(f"  {account.unlock_card()}")
                else:
                    print("  ❌ Invalid option.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "6":
            try:
                print("\n  Available Billers: Electricity | Water | Internet | Phone")
                biller = input("  Enter biller name: ").strip()
                if not biller:
                    print("  ❌ Biller name cannot be empty.")
                    continue
                amount_str = input("  Enter bill amount: $").strip()
                amount = float(amount_str)
                print(f"\n  {account.pay_bill(amount, biller)}")
            except ValueError:
                print("  ❌ Please enter a valid amount.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "7":
            try:
                print("\n  Available Operators: MTN | Vodafone | Airtel | Glo")
                operator = input("  Enter operator name: ").strip()
                if not operator:
                    print("  ❌ Operator name cannot be empty.")
                    continue
                amount_str = input("  Enter top-up amount: $").strip()
                amount = float(amount_str)
                print(f"\n  {account.buy_airtime(amount, operator)}")
            except ValueError:
                print("  ❌ Please enter a valid amount.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "8":
            try:
                amount_str = input("  Enter deposit amount: $").strip()
                amount = float(amount_str)
                print(f"\n  {account.deposit(amount)}")
            except ValueError:
                print("  ❌ Please enter a valid number.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "9":
            try:
                amount_str = input("  Enter withdrawal amount: $").strip()
                amount = float(amount_str)
                print(f"\n  {account.withdraw(amount)}")
            except ValueError:
                print("  ❌ Please enter a valid number.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "10":
            try:
                # Show available users
                all_users = bank.get_all_usernames()
                other_users = [u for u in all_users if u != user.username]
                
                if not other_users:
                    print("  ❌ No other users available for transfer.")
                    continue
                
                print(f"\n  Available users: {', '.join(other_users)}")
                recipient = input("  Enter recipient username: ").strip()
                
                if recipient not in other_users:
                    print("  ❌ Recipient not found or invalid.")
                    continue
                
                amount_str = input("  Enter transfer amount: $").strip()
                amount = float(amount_str)
                
                result = bank.transfer_money(user.username, recipient, amount)
                print(f"\n  {result}")
                
            except ValueError:
                print("  ❌ Please enter a valid amount.")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "11":
            try:
                print(f"\n  ⚙️ ACCOUNT SETTINGS")
                print(f"  {'='*50}")
                print(f"  Username: {user.username}")
                print(f"  Account Balance: ${account.balance:,.2f}")
                print(f"  Total Transactions: {len(account.get_transaction_history(1000))}")
                print(f"  {'='*50}")
            except Exception as e:
                print(f"  ❌ Error: {str(e)}")

        elif choice == "12":
            print(f"\n  👋 Thank you for banking with {bank.name}. Goodbye!")
            return None

        else:
            print("  ❌ Invalid option. Please choose 1-12.")


def main():
    try:
        db_manager = DatabaseManager()
        bank = Bank("RichPay", db_manager)

        # Authentication phase
        user = auth_menu(bank)
        if not user:
            return

        account = bank.get_account(user.username)
        if not account:
            print("❌ Account initialization error.")
            return
        assert account is not None

        # Main banking menu
        while True:
            banking_menu(bank, user, account)

            # After logout, allow re-login
            user = auth_menu(bank)
            if not user:
                return
            account = bank.get_account(user.username)
            if not account:
                print("❌ Account initialization error.")
                return
            assert account is not None
    
    except Exception as e:
        print(f"❌ Fatal error: {str(e)}")


if __name__ == "__main__":
    main()