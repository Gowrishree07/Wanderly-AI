import json, re
from wanderly.extensions import limiter

def reg(c, email="a@example.com", pw="secret1"):
    return c.post("/api/auth/register", json={"email": email, "password": pw})

def auth(r):
    return {"Authorization": "Bearer " + r.get_json()["token"]}

def stream(c, headers, message, cid=None):
    r = c.post("/api/chat/stream", json={"message": message, "conversationId": cid}, headers=headers)
    events = [json.loads(l[5:]) for l in r.get_data(as_text=True).split("\n\n") if l.startswith("data:")]
    return r, events

# ---------- pages ----------
def test_pages_served(client):
    for p in ["/", "/login.html", "/register.html", "/forgot-password.html", "/reset-password.html",
              "/chat.html", "/css/styles.css", "/js/api.js", "/js/auth.js", "/js/chat.js", "/js/theme.js"]:
        assert client.get(p).status_code == 200, p

# ---------- auth ----------
def test_register_login_me(client):
    r = reg(client); assert r.status_code == 201
    assert client.post("/api/auth/login", json={"email": "A@Example.com", "password": "secret1"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong"}).status_code == 401
    assert client.get("/api/auth/me", headers=auth(r)).get_json()["user"]["email"] == "a@example.com"
    assert client.get("/api/auth/me").status_code == 401

def test_register_validation(client):
    assert reg(client, "bad", "secret1").status_code == 400
    assert reg(client, "b@example.com", "123").status_code == 400
    assert reg(client, "b@example.com", "x" * 80).status_code == 400
    assert reg(client).status_code == 201 and reg(client).status_code == 409

def test_password_stored_hashed(client):
    from wanderly.db import get_db
    reg(client)
    h = get_db().users.find_one({"email": "a@example.com"})["password_hash"]
    assert h.startswith("$2") and "secret1" not in h

def test_forgot_and_reset_flow(client, capsys):
    reg(client)
    r = client.post("/api/auth/forgot-password", json={"email": "a@example.com"})
    r2 = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert r.status_code == r2.status_code == 200 and r.get_json() == r2.get_json()  # no account enumeration
    url = re.search(r"Reset URL: (\S+)", capsys.readouterr().out).group(1)
    assert "/reset-password.html?token=" in url
    token = url.split("token=")[1]

    from wanderly.db import get_db
    u = get_db().users.find_one({"email": "a@example.com"})
    assert u["reset_token_hash"] and u["reset_token_hash"] != token   # stored hashed

    assert client.post("/api/auth/reset-password", json={"token": "bogus", "password": "newpass1"}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "newpass1"}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "again12"}).status_code == 400  # single use
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "secret1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "newpass1"}).status_code == 200

def test_reset_token_expiry(client, capsys):
    from datetime import datetime, timedelta, timezone
    from wanderly.db import get_db
    reg(client); client.post("/api/auth/forgot-password", json={"email": "a@example.com"})
    token = re.search(r"token=(\S+)", capsys.readouterr().out).group(1)
    get_db().users.update_one({"email": "a@example.com"}, {"$set": {"reset_token_expires": datetime.now(timezone.utc) - timedelta(minutes=1)}})
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "newpass1"}).status_code == 400

def test_forgot_survives_smtp_failure(client, monkeypatch):
    import wanderly.routes_auth as ra
    def boom(*a, **k): raise RuntimeError("smtp down")
    monkeypatch.setattr(ra, "send_password_reset_email", boom)
    reg(client)
    assert client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).status_code == 200

# ---------- chat ----------
def test_chat_stream_save_resume_delete(client):
    h = auth(reg(client))
    r, ev = stream(client, h, "Best places in Paris?")
    assert r.status_code == 200 and r.mimetype == "text/event-stream"
    assert ev[0]["type"] == "meta" and ev[-1]["type"] == "done"
    assert any(e["type"] == "delta" for e in ev)
    cid = ev[0]["conversationId"]
    r, ev = stream(client, h, "And beaches in Goa?", cid)
    assert ev[0]["conversationId"] == cid
    convo = client.get(f"/api/chat/conversations/{cid}", headers=h).get_json()["conversation"]
    assert [m["role"] for m in convo["messages"]] == ["user", "assistant"] * 2
    assert len(client.get("/api/chat/conversations", headers=h).get_json()["conversations"]) == 1
    assert client.delete(f"/api/chat/conversations/{cid}", headers=h).status_code == 200
    assert client.get(f"/api/chat/conversations/{cid}", headers=h).status_code == 404

def test_chat_isolation_and_validation(client):
    h1 = auth(reg(client, "a@example.com")); h2 = auth(reg(client, "b@example.com"))
    _, ev = stream(client, h1, "Paris")
    cid = ev[0]["conversationId"]
    assert client.get(f"/api/chat/conversations/{cid}", headers=h2).status_code == 404
    assert client.delete(f"/api/chat/conversations/{cid}", headers=h2).status_code == 404
    assert client.post("/api/chat/stream", json={"message": "hi", "conversationId": cid}, headers=h2).status_code == 404
    assert client.get("/api/chat/conversations", headers=h2).get_json()["conversations"] == []
    assert client.post("/api/chat/stream", json={"message": "  "}, headers=h1).status_code == 400
    assert client.post("/api/chat/stream", json={"message": "x" * 4001}, headers=h1).status_code == 400
    assert client.post("/api/chat/stream", json={"message": "hi"}).status_code == 401
    assert client.get("/api/chat/conversations/not-an-id", headers=h1).status_code == 400

def test_failed_ai_leaves_no_empty_chat(client, monkeypatch):
    import wanderly.routes_chat as rc
    def bad(history, msg):
        raise RuntimeError("AI down")
        yield
    monkeypatch.setattr(rc, "stream_chat", bad)
    h = auth(reg(client))
    _, ev = stream(client, h, "Paris")
    assert ev[-1]["type"] == "error"
    assert client.get("/api/chat/conversations", headers=h).get_json()["conversations"] == []

# ---------- profile ----------
def test_profile_and_change_password(client):
    h = auth(reg(client))
    stream(client, h, "Paris")
    p = client.get("/api/profile", headers=h).get_json()["profile"]
    assert p["email"] == "a@example.com" and p["totalConversations"] == 1
    assert client.post("/api/profile/change-password", json={"currentPassword": "no", "newPassword": "newpass1"}, headers=h).status_code == 401
    assert client.post("/api/profile/change-password", json={"currentPassword": "secret1", "newPassword": "123"}, headers=h).status_code == 400
    assert client.post("/api/profile/change-password", json={"currentPassword": "secret1", "newPassword": "newpass1"}, headers=h).status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "newpass1"}).status_code == 200

# ---------- rate limiting ----------
def test_rate_limit_on_login(client):
    limiter.enabled = True; limiter.reset()
    try:
        codes = [client.post("/api/auth/login", json={"email": "a@example.com", "password": "x"}).status_code for _ in range(22)]
        assert 429 in codes
    finally:
        limiter.enabled = False
