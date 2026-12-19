"""Profile routes: view profile and change password."""
from flask import Blueprint, request, jsonify
from .db import get_db
from .auth_utils import hash_password, verify_password, is_valid_password
from .extensions import limiter
from .routes_auth import auth_required

bp = Blueprint("profile", __name__, url_prefix="/api/profile")

@bp.get("")
@auth_required
def get_profile():
    u = request.user
    created = u.get("created_at")
    chats_count = get_db().chats.count_documents({"user_id": u["_id"]})
    return jsonify(profile={
        "id": str(u["_id"]),
        "email": u["email"],
        "createdAt": created.isoformat() if created else None,
        "totalConversations": chats_count,
    })

@bp.post("/change-password")
@auth_required
@limiter.limit("10 per 15 minutes")
def change_password():
    data = request.get_json(silent=True) or {}
    current = data.get("currentPassword") or ""
    new_pw = data.get("newPassword") or ""
    u = request.user
    if not verify_password(current, u.get("password_hash", "")):
        return jsonify(error="Current password is incorrect"), 401
    if not is_valid_password(new_pw):
        return jsonify(error="New password must be 6–72 characters"), 400
    get_db().users.update_one({"_id": u["_id"]}, {"$set": {
        "password_hash": hash_password(new_pw),
    }})
    return jsonify(message="Password changed successfully.")
