# Wanderly — AI Tourism Guide Chatbot

Email + password login (no phone number), forgot-password reset link, profile / change password,
logout, and an AI tourism chatbot with streaming replies and saved chat history.

**Stack:** Flask · MongoDB (pymongo) · JWT + bcrypt · GEMINI API (with demo fallback) · plain HTML/CSS/JS

## Run

You need Python 3.9+ and a MongoDB server (local, or a free MongoDB Atlas URL).

```bash
cd wanderly
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
python app.py
```

Open [http://localhost:5000](https://gowrishree07.github.io/Wanderly-AI/
) → Register → chat.

## Configuration (`.env`)

| Variable | Purpose |
|---|---|
| `MONGO_URI` | MongoDB connection string (default `mongodb://127.0.0.1:27017/wanderly`) |
| `JWT_SECRET` | **Change this** to a long random string |
| `GEMINI_API_KEY` | Optional. Empty = built-in demo answers |
| `SMTP_HOST/PORT/USER/PASS/FROM` | Optional. Empty = reset link is printed in the server console |
| `CLIENT_URL` | Base URL used inside reset links |
| `RESET_TOKEN_TTL_MINUTES` | Reset link lifetime (default 60) |

## Forgot password (test mode)

1. Click **Forgot password?** on the login page and enter your email.
2. If SMTP is not configured, look at the terminal running `python app.py` — the reset link is printed there.
3. Open the link, choose a new password, sign in.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

Tests use `mongomock`, so no MongoDB is needed to run them.

## Project layout

```
app.py                  entry point
wanderly/               Flask package (config, db, auth, chat, profile, AI, email)
static/                 frontend (login, register, forgot/reset password, chat, css/, js/)
tests/test_app.py       backend tests
```
