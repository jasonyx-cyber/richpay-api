# Aurum

Modern digital banking app with a sleek web UI and REST API. Manage accounts, KYC, deposits, transfers, bills, airtime, and virtual cards — built with Python, FastAPI, and SQLite.

Run locally:

```bash
python -m pip install -r requirements.txt
uvicorn banking_api:app --reload
```

Open `aurum.html` in your browser for the frontend.

## API Endpoints

- `POST /register` — create a new user
- `POST /login` — login, return success/fail
- `GET /accounts/{username}/balance` — get balance (query param `password` required)
- `GET /accounts/{username}/transactions` — transaction history (query `limit` optional)
- `POST /accounts/{username}/deposit` — deposit money (JSON `amount`)
- `POST /accounts/{username}/withdraw` — withdraw money (JSON `amount`)
- `POST /accounts/{username}/transfer` — send money (JSON `recipient`, `amount`)
- `POST /accounts/{username}/pay-bill` — pay a bill (JSON `biller`, `amount`)
- `POST /accounts/{username}/airtime` — buy airtime (JSON `operator`, `amount`)
- `POST /accounts/{username}/lock-card` — lock virtual card
- `POST /accounts/{username}/unlock-card` — unlock virtual card
