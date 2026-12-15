"""QA round 3: the low-severity bugs. Links with spaces, implausible dates, duplicate
profile records, re-using the same password, and a skill list mistaken for a name."""

from collections.abc import Iterator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.services.cv_profile_service import read_name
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


def test_a_link_with_a_space_is_refused(client: TestClient) -> None:
    assert client.post("/projects", json={"name": "P", "url": "http://a b"}).status_code == 422
    assert client.post("/projects", json={"name": "P2", "url": "https://example.com/a?b=1"}).status_code == 201


NEXT_YEAR = (date.today() + timedelta(days=400)).isoformat()  # soon, but not started yet


@pytest.mark.parametrize(
    ("path", "body", "words"),
    [
        ("/projects", {"name": "A", "start_date": "2999-01-01"}, "10 years"),
        ("/projects", {"name": "A", "start_date": "2099-01-01"}, "10 years"),
        ("/projects", {"name": "A", "start_date": "1800-01-01"}, "1950"),
        ("/work-experiences", {"company": "C", "role": "R", "start_date": "0001-01-01"}, "1950"),
        ("/work-experiences", {"company": "C", "role": "R", "start_date": NEXT_YEAR}, "future"),
        ("/projects", {"name": "A", "start_date": NEXT_YEAR}, "future"),
    ],
)
def test_implausible_dates_are_refused(client: TestClient, path: str, body: dict, words: str) -> None:
    response = client.post(path, json=body)
    assert response.status_code == 422 and words in response.json()["detail"]


def test_an_expected_graduation_date_is_fine(client: TestClient) -> None:
    body = {"institution": "SRM", "start_date": "2024-01-01", "end_date": "2028-06-01"}
    assert client.post("/educations", json=body).status_code == 201


def test_the_same_project_job_or_education_cannot_be_added_twice(client: TestClient) -> None:
    assert client.post("/projects", json={"name": "Rayi"}).status_code == 201
    twin = client.post("/projects", json={"name": "  rayi "})
    assert twin.status_code == 409 and "already have" in twin.json()["detail"]

    job = {"company": "Evoqins", "role": "Engineer", "start_date": "2024-09-01"}
    assert client.post("/work-experiences", json=job).status_code == 201
    assert client.post("/work-experiences", json=job).status_code == 409
    assert client.post("/work-experiences", json={**job, "start_date": "2025-09-01"}).status_code == 201  # a new stint

    edu = {"institution": "SRM", "degree": "MCA"}
    assert client.post("/educations", json=edu).status_code == 201
    assert client.post("/educations", json=edu).status_code == 409
    assert client.post("/educations", json={"institution": "SRM", "degree": "BCA"}).status_code == 201


def test_renaming_onto_an_existing_record_is_refused_but_a_plain_edit_is_not(client: TestClient) -> None:
    first = client.post("/projects", json={"name": "One"}).json()
    second = client.post("/projects", json={"name": "Two"}).json()
    assert client.patch(f"/projects/{second['id']}", json={"name": "one"}).status_code == 409
    assert client.patch(f"/projects/{first['id']}", json={"name": "One", "description": "edited"}).status_code == 200


def test_the_edit_form_resending_an_odd_old_date_still_works(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    project = client.post("/projects", json={"name": "Old", "start_date": "2020-01-01"}).json()
    # the same start date is sent back unchanged along with a new description
    sent = client.patch(f"/projects/{project['id']}", json={"start_date": "2020-01-01", "description": "x"})
    assert sent.status_code == 200
    assert client.patch(f"/projects/{project['id']}", json={"start_date": "2999-01-01"}).status_code == 422


def test_changing_to_the_same_password_is_refused(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app import dependencies

    monkeypatch.setattr(dependencies, "ALLOW_DEFAULT_USER", False)
    password = "correct horse 42"
    assert client.post("/auth/signup", json={"email": "t@example.com", "password": password}).status_code == 201
    same = client.post("/auth/change-password", json={"current_password": password, "new_password": password})
    assert same.status_code == 422 and "different" in same.json()["detail"]
    other = client.post("/auth/change-password", json={"current_password": password, "new_password": "another horse 43"})
    assert other.status_code == 200


def test_a_line_of_skills_is_not_a_name() -> None:
    skills = {"python", "django", "docker"}
    assert read_name("Python Python\nExperience") is None  # a repeated word is never a name
    assert read_name("Python Django\nB Mohammed Thariq", skills) == "B Mohammed Thariq"
    assert read_name("Ruby Jones\nPython", {"ruby", "python"}) == "Ruby Jones"  # only half skill words
    assert read_name("Jane Doe\nPython", skills) == "Jane Doe"
