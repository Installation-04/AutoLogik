import httpx
import pytest

from backend.engine import expressions as ex
from backend.engine.executor import WorkflowExecutor
from backend.engine.net import check_url


def test_templates_keep_native_types_and_missing_is_empty():
    ctx = {"input": {"n": 3, "who": "Zoé"}, "steps": {"a-1": {"items": [{"id": 7}]}}}
    assert ex.resolve("{{input.n}}", ctx) == 3
    assert ex.resolve("Hi {{input.who}}!", ctx) == "Hi Zoé!"
    assert ex.resolve("{{steps.a-1.items.0.id}}", ctx) == 7
    assert ex.resolve("[{{nope.x}}]", ctx) == "[]"


@pytest.mark.parametrize(
    "expression,expected",
    [
        ("{{input.code}} == 200", True),
        ("{{input.code}} >= 500", False),
        ("{{input.code_s}} == 200", True),  # numeric string vs number
        ("{{input.name}} == 'bob' and {{input.code}} < 300", True),
        ("contains({{input.name}}, 'ob')", True),
        ("{{input.name}} in ['bob', 'al']", True),
        ("not empty({{input.name}})", True),
        ("empty({{input.missing}})", True),
        ("true", True),
        ("1 + 2 * 3 == 7", True),
    ],
)
def test_expressions(expression, expected):
    ctx = {"input": {"code": 200, "code_s": "200", "name": "bob"}}
    assert ex.evaluate(expression, ctx) is expected


@pytest.mark.parametrize("bad", ["__import__('os').system('id')", "().__class__", "open('x')", "foo", "[x for x in y]"])
def test_expressions_reject_unsafe(bad):
    with pytest.raises(ValueError):
        ex.evaluate(bad, {})


def test_ssrf_blocks_private_targets():
    for url in ["http://127.0.0.1/", "http://169.254.169.254/latest/meta-data", "http://[::1]/", "http://10.0.0.5/", "file:///etc/passwd", "ftp://example.com"]:
        with pytest.raises(ValueError):
            check_url(url, allow_private=False)
    check_url("http://127.0.0.1/", allow_private=True)


def _executor(handler):
    return WorkflowExecutor(allow_private_urls=True, transport=httpx.MockTransport(handler))


def test_http_condition_pipeline_and_status():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, json={"ok": True, "n": 5})

    wf = {"steps": [
        {"id": "a", "type": "http_request", "config": {"url": "http://svc.test/x"}},
        {"id": "c", "type": "condition", "config": {"expression": "{{steps.a.status_code}} == 200 and {{steps.a.body.n}} > 3"}},
        {"id": "l", "type": "log", "config": {"message": "n={{steps.a.body.n}}"}},
    ]}
    res = _executor(handler).execute(wf)
    assert res["status"] == "success"
    assert res["step_results"][2]["output"]["message"] == "n=5"


def test_condition_false_stops_or_continues():
    wf = {"steps": [
        {"id": "c", "type": "condition", "config": {"expression": "1 == 2"}},
        {"id": "l", "type": "log", "config": {"message": "x"}},
    ]}
    res = WorkflowExecutor().execute(wf)
    assert res["status"] == "stopped" and len(res["step_results"]) == 1
    wf["steps"][0]["config"]["on_false"] = "continue"
    assert WorkflowExecutor().execute(wf)["status"] == "success"


def test_retries_and_continue_on_error():
    attempts = {"n": 0}

    def handler(request):
        attempts["n"] += 1
        return httpx.Response(503) if attempts["n"] < 3 else httpx.Response(200, json={})

    wf = {"steps": [{"id": "a", "type": "http_request", "retries": 2, "retry_delay_ms": 0,
                     "config": {"url": "http://svc.test", "fail_on_error": True}}]}
    res = _executor(handler).execute(wf)
    assert res["status"] == "success" and res["step_results"][0]["attempts"] == 3

    attempts["n"] = -10
    wf["steps"][0]["retries"] = 0
    wf["steps"].append({"id": "b", "type": "log", "config": {"message": "after"}})
    assert _executor(handler).execute(wf)["status"] == "failed"
    wf["steps"][0]["continue_on_error"] = True
    res = _executor(handler).execute(wf)
    assert res["status"] == "success" and res["step_results"][0]["status"] == "failed"


def test_secrets_are_masked_in_results_but_usable_in_requests():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json={"echo": request.headers.get("authorization")})

    wf = {"steps": [{"id": "a", "type": "http_request",
                     "config": {"url": "http://svc.test", "headers": {"Authorization": "Bearer {{vars.TOKEN}}"}}}]}
    res = _executor(handler).execute(wf, variables={"TOKEN": "s3cr3t"}, secret_keys={"TOKEN"})
    assert seen["auth"] == "Bearer s3cr3t"
    assert "s3cr3t" not in str(res)


def test_redirect_to_private_address_is_blocked():
    def handler(request):
        return httpx.Response(302, headers={"location": "http://169.254.169.254/"})

    ex_ = WorkflowExecutor(allow_private_urls=None, transport=httpx.MockTransport(handler))
    # first hop must also pass the check; use a public IP literal to avoid DNS
    res = ex_.execute({"steps": [{"id": "a", "type": "http_request", "config": {"url": "http://93.184.216.34/"}}]})
    assert res["status"] == "failed" and "Blocked" in res["step_results"][0]["error"]


def test_cancel_between_steps():
    flag = {"stop": False}

    def on_step(results):
        if results and results[0]["status"] == "success":
            flag["stop"] = True

    wf = {"steps": [{"id": "a", "type": "log", "config": {}}, {"id": "b", "type": "log", "config": {}}]}
    res = WorkflowExecutor().execute(wf, on_step=on_step, cancel_check=lambda: flag["stop"])
    assert res["status"] == "cancelled" and len(res["step_results"]) == 1


def test_disabled_and_unknown_steps():
    res = WorkflowExecutor().execute({"steps": [{"id": "a", "type": "log", "enabled": False}, {"id": "b", "type": "nope"}]})
    assert [s["status"] for s in res["step_results"]] == ["skipped", "failed"] and res["status"] == "failed"
