import sys
from pathlib import Path

from backend import config, updater


def test_not_portable_when_not_frozen(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert config.portable_dir() is None


def test_portable_marker_next_to_exe(monkeypatch, tmp_path):
    exe = tmp_path / "AutoLogik.exe"
    exe.write_bytes(b"MZ")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.delenv("AUTOLOGIK_DATA_DIR", raising=False)
    assert config.portable_dir() is None  # pas de portable.txt : dossier utilisateur
    (tmp_path / config.PORTABLE_MARKER).write_text("x")
    assert config.portable_dir() == tmp_path / "data"
    assert config.data_dir() == tmp_path / "data" and (tmp_path / "data").is_dir()
    monkeypatch.setenv("AUTOLOGIK_DATA_DIR", str(tmp_path / "ailleurs"))
    assert config.data_dir() == tmp_path / "ailleurs"  # la variable d'environnement garde la priorité


def test_updater_needs_writable_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "AutoLogik.exe"))
    assert updater.can_install() is True
    monkeypatch.setattr(updater.os, "access", lambda *a: False)  # ex. Program Files sans droits admin
    assert updater.can_install() is False
