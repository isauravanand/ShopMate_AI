import uuid
from datetime import timedelta
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.app import app
from app.db import get_db, get_db_session
from app.models.sqlalchemy.user import User
from app.services.user_service import UserServices
from app.schemas.user_schemas import UserCreate
from app.config import (
    validate_jwt_secret,
    INSECURE_JWT_PLACEHOLDERS,
    DEV_DEFAULT_JWT_SECRET
)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def test_user(client):
    """Fixture that registers a unique test user and cleans it up after the test."""
    unique_suffix = uuid.uuid4().hex[:8]
    email = f"auth_test_{unique_suffix}@example.com"
    password = f"SecureP@ss_{unique_suffix}"

    register_payload = {
        "email": email,
        "password": password,
        "first_name": "Auth",
        "last_name": "Tester"
    }

    response = client.post("/register", json=register_payload)
    assert response.status_code == 201
    user_data = response.json()

    yield {
        "email": email,
        "password": password,
        "uuid": user_data.get("uuid") or user_data.get("id"),
        "response": user_data
    }

    # Teardown: delete created test user
    db: Session = get_db_session()
    try:
        user_to_delete = db.query(User).filter(User.email == email).first()
        if user_to_delete:
            db.delete(user_to_delete)
            db.commit()
    finally:
        db.close()


