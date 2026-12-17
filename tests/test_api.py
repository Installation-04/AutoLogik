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


def test_versions_diff_restore_and_backup(client):
    c1 = {"tags": [{"name": "A"}, {"name": "B"}], "routines": [{"name": "Main", "language": "RLL", "is_main": True, "code": "XIC(A)OTE(B);"}]}
    p = client.post("/api/programs", json={"name": "H", "vendor": "rockwell", "content": c1}).json()
    v = client.post(f"/api/programs/{p['id']}/versions", json={"label": "v1"}).json()
    assert v["tags"] == 2 and not v["auto"]
    c2 = {"tags": [{"name": "A", "description": "start"}, {"name": "C"}],
          "routines": [{"name": "Main", "language": "RLL", "is_main": True, "code": "XIC(A)OTE(C);"}, {"name": "Aux", "language": "ST", "code": "C := A;"}]}
    client.patch(f"/api/programs/{p['id']}", json={"content": c2})
    d = client.get(f"/api/versions/{v['id']}/diff").json()   # v1 -> actuel
    assert d["tags"]["added"] == ["C"] and d["tags"]["removed"] == ["B"] and d["tags"]["changed"][0]["name"] == "A"
    assert {(r["name"], r["status"]) for r in d["routines"]} == {("Main", "changed"), ("Aux", "added")}
    assert "-XIC(A)OTE(B);" not in d["routines"][0]["diff"] or "+XIC(A)OTE(C);" in d["routines"][0]["diff"]
    assert client.post(f"/api/programs/{p['id']}/versions", json={"label": "v1", "content": c1}).json()["tags"] == 2
    r = client.post(f"/api/versions/{v['id']}/restore").json()
    assert [t["name"] for t in r["content"]["tags"]] == ["A", "B"]
    vs = client.get(f"/api/programs/{p['id']}/versions").json()
    assert any(x["auto"] and x["label"] == "Avant restauration" for x in vs)
    assert client.get(f"/api/versions/{v['id']}/diff").json()["identical"]
    # sauvegarde / restauration conserve l'historique
    b = client.post("/api/backups").json()
    client.delete(f"/api/versions/{v['id']}")
    n = len(client.get(f"/api/programs/{p['id']}/versions").json())
    assert client.post(f"/api/backups/{b['name']}/restore").status_code == 200
    assert len(client.get(f"/api/programs/{p['id']}/versions").json()) == n + 1
    client.delete(f"/api/programs/{p['id']}")
    assert client.get(f"/api/programs/{p['id']}/versions").status_code == 404


def test_io_list_import_rename_and_doc(client):
    csv = "Nom;Adresse;Type;Description;E/S\nPB Start;%I0.0;;Bouton marche;DI\nMotor Run;%Q0.0;BOOL;Contacteur;DO\nPT_101;%IW64;;Pression;AI\nPB Start;%I0.1;;doublon;DI\n"
    r = client.post("/api/tags/import", files={"file": ("io.csv", csv.encode())}).json()
    by = {t["name"]: t for t in r["tags"]}
    assert list(by) == ["PB_Start", "Motor_Run", "PT_101"] and r["skipped"] == 1
    assert by["PB_Start"]["direction"] == "input" and by["PB_Start"]["data_type"] == "BOOL" and by["Motor_Run"]["direction"] == "output"
    assert by["PT_101"]["data_type"] == "INT" and any("corrigé" in w for w in r["warnings"])
    assert client.post("/api/tags/import", files={"file": ("x.csv", b"a;b\n1;2\n")}).status_code == 422

    content = {"tags": [{"name": "Start"}, {"name": "Motor"}, {"name": "T1", "data_type": "TIMER"}],
               "routines": [{"name": "Main", "language": "RLL", "is_main": True, "code": "XIC(Start)TON(T1,3000,0);\nXIC(T1.DN)OTE(Motor);"},
                            {"name": "S", "language": "ST", "code": "Motor := Start AND NOT Other; // Start ok\nInst(Start := Start);"}]}
    r = client.post("/api/refactor/rename-tag", json={"content": content, "old": "Start", "new": "PB_Start"}).json()
    codes = [x["code"] for x in r["content"]["routines"]]
    assert r["occurrences"] == 4 and "XIC(PB_Start)" in codes[0] and "Inst(Start := PB_Start)" in codes[1] and r["content"]["tags"][0]["name"] == "PB_Start"
    assert client.post("/api/refactor/rename-tag", json={"content": content, "old": "Start", "new": "Motor"}).status_code == 422
    assert client.post("/api/refactor/rename-tag", json={"content": content, "old": "Start", "new": "1bad"}).status_code == 422
    r = client.post("/api/refactor/rename-tag", json={"content": content, "old": "T1", "new": "Delay"}).json()
    assert "XIC(Delay.DN)" in r["content"]["routines"][0]["code"]

    p = client.post("/api/programs", json={"name": "Doc <1>", "vendor": "rockwell", "description": "d", "spec": "<script>x</script>", "content": content}).json()
    html = client.get(f"/api/programs/{p['id']}/export/doc")
    assert html.status_code == 200 and "<script>x</script>" not in html.text and "&lt;script&gt;" in html.text and "Références croisées" in html.text
    assert "Doc &lt;1&gt;" in html.text


