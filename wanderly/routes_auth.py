"""Auth routes: register, login, me, forgot/reset password."""
from datetime import datetime, timezone
from functools import wraps
from flask import Blueprint, request, jsonify
from bson import ObjectId
from .db import get_db
from .config import Config
from .extensions import limiter
from .auth_utils import (
    is_valid_email, is_valid_password, hash_password, verify_password,
    create_auth_token, decode_auth_token, create_reset_token, hash_reset_token, reset_expiry,
)
from .email_service import send_password_reset_email

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header[7:] if header.startswith("Bearer ") else None
        user_id = decode_auth_token(token) if token else None
        if not user_id:
            return jsonify(error="Missing or invalid authorization token"), 401
        try:
            user = get_db().users.find_one({"_id": ObjectId(user_id)})
        except Exception:
            user = None
        if not user:
            return jsonify(error="User not found"), 401
        request.user = user
        return fn(*args, **kwargs)
    return wrapper

@bp.post("/register")
@limiter.limit("30 per 15 minutes")
def register():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not is_valid_email(email):
        return jsonify(error="Please enter a valid email address"), 400
    if not is_valid_password(password):
        return jsonify(error="Password must be 6–72 characters"), 400
    db = get_db()
    if db.users.find_one({"email": email}):
        return jsonify(error="An account with this email already exists"), 409
    result = db.users.insert_one({
        "email": email,
        "password_hash": hash_password(password),
        "reset_token_hash": None,
        "reset_token_expires": None,
        "created_at": datetime.now(timezone.utc),
    })
    token = create_auth_token(result.inserted_id)
    return jsonify(token=token, user={"id": str(result.inserted_id), "email": email}), 201

@bp.post("/login")
@limiter.limit("20 per 15 minutes")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not is_valid_email(email) or not isinstance(password, str):
        return jsonify(error="Email and password are required"), 400
    user = get_db().users.find_one({"email": email})
    if not user or not verify_password(password, user.get("password_hash", "")):
        return jsonify(error="Invalid email or password"), 401
    token = create_auth_token(user["_id"])
    return jsonify(token=token, user={"id": str(user["_id"]), "email": user["email"]})

@bp.get("/me")
@auth_required
def me():
    u = request.user
    created = u.get("created_at")
    return jsonify(user={
        "id": str(u["_id"]),
        "email": u["email"],
        "createdAt": created.isoformat() if created else None,
    })

@bp.post("/forgot-password")
@limiter.limit("10 per 15 minutes")
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not is_valid_email(email):
        return jsonify(error="Please enter a valid email address"), 400
    user = get_db().users.find_one({"email": email})
    if user:
        raw, hashed = create_reset_token()
        get_db().users.update_one({"_id": user["_id"]}, {"$set": {
            "reset_token_hash": hashed,
            "reset_token_expires": reset_expiry(),
        }})
        reset_url = f"{Config.CLIENT_URL}/reset-password.html?token={raw}"
        try:
            send_password_reset_email(user["email"], reset_url)
        except Exception as e:  # keep the response identical whether or not sending worked
            print(f"[forgot-password] email send failed: {e}")
    return jsonify(message="If that email is registered, a reset link has been sent.")

@bp.post("/reset-password")
@limiter.limit("30 per 15 minutes")
def reset_password():
    data = request.get_json(silent=True) or {}
    token = data.get("token") or ""
    password = data.get("password") or ""
    if not token:
        return jsonify(error="Missing reset token"), 400
    if not is_valid_password(password):
        return jsonify(error="Password must be 6–72 characters"), 400
    hashed = hash_reset_token(token)
    user = get_db().users.find_one({
        "reset_token_hash": hashed,
        "reset_token_expires": {"$gt": datetime.now(timezone.utc)},
    })
    if not user:
        return jsonify(error="Reset link is invalid or has expired"), 400
    get_db().users.update_one({"_id": user["_id"]}, {"$set": {
        "password_hash": hash_password(password),
        "reset_token_hash": None,
        "reset_token_expires": None,
    }})
    return jsonify(message="Password updated. You can now log in.")
