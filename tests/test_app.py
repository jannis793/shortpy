from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.testclient import TestClient

from shortpy.config import Settings, get_settings
from shortpy.database import get_db
from shortpy.main import app
from shortpy.models import Base


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    def override_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_settings() -> Settings:
        return Settings(
            SHORTPY_BASE_URL="http://testserver",
            SHORTPY_DATABASE_URL="sqlite://",
            SHORTPY_RATE_LIMIT="1000/minute",
        )

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = override_settings

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_create_short_link_and_read_stats(client: TestClient) -> None:
    response = client.post("/api/links", json={"target_url": "https://example.com/articles/a"})

    assert response.status_code == 201
    data = response.json()
    assert len(data["code"]) == 7
    assert data["target_url"] == "https://example.com/articles/a"
    assert data["short_url"] == f"http://testserver/{data['code']}"
    assert data["clicks"] == 0

    stats = client.get(f"/api/links/{data['code']}")

    assert stats.status_code == 200
    assert stats.json()["recent_clicks"] == []


def test_custom_code_conflict_returns_409(client: TestClient) -> None:
    first = client.post(
        "/api/links",
        json={"target_url": "https://example.com/one", "custom_code": "launch"},
    )
    second = client.post(
        "/api/links",
        json={"target_url": "https://example.com/two", "custom_code": "launch"},
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_reserved_custom_code_returns_409(client: TestClient) -> None:
    response = client.post(
        "/api/links",
        json={"target_url": "https://example.com/docs", "custom_code": "docs"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Short code 'docs' is reserved."


def test_redirect_records_click_analytics(client: TestClient) -> None:
    created = client.post(
        "/api/links",
        json={"target_url": "https://example.com/product", "custom_code": "go1"},
    ).json()

    redirect = client.get("/go1", follow_redirects=False, headers={"user-agent": "pytest"})

    assert redirect.status_code == 301
    assert redirect.headers["location"] == "https://example.com/product"

    stats = client.get(f"/api/links/{created['code']}").json()
    assert stats["clicks"] == 1
    assert stats["recent_clicks"][0]["user_agent"] == "pytest"


def test_unknown_short_code_returns_404(client: TestClient) -> None:
    response = client.get("/missing", follow_redirects=False)

    assert response.status_code == 404
    assert response.json()["detail"] == "Short link not found."


def test_rejects_invalid_urls(client: TestClient) -> None:
    response = client.post("/api/links", json={"target_url": "not-a-url"})

    assert response.status_code == 422


def test_web_form_creates_link(client: TestClient) -> None:
    response = client.post("/", data={"target_url": "https://example.com"})

    assert response.status_code == 201
    assert "http://testserver/" in response.text
