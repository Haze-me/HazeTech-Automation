"""Tests run on a real PostgreSQL test database built by the Alembic migrations."""
import os
from pathlib import Path

import pytest
from dotenv import dotenv_values

BACKEND = Path(__file__).resolve().parent.parent
_file = dotenv_values(BACKEND / ".env")
TEST_URL = os.environ.get("TEST_DATABASE_URL") or _file.get("TEST_DATABASE_URL")
if not TEST_URL:
    raise pytest.UsageError("Set TEST_DATABASE_URL (see backend/.env.example)")
if not TEST_URL.rsplit("/", 1)[-1].split("?")[0].endswith("_test_db"):
    # The tests erase every table, so refuse anything that is not obviously a test database.
    raise pytest.UsageError("TEST_DATABASE_URL must point to a database ending in '_test_db'")

# Must happen before the app is imported.
os.environ.update(
    DATABASE_URL=TEST_URL, ENVIRONMENT="test", SECRET_KEY="test-only-secret-key-not-used-anywhere-else",
    FRONTEND_ORIGINS="http://localhost:5173", COOKIE_SECURE="false", ACCESS_TOKEN_MINUTES="60",
    WHATSAPP_ACCESS_TOKEN="", AI_API_KEY="",
)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password, login_by_account, login_by_ip  # noqa: E402

EMAIL, PASSWORD = "admin@example.com", "correct-horse-battery"


@pytest.fixture(scope="session", autouse=True)
def schema():
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    config = Config(str(BACKEND / "alembic.ini"))
    config.attributes["url"] = TEST_URL
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_database(schema):
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    login_by_account.clear()
    login_by_ip.clear()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def admin(db):
    user = User(email=EMAIL, full_name="Test Admin", password_hash=hash_password(PASSWORD))
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def anon():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def client(anon, admin):
    response = anon.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return anon


@pytest.fixture
def make_lead(client):
    def make(**values):
        values.setdefault("business_name", "Ade Bakery")
        response = client.post("/api/v1/leads", json=values)
        assert response.status_code == 201, response.text
        return response.json()
    return make
