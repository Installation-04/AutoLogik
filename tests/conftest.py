import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["AUTOLOGIK_DATA_DIR"] = _tmp

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import config  # noqa: E402
from backend.database import Base, engine  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    for f in config.BACKUP_DIR.glob("*.zip"):
        f.unlink()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def prog(client):
    r = client.post("/api/programs", json={"name": "Demo", "vendor": "rockwell", "content": {
        "tags": [{"name": "Start"}, {"name": "Stop"}, {"name": "Run"}, {"name": "T1", "data_type": "TIMER", "initial": "2000"}],
        "routines": [{"name": "Main", "language": "RLL", "code": "// seal-in\n[XIC(Start),XIC(Run)]XIC(Stop)OTE(Run);\nXIC(Run)TON(T1,?,?);"}]}})
    assert r.status_code == 201
    return r.json()
