import hashlib
from pathlib import Path

import pytest

from backend import updater

SHA_URL = updater.ASSET_PREFIX + "v9.9.9/AutoLogik.exe.sha256"
EXE_URL = updater.ASSET_PREFIX + "v9.9.9/AutoLogik.exe"
REL = {"tag_name": "v9.9.9", "body": "Notes", "html_url": "https://github.com/x", "published_at": "2030-01-01T00:00:00Z",
       "assets": [{"name": "AutoLogik.exe", "browser_download_url": EXE_URL},
                  {"name": "AutoLogik.exe.sha256", "browser_download_url": SHA_URL}]}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    updater._cache.update(at=0.0, data=None)
    monkeypatch.setattr(updater, "_http_json", lambda url: REL)


def test_versions():
    assert updater.is_newer("3.1.10", "3.1.9") and updater.is_newer("v4.0.0", "3.9.9")
    assert not updater.is_newer("3.1.0", "3.1.0") and not updater.is_newer("3.0.9", "3.1.0")
    assert not updater.is_newer("n'importe quoi", "3.1.0")


def test_check_endpoint(client):
    r = client.get("/api/update/check?force=true")
    d = r.json()
    assert r.status_code == 200 and d["available"] and d["latest"] == "9.9.9" and d["notes"] == "Notes"
    assert d["can_install"] is False  # pas un exe Windows ici : téléchargement manuel


def test_check_network_error(client, monkeypatch):
    def boom(url):
        raise OSError("offline")
    monkeypatch.setattr(updater, "_http_json", boom)
    r = client.get("/api/update/check?force=true")
    assert r.status_code == 502 and "GitHub" in r.json()["detail"]


def test_foreign_asset_url_not_installable(monkeypatch):
    rel = {**REL, "assets": [{"name": "AutoLogik.exe", "browser_download_url": "https://evil.example/AutoLogik.exe"},
                             {"name": "AutoLogik.exe.sha256", "browser_download_url": SHA_URL}]}
    monkeypatch.setattr(updater, "_http_json", lambda url: rel)
    monkeypatch.setattr(updater, "can_install", lambda: True)
    assert updater.check(force=True)["can_install"] is False


def test_install_refused_off_windows(client):
    r = client.post("/api/update/install")
    assert r.status_code == 409


def test_install_flow_and_hash_check(monkeypatch, tmp_path):
    monkeypatch.setattr(updater, "can_install", lambda: True)
    monkeypatch.setattr(updater.config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(updater.backup, "create_backup", lambda kind="manual": tmp_path / "b.zip")
    blob = b"MZ" + b"\0" * 100
    good = hashlib.sha256(blob).hexdigest() + "  AutoLogik.exe\n"
    files = {EXE_URL: blob, SHA_URL: good.encode()}
    monkeypatch.setattr(updater, "_http_bytes", lambda url, limit: files[url])
    spawned = []
    monkeypatch.setattr(updater.subprocess, "Popen", lambda *a, **k: spawned.append((a, k)))
    out = updater.install(exit_app=False)
    assert out["version"] == "9.9.9" and spawned
    assert (tmp_path / "updates" / "AutoLogik-9.9.9.exe").read_bytes() == blob
    bat = (tmp_path / "updates" / "apply-update.bat").read_text("cp1252")
    assert "move /y" in bat and ".bak" in bat and "start" in bat
    # empreinte fausse : rejeté, rien n'est lancé
    spawned.clear()
    files[SHA_URL] = (("0" * 64) + "  AutoLogik.exe").encode()
    with pytest.raises(updater.UpdateError, match="SHA-256"):
        updater.install(exit_app=False)
    assert not spawned
    # pas un exécutable
    files[SHA_URL] = (hashlib.sha256(b"abc").hexdigest()).encode()
    files[EXE_URL] = b"abc"
    with pytest.raises(updater.UpdateError, match="exécutable"):
        updater.install(exit_app=False)


def test_update_check_setting_default(client):
    assert client.get("/api/settings").json()["settings"]["update_check"] == "on"


def test_open_url_only_for_repo(client, monkeypatch):
    opened = []
    monkeypatch.setattr("backend.routers.update.webbrowser.open", lambda u: opened.append(u))
    assert client.post("/api/update/open", json={"url": "https://evil.example/x"}).status_code == 400
    assert client.post("/api/update/open", json={"url": "https://github.com/Installation-04/AutoLogikEvil"}).status_code == 400
    assert client.post("/api/update/open", json={"url": "https://github.com/Installation-04/AutoLogik@evil.com/"}).status_code == 400
    ok = client.post("/api/update/open", json={"url": "https://github.com/Installation-04/AutoLogik/releases/latest"})
    assert ok.status_code == 200 and opened[-1].endswith("/releases/latest")