def test_user_registration_success(client):
    """Verify that a user can be successfully registered."""
    unique_suffix = uuid.uuid4().hex[:8]
    email = f"reg_success_{unique_suffix}@example.com"
    password = "MySecurePassword!123"

    response = client.post(
        "/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Alice",
            "last_name": "Smith"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == email
    assert data["first_name"] == "Alice"
    assert data["last_name"] == "Smith"
    assert "password" not in data
    assert "hashed_password" not in data
    assert "salt" not in data
    assert "uuid" in data or "id" in data

    # Cleanup
    db = get_db_session()
    try:
        u = db.query(User).filter(User.email == email).first()
        if u:
            # Verify password was securely hashed and not stored in plaintext
            assert u.hashed_password != password
            assert u.salt is not None
            assert len(u.salt) > 0
            db.delete(u)
            db.commit()
    finally:
        db.close()


def test_duplicate_email_registration_fails(client, test_user):
    """Verify that registering with an already existing email returns HTTP 409 Conflict."""
    response = client.post(
        "/register",
        json={
            "email": test_user["email"],
            "password": "AnotherPassword456!",
            "first_name": "Duplicate",
            "last_name": "Attempt"
        }
    )
    assert response.status_code == 409
    assert "already registered" in response.json()["detail"].lower()


def test_login_success_with_form_data(client, test_user):
    """Verify OAuth2 password form login returning valid JWT."""
    response = client.post(
        "/token",
        data={
            "username": test_user["email"],
            "password": test_user["password"]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 20


def test_login_success_with_json(client, test_user):
    """Verify JSON body login returning valid JWT."""
    response = client.post(
        "/login",
        json={
            "email": test_user["email"],
            "password": test_user["password"]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_invalid_password_returns_401(client, test_user):
    """Verify that incorrect password returns HTTP 401."""
    response = client.post(
        "/token",
        data={
            "username": test_user["email"],
            "password": "WrongPassword999!"
        }
    )
    assert response.status_code == 401
    assert "incorrect" in response.json()["detail"].lower()


def test_login_nonexistent_email_returns_401(client):
    """Verify that non-existent email returns HTTP 401."""
    response = client.post(
        "/token",
        data={
            "username": "non_existent_user_99999@example.com",
            "password": "AnyPassword123"
        }
    )
    assert response.status_code == 401
    assert "incorrect" in response.json()["detail"].lower()


def test_login_inactive_user_rejected_via_token_endpoint(client, test_user):
    """Verify that inactive accounts cannot obtain a JWT via /token (returns 401 without leaking status)."""
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == test_user["email"]).first()
        user.is_active = False
        db.commit()

        response = client.post(
            "/token",
            data={
                "username": test_user["email"],
                "password": test_user["password"]
            }
        )
        assert response.status_code == 401
        assert "access_token" not in response.json()
        assert "incorrect" in response.json()["detail"].lower()
    finally:
        user = db.query(User).filter(User.email == test_user["email"]).first()
        if user:
            user.is_active = True
            db.commit()
        db.close()


def test_login_inactive_user_rejected_via_login_json(client, test_user):
    """Verify that inactive accounts cannot obtain a JWT via /login (returns 401 without leaking status)."""
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == test_user["email"]).first()
        user.is_active = False
        db.commit()

        response = client.post(
            "/login",
            json={
                "email": test_user["email"],
                "password": test_user["password"]
            }
        )
        assert response.status_code == 401
        assert "access_token" not in response.json()
        assert "incorrect" in response.json()["detail"].lower()
    finally:
        user = db.query(User).filter(User.email == test_user["email"]).first()
        if user:
            user.is_active = True
            db.commit()
        db.close()


def test_get_current_user_me_endpoint_success(client, test_user):
    """Verify that GET /me returns authenticated user details when supplied valid Bearer token."""
    login_resp = client.post(
        "/token",
        data={
            "username": test_user["email"],
            "password": test_user["password"]
        }
    )
    token = login_resp.json()["access_token"]

    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_user["email"]
    assert data["is_active"] is True
    assert "password" not in data


def test_get_current_user_missing_token_returns_401(client):
    """Verify that accessing protected route without Authorization header returns HTTP 401."""
    response = client.get("/me")
    assert response.status_code == 401


def test_get_current_user_invalid_token_returns_401(client):
    """Verify that an invalid or malformed JWT returns HTTP 401."""
    response = client.get("/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert response.status_code == 401
    assert "could not validate credentials" in response.json()["detail"].lower()


def test_get_current_user_expired_token_returns_401(client, test_user):
    """Verify that an expired JWT token returns HTTP 401."""
    expired_token = UserServices.create_access_token(
        subject=test_user["uuid"],
        expires_delta=timedelta(minutes=-15)
    )

    response = client.get("/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert response.status_code == 401
    assert "could not validate credentials" in response.json()["detail"].lower()


def test_get_current_user_inactive_user_rejected(client, test_user):
    """Verify that an inactive user account is rejected when accessing protected routes."""
    db: Session = get_db_session()
    try:
        user = db.query(User).filter(User.email == test_user["email"]).first()
        user.is_active = False
        db.commit()

        login_token = UserServices.create_access_token(subject=user.uuid)
        response = client.get("/me", headers={"Authorization": f"Bearer {login_token}"})
        assert response.status_code == 400
        assert "inactive" in response.json()["detail"].lower()
    finally:
        # Restore active state for fixture teardown
        user = db.query(User).filter(User.email == test_user["email"]).first()
        if user:
            user.is_active = True
            db.commit()
        db.close()


def test_user_services_direct_lookup_and_auth():
    """Verify UserServices query and verification helper methods directly with a DB session."""
    db: Session = get_db_session()
    try:
        unique_suffix = uuid.uuid4().hex[:8]
        created = UserServices.register_user(
            db,
            UserCreate(
                email=f"direct_{unique_suffix}@example.com",
                password="DirectPassword!123",
                first_name="Direct",
                last_name="Test"
            )
        )
        assert created.uuid is not None

        # Look up by email
        found_by_email = UserServices.get_user_by_email(db, created.email)
        assert found_by_email is not None
        assert found_by_email.uuid == created.uuid

        # Look up by UUID
        found_by_uuid = UserServices.get_user_by_uuid(db, created.uuid)
        assert found_by_uuid is not None
        assert found_by_uuid.email == created.email

        # Authenticate success
        auth_success = UserServices.authenticate_user(db, created.email, "DirectPassword!123")
        assert auth_success is not None
        assert auth_success.uuid == created.uuid

        # Authenticate failure (wrong password)
        auth_fail = UserServices.authenticate_user(db, created.email, "WrongPassword")
        assert auth_fail is None

        # Cleanup
        db.delete(created)
        db.commit()
    finally:
        db.close()


def test_get_current_user_nonexistent_subject_returns_401(client):
    """Verify that a valid token pointing to a non-existent UUID returns HTTP 401."""
    random_uuid = uuid.uuid4()
    valid_token_ghost_user = UserServices.create_access_token(subject=random_uuid)

    response = client.get("/me", headers={"Authorization": f"Bearer {valid_token_ghost_user}"})
    assert response.status_code == 401


def test_protected_route_with_valid_token(client, test_user):
    """Verify that GET /protected accepts valid token and returns user info."""
    login_resp = client.post(
        "/token",
        data={
            "username": test_user["email"],
            "password": test_user["password"]
        }
    )
    token = login_resp.json()["access_token"]

    response = client.get("/protected", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "This is a protected route"
    assert data["email"] == test_user["email"]


def test_api_prefix_routes_work_identically(client, test_user):
    """Verify that routes mounted under /api/ also work."""
    response = client.post(
        "/api/token",
        data={
            "username": test_user["email"],
            "password": test_user["password"]
        }
    )
    assert response.status_code == 200
    token = response.json()["access_token"]

    me_resp = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == test_user["email"]


# ============================================================================
# Security Review Verification Tests: Configuration & Uniqueness Handling
# ============================================================================

def test_jwt_config_production_fails_when_secret_missing():
    """Verify production startup/config fails when JWT_SECRET_KEY is missing or empty."""
    with pytest.raises(ValueError, match="required and cannot be empty"):
        validate_jwt_secret("", environment="production")

    with pytest.raises(ValueError, match="required and cannot be empty"):
        validate_jwt_secret(None, environment="production")

    with pytest.raises(ValueError, match="required and cannot be empty"):
        validate_jwt_secret("   ", environment="staging")


def test_jwt_config_production_fails_for_insecure_placeholder():
    """Verify production/staging config rejects known insecure placeholder secrets."""
    for placeholder in INSECURE_JWT_PLACEHOLDERS:
        with pytest.raises(ValueError, match="Known insecure placeholder detected"):
            validate_jwt_secret(placeholder, environment="production")
        with pytest.raises(ValueError, match="Known insecure placeholder detected"):
            validate_jwt_secret(placeholder, environment="staging")


def test_jwt_config_production_fails_for_short_secret():
    """Verify production/staging config rejects secrets with length < 32 characters."""
    short_secret = "too-short-secret-only-24"
    with pytest.raises(ValueError, match="at least 32 characters long"):
        validate_jwt_secret(short_secret, environment="production")


def test_jwt_config_production_accepts_valid_secret():
    """Verify production and staging accept a strong, 32+ character random secret."""
    valid_secret = "f4c2810a9f8b7e6d5c4b3a2109876543210abcdef0123456789abcdef012"
    assert validate_jwt_secret(valid_secret, environment="production") == valid_secret
    assert validate_jwt_secret(valid_secret, environment="staging") == valid_secret


def test_jwt_config_development_fallback():
    """Verify development/test environments fall back cleanly to dev secret without crashing."""
    dev_secret = validate_jwt_secret(None, environment="development")
    assert dev_secret == DEV_DEFAULT_JWT_SECRET
    assert len(dev_secret) >= 32


def test_simulated_database_uniqueness_race_returns_409_and_rolls_back():
    """Verify concurrent registration collision caught by IntegrityError returns HTTP 409 and rolls back."""
    db = get_db_session()
    try:
        unique_suffix = uuid.uuid4().hex[:8]
        user_data = UserCreate(
            email=f"race_{unique_suffix}@example.com",
            password="SecurePassword!123"
        )

        # Spy on rollback and mock commit to raise IntegrityError for email uniqueness
        original_commit = db.commit
        original_rollback = db.rollback
        rollback_called = []

        def spy_rollback():
            rollback_called.append(True)
            original_rollback()

        db.rollback = spy_rollback

        simulated_exc = IntegrityError(
            statement="INSERT INTO users ...",
            params={},
            orig=Exception('duplicate key value violates unique constraint "users_email_key"')
        )

        def mock_failing_commit():
            raise simulated_exc

        db.commit = mock_failing_commit

        with pytest.raises(HTTPException) as exc_info:
            UserServices.register_user(db, user_data)

        assert exc_info.value.status_code == 409
        assert "already registered" in exc_info.value.detail.lower()
        assert len(rollback_called) == 1, "db.rollback() was not called on IntegrityError"

        # Verify session remains usable after rollback
        db.commit = original_commit
        db.rollback = original_rollback
        # Querying the database should succeed cleanly without transaction abort error
        assert db.query(User).count() >= 0
    finally:
        db.close()


def test_unrelated_integrity_error_is_not_reported_as_duplicate_email():
    """Verify non-email IntegrityError (e.g., check constraint or foreign key) is re-raised and not masked."""
    db = get_db_session()
    try:
        unique_suffix = uuid.uuid4().hex[:8]
        user_data = UserCreate(
            email=f"other_error_{unique_suffix}@example.com",
            password="SecurePassword!123"
        )

        rollback_called = []
        original_rollback = db.rollback
        def spy_rollback():
            rollback_called.append(True)
            original_rollback()
        db.rollback = spy_rollback

        unrelated_exc = IntegrityError(
            statement="INSERT INTO users ...",
            params={},
            orig=Exception('violates check constraint "users_age_check"')
        )

        def mock_failing_commit():
            raise unrelated_exc

        db.commit = mock_failing_commit

        with pytest.raises(IntegrityError):
            UserServices.register_user(db, user_data)

        assert len(rollback_called) == 1, "db.rollback() was not called on unrelated IntegrityError"
    finally:
        db.close()


# ============================================================================
# Google Authentication Tests (Section 7.7)
# ============================================================================

def test_google_auth_new_user_success(client):
    """Verify successful Google registration and JWT token issuance."""
    unique_sub = f"google_sub_{uuid.uuid4().hex[:12]}"
    email = f"google_user_{uuid.uuid4().hex[:8]}@example.com"
    from unittest.mock import patch
    from app.config import GOOGLE_CLIENT_ID

    fake_idinfo = {
        "sub": unique_sub,
        "email": email,
        "email_verified": True,
        "given_name": "Google",
        "family_name": "User",
        "iss": "https://accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
    }

    with patch("google.oauth2.id_token.verify_oauth2_token", return_value=fake_idinfo):
        response = client.post("/auth/google", json={"credential": "valid.mock.token"})
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == email

        # Verify access to /me with the returned JWT
        me_resp = client.get("/me", headers={"Authorization": f"Bearer {data['access_token']}"})
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == email

    # Cleanup
    db = get_db_session()
    try:
        u = db.query(User).filter(User.google_sub == unique_sub).first()
        if u:
            db.delete(u)
            db.commit()
    finally:
        db.close()


def test_google_auth_existing_user_login(client):
    """Verify logging in with an already existing Google user returns the existing account."""
    unique_sub = f"google_sub_{uuid.uuid4().hex[:12]}"
    email = f"google_repeat_{uuid.uuid4().hex[:8]}@example.com"
    from unittest.mock import patch
    from app.config import GOOGLE_CLIENT_ID

    fake_idinfo = {
        "sub": unique_sub,
        "email": email,
        "email_verified": True,
        "given_name": "Repeat",
        "family_name": "User",
        "iss": "https://accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
    }

    with patch("google.oauth2.id_token.verify_oauth2_token", return_value=fake_idinfo):
        resp1 = client.post("/auth/google", json={"credential": "valid.mock.token"})
        assert resp1.status_code == 200
        user_uuid1 = resp1.json()["user"]["uuid"]

        resp2 = client.post("/auth/google", json={"credential": "valid.mock.token"})
        assert resp2.status_code == 200
        user_uuid2 = resp2.json()["user"]["uuid"]
        assert user_uuid1 == user_uuid2

    # Cleanup
    db = get_db_session()
    try:
        u = db.query(User).filter(User.google_sub == unique_sub).first()
        if u:
            db.delete(u)
            db.commit()
    finally:
        db.close()


def test_google_auth_links_existing_email_account(client, test_user):
    """Verify that logging in via Google with an existing verified email links the Google sub."""
    from unittest.mock import patch
    from app.config import GOOGLE_CLIENT_ID

    unique_sub = f"google_link_{uuid.uuid4().hex[:12]}"
    fake_idinfo = {
        "sub": unique_sub,
        "email": test_user["email"],
        "email_verified": True,
        "given_name": "Linked",
        "family_name": "User",
        "iss": "accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
    }

    with patch("google.oauth2.id_token.verify_oauth2_token", return_value=fake_idinfo):
        response = client.post("/auth/google", json={"credential": "valid.mock.token"})
        assert response.status_code == 200
        data = response.json()
        assert data["user"]["email"] == test_user["email"]

    # Verify database record now has google_sub
    db = get_db_session()
    try:
        u = db.query(User).filter(User.email == test_user["email"]).first()
        assert u is not None
        assert u.google_sub == unique_sub
    finally:
        db.close()


def test_google_auth_invalid_token_returns_401(client):
    """Verify that invalid/tampered Google token returns 401."""
    from unittest.mock import patch

    with patch("google.oauth2.id_token.verify_oauth2_token", side_effect=ValueError("Invalid token")):
        response = client.post("/auth/google", json={"credential": "invalid.google.token"})
        assert response.status_code == 401
        assert "invalid google credentials" in response.json()["detail"].lower()


def test_google_auth_unverified_email_rejected(client):
    """Verify that Google tokens with unverified emails are rejected with 400."""
    from unittest.mock import patch
    from app.config import GOOGLE_CLIENT_ID

    fake_idinfo = {
        "sub": "some_google_sub",
        "email": "unverified@example.com",
        "email_verified": False,
        "iss": "https://accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
    }

    with patch("google.oauth2.id_token.verify_oauth2_token", return_value=fake_idinfo):
        response = client.post("/auth/google", json={"credential": "valid.mock.token"})
        assert response.status_code == 400
        assert "verified" in response.json()["detail"].lower()


def test_google_auth_wrong_audience_rejected(client):
    """Verify that Google tokens with incorrect audience are rejected with 401."""
    from unittest.mock import patch

    fake_idinfo = {
        "sub": "some_google_sub",
        "email": "aud_mismatch@example.com",
        "email_verified": True,
        "iss": "https://accounts.google.com",
        "aud": "wrong-client-id.apps.googleusercontent.com",
    }

    with patch("google.oauth2.id_token.verify_oauth2_token", return_value=fake_idinfo):
        response = client.post("/auth/google", json={"credential": "valid.mock.token"})
        assert response.status_code == 401
        assert "audience" in response.json()["detail"].lower()


def test_google_auth_inactive_account_rejected(client):
    """Verify that an inactive account cannot log in via Google."""
    unique_sub = f"inactive_sub_{uuid.uuid4().hex[:12]}"
    email = f"inactive_google_{uuid.uuid4().hex[:8]}@example.com"
    from unittest.mock import patch
    from app.config import GOOGLE_CLIENT_ID

    # Create inactive user in DB
    db = get_db_session()
    try:
        user = User(
            email=email,
            google_sub=unique_sub,
            hashed_password="!disabled",
            salt="salt",
            is_active=False
        )
        db.add(user)
        db.commit()

        fake_idinfo = {
            "sub": unique_sub,
            "email": email,
            "email_verified": True,
            "iss": "https://accounts.google.com",
            "aud": GOOGLE_CLIENT_ID,
        }

        with patch("google.oauth2.id_token.verify_oauth2_token", return_value=fake_idinfo):
            response = client.post("/auth/google", json={"credential": "valid.mock.token"})
            assert response.status_code == 401
            assert "inactive" in response.json()["detail"].lower()

        db.delete(user)
        db.commit()
    finally:
        db.close()

