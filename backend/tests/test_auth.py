import hashlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select

from app.db.base import SessionLocal
from app.db.models import PasswordResetToken


def test_signup_login_and_protected_profile(client):
    email = f"exhibition-{uuid4().hex}@example.com"
    signup = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Exhibition User",
            "email": email,
            "password": "weather123",
            "confirm_password": "weather123",
        },
    )
    assert signup.status_code == 201
    token = signup.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "weather123"},
    )
    assert login.status_code == 200

    duplicate = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Duplicate",
            "email": email,
            "password": "weather123",
            "confirm_password": "weather123",
        },
    )
    assert duplicate.status_code == 409


def test_protected_route_rejects_missing_or_invalid_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_password_reset_tokens_expire_are_single_use_and_update_password(client, monkeypatch):
    from app.api.v1 import auth

    email = f"reset-{uuid4().hex}@example.com"
    signup = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Reset User",
            "email": email,
            "password": "weather123",
            "confirm_password": "weather123",
        },
    )
    assert signup.status_code == 201
    delivered_tokens = []
    monkeypatch.setattr(auth.email_service, "is_configured", lambda: True)
    monkeypatch.setattr(
        auth.email_service,
        "send_password_reset_email",
        lambda recipient, token: delivered_tokens.append((recipient, token)),
    )

    requested = client.post("/api/v1/auth/password-reset/request", json={"email": email})
    assert requested.status_code == 202
    assert requested.json() == {
        "message": "If an account exists for that email, password reset instructions will be sent."
    }
    token = delivered_tokens[-1][1]
    with SessionLocal() as db:
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        stored = db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        assert stored is not None
        assert stored.token_hash == token_hash
        assert stored.token_hash != token

    unknown = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": f"missing-{uuid4().hex}@example.com"},
    )
    assert unknown.status_code == requested.status_code
    assert unknown.json() == requested.json()

    reset_payload = {
        "token": token,
        "password": "newweather123",
        "confirm_password": "newweather123",
    }
    invalid = client.post(
        "/api/v1/auth/password-reset/complete",
        json={**reset_payload, "token": "not-a-valid-token"},
    )
    assert invalid.status_code == 400

    with SessionLocal() as db:
        stored = db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        assert stored is not None
        stored.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    expired = client.post("/api/v1/auth/password-reset/complete", json=reset_payload)
    assert expired.status_code == 400

    requested_again = client.post("/api/v1/auth/password-reset/request", json={"email": email})
    assert requested_again.status_code == 202
    fresh_token = delivered_tokens[-1][1]
    complete = client.post(
        "/api/v1/auth/password-reset/complete",
        json={
            "token": fresh_token,
            "password": "newweather123",
            "confirm_password": "newweather123",
        },
    )
    assert complete.status_code == 200
    assert client.post(
        "/api/v1/auth/password-reset/complete",
        json={
            "token": fresh_token,
            "password": "anotherweather123",
            "confirm_password": "anotherweather123",
        },
    ).status_code == 400

    assert client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "weather123"},
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "newweather123"},
    ).status_code == 200


def test_password_reset_request_is_rate_limited_per_client(client, monkeypatch):
    from app.api.v1 import auth

    monkeypatch.setattr(auth, "_reset_rate_limits", {})
    monkeypatch.setattr(auth.email_service, "is_configured", lambda: True)
    for _ in range(auth._RESET_LIMIT_MAX_REQUESTS):
        response = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": f"missing-{uuid4().hex}@example.com"},
        )
        assert response.status_code == 202

    limited = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": f"missing-{uuid4().hex}@example.com"},
    )
    assert limited.status_code == 429


def test_reset_request_without_smtp_has_same_configuration_error_for_any_email(client, monkeypatch):
    from app.api.v1 import auth

    email = f"no-mail-{uuid4().hex}@example.com"
    signup = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "No Mail User",
            "email": email,
            "password": "weather123",
            "confirm_password": "weather123",
        },
    )
    assert signup.status_code == 201
    monkeypatch.setattr(auth, "_reset_rate_limits", {})
    monkeypatch.setattr(auth.email_service, "is_configured", lambda: False)

    registered = client.post("/api/v1/auth/password-reset/request", json={"email": email})
    unregistered = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": f"missing-{uuid4().hex}@example.com"},
    )
    assert registered.status_code == unregistered.status_code == 503
    assert registered.json() == unregistered.json()
