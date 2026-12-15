"""A value PostgreSQL itself refuses (an id past 32 bits, a NUL character) is the caller's
mistake: 422, never 500. Matched by PostgreSQL's error codes; other database errors stay 500.
The tests run on SQLite, so the PostgreSQL error is built by hand."""

import asyncio
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.errors import database_value_error_handler
from app.dependencies import get_db
from app.main import app
from database import Base


@pytest.fixture()
def client() -> Iterator[TestClient]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    def override_get_db() -> Iterator[Session]:
        with Session(engine, autoflush=False) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
    engine.dispose()


class _PgError(Exception):  # what pg8000 raises: one dict of fields as its only argument
    pass


def _db_error(code: str) -> DBAPIError:
    return DBAPIError("SELECT 1", None, _PgError({"C": code, "M": "boom"}))


@pytest.mark.parametrize("path", ["/skills/99999999999999999999/cv-status", "/skills/99999999999999999999/learning-path"])
def test_an_id_too_big_for_the_database_is_422(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 422
    assert "too large" in response.json()["detail"]


def test_a_too_big_number_in_a_body_is_422(client: TestClient) -> None:
    response = client.post("/user-skills", json={"skill_id": 99999999999999999999})
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("code", "words"), [("22003", "too large"), ("22021", "null")],
)
def test_postgres_value_errors_become_422(code: str, words: str) -> None:
    response = asyncio.run(database_value_error_handler(None, _db_error(code)))
    assert response.status_code == 422
    assert words in response.body.decode()


def test_other_database_errors_stay_errors() -> None:
    error = _db_error("23505")  # unique violation: a real server problem here
    with pytest.raises(DBAPIError):
        asyncio.run(database_value_error_handler(None, error))
