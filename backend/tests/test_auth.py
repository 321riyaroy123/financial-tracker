
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core import security
from app.core.security import create_access_token, verify_password
from app.models.user import User


def registration_payload(**overrides):
    payload = {
        "name": "Auth Tester",
        "email": "auth-test@example.com",
        "password": "TestPassword123",
    }
    payload.update(overrides)
    return payload


def register_for_auth(client, email="auth-user@example.com", password="TestPassword123"):
    response = client.post(
        "/api/auth/register",
        json=registration_payload(email=email, password=password),
    )
    assert response.status_code == 201
    return response.json()


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def make_signed_token(claims, secret=None):
    return jwt.encode(
        claims,
        secret if secret is not None else security.JWT_SECRET_KEY,
        algorithm=security.ALGORITHM,
    )


def test_register_user(client):
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "test@example.com",
            "password": "TestPassword123"
        }
    )

    assert response.status_code == 201
    assert response.json()["email"] == "test@example.com"


def test_login_user(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "test@example.com",
            "password": "TestPassword123"
        }
    )

    response = client.post(
        "/api/auth/login",
        data={
            "username": "test@example.com",
            "password": "TestPassword123"
        }
    )

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


def test_login_invalid_password(client):
    client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "test@example.com",
            "password": "TestPassword123"
        }
    )

    response = client.post(
        "/api/auth/login",
        data={
            "username": "test@example.com",
            "password": "WrongPassword123"
        }
    )

    assert response.status_code == 401


def test_password_is_hashed_and_never_returned_by_auth_endpoints(client, db):
    password = "CorrectHorseBattery7!"
    response = client.post(
        "/api/auth/register",
        json=registration_payload(password=password),
    )

    assert response.status_code == 201
    assert set(response.json()) == {"id", "name", "email", "is_active"}
    assert password not in response.text
    assert "hashed_password" not in response.json()

    user = db.query(User).filter(User.email == "auth-test@example.com").one()
    stored_hash = user.hashed_password
    assert stored_hash != password
    assert verify_password(password, stored_hash) is True
    assert verify_password("incorrect password", stored_hash) is False

    login_response = client.post(
        "/api/auth/login",
        data={"username": user.email, "password": password},
    )
    assert login_response.status_code == 200
    assert set(login_response.json()) == {"access_token", "token_type"}
    assert password not in login_response.text
    assert stored_hash not in login_response.text

    profile_response = client.get(
        "/api/auth/me",
        headers=bearer(login_response.json()["access_token"]),
    )
    assert profile_response.status_code == 200
    assert set(profile_response.json()) == {"id", "name", "email", "is_active"}
    assert password not in profile_response.text
    assert stored_hash not in profile_response.text


def test_duplicate_registration_does_not_add_or_change_user(client, db):
    registered = client.post(
        "/api/auth/register",
        json=registration_payload(),
    )
    assert registered.status_code == 201
    existing = db.query(User).filter(User.email == "auth-test@example.com").one()
    original_hash = existing.hashed_password
    user_count = db.query(User).count()

    duplicate = client.post(
        "/api/auth/register",
        json=registration_payload(password="DifferentPassword456"),
    )

    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "An account with this email already exists"
    assert "access_token" not in duplicate.json()
    db.expire_all()
    assert db.query(User).count() == user_count
    unchanged = db.query(User).filter(User.email == "auth-test@example.com").one()
    assert unchanged.hashed_password == original_hash
    assert verify_password("TestPassword123", unchanged.hashed_password) is True


@pytest.mark.parametrize(
    "field",
    ["name", "email", "password"],
)
def test_registration_requires_all_fields(client, db, field):
    payload = registration_payload()
    del payload[field]

    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 422
    assert db.query(User).count() == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"email": "not-an-email"},
        {"email": ""},
        {"name": ""},
        {"password": ""},
        {"name": "A"},
        {"password": "short7"},
        {"name": "N" * 101},
        {"password": "P" * 129},
    ],
)
def test_registration_rejects_invalid_fields_without_creating_users(
    client, db, overrides
):
    response = client.post(
        "/api/auth/register",
        json=registration_payload(**overrides),
    )

    assert response.status_code == 422
    assert db.query(User).count() == 0


def test_registration_accepts_schema_length_boundaries(client, db):
    minimum = client.post(
        "/api/auth/register",
        json=registration_payload(name="AB", password="P" * 8),
    )
    maximum = client.post(
        "/api/auth/register",
        json=registration_payload(
            name="N" * 100,
            email="auth-max@example.com",
            password="P" * 128,
        ),
    )

    assert minimum.status_code == 201
    assert maximum.status_code == 201
    assert db.query(User).count() == 2
    assert verify_password(
        "P" * 8,
        db.query(User).filter(User.email == "auth-test@example.com").one().hashed_password,
    ) is True
    assert verify_password(
        "P" * 128,
        db.query(User).filter(User.email == "auth-max@example.com").one().hashed_password,
    ) is True


def test_registration_rejects_whitespace_only_name(client, db):
    response = client.post(
        "/api/auth/register",
        json=registration_payload(name="   "),
    )

    assert response.status_code == 422
    assert db.query(User).count() == 0


