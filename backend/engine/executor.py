import re
import time
import httpx
from datetime import datetime, timezone
from typing import Any, Dict, List


class WorkflowExecutor:
    def __init__(self):
        self._handlers = {
            "http_request": self._http_request,
            "log": self._log,
            "condition": self._condition,
            "transform": self._transform,
            "notification": self._notification,
            "wait": self._wait,
        }

    def execute(self, workflow_data: Dict, input_data: Dict = None) -> Dict:
        steps = workflow_data.get("steps", [])
        context = {"input": input_data or {}, "steps": {}}
        step_results = []
        final_status = "success"

        for step in steps:
            step_id = step.get("id", "")
            step_name = step.get("name", "Unnamed Step")
            step_type = step.get("type", "log")
            step_config = step.get("config", {})

            started_at = datetime.now(timezone.utc)
            result: Dict[str, Any] = {
                "step_id": step_id,
                "step_name": step_name,
                "step_type": step_type,
                "status": "pending",
                "started_at": started_at.isoformat(),
                "completed_at": None,
                "duration_ms": None,
                "output": None,
                "error": None,
            }

            handler = self._handlers.get(step_type)
            if not handler:
                result["status"] = "failed"
                result["error"] = f"Unknown step type: {step_type}"
                step_results.append(result)
                final_status = "failed"
                break

            try:
                output = handler(step_config, context)
                completed_at = datetime.now(timezone.utc)
                result["status"] = "success"
                result["output"] = output
                result["completed_at"] = completed_at.isoformat()
                result["duration_ms"] = int((completed_at - started_at).total_seconds() * 1000)

                if step_id:
                    context["steps"][step_id] = output

                if step_type == "condition" and not output.get("result"):
                    if step_config.get("on_false", "stop") == "stop":
                        result["status"] = "condition_false"
                        step_results.append(result)
                        final_status = "stopped"
                        break

            except Exception as exc:
                completed_at = datetime.now(timezone.utc)
                result["status"] = "failed"
                result["error"] = str(exc)
                result["completed_at"] = completed_at.isoformat()
                result["duration_ms"] = int((completed_at - started_at).total_seconds() * 1000)
                final_status = "failed"
                step_results.append(result)
                break

            step_results.append(result)

        return {"status": final_status, "step_results": step_results, "context": context}

    # ── Template helpers ──────────────────────────────────────────────────────

    def _resolve(self, value: Any, context: Dict) -> Any:
        if not isinstance(value, str):
            return value

        def _sub(match: re.Match) -> str:
            parts = match.group(1).strip().split(".")
            current: Any = context
            for part in parts:
                if isinstance(current, dict):
                    current = current.get(part, "")
                else:
                    return ""
            return str(current) if current is not None else ""

        return re.sub(r"\{\{([^}]+)\}\}", _sub, value)

    def _resolve_config(self, config: Dict, context: Dict) -> Dict:
        out = {}
        for k, v in config.items():
            if isinstance(v, str):
                out[k] = self._resolve(v, context)
            elif isinstance(v, dict):
                out[k] = self._resolve_config(v, context)
            else:
                out[k] = v
        return out

    # ── Step handlers ─────────────────────────────────────────────────────────

    def _http_request(self, config: Dict, context: Dict) -> Dict:
        cfg = self._resolve_config(config, context)
        url = cfg.get("url", "")
        if not url:
            raise ValueError("URL is required for http_request step")

        method = cfg.get("method", "GET").upper()
        headers = cfg.get("headers", {})
        body = cfg.get("body")
        timeout = float(cfg.get("timeout", 30))

        with httpx.Client(timeout=timeout) as client:
            kwargs: Dict[str, Any] = {"headers": headers}
            if isinstance(body, dict):
                kwargs["json"] = body
            elif isinstance(body, str) and body:
                kwargs["content"] = body.encode()

            response = client.request(method, url, **kwargs)

        try:
            resp_body = response.json()
        except Exception:
            resp_body = response.text

        return {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "body": resp_body,
            "url": str(response.url),
        }

    def _log(self, config: Dict, context: Dict) -> Dict:
        message = self._resolve(config.get("message", ""), context)
        level = config.get("level", "info")
        return {"message": message, "level": level, "logged_at": datetime.now(timezone.utc).isoformat()}

    def _condition(self, config: Dict, context: Dict) -> Dict:
        expression = self._resolve(config.get("expression", "true"), context)
        result = self._safe_eval(expression)
        return {"expression": expression, "result": result}

    def _safe_eval(self, expression: str) -> bool:
        dangerous = {"import", "exec", "eval", "__", "open", "os", "sys", "subprocess", "compile", "globals", "locals"}
        for kw in dangerous:
            if kw in expression:
                raise ValueError(f"Unsafe expression: contains '{kw}'")
        try:
            return bool(eval(expression, {"__builtins__": {}}, {"true": True, "false": False, "null": None}))
        except Exception as exc:
            raise ValueError(f"Cannot evaluate '{expression}': {exc}") from exc

    def _transform(self, config: Dict, context: Dict) -> Dict:
        operations: List[Dict] = config.get("operations", [])
        data: Dict = {}
        for op in operations:
            op_type = op.get("type")
            if op_type == "set":
                data[op["key"]] = self._resolve(op.get("value", ""), context)
            elif op_type == "extract":
                parts = op.get("source", "").split(".")
                current: Any = context
                for part in parts:
                    current = current.get(part) if isinstance(current, dict) else None
                data[op.get("target", "result")] = current
        return {"transformed": data}

    def _notification(self, config: Dict, context: Dict) -> Dict:
        return {
            "sent": True,
            "channel": config.get("channel", "default"),
            "title": self._resolve(config.get("title", "AutoLogik"), context),
            "message": self._resolve(config.get("message", ""), context),
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }

    def _wait(self, config: Dict, context: Dict) -> Dict:
        ms = min(int(config.get("duration_ms", 1000)), 30_000)
        time.sleep(ms / 1000)
        return {"waited_ms": ms}
