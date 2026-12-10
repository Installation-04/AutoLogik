import time
from datetime import datetime, timezone

from backend import cron
from backend.scheduler import scheduler


def wf_payload(**kw):
    base = {"name": "t", "steps": [{"id": "s1", "name": "log", "type": "log", "config": {"message": "hi {{input.who}}"}}]}
    base.update(kw)
    return base


def test_auth_flow(client):
    assert client.get("/api/auth/status").json() == {"auth_enabled": True, "setup_required": True}
    assert client.get("/api/workflows/").status_code == 401
    r = client.post("/api/auth/setup", json={"username": "admin", "password": "supersecret1"})
    token = r.json()["access_token"]
    assert client.post("/api/auth/setup", json={"username": "x" * 5, "password": "supersecret1"}).status_code == 409
    assert client.get("/api/workflows/", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.get("/api/workflows/", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "admin", "password": "wrongwrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "admin", "password": "supersecret1"}).status_code == 200


def test_login_rate_limit(client):
    client.post("/api/auth/setup", json={"username": "admin", "password": "supersecret1"})
    codes = [client.post("/api/auth/login", json={"username": "admin", "password": "badbadbad"}).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_workflow_crud_and_run(auth):
    r = auth.post("/api/workflows/", json=wf_payload())
    assert r.status_code == 201
    wid = r.json()["id"]
    run = auth.post(f"/api/workflows/{wid}/run", json={"input_data": {"who": "Zoé"}}).json()
    assert run["status"] == "success"
    assert run["step_results"][0]["output"]["message"] == "hi Zoé"
    assert run["created_at"].endswith("Z")  # explicit UTC for the browser
    wf = auth.get(f"/api/workflows/{wid}").json()
    assert wf["execution_count"] == 1 and wf["last_execution_status"] == "success"
    assert auth.get("/api/workflows/").json()[0]["execution_count"] == 1
    assert auth.put(f"/api/workflows/{wid}", json={"name": "renamed"}).json()["name"] == "renamed"
    assert auth.patch(f"/api/workflows/{wid}/toggle").json()["is_active"] is False
    assert auth.post(f"/api/workflows/{wid}/run").status_code == 400
    assert auth.delete(f"/api/workflows/{wid}").status_code == 204
    assert auth.get(f"/api/workflows/{wid}").status_code == 404


def test_validation(auth):
    bad_type = wf_payload(steps=[{"id": "a", "type": "rm_rf", "config": {}}])
    assert auth.post("/api/workflows/", json=bad_type).status_code == 422
    dup = wf_payload(steps=[{"id": "a", "type": "log"}, {"id": "a", "type": "log"}])
    assert auth.post("/api/workflows/", json=dup).status_code == 422
    assert auth.post("/api/workflows/", json=wf_payload(trigger_type="schedule", trigger_config={"cron": "nope"})).status_code == 422
    assert auth.post("/api/workflows/", json=wf_payload(trigger_type="schedule", trigger_config={"cron": "*/5 * * * *"})).status_code == 201
    wid = auth.post("/api/workflows/", json=wf_payload()).json()["id"]
    assert auth.put(f"/api/workflows/{wid}", json={"trigger_type": "schedule", "trigger_config": {"cron": "x"}}).status_code == 422


def test_webhook_trigger(auth):
    wf = auth.post("/api/workflows/", json=wf_payload(trigger_type="webhook")).json()
    path = wf["webhook_path"]
    assert path and path.startswith(f"/api/hooks/{wf['id']}/")
    anon = auth.__class__(auth.app)  # no Authorization header: hooks are public
    r = anon.post(path + "?wait=true", json={"who": "hook"})
    assert r.status_code == 202 and r.json()["status"] == "success"
    ex = auth.get(f"/api/executions/{r.json()['execution_id']}").json()
    assert ex["trigger"] == "webhook" and ex["input_data"]["body"] == {"who": "hook"}
    assert "authorization" not in ex["input_data"]["headers"]
    assert anon.post(f"/api/hooks/{wf['id']}/wrong-token").status_code == 404
    rotated = auth.post(f"/api/workflows/{wf['id']}/webhook/rotate").json()["webhook_path"]
    assert rotated != path and anon.post(path).status_code == 404 and anon.post(rotated).status_code == 202
    manual = auth.post("/api/workflows/", json=wf_payload()).json()
    assert manual["webhook_path"] is None


def test_variables_masking_and_use(auth):
    assert auth.put("/api/variables/API_TOKEN", json={"value": "tok-123", "is_secret": True}).json()["value"] == "********"
    assert auth.put("/api/variables/REGION", json={"value": "ca", "is_secret": False}).json()["value"] == "ca"
    assert auth.put("/api/variables/bad-key", json={"value": "x"}).status_code == 422
    # re-saving a secret without a value keeps it
    auth.put("/api/variables/API_TOKEN", json={"is_secret": True})
    wid = auth.post("/api/workflows/", json=wf_payload(steps=[
        {"id": "s", "type": "log", "config": {"message": "{{vars.REGION}}/{{vars.API_TOKEN}}"}}])).json()["id"]
    run = auth.post(f"/api/workflows/{wid}/run").json()
    assert run["step_results"][0]["output"]["message"] == "ca/***"
    assert "tok-123" not in str(run)
    assert auth.delete("/api/variables/REGION").status_code == 204


def test_async_run_cancel_retry_and_filters(auth):
    wid = auth.post("/api/workflows/", json=wf_payload(steps=[
        {"id": "w", "type": "wait", "config": {"duration_ms": 5000}}, {"id": "l", "type": "log"}])).json()["id"]
    ex = auth.post(f"/api/workflows/{wid}/run?wait=false").json()
    assert ex["status"] in ("pending", "running")
    time.sleep(0.4)
    assert auth.post(f"/api/executions/{ex['id']}/cancel").status_code == 200
    for _ in range(50):
        cur = auth.get(f"/api/executions/{ex['id']}").json()
        if cur["status"] == "cancelled":
            break
        time.sleep(0.1)
    assert cur["status"] == "cancelled" and len(cur["step_results"]) == 1
    assert auth.post(f"/api/executions/{ex['id']}/cancel").status_code == 409
    assert [e["id"] for e in auth.get("/api/executions/?status=cancelled").json()] == [ex["id"]]
    assert auth.get("/api/executions/?status=success").json() == []
    assert auth.post(f"/api/executions/{ex['id']}/retry").status_code == 202
    assert auth.delete(f"/api/executions/{ex['id']}").status_code == 204


def test_stats_templates_duplicate_export(auth):
    wid = auth.post("/api/workflows/", json=wf_payload()).json()["id"]
    auth.post(f"/api/workflows/{wid}/run")
    s = auth.get("/api/stats/").json()
    assert s["executions_total"] == 1 and s["success_rate"] == 100.0 and len(s["daily"]) == 7
    assert sum(d["success"] for d in s["daily"]) == 1
    tpls = auth.get("/api/templates/").json()
    assert tpls and all(auth.post("/api/workflows/", json={k: t[k] for k in ("name", "description", "trigger_type", "trigger_config", "steps")}).status_code == 201 for t in tpls)
    dup = auth.post(f"/api/workflows/{wid}/duplicate").json()
    assert dup["name"].endswith("(copy)") and dup["is_active"] is False
    assert auth.get(f"/api/workflows/{wid}/export").json()["steps"][0]["id"] == "s1"


def test_cron_matching():
    c = cron.Cron("*/15 9-17 * * 1-5")
    assert c.matches(datetime(2026, 12, 10, 9, 30))  # Thursday
    assert not c.matches(datetime(2026, 12, 10, 9, 31))
    assert not c.matches(datetime(2026, 12, 12, 9, 30))  # Saturday
    assert cron.Cron("0 0 * * 7").matches(datetime(2026, 12, 13, 0, 0))  # Sunday as 7
    for bad in ["* * * *", "60 * * * *", "*/0 * * * *", "a b c d e"]:
        try:
            cron.Cron(bad)
            raise AssertionError(bad)
        except ValueError:
            pass


def test_scheduler_fires_once_per_minute(auth):
    wid = auth.post("/api/workflows/", json=wf_payload(trigger_type="schedule", trigger_config={"cron": "30 14 * * *", "timezone": "America/Toronto"})).json()["id"]
    scheduler._last_fired.clear()
    at = datetime(2026, 12, 10, 19, 30, 5, tzinfo=timezone.utc)  # 14:30 in Toronto (EST)
    assert scheduler.tick(at) == 1
    assert scheduler.tick(at) == 0  # same minute: no double fire
    assert scheduler.tick(datetime(2026, 12, 10, 14, 30, tzinfo=timezone.utc)) == 0  # 09:30 Toronto
    time.sleep(0.5)
    execs = auth.get(f"/api/workflows/{wid}/executions").json()
    assert len(execs) == 1 and execs[0]["trigger"] == "schedule"


def test_auth_can_be_disabled(client, monkeypatch):
    from backend import config

    monkeypatch.setattr(config, "AUTH_ENABLED", False)
    assert client.get("/api/workflows/").status_code == 200
