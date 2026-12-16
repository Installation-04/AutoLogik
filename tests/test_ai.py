import json

import httpx
import pytest

from backend.ai import generate
from backend.ai.providers import AIConfig, AIError, chat, list_models
from backend.plc.ir import ProgramContent

GOOD = {"message": "Fait.", "program": {"tags": [{"name": "Start"}, {"name": "Motor"}],
        "routines": [{"name": "Main", "language": "RLL", "code": "XIC(Start)OTE(Motor);"}]}}


def test_extract_json_variants():
    assert generate.extract_json("```json\n" + json.dumps(GOOD) + "\n```")["message"] == "Fait."
    assert generate.extract_json("Voici : " + json.dumps(GOOD) + " bonne chance")["program"]["tags"][0]["name"] == "Start"
    with pytest.raises(ValueError):
        generate.extract_json("pas de json")


def test_system_prompt_per_vendor_and_conventions():
    assert "Logix" in generate.build_system("rockwell") and "SCL" in generate.build_system("siemens")
    assert "prefix Tag with X_" in generate.build_system("schneider", "prefix Tag with X_")


def fake(monkeypatch, replies):
    calls = []

    def _chat(cfg, system, messages, transport=None):
        calls.append(messages)
        return replies[min(len(calls) - 1, len(replies) - 1)]

    monkeypatch.setattr(generate, "chat", _chat)
    monkeypatch.setattr("backend.ai.review.chat", _chat)
    return calls


def test_generate_ok(monkeypatch):
    calls = fake(monkeypatch, [json.dumps(GOOD)])
    r = generate.run(AIConfig(model="m"), "rockwell", ProgramContent(), [], "fais un moteur")
    assert r["repaired"] is False and r["program"]["routines"][0]["is_main"] and len(calls) == 1
    assert "empty" in calls[0][-1]["content"]


def test_generate_repairs_invalid_json_then_static_errors(monkeypatch):
    bad_static = {"message": "x", "program": {"tags": [{"name": "Start"}], "routines": [{"name": "Main", "language": "RLL", "code": "XIC(Start"}]}}
    calls = fake(monkeypatch, ["désolé, voici du texte", json.dumps(bad_static), json.dumps(GOOD)])
    r = generate.run(AIConfig(model="m"), "rockwell", ProgramContent(), [], "x")
    assert len(calls) == 3 and r["repaired"] is True and not [i for i in r["issues"] if i["level"] == "error"]


def test_generate_gives_up_on_garbage(monkeypatch):
    fake(monkeypatch, ["nope"])
    with pytest.raises(AIError):
        generate.run(AIConfig(model="m"), "rockwell", ProgramContent(), [], "x")


def test_generate_endpoint(client, prog, monkeypatch):
    fake(monkeypatch, [json.dumps(GOOD)])
    r = client.post(f"/api/programs/{prog['id']}/generate", json={"prompt": "ajoute un moteur"})
    assert r.status_code == 200 and r.json()["program"]["tags"][1]["name"] == "Motor"
    assert client.get(f"/api/programs/{prog['id']}").json()["content"]["tags"][0]["name"] == "Start"  # rien d'écrit sans « Appliquer »

    def boom(*a, **k):
        raise AIError("hors ligne")

    monkeypatch.setattr(generate, "chat", boom)
    r = client.post(f"/api/programs/{prog['id']}/generate", json={"prompt": "encore"})
    assert r.status_code == 502 and "hors ligne" in r.json()["detail"]


