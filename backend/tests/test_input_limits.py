"""Empty postings and oversized text are refused with a clear 422 (QA round 1)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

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
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.mark.parametrize("text", ["", "   ", " \n\t \n"])
def test_an_empty_job_posting_is_refused(client: TestClient, text: str) -> None:
    response = client.post("/job-descriptions", json={"raw_text": text})
    assert response.status_code == 422
    assert "Paste the job posting" in response.json()["detail"]
    assert client.get("/job-descriptions").json() == []


def test_a_normal_job_posting_still_works(client: TestClient) -> None:
    assert client.post("/job-descriptions", json={"raw_text": "We need Python."}).status_code == 201


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/job-descriptions", {"raw_text": "x" * 100_001}),
        ("/skills", {"name": "n" * 201}),
        ("/skills", {"name": "ok", "category": "c" * 101}),
        ("/projects", {"name": "p" * 301}),
        ("/projects", {"name": "p", "description": "d" * 10_001}),
        ("/work-experiences", {"company": "c" * 301, "role": "r", "start_date": "2020-01-01"}),
        ("/educations", {"institution": "i" * 301}),
        ("/evidence", {"evidence_type": "project", "title": "t" * 301}),
    ],
)
def test_oversized_text_is_refused(client: TestClient, path: str, body: dict) -> None:
    assert client.post(path, json=body).status_code == 422


def test_the_limits_leave_room_for_real_text(client: TestClient) -> None:
    assert client.post("/job-descriptions", json={"raw_text": "word " * 15_000}).status_code == 201
    assert client.post("/projects", json={"name": "p" * 300, "description": "d" * 10_000}).status_code == 201


def test_a_job_note_and_an_alias_are_limited_too(client: TestClient) -> None:
    job = client.post("/job-descriptions", json={"raw_text": "Python"}).json()
    assert client.patch(f"/job-descriptions/{job['id']}/application", json={"notes": "n" * 10_001}).status_code == 422
    skill = client.post("/skills", json={"name": "Python"}).json()
    assert client.post(f"/skills/{skill['id']}/aliases", json={"alias": "a" * 201}).status_code == 422
