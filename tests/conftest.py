import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["AUTOLOGIK_DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["AUTOLOGIK_SECRET_KEY"] = "test-secret"
os.environ["AUTOLOGIK_SCHEDULER"] = "false"
os.environ["AUTOLOGIK_ALLOW_PRIVATE_URLS"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.database import Base, engine  # noqa: E402
from backend.deps import login_limiter  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    login_limiter.reset()
    with TestClient(app) as c:  # runs lifespan -> init_db
        yield c


@pytest.fixture()
def auth(client):
    r = client.post("/api/auth/setup", json={"username": "admin", "password": "supersecret1"})
    assert r.status_code == 201
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client
