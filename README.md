# Banking API

Simple Flask API wrapper around the existing `simple banking app.py` logic.

Run locally:

```bash
python -m pip install -r requirements.txt
python main.py
```

Endpoints implemented:

- `POST /register` — create a new user
- `POST /login` — login, return success/fail
- `GET /accounts/{username}/balance` — get balance (query param `password` required)
- `GET /accounts/{username}/transactions` — transaction history (query `limit` optional)
- `POST /accounts/{username}/deposit` — deposit money (JSON `amount`)
- `POST /accounts/{username}/withdraw` — withdraw money (JSON `amount`)
- `POST /accounts/{username}/transfer` — send money (JSON `recipient`, `amount`)
- `POST /accounts/{username}/pay-bill` — pay a bill (JSON `biller` or `biller_name`, `amount`)
