import hashlib
import sys
from pathlib import Path
from typing import Any, Dict, Generator
import pytest
from fastapi.testclient import TestClient

# Ensure backend root directory is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.api.routes.assistant import get_assistant_service
from app.api.routes.menu import get_menu_service
from app.api.routes.orders import get_order_service
from app.core.config import settings
from app.db.database import init_db
from app.main import app
from app.services.ai_service import AIAssistantService
from app.services.menu_service import MenuService
from app.services.order_service import OrderService


@pytest.fixture(scope="session", autouse=True)
def verify_dev_database_unmodified_session() -> Generator[Dict[str, Any], None, None]:
    """
    Session-level immutability fixture:
    1. Snapshots development database state before ANY test in the session executes.
    2. Yields control to run all tests in the session.
    3. Asserts byte-for-byte immutability after ALL tests in the session finish.
    """
    backend_db = backend_dir / "dineflow.db"
    initial_exists = backend_db.exists()
    initial_bytes = backend_db.read_bytes() if initial_exists else b""
    initial_hash = hashlib.sha256(initial_bytes).hexdigest() if initial_exists else None
    initial_size = len(initial_bytes)

    state = {
        "exists": initial_exists,
        "hash": initial_hash,
        "size": initial_size,
        "bytes": initial_bytes,
    }

    yield state

    # Post-session teardown verification (runs after the entire test suite completes)
    if initial_exists:
        assert backend_db.exists(), "Development database backend/dineflow.db was deleted during test session"
        post_bytes = backend_db.read_bytes()
        post_hash = hashlib.sha256(post_bytes).hexdigest()
        assert len(post_bytes) == initial_size, (
            f"Development database size changed during test session: {len(post_bytes)} != {initial_size}"
        )
        assert post_hash == initial_hash, (
            f"Development database SHA-256 hash changed during test session: {post_hash} != {initial_hash}"
        )
    else:
        assert not backend_db.exists(), (
            "Development database backend/dineflow.db was created during test session"
        )


@pytest.fixture(scope="session")
def dev_db_initial_state(verify_dev_database_unmodified_session: Dict[str, Any]) -> Dict[str, Any]:
    """Provides session snapshot state to individual test cases if needed."""
    return verify_dev_database_unmodified_session


@pytest.fixture(autouse=True)
def isolate_dev_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Ensure app lifespan and default settings never touch the actual development database."""
    lifespan_db = tmp_path / "lifespan_test.db"
    monkeypatch.setattr(settings, "database_path", str(lifespan_db))
    monkeypatch.setattr(settings, "security_file", str(tmp_path / "security.json"))
    from app.core import security
    security._SESSIONS.clear()
    security._ATTEMPTS.clear()
    security._PUBLIC_RATE.clear()
    security.configure_password("Test-only-password-981!")
    return lifespan_db


@pytest.fixture
def test_db_path(tmp_path: Path) -> str:
    """Provides an isolated temporary SQLite database path."""
    db_file = tmp_path / "test_dineflow.db"
    init_db(str(db_file))
    return str(db_file)


@pytest.fixture
def menu_service(test_db_path: str) -> MenuService:
    """Provides a MenuService instance pointing to the temporary test database."""
    return MenuService(db_path=test_db_path)


@pytest.fixture
def order_service(test_db_path: str) -> OrderService:
    """Provides an OrderService instance pointing to the temporary test database."""
    return OrderService(db_path=test_db_path)


@pytest.fixture
def client(test_db_path: str) -> Generator[TestClient, None, None]:
    """Provides a TestClient with dependency override ensuring tests never touch production/dev DB."""
    test_menu_service = MenuService(db_path=test_db_path)
    test_order_service = OrderService(db_path=test_db_path)
    test_assistant_service = AIAssistantService(menu_service=test_menu_service)

    app.dependency_overrides[get_menu_service] = lambda: test_menu_service
    app.dependency_overrides[get_order_service] = lambda: test_order_service
    app.dependency_overrides[get_assistant_service] = lambda: test_assistant_service

    from app.core.security import configure_password
    configure_password("Test-only-password-981!")
    with TestClient(app, headers={"X-Dineflow-Request": "1"}) as test_client:
        assert test_client.post("/api/auth/login", json={"password": "Test-only-password-981!"}).status_code == 200
        yield test_client

    app.dependency_overrides.clear()