def test_provider_openai_compatible_and_ollama_and_anthropic():
    seen = {}

    def handler(req: httpx.Request):
        seen[req.url.path] = (dict(req.headers), json.loads(req.content or b"{}"))
        p = req.url.path
        if p.endswith("/chat/completions"):
            return httpx.Response(200, json={"choices": [{"message": {"content": "A"}}]})
        if p == "/api/chat":
            return httpx.Response(200, json={"message": {"content": "O"}})
        if p == "/v1/messages":
            return httpx.Response(200, json={"content": [{"type": "text", "text": "C"}]})
        if p == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5-coder:7b"}, {"name": "llama3"}]})
        if p.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gpt-x"}, {"id": "models/gem"}]})
        return httpx.Response(404, json={"error": {"message": "nope"}})

    t = httpx.MockTransport(handler)
    msgs = [{"role": "user", "content": "hi"}]
    assert chat(AIConfig("openai", "https://api.example/v1", "KEY", "m"), "sys", msgs, t) == "A"
    assert seen["/v1/chat/completions"][0]["authorization"] == "Bearer KEY"
    assert seen["/v1/chat/completions"][1]["messages"][0] == {"role": "system", "content": "sys"}
    assert chat(AIConfig("ollama", "http://localhost:11434", "", "m"), "sys", msgs, t) == "O"
    assert chat(AIConfig("anthropic", "https://api.anthropic.com", "AK", "m"), "sys", msgs, t) == "C"
    assert seen["/v1/messages"][0]["x-api-key"] == "AK" and seen["/v1/messages"][1]["system"] == "sys"
    assert list_models(AIConfig("ollama", "http://localhost:11434"), t) == ["llama3", "qwen2.5-coder:7b"]
    assert list_models(AIConfig("openai", "https://x/v1", "k"), t) == ["gem", "gpt-x"]


def test_provider_errors_are_friendly():
    t = httpx.MockTransport(lambda r: httpx.Response(401, json={"error": {"message": "bad key"}}))
    with pytest.raises(AIError, match="Clé API"):
        chat(AIConfig("openai", "https://x/v1", "k", "m"), "s", [], t)
    with pytest.raises(AIError, match="modèle"):
        chat(AIConfig("openai", "https://x/v1", "k", ""), "s", [])

    def refuse(req):
        raise httpx.ConnectError("refused")

    with pytest.raises(AIError, match="Connexion impossible"):
        chat(AIConfig("ollama", "http://localhost:1", "", "m"), "s", [], httpx.MockTransport(refuse))


def test_scope_routine_merges_without_losing_the_rest(monkeypatch):
    current = ProgramContent.model_validate({
        "tags": [{"name": "Start"}, {"name": "Motor"}],
        "routines": [{"name": "Main", "language": "RLL", "is_main": True, "code": "XIC(Start)OTE(Motor);"}]})
    part = {"message": "ok", "program": {"tags": [{"name": "Lamp"}], "routines": [
        {"name": "Voyants", "language": "RLL", "code": "XIC(Motor)OTE(Lamp);"}]}}
    calls = fake(monkeypatch, [json.dumps(part)])
    r = generate.run(AIConfig(model="m"), "rockwell", current, [], "ajoute les voyants", scope="routine")
    names = [(x["name"], x["is_main"]) for x in r["program"]["routines"]]
    assert names == [("Main", True), ("Voyants", False)] and [t["name"] for t in r["program"]["tags"]] == ["Start", "Motor", "Lamp"]
    assert "SCOPE: work on ONE new routine" in calls[0][-1]["content"]
    assert not [i for i in r["issues"] if i["level"] == "error"]


def test_scope_routine_replaces_target_keeps_main_flag(monkeypatch):
    current = ProgramContent.model_validate({
        "tags": [{"name": "A"}, {"name": "B"}],
        "routines": [{"name": "Main", "language": "ST", "is_main": True, "code": "B := A;"}, {"name": "Aux", "language": "ST", "code": "B := FALSE;"}]})
    part = {"message": "", "program": {"routines": [{"name": "main", "language": "ST", "code": "B := NOT A;"}]}}
    fake(monkeypatch, [json.dumps(part)])
    r = generate.run(AIConfig(model="m"), "siemens", current, [], "inverse", scope="routine", target="Main")
    rs = {x["name"]: x for x in r["program"]["routines"]}
    assert len(rs) == 2 and rs["main"]["code"] == "B := NOT A;" and rs["main"]["is_main"] and not rs["Aux"]["is_main"]


