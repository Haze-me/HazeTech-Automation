from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import Settings
from app.main import app
from app.security import COOKIE_NAME

from .conftest import EMAIL, PASSWORD

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"


def test_login_sets_httponly_cookie_and_never_returns_the_hash(anon, admin):
    response = anon.post(LOGIN, json={"email": EMAIL.upper(), "password": PASSWORD})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "password" not in response.text and "token" not in response.text
    assert anon.get(ME).json()["email"] == EMAIL
    assert admin.password_hash.startswith("$argon2id$")


@pytest.mark.parametrize("email,password", [(EMAIL, "wrong"), ("nobody@example.com", PASSWORD)])
def test_wrong_details_get_the_same_answer(anon, admin, email, password):
    response = anon.post(LOGIN, json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_is_locked_after_five_failures(anon, admin):
    for _ in range(5):
        assert anon.post(LOGIN, json={"email": EMAIL, "password": "no"}).status_code == 401
    response = anon.post(LOGIN, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 429
    assert "15 minute" in response.json()["detail"]
    assert int(response.headers["retry-after"]) <= 900


def test_every_api_route_needs_a_session(anon):
    """Checks the whole route list, so a new unprotected route fails this test."""
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith("/api/") or path.endswith("/auth/login"):
            continue
        url = path
        for name in ("lead_id", "message_id", "item_id", "conversation_id"):
            url = url.replace("{" + name + "}", "1")
        for method in operations:
            response = anon.request(method.upper(), url, json={})
            assert response.status_code == 401, f"{method} {path} -> {response.status_code}"
            checked += 1
    assert checked > 30


def test_logout_revokes_a_copied_cookie(client):
    stolen = client.cookies.get(COOKIE_NAME)
    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.set(COOKIE_NAME, stolen)
    assert client.get(ME).status_code == 401


def test_expired_and_forged_tokens_are_rejected(anon, admin):
    past = datetime.now(UTC) - timedelta(minutes=1)
    expired = jwt.encode({"sub": str(admin.id), "ver": 0, "exp": past},
                         "test-only-secret-key-not-used-anywhere-else", algorithm="HS256")
    forged = jwt.encode({"sub": str(admin.id), "ver": 0, "exp": past + timedelta(hours=1)},
                        "a-different-secret-key-of-sufficient-length", algorithm="HS256")
    for token in (expired, forged, "rubbish"):
        anon.cookies.set(COOKIE_NAME, token)
        assert anon.get(ME).status_code == 401


def test_password_change_signs_out_other_sessions(client):
    old = client.cookies.get(COOKIE_NAME)
    url = "/api/v1/auth/password"
    assert client.post(url, json={"current_password": "no", "new_password": "x" * 12}).status_code == 422
    assert client.post(url, json={"current_password": PASSWORD, "new_password": "short"}).status_code == 422
    assert client.post(url, json={"current_password": PASSWORD, "new_password": "new-long-password"}).status_code == 204
    assert client.get(ME).status_code == 200  # this device stays signed in
    client.cookies.clear()
    client.cookies.set(COOKIE_NAME, old)
    assert client.get(ME).status_code == 401


def test_changing_email_needs_the_password(client):
    url = "/api/v1/auth/profile"
    assert client.put(url, json={"full_name": "A", "email": "new@example.com"}).status_code == 422
    response = client.put(url, json={"full_name": "A", "email": "new@example.com",
                                     "current_password": PASSWORD})
    assert response.json()["email"] == "new@example.com"


def test_changes_from_another_website_are_blocked(client):
    body = {"business_name": "Injected"}
    for headers in ({"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
        assert client.post("/api/v1/leads", json=body, headers=headers).status_code == 403
    assert client.get("/api/v1/leads").json()["total"] == 0
    allowed = client.post("/api/v1/leads", json=body, headers={"Origin": "http://localhost:5173"})
    assert allowed.status_code == 201


def test_cors_allows_only_the_frontend(anon):
    def preflight(origin):
        return anon.options(LOGIN, headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
    assert preflight("http://localhost:5173").headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in preflight("https://evil.example").headers


def test_production_refuses_unsafe_settings():
    base = dict(database_url="postgresql://x", secret_key="k" * 40, environment="production")
    with pytest.raises(ValueError, match="COOKIE_SECURE"):
        Settings(**base, cookie_secure=False, frontend_origins="https://app.hazetech.online", _env_file=None)
    with pytest.raises(ValueError, match="https"):
        Settings(**base, cookie_secure=True, frontend_origins="http://app.hazetech.online", _env_file=None)
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(database_url="postgresql://x", secret_key="short", _env_file=None)


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_a_cloud_database_address_works_as_given(scheme):
    rest = "app:p%40ss@db.example.com:5432/hazetech?sslmode=require"
    settings = Settings(database_url=f"{scheme}://{rest}", secret_key="k" * 40, _env_file=None)
    assert settings.database_url == f"postgresql+psycopg://{rest}"


def test_integration_status_never_exposes_values(client, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "whatsapp_access_token", "SUPER-SECRET-VALUE")
    response = client.get("/api/v1/settings/integrations")
    assert "SUPER-SECRET-VALUE" not in response.text
    assert response.json()["whatsapp"] == {
        "active": False,
        "variables": {**response.json()["whatsapp"]["variables"], "WHATSAPP_ACCESS_TOKEN": True},
    }
