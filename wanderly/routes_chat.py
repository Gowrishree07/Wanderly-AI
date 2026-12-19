"""Chat routes: conversations CRUD + SSE streaming AI replies."""
import json
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify, Response, stream_with_context
from bson import ObjectId
from .db import get_db
from .extensions import limiter
from .ai_service import stream_chat
from .routes_auth import auth_required

bp = Blueprint("chat", __name__, url_prefix="/api/chat")

def _oid(v):
    try:
        return ObjectId(v)
    except Exception:
        return None

@bp.get("/conversations")
@auth_required
def list_conversations():
    chats = get_db().chats.find({"user_id": request.user["_id"]}).sort("updated_at", -1)
    out = []
    for c in chats:
        updated = c.get("updated_at")
        out.append({
            "id": str(c["_id"]),
            "title": c.get("title", "New chat"),
            "updatedAt": updated.isoformat() if updated else None,
        })
    return jsonify(conversations=out)

@bp.get("/conversations/<cid>")
@auth_required
def get_conversation(cid):
    oid = _oid(cid)
    if not oid:
        return jsonify(error="Invalid conversation id"), 400
    c = get_db().chats.find_one({"_id": oid, "user_id": request.user["_id"]})
    if not c:
        return jsonify(error="Conversation not found"), 404
    messages = [{
        "role": m["role"],
        "content": m["content"],
        "createdAt": m["created_at"].isoformat() if m.get("created_at") else None,
    } for m in c.get("messages", [])]
    return jsonify(conversation={
        "id": str(c["_id"]),
        "title": c.get("title", "New chat"),
        "messages": messages,
    })

@bp.delete("/conversations/<cid>")
@auth_required
def delete_conversation(cid):
    oid = _oid(cid)
    if not oid:
        return jsonify(error="Invalid conversation id"), 400
    r = get_db().chats.delete_one({"_id": oid, "user_id": request.user["_id"]})
    if r.deleted_count == 0:
        return jsonify(error="Conversation not found"), 404
    return jsonify(ok=True)

@bp.post("/stream")
@auth_required
@limiter.limit("60 per minute")
def stream():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    conversation_id = data.get("conversationId")
    if not message:
        return jsonify(error="Message is required"), 400
    if len(message) > 4000:
        return jsonify(error="Message is too long (max 4000 characters)"), 400

    db = get_db()
    now = datetime.now(timezone.utc)

    if conversation_id:
        oid = _oid(conversation_id)
        chat = db.chats.find_one({"_id": oid, "user_id": request.user["_id"]}) if oid else None
        if not chat:
            return jsonify(error="Conversation not found"), 404
        chat_id, title, history_docs, is_new = chat["_id"], chat.get("title", "New chat"), chat.get("messages", []), False
    else:
        # Don't write an empty chat up front: it's only saved once the AI has answered,
        # so a failed request never leaves a blank conversation in the sidebar.
        chat_id, title, history_docs, is_new = ObjectId(), message[:50], [], True

    user_id = request.user["_id"]
    history = [{"role": m["role"], "content": m["content"]} for m in history_docs]

    def generate():
        assistant_text = ""
        yield f"data: {json.dumps({'type': 'meta', 'conversationId': str(chat_id), 'title': title})}\n\n"
        try:
            for delta in stream_chat(history, message):
                assistant_text += delta
                yield f"data: {json.dumps({'type': 'delta', 'content': delta})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
            return

        if not assistant_text.strip():
            yield f"data: {json.dumps({'type': 'error', 'error': 'The AI returned an empty answer. Please try again.'})}\n\n"
            return

        done_at = datetime.now(timezone.utc)
        new_msgs = [
            {"role": "user", "content": message, "created_at": now},
            {"role": "assistant", "content": assistant_text, "created_at": done_at},
        ]
        try:
            if is_new:
                db.chats.insert_one({
                    "_id": chat_id, "user_id": user_id, "title": title,
                    "messages": new_msgs, "created_at": now, "updated_at": done_at,
                })
            else:
                db.chats.update_one({"_id": chat_id, "user_id": user_id}, {
                    "$push": {"messages": {"$each": new_msgs}},
                    "$set": {"updated_at": done_at},
                })
        except Exception:
            yield f"data: {json.dumps({'type': 'error', 'error': 'Failed to save response'})}\n\n"
            return
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
