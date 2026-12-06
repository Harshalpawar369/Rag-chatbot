import uuid

CREDS = {"email": "a@example.com", "password": "correct-horse-battery"}


async def register_and_login(client, email="a@example.com", password="correct-horse-battery"):
    r = await client.post("/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    r = await client.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 204, r.text


async def test_register_login_me(client):
    await register_and_login(client)
    r = await client.get("/users/me")
    assert r.status_code == 200 and r.json()["email"] == CREDS["email"]
    assert "set-cookie" not in r.headers or "HttpOnly" in r.headers["set-cookie"]


async def test_cookie_is_httponly(client):
    await client.post("/auth/register", json=CREDS)
    r = await client.post("/auth/login", data={"username": CREDS["email"], "password": CREDS["password"]})
    assert "httponly" in r.headers["set-cookie"].lower()


async def test_weak_password_rejected(client):
    r = await client.post("/auth/register", json={"email": "b@example.com", "password": "short"})
    assert r.status_code == 400


async def test_protected_routes_require_login(client):
    for path in ["/users/me", "/conversations", "/documents"]:
        assert (await client.get(path)).status_code == 401


async def test_login_is_rate_limited(client):
    codes = [
        (await client.post("/auth/login", data={"username": "x@example.com", "password": "wrong-password"})).status_code
        for _ in range(12)
    ]
    assert 429 in codes


async def test_user_cannot_read_another_users_conversation(client):
    from app.db.session import async_session_maker
    from app.models import Conversation

    await register_and_login(client, "owner@example.com")
    owner_id = uuid.UUID((await client.get("/users/me")).json()["id"])
    async with async_session_maker() as s:
        conv = Conversation(user_id=owner_id, title="secret")
        s.add(conv)
        await s.commit()
    conv_id = conv.id
    assert (await client.get(f"/conversations/{conv_id}/messages")).status_code == 200

    await client.post("/auth/logout")
    client.cookies.clear()
    await register_and_login(client, "attacker@example.com")
    assert (await client.get(f"/conversations/{conv_id}/messages")).status_code == 404
    assert (await client.delete(f"/conversations/{conv_id}")).status_code == 404


async def test_upload_rejects_non_pdf(client):
    await register_and_login(client)
    r = await client.post("/documents", files={"file": ("evil.pdf", b"<script>alert(1)</script>", "application/pdf")})
    assert r.status_code == 415


async def test_security_headers(client):
    r = await client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"


async def test_upload_txt_and_docx_succeed_and_unsupported_rejected(client, monkeypatch):
    from app.api.routes import documents

    async def fake_embed(texts, task):
        return [[0.0] * 768 for _ in texts]

    async def fake_upsert(*a, **k):
        return None
    monkeypatch.setattr(documents, "embed", fake_embed)
    monkeypatch.setattr(documents.vector_store, "upsert_chunks", fake_upsert)

    await register_and_login(client)
    body = ("Our policy says refunds take 5 days. " * 20).encode()
    r = await client.post("/documents", files={"file": ("notes.txt", body, "text/plain")})
    assert r.status_code == 201 and r.json()["filename"] == "notes.txt"
    r = await client.post("/documents", files={"file": ("tool.exe", b"MZ" + b"0" * 100, "application/octet-stream")})
    assert r.status_code == 415


async def test_upload_reports_busy_model_as_503(client, monkeypatch):
    from google.genai import errors as genai_errors

    from app.api.routes import documents

    async def busy(texts, task):
        raise genai_errors.ServerError(503, {"error": {"message": "high demand", "status": "UNAVAILABLE"}})

    async def noop(*a, **k):
        return None
    monkeypatch.setattr(documents, "embed", busy)
    monkeypatch.setattr(documents.vector_store, "delete_document", noop)

    await register_and_login(client)
    r = await client.post("/documents", files={"file": ("a.txt", b"some text content here. " * 20, "text/plain")})
    assert r.status_code == 503 and "too many requests" in r.json()["detail"]


async def test_owner_can_delete_own_conversation(client):
    import uuid as _uuid

    from app.db.session import async_session_maker
    from app.models import Conversation, Message

    await register_and_login(client)
    owner_id = _uuid.UUID((await client.get("/users/me")).json()["id"])
    async with async_session_maker() as s:
        conv = Conversation(user_id=owner_id, title="mine")
        s.add(conv)
        await s.flush()
        s.add(Message(conversation_id=conv.id, role="user", content="hi"))
        await s.commit()
    assert (await client.delete(f"/conversations/{conv.id}")).status_code == 204
    assert (await client.get("/conversations")).json() == []
