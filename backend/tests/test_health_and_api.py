from app.core.config import Settings
from app.db.session import DatabaseManager, get_database_manager
from app.main import create_app
from fastapi.testclient import TestClient


class _HealthyDbStub:
    def check_connectivity(self) -> tuple[bool, str]:
        return True, "connected"


class _UnreachableDbStub:
    def check_connectivity(self) -> tuple[bool, str]:
        return False, "Database is unreachable."


def test_health_endpoint_works_without_database() -> None:
    app = create_app(Settings(DATABASE_URL=""))
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "Fiscally",
        "version": "0.1.0",
    }
    assert "X-Request-ID" in response.headers


def test_ready_returns_503_when_database_missing() -> None:
    app = create_app(Settings(DATABASE_URL=""))
    manager = DatabaseManager(Settings(DATABASE_URL=""))
    app.dependency_overrides[get_database_manager] = lambda: manager

    with TestClient(app) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["database"] == "unavailable"
    assert "missing" in body["detail"].lower()


def test_ready_returns_503_when_database_unreachable() -> None:
    app = create_app(Settings(DATABASE_URL=""))
    app.dependency_overrides[get_database_manager] = lambda: _UnreachableDbStub()

    with TestClient(app) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"


def test_ready_returns_200_with_mocked_healthy_database() -> None:
    app = create_app(Settings(DATABASE_URL=""))
    app.dependency_overrides[get_database_manager] = lambda: _HealthyDbStub()

    with TestClient(app) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected", "detail": None}


def test_cors_allows_configured_origin_and_blocks_others() -> None:
    app = create_app(Settings(DATABASE_URL="", CORS_ORIGINS=["http://localhost:5173"]))
    with TestClient(app) as client:
        allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
        blocked = client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})

    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in blocked.headers


def test_error_response_structure_for_unknown_route() -> None:
    app = create_app(Settings(DATABASE_URL=""))
    with TestClient(app) as client:
        response = client.get("/api/v1/nonexistent")

    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "http_error"
    assert body["error"]["request_id"]