def test_scope_aoi_adds_aoi_and_instance(monkeypatch):
    part = {"message": "", "program": {"tags": [{"name": "P1", "data_type": "Pump"}], "aois": [{
        "name": "Pump", "parameters": [{"name": "Cmd"}, {"name": "Run", "usage": "output"}],
        "routines": [{"name": "Logic", "language": "RLL", "is_main": True, "code": "XIC(Cmd)OTE(Run);"}]}]}}
    fake(monkeypatch, [json.dumps(part)])
    cur = ProgramContent.model_validate({"tags": [{"name": "X"}], "routines": [{"name": "Main", "language": "ST", "code": "X := TRUE;"}]})
    r = generate.run(AIConfig(model="m"), "rockwell", cur, [], "fais une AOI pompe", scope="aoi")
    assert [a["name"] for a in r["program"]["aois"]] == ["Pump"] and len(r["program"]["routines"]) == 1


def _docx_bytes(paragraphs):
    import io
    import zipfile
    body = "".join(f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in paragraphs)
    xml = f'<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


def test_static_analysis_findings(client):
    content = {"tags": [{"name": "Start"}, {"name": "Motor"}, {"name": "Orphan"}, {"name": "Latch"}],
               "routines": [{"name": "Main", "language": "RLL", "is_main": True, "code": "XIC(Start)OTE(Motor);\nXIC(Start)OTL(Latch);"},
                            {"name": "Other", "language": "ST", "code": "Motor := TRUE;"},
                            {"name": "Unused", "language": "RLL", "code": "XIC(Start)OTE(Ghost);"}]}
    p = client.post("/api/programs", json={"name": "A", "vendor": "rockwell", "content": content}).json()
    r = client.post(f"/api/programs/{p['id']}/analyze", json={}).json()
    kinds = {(f["kind"], f["where"]) for f in r["findings"]}
    assert ("unused", "Tag Orphan") in kinds and ("multi_writer", "Tag Motor") in kinds
    assert ("latch_never_reset", "Tag Latch") in kinds and ("routine_not_called", "Routine Unused") in kinds
    assert any(f["kind"] == "undeclared" and "Ghost" in f["message"] for f in r["findings"])
    assert r["stats"]["routines"] == 3 and r["review"] is None
    row = next(x for x in r["xref"] if x["name"] == "Motor")
    assert row["writes"] == 2 and row["reads"] == 0


def test_ai_review_and_quote(client, monkeypatch):
    p = client.post("/api/programs", json={"name": "A", "vendor": "siemens", "plc_version": "V18",
                                           "content": {"tags": [{"name": "A"}], "routines": [{"name": "Main", "language": "ST", "code": "A := TRUE;"}]}}).json()
    calls = fake(monkeypatch, ["## Résumé\nOK", json.dumps({"summary": "Pompe", "questions": ["Quel moteur ?"],
                                                       "tags": [{"name": "Pump1_Run", "data_type": "BOOL", "direction": "output"}, {"name": "bad name"}]})])
    r = client.post(f"/api/programs/{p['id']}/analyze", json={"ai": True, "focus": "safety"}).json()
    assert r["review"].startswith("## Résumé") and "safety" in calls[0][-1]["content"].lower() and "V18" in calls[0][-1]["content"]
    q = client.post(f"/api/programs/{p['id']}/quote/analyze", json={"text": "Pompe de 5 HP avec arrêt d'urgence"}).json()
    assert [t["name"] for t in q["tags"]] == ["Pump1_Run"] and q["questions"] == ["Quel moteur ?"]
    assert client.post(f"/api/programs/{p['id']}/quote/analyze", json={"text": "  "}).status_code == 502


def test_document_extract(client):
    r = client.post("/api/documents/extract", files={"file": ("devis.docx", _docx_bytes(["Devis 123", "Convoyeur 2 moteurs"]))})
    assert r.status_code == 200 and "Convoyeur 2 moteurs" in r.json()["text"]
    assert client.post("/api/documents/extract", files={"file": ("a.txt", "héhé".encode("cp1252"))}).json()["text"] == "héhé"
    assert client.post("/api/documents/extract", files={"file": ("a.exe", b"MZ")}).status_code == 422
    assert client.post("/api/documents/extract", files={"file": ("a.pdf", b"not a pdf")}).status_code == 422
