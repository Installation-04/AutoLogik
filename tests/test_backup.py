import io
import sqlite3
import zipfile

from backend import backup, config


def seed(client):
    f = client.post("/api/folders", json={"name": "Ligne A"}).json()
    client.post("/api/programs", json={"name": "P1", "folder_id": f["id"]})
    client.put("/api/settings", json={"values": {"ai_api_key": "sk-TOP-SECRET", "ai_model": "m"}})


def test_backup_excludes_secrets_and_restores(client):
    seed(client)
    name = client.post("/api/backups").json()["name"]
    path = config.BACKUP_DIR / name
    with zipfile.ZipFile(path) as z:
        assert set(z.namelist()) == {"autologik.db", "manifest.json"}
        assert b"sk-TOP-SECRET" not in z.read("autologik.db")
    # on abîme les données puis on restaure
    for p in client.get("/api/tree").json()["programs"]:
        client.delete(f"/api/programs/{p['id']}")
    client.post("/api/folders", json={"name": "Autre"})
    r = client.post(f"/api/backups/{name}/restore").json()
    assert r["restored"] == {"folders": 1, "programs": 1} and r["safety_backup"].startswith("autologik-pre-restore-")
    tree = client.get("/api/tree").json()
    assert [f["name"] for f in tree["folders"]] == ["Ligne A"] and [p["name"] for p in tree["programs"]] == ["P1"]
    assert client.get("/api/settings").json()["settings"]["has_api_key"] is True  # paramètres intacts
    names = [b["name"] for b in client.get("/api/backups").json()["backups"]]
    assert r["safety_backup"] in names


def test_restore_upload_and_rejections(client):
    seed(client)
    name = client.post("/api/backups").json()["name"]
    data = (config.BACKUP_DIR / name).read_bytes()
    assert client.post("/api/backups/restore", files={"file": ("b.zip", data, "application/zip")}).status_code == 200
    assert client.post("/api/backups/restore", files={"file": ("b.zip", b"junk", "application/zip")}).status_code == 400
    wrong = io.BytesIO()
    with zipfile.ZipFile(wrong, "w") as z:
        z.writestr("manifest.json", "{}")
        z.writestr("autologik.db", b"not sqlite")
    assert client.post("/api/backups/restore", files={"file": ("b.zip", wrong.getvalue(), "application/zip")}).status_code == 400
    assert client.get("/api/backups/evil.zip/download").status_code == 404


def test_auto_backup_once_and_prune(client):
    seed(client)
    assert backup.auto_backup_if_due() is None  # le démarrage de l'app en a déjà créé une
    for f in config.BACKUP_DIR.glob("autologik-auto-*.zip"):
        f.unlink()
    assert backup.auto_backup_if_due() is not None
    assert backup.auto_backup_if_due() is None  # déjà une récente
    for i in range(5):
        (config.BACKUP_DIR / f"autologik-auto-2020010{i}-000000.zip").write_bytes(b"x")
    backup.prune_auto(2)
    assert len(list(config.BACKUP_DIR.glob("autologik-auto-*.zip"))) == 2
