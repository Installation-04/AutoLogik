import json

from backend.plc.exporters import TARGETS


def test_tree_folders_and_moves(client, prog):
    a = client.post("/api/folders", json={"name": "Ligne 1"}).json()
    b = client.post("/api/folders", json={"name": "Convoyeurs", "parent_id": a["id"]}).json()
    assert client.patch(f"/api/programs/{prog['id']}", json={"move": True, "folder_id": b["id"]}).json()["folder_id"] == b["id"]
    assert client.patch(f"/api/folders/{a['id']}", json={"move": True, "parent_id": b["id"]}).status_code == 400  # cycle
    assert client.patch(f"/api/folders/{b['id']}", json={"name": "Convoyeurs 2"}).json()["name"] == "Convoyeurs 2"
    t = client.get("/api/tree").json()
    assert len(t["folders"]) == 2 and t["programs"][0]["folder_id"] == b["id"]
    assert client.delete(f"/api/folders/{a['id']}").status_code == 204  # supprime aussi sous-dossier + programme
    t = client.get("/api/tree").json()
    assert t["folders"] == [] and t["programs"] == []


def test_program_crud_and_duplicate(client, prog):
    r = client.patch(f"/api/programs/{prog['id']}", json={"name": "Renommé", "spec": "notes", "chat": [{"role": "user", "content": "yo"}]}).json()
    assert r["name"] == "Renommé" and r["spec"] == "notes" and r["chat"][0]["content"] == "yo"
    assert client.post("/api/programs", json={"name": "x", "vendor": "abb"}).status_code == 422
    d = client.post(f"/api/programs/{prog['id']}/duplicate").json()
    assert d["name"].endswith("(copie)") and d["content"] == r["content"]
    assert client.delete(f"/api/programs/{prog['id']}").status_code == 204
    assert client.get(f"/api/programs/{prog['id']}").status_code == 404


def test_ladder_and_validate_endpoints(client):
    r = client.post("/api/ladder", json={"code": "XIC(a)OTE(b);"}).json()
    assert r["rungs"][0]["tree"]["items"][1]["kind"] == "coil"
    v = client.post("/api/validate", json={"vendor": "rockwell", "content": {"tags": [], "routines": [{"name": "M", "language": "RLL", "code": "XIC(a"}]}}).json()
    assert v[0]["level"] == "error"


def test_export_targets_and_errors(client, prog):
    assert {t["id"] for t in client.get("/api/export/targets").json()} == set(TARGETS)
    r = client.get(f"/api/programs/{prog['id']}/export/l5x?revision=33.00")
    assert r.status_code == 200 and 'filename="Demo.L5X"' in r.headers["content-disposition"] and b'SoftwareRevision="33.00"' in r.content
    assert b"TYPE,SCOPE,NAME" in client.get(f"/api/programs/{prog['id']}/export/rockwell-csv").content
    assert client.get(f"/api/programs/{prog['id']}/export/csv").content.startswith("﻿name".encode())
    assert client.get(f"/api/programs/{prog['id']}/export/scl").status_code == 400  # mauvais fabricant
    assert client.get(f"/api/programs/{prog['id']}/export/nope").status_code == 400
    bad = client.post("/api/programs", json={"name": "Bad", "content": {"tags": [{"name": "1x"}], "routines": []}}).json()
    assert client.get(f"/api/programs/{bad['id']}/export/l5x").status_code == 422  # erreurs bloquantes


def test_import_l5x_roundtrip(client, prog):
    l5x = client.get(f"/api/programs/{prog['id']}/export/l5x").content
    r = client.post("/api/import/l5x", files={"file": ("Demo.L5X", l5x, "application/xml")})
    assert r.status_code == 201 and r.json()["tags"] == 4 and r.json()["routines"] == 1
    imported = client.get(f"/api/programs/{r.json()['id']}").json()
    assert imported["content"]["routines"][0]["code"].startswith("// seal-in")
    assert client.post("/api/import/l5x", files={"file": ("x.L5X", b"junk", "application/xml")}).status_code == 400


def test_samples_all_valid_and_exportable(client):
    assert client.post("/api/samples").status_code == 201
    programs = client.get("/api/tree").json()["programs"]
    assert len(programs) == 5
    for p in programs:
        issues = client.post("/api/validate", json={"vendor": p["vendor"], "content": client.get(f"/api/programs/{p['id']}").json()["content"]}).json()
        assert not [i for i in issues if i["level"] == "error"], (p["name"], issues)
        target = {"rockwell": "l5x", "siemens": "scl", "schneider": "plcopen"}[p["vendor"]]
        assert client.get(f"/api/programs/{p['id']}/export/{target}").status_code == 200


def test_settings_secret_never_returned(client):
    r = client.put("/api/settings", json={"values": {"ai_provider": "openai", "ai_api_key": "sk-secret", "ai_model": "m", "bogus": "x"}}).json()
    assert r["settings"]["has_api_key"] is True and "ai_api_key" not in r["settings"] and "sk-secret" not in json.dumps(r)
    r = client.put("/api/settings", json={"values": {"ai_api_key": "", "ai_model": "m2"}}).json()  # clé vide = conservée
    assert r["settings"]["has_api_key"] is True and r["settings"]["ai_model"] == "m2"
    assert client.put("/api/settings", json={"values": {}, "clear_api_key": True}).json()["settings"]["has_api_key"] is False


def test_target_version_drives_export(client):
    body = {"name": "V", "vendor": "rockwell", "plc_model": "1756-L83E", "plc_version": "v34",
            "content": {"tags": [{"name": "A", "data_type": "BOOL"}, {"name": "B", "data_type": "BOOL"}],
                        "routines": [{"name": "Main", "language": "RLL", "is_main": True, "code": "XIC(A)OTE(B);"}]}}
    p = client.post("/api/programs", json=body).json()
    assert p["plc_version"] == "v34" and client.get(f"/api/programs/{p['id']}").json()["plc_model"] == "1756-L83E"
    assert 'SoftwareRevision="34.00"' in client.get(f"/api/programs/{p['id']}/export/l5x").text
    assert 'SoftwareRevision="30.00"' in client.get(f"/api/programs/{p['id']}/export/l5x?revision=30.00").text
    client.patch(f"/api/programs/{p['id']}", json={"vendor": "siemens", "plc_version": "V18", "plc_model": "S7-1500"})
    assert client.get(f"/api/programs/{p['id']}/export/scl").text.startswith("// Cible déclarée : S7-1500 · V18")
    assert "<!-- Cible déclarée : S7-1500 · V18 -->" in client.get(f"/api/programs/{p['id']}/export/plcopen").text
