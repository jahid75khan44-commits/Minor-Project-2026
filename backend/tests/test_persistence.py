from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.db.base import Base, SessionLocal, init_db
from app.db.models import Message
from app.db.repository import repo


def create_user(client, name="User"):
    email = f"{name.lower()}-{uuid4().hex}@example.com"
    response = client.post("/api/v1/auth/signup", json={
        "name": name,
        "email": email,
        "password": "weather123",
        "confirm_password": "weather123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_saved_locations_are_user_isolated(client):
    user_a = create_user(client, "UserA")
    user_b = create_user(client, "UserB")
    payload = {
        "label": "Home",
        "name": "Indore",
        "pincode": "452001",
        "district": "Indore",
        "state": "Madhya Pradesh",
        "latitude": 22.7196,
        "longitude": 75.8577,
    }
    created = client.post("/api/v1/locations", json=payload, headers=user_a)
    assert created.status_code == 200
    location_id = created.json()["id"]

    assert client.get("/api/v1/locations", headers=user_b).json() == []
    assert client.delete(f"/api/v1/locations/{location_id}", headers=user_b).status_code == 404
    assert client.delete(f"/api/v1/locations/{location_id}", headers=user_a).status_code == 200


def test_conversation_and_preferences_are_user_isolated(client):
    user_a = create_user(client, "ConversationA")
    user_b = create_user(client, "ConversationB")
    created = client.post(
        "/api/v1/conversations",
        json={"session_id": f"session-{uuid4().hex}", "language": "en"},
        headers=user_a,
    )
    assert created.status_code == 200
    session_id = created.json()["session_id"]

    assert client.get("/api/v1/conversations", headers=user_b).json() == []
    assert client.delete(f"/api/v1/conversations/{session_id}", headers=user_b).status_code == 404

    preference = client.put(
        "/api/v1/preferences",
        json={"language": "hi", "occupation": "farmer", "theme": "dark"},
        headers=user_a,
    )
    assert preference.status_code == 200
    assert preference.json()["language"] == "hi"
    assert client.get("/api/v1/preferences", headers=user_b).json()["language"] == "en"


def test_delete_conversation_is_owner_scoped_and_removes_messages(client):
    user_a = create_user(client, "DeleteA")
    user_b = create_user(client, "DeleteB")
    created = client.post(
        "/api/v1/conversations",
        json={"session_id": f"delete-{uuid4().hex}", "language": "en"},
        headers=user_a,
    )
    session_id = created.json()["session_id"]
    owner_id = client.get("/api/v1/auth/me", headers=user_a).json()["id"]
    repo.append_message(session_id, owner_id, "user", "weather")

    assert client.delete(f"/api/v1/conversations/{session_id}", headers=user_b).status_code == 404
    assert client.get(
        f"/api/v1/conversations/{session_id}/messages", headers=user_a
    ).json()[0]["content"] == "weather"

    deleted = client.delete(f"/api/v1/conversations/{session_id}", headers=user_a)
    assert deleted.status_code == 200
    assert deleted.json() == {"status": "deleted", "session_id": session_id}
    assert client.get(
        f"/api/v1/conversations/{session_id}/messages", headers=user_a
    ).status_code == 404
    with SessionLocal() as db:
        message_count = db.scalar(
            select(func.count(Message.id)).where(Message.conversation_id == session_id)
        )
    assert message_count == 0


def test_clear_all_conversations_deletes_only_authenticated_users_history(client):
    assert client.delete("/api/v1/conversations").status_code == 401
    user_a = create_user(client, "ClearA")
    user_b = create_user(client, "ClearB")
    owner_a_id = client.get("/api/v1/auth/me", headers=user_a).json()["id"]
    owner_b_id = client.get("/api/v1/auth/me", headers=user_b).json()["id"]
    sessions_a = [
        f"clear-{uuid4().hex}",
        f"clear-{uuid4().hex}",
    ]
    session_b = f"clear-{uuid4().hex}"
    for session_id, headers in [
        (sessions_a[0], user_a),
        (sessions_a[1], user_a),
        (session_b, user_b),
    ]:
        created = client.post(
            "/api/v1/conversations",
            json={"session_id": session_id, "language": "en"},
            headers=headers,
        )
        assert created.status_code == 200
    repo.append_message(sessions_a[0], owner_a_id, "user", "A history")
    repo.append_message(session_b, owner_b_id, "user", "B history")

    cleared = client.delete("/api/v1/conversations", headers=user_a)
    assert cleared.status_code == 200
    assert cleared.json() == {"status": "deleted", "deleted_count": 2}
    assert client.get("/api/v1/conversations", headers=user_a).json() == []
    user_b_conversations = client.get("/api/v1/conversations", headers=user_b).json()
    assert [item["session_id"] for item in user_b_conversations] == [session_b]
    assert client.get(
        f"/api/v1/conversations/{session_b}/messages", headers=user_b
    ).json()[0]["content"] == "B history"
    with SessionLocal() as db:
        owner_a_message_count = db.scalar(
            select(func.count(Message.id)).where(Message.user_id == owner_a_id)
        )
        owner_b_message_count = db.scalar(
            select(func.count(Message.id)).where(Message.user_id == owner_b_id)
        )
    assert owner_a_message_count == 0
    assert owner_b_message_count == 1


def test_database_initialization_surfaces_failures(monkeypatch):
    def fail_create_all(bind):
        raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr(Base.metadata, "create_all", fail_create_all)
    with pytest.raises(SQLAlchemyError):
        init_db()
