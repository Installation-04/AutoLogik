"""Workflow executor: runs steps sequentially with retries, templating, secret masking and cancellation."""
import json
import smtplib
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urljoin

import httpx

from backend import config
from backend.engine import expressions as expr
from backend.engine.net import check_url

STEP_TYPES = ("http_request", "log", "condition", "transform", "notification", "wait", "email")
MASK = "***"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowExecutor:
    def __init__(self, allow_private_urls: Optional[bool] = None, transport: Optional[httpx.BaseTransport] = None):
        self.allow_private_urls = allow_private_urls
        self._transport = transport  # injectable for tests
        self._handlers: Dict[str, Callable[[Dict, Dict], Dict]] = {
            "http_request": self._http_request,
            "log": self._log,
            "condition": self._condition,
            "transform": self._transform,
            "notification": self._notification,
            "wait": self._wait,
            "email": self._email,
        }
        self._cancel_check: Callable[[], bool] = lambda: False

    # ── Main loop ─────────────────────────────────────────────────────────────

    def execute(
        self,
        workflow_data: Dict,
        input_data: Optional[Dict] = None,
        variables: Optional[Dict[str, str]] = None,
        secret_keys: Optional[set] = None,
        on_step: Optional[Callable[[List[Dict]], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Dict:
        self._cancel_check = cancel_check or (lambda: False)
        variables = variables or {}
        secret_values = [variables[k] for k in (secret_keys or set()) if variables.get(k)]
        context: Dict[str, Any] = {"input": input_data or {}, "steps": {}, "vars": dict(variables)}
        step_results: List[Dict] = []
        final_status = "success"

        def mask(value: Any) -> Any:
            if not secret_values:
                return value
            text = json.dumps(value, default=str)
            for s in secret_values:
                text = text.replace(json.dumps(s)[1:-1], MASK)
            return json.loads(text)

        for index, step in enumerate(workflow_data.get("steps", [])):
            if self._cancel_check():
                final_status = "cancelled"
                break

            step_id = step.get("id") or f"step-{index + 1}"
            step_type = step.get("type", "log")
            result: Dict[str, Any] = {
                "step_id": step_id,
                "step_name": step.get("name", "Unnamed Step"),
                "step_type": step_type,
                "status": "running",
                "started_at": _now().isoformat(),
                "completed_at": None,
                "duration_ms": None,
                "output": None,
                "error": None,
                "attempts": 0,
            }

            if step.get("enabled", True) is False:
                result.update(status="skipped", completed_at=_now().isoformat(), duration_ms=0)
                step_results.append(result)
                self._notify(on_step, step_results)
                continue

            handler = self._handlers.get(step_type)
            if handler is None:
                result.update(status="failed", error=f"Unknown step type: {step_type}")
                step_results.append(result)
                final_status = "failed"
                break

            step_results.append(result)
            self._notify(on_step, step_results)

            retries = max(0, min(int(step.get("retries", 0) or 0), 5))
            delay_ms = max(0, min(int(step.get("retry_delay_ms", 1000) or 0), 30_000))
            started = time.monotonic()
            error: Optional[str] = None
            output: Optional[Dict] = None

            for attempt in range(1, retries + 2):
                result["attempts"] = attempt
                try:
                    output = handler(step.get("config", {}) or {}, context)
                    error = None
                    break
                except Exception as exc:  # noqa: BLE001 - surface any step error
                    error = str(exc) or exc.__class__.__name__
                    if attempt <= retries and not self._cancel_check():
                        self._sleep(delay_ms / 1000)

            result["completed_at"] = _now().isoformat()
            result["duration_ms"] = int((time.monotonic() - started) * 1000)

            if error is not None:
                result.update(status="failed", error=mask(error))
                if step.get("continue_on_error"):
                    context["steps"][step_id] = {"error": result["error"]}
                    self._notify(on_step, step_results)
                    continue
                final_status = "failed"
                self._notify(on_step, step_results)
                break

            result.update(status="success", output=mask(output))
            context["steps"][step_id] = output  # raw (unmasked) value stays available to later steps

            if step_type == "condition" and not output.get("result"):
                if (step.get("config", {}) or {}).get("on_false", "stop") == "stop":
                    result["status"] = "condition_false"
                    final_status = "stopped"
                    self._notify(on_step, step_results)
                    break
            self._notify(on_step, step_results)

        if final_status == "success" and self._cancel_check():
            final_status = "cancelled"
        return {"status": final_status, "step_results": step_results, "context": {"input": context["input"], "steps": mask(context["steps"])}}

    @staticmethod
    def _notify(cb: Optional[Callable[[List[Dict]], None]], results: List[Dict]) -> None:
        if cb:
            cb(results)

    def _sleep(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self._cancel_check():
            time.sleep(min(0.1, max(0.0, end - time.monotonic())))

    # ── Step handlers ─────────────────────────────────────────────────────────

    def _http_request(self, config_: Dict, context: Dict) -> Dict:
        cfg = expr.resolve(config_, context)
        url = expr.to_text(cfg.get("url"))
        if not url:
            raise ValueError("URL is required for http_request step")
        method = expr.to_text(cfg.get("method") or "GET").upper()
        headers = {str(k): expr.to_text(v) for k, v in (cfg.get("headers") or {}).items()}
        body = cfg.get("body")
        timeout = max(1.0, min(float(cfg.get("timeout") or 30), 120.0))
        kwargs: Dict[str, Any] = {"headers": headers}
        if isinstance(body, (dict, list)):
            kwargs["json"] = body
        elif body not in (None, ""):
            kwargs["content"] = expr.to_text(body).encode()

        with httpx.Client(timeout=timeout, follow_redirects=False, transport=self._transport) as client:
            for _ in range(6):  # follow up to 5 redirects, re-validating every hop (SSRF)
                check_url(url, self.allow_private_urls)
                with client.stream(method, url, **kwargs) as response:
                    if response.is_redirect and response.headers.get("location"):
                        url = urljoin(url, response.headers["location"])
                        if response.status_code in (301, 302, 303):
                            method = "GET"
                            kwargs.pop("json", None)
                            kwargs.pop("content", None)
                        continue
                    chunks, size, truncated = [], 0, False
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > config.MAX_RESPONSE_BYTES:
                            truncated = True
                            break
                        chunks.append(chunk)
                    raw = b"".join(chunks)
                    text = raw.decode(response.encoding or "utf-8", errors="replace")
                    try:
                        resp_body: Any = json.loads(text)
                    except ValueError:
                        resp_body = text
                    out = {
                        "status_code": response.status_code,
                        "ok": response.is_success,
                        "headers": dict(response.headers),
                        "body": resp_body,
                        "url": str(response.url),
                        "truncated": truncated,
                    }
                    if cfg.get("fail_on_error") and not response.is_success:
                        raise ValueError(f"HTTP {response.status_code} from {url}")
                    return out
        raise ValueError("Too many redirects")

    def _log(self, config_: Dict, context: Dict) -> Dict:
        return {
            "message": expr.to_text(expr.resolve(config_.get("message", ""), context)),
            "level": config_.get("level", "info"),
            "logged_at": _now().isoformat(),
        }

    def _condition(self, config_: Dict, context: Dict) -> Dict:
        expression = config_.get("expression", "true")
        return {"expression": expression, "result": expr.evaluate(expression, context)}

    def _transform(self, config_: Dict, context: Dict) -> Dict:
        data: Dict[str, Any] = {}
        for op in config_.get("operations", []):
            kind = op.get("type")
            if kind == "set":
                data[op["key"]] = expr.resolve(op.get("value", ""), context)
            elif kind == "extract":
                data[op.get("target", "result")] = expr.lookup(context, op.get("source", ""))
            else:
                raise ValueError(f"Unknown transform operation: {kind}")
        return {"transformed": data}

    def _notification(self, config_: Dict, context: Dict) -> Dict:
        cfg = expr.resolve(config_, context)
        title = expr.to_text(cfg.get("title") or "AutoLogik")
        message = expr.to_text(cfg.get("message"))
        out = {"sent": True, "channel": cfg.get("channel", "default"), "title": title, "message": message, "sent_at": _now().isoformat()}
        url = expr.to_text(cfg.get("webhook_url"))
        if url:  # Slack/Teams/Discord-style incoming webhook
            check_url(url, self.allow_private_urls)
            with httpx.Client(timeout=15, follow_redirects=False, transport=self._transport) as client:
                resp = client.post(url, json={"text": f"*{title}*\n{message}", "content": f"**{title}**\n{message}", "title": title, "message": message})
            out["delivery_status"] = resp.status_code
            if resp.status_code >= 400:
                raise ValueError(f"Notification webhook returned HTTP {resp.status_code}")
        return out

    def _wait(self, config_: Dict, context: Dict) -> Dict:
        ms = max(0, min(int(config_.get("duration_ms", 1000)), 30_000))
        self._sleep(ms / 1000)
        return {"waited_ms": ms}

    def _email(self, config_: Dict, context: Dict) -> Dict:
        if not config.SMTP_HOST:
            raise ValueError("SMTP is not configured (set AUTOLOGIK_SMTP_HOST, ...)")
        cfg = expr.resolve(config_, context)
        to = expr.to_text(cfg.get("to"))
        if not to:
            raise ValueError("'to' is required for email step")
        msg = EmailMessage()
        msg["From"], msg["To"] = config.SMTP_FROM or config.SMTP_USER, to
        msg["Subject"] = expr.to_text(cfg.get("subject") or "AutoLogik")
        msg.set_content(expr.to_text(cfg.get("body")))
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as smtp:
            smtp.starttls()
            if config.SMTP_USER:
                smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(msg)
        return {"sent": True, "to": to, "subject": msg["Subject"]}
