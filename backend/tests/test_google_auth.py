import uuid
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.app import app
from app.db import get_db_session
from app.models.sqlalchemy.user import User
from app.config import GOOGLE_CLIENT_ID


@pytest.fixture
def client():
    return TestClient(app)


def test_google_auth_rejects_invalid_token(client):
    """Verify that forged or malformed tokens are rejected with HTTP 401."""
    response = client.post("/auth/google", json={"credential": "forged_or_expired_jwt"})
    assert response.status_code == 401
    assert "Invalid Google credentials" in response.json()["detail"]


def test_google_auth_audience_mismatch(client):
    """Verify that tokens issued for an incorrect audience/client ID are rejected."""
    mock_idinfo = {
        "iss": "https://accounts.google.com",
        "aud": "wrong-client-id.apps.googleusercontent.com",
        "sub": "1234567890",
        "email": "user@example.com",
        "email_verified": True,
        "given_name": "Audience",
        "family_name": "Tester",
    }
    with patch("app.services.user_service.id_token.verify_oauth2_token", return_value=mock_idinfo):
        response = client.post("/auth/google", json={"credential": "dummy_token"})
        assert response.status_code == 401
        assert "audience mismatch" in response.json()["detail"].lower()


def test_google_auth_unverified_email_rejected(client):
    """Verify that unverified Google accounts cannot authenticate."""
    mock_idinfo = {
        "iss": "https://accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
        "sub": "1234567890",
        "email": "unverified@example.com",
        "email_verified": False,
        "given_name": "Unverified",
        "family_name": "Tester",
    }
    with patch("app.services.user_service.id_token.verify_oauth2_token", return_value=mock_idinfo):
        response = client.post("/auth/google", json={"credential": "dummy_token"})
        assert response.status_code == 400
        assert "email must be verified" in response.json()["detail"].lower()


def test_google_auth_new_user_registration_and_jwt_issuance(client):
    """Verify that a valid Google token registers a new user and returns a signed JWT."""
    test_sub = f"google_sub_{uuid.uuid4().hex[:12]}"
    test_email = f"google_{uuid.uuid4().hex[:8]}@example.com"

    mock_idinfo = {
        "iss": "https://accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
        "sub": test_sub,
        "email": test_email,
        "email_verified": True,
        "given_name": "Google",
        "family_name": "NewUser",
    }

    with patch("app.services.user_service.id_token.verify_oauth2_token", return_value=mock_idinfo):
        response = client.post("/auth/google", json={"credential": "valid_mock_token"})
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == test_email
        assert data["user"]["first_name"] == "Google"

    # Verify user exists in database and cleanup
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == test_email).first()
        assert user is not None
        assert user.google_sub == test_sub
        assert user.email_verified is True
        assert user.hashed_password.startswith("!google_oauth_")
        db.delete(user)
        db.commit()
    finally:
        db.close()


def test_google_auth_links_existing_email_account(client):
    """Verify that an existing email-registered user has their Google sub linked seamlessly."""
    test_email = f"link_{uuid.uuid4().hex[:8]}@example.com"
    test_sub = f"google_sub_{uuid.uuid4().hex[:12]}"

    # Pre-register via regular email/password
    reg_res = client.post(
        "/register",
        json={
            "email": test_email,
            "password": "Password123!",
            "first_name": "Original",
            "last_name": "User",
        },
    )
    assert reg_res.status_code == 201

    mock_idinfo = {
        "iss": "accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
        "sub": test_sub,
        "email": test_email,
        "email_verified": True,
        "given_name": "Original",
        "family_name": "User",
    }

    with patch("app.services.user_service.id_token.verify_oauth2_token", return_value=mock_idinfo):
        response = client.post("/auth/google", json={"credential": "valid_mock_token"})
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["user"]["email"] == test_email

    # Verify Google sub was linked to existing user
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == test_email).first()
        assert user is not None
        assert user.google_sub == test_sub
        assert user.email_verified is True
        db.delete(user)
        db.commit()
    finally:
        db.close()


def test_google_auth_duplicate_sub_conflict(client):
    """Verify conflict when attempting to link a different Google account to an already linked user."""
    test_email = f"conflict_{uuid.uuid4().hex[:8]}@example.com"
    original_sub = f"sub_orig_{uuid.uuid4().hex[:8]}"
    differing_sub = f"sub_diff_{uuid.uuid4().hex[:8]}"

    db: Session = get_db_session()
    try:
        user = User(
            email=test_email,
            google_sub=original_sub,
            hashed_password="dummy_password_hash",
            salt="salt123",
            first_name="Conflict",
            last_name="Tester",
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        db.commit()

        mock_idinfo = {
            "iss": "https://accounts.google.com",
            "aud": GOOGLE_CLIENT_ID,
            "sub": differing_sub,
            "email": test_email,
            "email_verified": True,
            "given_name": "Conflict",
            "family_name": "Tester",
        }

        with patch("app.services.user_service.id_token.verify_oauth2_token", return_value=mock_idinfo):
            response = client.post("/auth/google", json={"credential": "mock_token"})
            assert response.status_code == 409
            assert "different google account" in response.json()["detail"].lower()

        db.delete(user)
        db.commit()
    finally:
        db.close()