L5X_REF = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<RSLogix5000Content SchemaRevision="1.0" SoftwareRevision="35.00" TargetName="Ref" TargetType="Program" ContainsContext="true" ExportOptions="References NoRawData L5KData DecoratedData Context Dependencies ForceProtectedEncoding AllProjDocTrans">
<Controller Use="Context" Name="C" ProcessorType="1756-L83E" MajorRev="35">
<Programs Use="Context"><Program Use="Target" Name="Ref" MainRoutineName="Main"><Tags Use="Context"><Tag Name="A" TagType="Base" DataType="BOOL" Radix="Decimal" Constant="false" ExternalAccess="Read/Write"/></Tags>
<Routines Use="Context"><Routine Name="Main" Type="RLL"><RLLContent><Rung Number="0" Type="N"><Text><![CDATA[XIC(A)OTE(A);]]></Text></Rung></RLLContent></Routine></Routines></Program></Programs></Controller></RSLogix5000Content>"""


def test_format_reference_flow(client):
    r = client.post("/api/references?vendor=rockwell", files={"file": ("ref.L5X", L5X_REF)})
    assert r.status_code == 201
    ref = r.json()
    assert ref["software_revision"] == "35.00" and ref["kind"] == "l5x" and "/RSLogix5000Content/Controller/Programs/Program/Tags/Tag" in ref["paths"]
    p = client.post("/api/programs", json={"name": "T", "vendor": "rockwell", "content": {"tags": [{"name": "A", "data_type": "BOOL"}], "routines": [{"name": "Main", "language": "RLL", "code": "XIC(A)OTE(A);", "is_main": True}]}}).json()
    client.patch(f"/api/programs/{p['id']}", json={"format_ref": ref["id"]})
    body = client.get(f"/api/programs/{p['id']}/export/l5x").text
    assert 'SoftwareRevision="35.00"' in body and "References NoRawData" in body      # repris de la référence
    chk = client.get(f"/api/programs/{p['id']}/export-check/l5x").json()
    assert chk["available"] and any("MajorRev" in i["text"] or "ProcessorType" in i["text"] for i in chk["items"])
    assert client.get(f"/api/programs/{p['id']}").json()["format_ref"] == ref["id"]
    client.delete(f"/api/references/{ref['id']}")
    assert client.get(f"/api/programs/{p['id']}").json()["format_ref"] == ""


def test_reference_rejects_doctype(client):
    r = client.post("/api/references", files={"file": ("x.xml", b'<!DOCTYPE a [<!ENTITY b "c">]><a/>')})
    assert r.status_code == 422


def test_structured_brief(client):
    p = client.post("/api/programs", json={"name": "B", "vendor": "siemens", "plc_model": "S7-1500", "plc_version": "V18"}).json()
    r = client.post(f"/api/programs/{p['id']}/brief", json={"prompt": "Convoyeur avec un moteur et un détecteur", "attachments": [{"name": "devis.pdf", "text": "Le moteur démarre après 5 s. Arrêt d'urgence NF."}]})
    assert r.status_code == 200
    d = r.json()["brief"]
    assert "## Objectif" in d and "S7-1500 V18" in d and "## Document fourni : devis.pdf" in d and "## Livrable attendu" in d
    assert "Arrêt d'urgence / sécurité" not in " ".join(r.json()["questions"])   # le devis en parle
    assert "Défauts et alarmes" in " ".join(r.json()["questions"])              # absent partout → question
