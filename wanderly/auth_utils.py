"""Password hashing, JWT tokens, reset tokens."""
import re
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from .config import Config

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

def is_valid_email(email):
    return isinstance(email, str) and bool(EMAIL_RE.match(email.strip()))

def is_valid_password(pw):
    """6+ characters; bcrypt only uses the first 72 bytes, so reject longer ones."""
    return isinstance(pw, str) and len(pw) >= 6 and len(pw.encode()) <= 72

def hash_password(pw):
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw, hashed):
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False

def create_auth_token(user_id):
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(days=Config.JWT_EXPIRES_DAYS)}
    return jwt.encode(payload, Config.JWT_SECRET, algorithm="HS256")

def decode_auth_token(token):
    try:
        payload = jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])
        return payload.get("sub")
    except Exception:
        return None

def create_reset_token():
    raw = secrets.token_hex(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()

def hash_reset_token(raw):
    return hashlib.sha256(raw.encode()).hexdigest()

def reset_expiry():
    return datetime.now(timezone.utc) + timedelta(minutes=Config.RESET_TOKEN_TTL_MINUTES)
