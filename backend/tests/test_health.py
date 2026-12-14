from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings


def test_root_endpoint(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert settings.app_name in data["message"]
    assert data["version"] == settings.app_version


def test_health_endpoint(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == settings.app_name
    assert data["version"] == settings.app_version


def test_app_metadata():
    assert app.title == "DineFlow AI API"
    assert app.version == "0.1.0"
