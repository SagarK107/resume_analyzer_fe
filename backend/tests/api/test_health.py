from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.clear()


def use_database(url: str) -> None:
    def override() -> Iterator[Session]:
        with Session(create_engine(url)) as session:
            yield session

    app.dependency_overrides[get_session] = override


def test_live_does_not_need_a_database(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_when_database_answers(client: TestClient) -> None:
    use_database("sqlite://")

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_not_ready_when_database_is_unreachable(client: TestClient, tmp_path: Path) -> None:
    use_database(f"sqlite:///{tmp_path}/missing-dir/db.sqlite")

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
