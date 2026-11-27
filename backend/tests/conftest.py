import os
import tempfile
from pathlib import Path

import pytest

_DB_DIR = Path(tempfile.mkdtemp(prefix="ecard-test-"))

# Must be set before the app (and its cached settings / engine) is imported.
os.environ.update(
    {
        "ENVIRONMENT": "dev",
        "DATABASE_URL": f"sqlite:///{(_DB_DIR / 'test.db').as_posix()}",
        "SECRET_KEY": "test-secret-key-that-is-long-enough-1234",
        "ADMIN_API_KEY": "test-admin-key",
        "SEED_DEMO": "true",
        "CORS_ORIGINS": "",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.seed import DEMO_SCANNER_KEY  # noqa: E402

ADMIN = {"X-Admin-Key": "test-admin-key"}
DEMO_SCANNER = {"X-Scanner-Key": DEMO_SCANNER_KEY}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def demo_token(client):
    res = client.post("/auth/login", json={"studentId": "SA-104237", "password": "park2026"})
    assert res.status_code == 200, res.text
    return res.json()["accessToken"]
