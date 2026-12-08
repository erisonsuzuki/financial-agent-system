from datetime import datetime, timedelta, timezone
from fastapi import status
from app import models
from app import crud
from app.security import get_password_hash
from app.services.magic_link_service import hash_magic_token


def test_login_flow_for_user_with_password(client, db_session):
    payload = {"email": "user@example.com", "password": "secret123"}
    crud.create_user(
        db_session,
        email=payload["email"],
        password_hash=get_password_hash(payload["password"]),
    )
    login_response = client.post("/auth/login", json=payload)
    assert login_response.status_code == status.HTTP_200_OK
    assert "access_token" in login_response.json()


def test_magic_link_request_returns_202(client, monkeypatch):
    sent = []
    monkeypatch.setattr("app.routers.auth.send_html_email", lambda **data: sent.append(data))
    response = client.post("/auth/register/magic-link", json={"email": "new@example.com"})
    assert response.status_code == status.HTTP_202_ACCEPTED
    assert "message" in response.json()
    assert [message["to_email"] for message in sent] == ["new@example.com"]


def test_login_with_invalid_credentials(client, db_session):
    payload = {"email": "missing@example.com", "password": "secret123"}
    crud.create_user(
        db_session,
        email=payload["email"],
        password_hash=get_password_hash(payload["password"]),
    )
    invalid = client.post("/auth/login", json={"email": payload["email"], "password": "wrong"})
    assert invalid.status_code == status.HTTP_401_UNAUTHORIZED
    assert invalid.json()["detail"] == "Invalid credentials"


def test_magic_link_requires_password_setup_for_new_user(client, db_session, monkeypatch):
    monkeypatch.setattr("app.routers.auth.send_html_email", lambda **_: None)
    email = "magic-new@example.com"
    request_response = client.post("/auth/register/magic-link", json={"email": email})
    assert request_response.status_code == status.HTTP_202_ACCEPTED

    token_record = db_session.query(models.MagicLinkToken).filter(models.MagicLinkToken.email == email).first()
    assert token_record is not None

    raw_token = "token-not-known"
    invalid_consume = client.post("/auth/register/magic-link/consume", json={"token": raw_token})
    assert invalid_consume.status_code == status.HTTP_400_BAD_REQUEST


def test_magic_link_create_password_flow(client, db_session):
    raw_token = "test-magic-token"
    email = "magic-flow@example.com"
    db_session.add(
        models.MagicLinkToken(
            email=email,
            token_hash=hash_magic_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
            purpose="register",
        )
    )
    db_session.commit()

    consume_response = client.post("/auth/register/magic-link/consume", json={"token": raw_token})
    assert consume_response.status_code == status.HTTP_200_OK
    payload = consume_response.json()
    assert payload["requires_password_setup"] is True
    assert "setup_token" in payload

    set_password_response = client.post(
        "/auth/register/magic-link/set-password",
        json={"setup_token": payload["setup_token"], "password": "secret123"},
    )
    assert set_password_response.status_code == status.HTTP_200_OK
    assert "access_token" in set_password_response.json()


def test_password_setup_issues_an_access_token_only_on_completion(client, db_session):
    raw_token = "test-scoped-magic-link"
    email = "scope-flow@example.com"
    db_session.add(
        models.MagicLinkToken(
            email=email,
            token_hash=hash_magic_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
            purpose="register",
        )
    )
    db_session.commit()
    setup_payload = client.post(
        "/auth/register/magic-link/consume", json={"token": raw_token}
    ).json()
    setup_token = setup_payload["setup_token"]
    payload = {"setup_token": setup_token, "password": "test-long-password"}

    assert setup_payload["access_token"] is None
    assert client.get(
        "/agent-actions/", headers={"Authorization": f"Bearer {setup_token}"}
    ).status_code == status.HTTP_401_UNAUTHORIZED

    completed = client.post("/auth/register/magic-link/set-password", json=payload)
    assert completed.status_code == status.HTTP_200_OK
    access_token = completed.json()["access_token"]
    assert client.get(
        "/agent-actions/", headers={"Authorization": f"Bearer {access_token}"}
    ).status_code == status.HTTP_200_OK
    assert client.post(
        "/auth/register/magic-link/set-password", json=payload
    ).status_code == status.HTTP_401_UNAUTHORIZED


def test_password_setup_rolls_back_token_claim_when_password_update_loses_race(db_session):
    email = "setup-rollback@example.com"
    pending_user = crud.create_user_without_password(db_session, email)
    user_id = pending_user.id
    db_session.expunge(pending_user)

    token = crud.create_magic_link_token(
        db_session,
        email=email,
        token_hash=hash_magic_token("test-setup-rollback"),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    crud.consume_magic_link_token(db_session, token)
    token_id = token.id

    # Keep the detached snapshot pending while another setup saves its password.
    winning_hash = get_password_hash("winning-password")
    current_user = crud.get_user(db_session, user_id)
    crud.set_user_password(db_session, current_user, winning_hash)

    assert not crud.complete_password_setup(
        db_session, pending_user, token_id, get_password_hash("stale-password")
    )
    db_session.refresh(token)
    assert token.setup_used is False
    assert crud.get_user(db_session, user_id).password_hash == winning_hash