@pytest.mark.parametrize(
    "name,expected_name,email",
    [
        ("  Trimmed Name  ", "Trimmed Name", "trimmed-name@example.com"),
        ("Regular Name", "Regular Name", "regular-name@example.com"),
        ("Name With Internal Spaces", "Name With Internal Spaces", "internal-spaces@example.com"),
    ],
)
def test_registration_normalizes_name_and_persists_expected_value(
    client, db, name, expected_name, email
):
    response = client.post(
        "/api/auth/register",
        json=registration_payload(name=name, email=email),
    )

    assert response.status_code == 201
    assert response.json()["name"] == expected_name
    stored_user = db.query(User).filter(User.email == email).one()
    assert stored_user.name == expected_name


@pytest.mark.parametrize(
    "email,password",
    [
        ("auth-login@example.com", "WrongPassword999"),
        ("missing-login@example.com", "TestPassword123"),
    ],
)
def test_unsuccessful_login_does_not_issue_token_or_change_user(
    client, db, email, password
):
    registered = client.post(
        "/api/auth/register",
        json=registration_payload(email="auth-login@example.com"),
    )
    assert registered.status_code == 201
    user = db.query(User).filter(User.email == "auth-login@example.com").one()
    original_hash = user.hashed_password
    user_count = db.query(User).count()

    response = client.post(
        "/api/auth/login",
        data={"username": email, "password": password},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"
    assert response.headers["www-authenticate"] == "Bearer"
    assert "access_token" not in response.json()
    db.expire_all()
    unchanged = db.query(User).filter(User.email == "auth-login@example.com").one()
    assert db.query(User).count() == user_count
    assert unchanged.hashed_password == original_hash
    assert unchanged.is_active is True


def test_login_rejects_inactive_user_without_token(client, db):
    registered = client.post(
        "/api/auth/register",
        json=registration_payload(email="inactive-login@example.com"),
    )
    assert registered.status_code == 201
    user = db.query(User).filter(User.email == "inactive-login@example.com").one()
    original_hash = user.hashed_password
    user.is_active = False
    db.commit()

    response = client.post(
        "/api/auth/login",
        data={
            "username": "inactive-login@example.com",
            "password": "TestPassword123",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "This account is inactive"
    assert "access_token" not in response.json()
    db.expire_all()
    unchanged = db.query(User).filter(User.email == "inactive-login@example.com").one()
    assert unchanged.is_active is False
    assert unchanged.hashed_password == original_hash


@pytest.mark.parametrize(
    "request_kwargs",
    [
        {"data": {}},
        {"json": {"username": "auth-login@example.com"}},
    ],
)
def test_login_rejects_missing_or_malformed_credentials(client, db, request_kwargs):
    response = client.post("/api/auth/login", **request_kwargs)

    assert response.status_code == 422
    assert "access_token" not in response.json()
    assert db.query(User).count() == 0


def assert_invalid_authentication_response(response):
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired authentication token"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "token_factory",
    [
        lambda user_id: "not-a-jwt",
        lambda user_id: make_signed_token(
            {"sub": str(user_id), "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
            secret="invalid-test-signature-key-" * 3,
        ),
        lambda user_id: make_signed_token(
            {"sub": str(user_id), "exp": datetime.now(timezone.utc) - timedelta(minutes=5)}
        ),
        lambda user_id: make_signed_token(
            {"exp": datetime.now(timezone.utc) + timedelta(minutes=5)}
        ),
        lambda user_id: make_signed_token(
            {"sub": "not-an-integer", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}
        ),
    ],
    ids=["malformed", "invalid-signature", "expired", "missing-sub", "invalid-sub"],
)
def test_me_rejects_malformed_expired_or_invalid_claim_tokens(
    client, token_factory
):
    response = client.get(
        "/api/auth/me",
        headers=bearer(token_factory(123)),
    )

    assert_invalid_authentication_response(response)


def test_me_rejects_missing_token(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_rejects_token_for_nonexistent_user(client, db):
    token = create_access_token(999999999)

    response = client.get("/api/auth/me", headers=bearer(token))

    assert_invalid_authentication_response(response)
    assert db.query(User).count() == 0


def test_me_rejects_token_for_inactive_user(client, db):
    registered = client.post(
        "/api/auth/register",
        json=registration_payload(email="inactive-profile@example.com"),
    )
    assert registered.status_code == 201
    user = db.query(User).filter(User.email == "inactive-profile@example.com").one()
    token = create_access_token(user.id)
    user.is_active = False
    db.commit()

    response = client.get("/api/auth/me", headers=bearer(token))

    assert_invalid_authentication_response(response)
    db.expire_all()
    unchanged = db.query(User).filter(User.id == user.id).one()
    assert unchanged.is_active is False
    assert verify_password("TestPassword123", unchanged.hashed_password) is True


def test_me_returns_only_the_user_identified_by_each_valid_token(client):
    first = register_for_auth(client, email="first-profile@example.com")
    second = register_for_auth(client, email="second-profile@example.com")
    first_token = create_access_token(first["id"])
    second_token = create_access_token(second["id"])

    first_response = client.get("/api/auth/me", headers=bearer(first_token))
    second_response = client.get("/api/auth/me", headers=bearer(second_token))

    assert first_response.status_code == 200
    assert first_response.json()["id"] == first["id"]
    assert first_response.json()["email"] == "first-profile@example.com"
    assert second_response.status_code == 200
    assert second_response.json()["id"] == second["id"]
    assert second_response.json()["email"] == "second-profile@example.com"
