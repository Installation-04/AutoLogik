"""Starter workflows offered by the UI ("New from template")."""

TEMPLATES = [
    {
        "id": "uptime-check",
        "name": "Website uptime check",
        "description": "Every 5 minutes, call a URL and alert if it does not answer 200.",
        "trigger_type": "schedule",
        "trigger_config": {"cron": "*/5 * * * *", "timezone": "UTC"},
        "steps": [
            {"id": "check", "name": "Call site", "type": "http_request", "retries": 2, "retry_delay_ms": 2000,
             "continue_on_error": True, "config": {"url": "https://example.com", "method": "GET", "timeout": 10}},
            {"id": "is_down", "name": "Is it down?", "type": "condition",
             "config": {"expression": "empty({{steps.check.status_code}}) or {{steps.check.status_code}} != 200", "on_false": "stop"}},
            {"id": "alert", "name": "Alert", "type": "notification",
             "config": {"title": "Site down", "message": "example.com did not return 200", "channel": "ops", "webhook_url": "{{vars.ALERT_WEBHOOK_URL}}"}},
        ],
    },
    {
        "id": "webhook-relay",
        "name": "Webhook → forward to API",
        "description": "Receive a webhook, reshape the payload and forward it to another service.",
        "trigger_type": "webhook",
        "trigger_config": {},
        "steps": [
            {"id": "shape", "name": "Reshape payload", "type": "transform",
             "config": {"operations": [{"type": "set", "key": "event", "value": "{{input.body.event}}"},
                                       {"type": "extract", "source": "input.body.data", "target": "data"}]}},
            {"id": "forward", "name": "Forward", "type": "http_request", "retries": 3,
             "config": {"url": "https://api.example.com/ingest", "method": "POST",
                        "headers": {"Authorization": "Bearer {{vars.API_TOKEN}}"},
                        "body": {"event": "{{steps.shape.transformed.event}}", "data": "{{steps.shape.transformed.data}}"},
                        "fail_on_error": True}},
        ],
    },
    {
        "id": "daily-report",
        "name": "Daily report by email",
        "description": "Weekdays at 08:00, fetch a metric and email it (requires SMTP settings).",
        "trigger_type": "schedule",
        "trigger_config": {"cron": "0 8 * * 1-5", "timezone": "America/Toronto"},
        "steps": [
            {"id": "fetch", "name": "Fetch metric", "type": "http_request",
             "config": {"url": "https://api.example.com/metrics/daily", "method": "GET", "fail_on_error": True}},
            {"id": "mail", "name": "Send email", "type": "email",
             "config": {"to": "team@example.com", "subject": "Daily report", "body": "Result: {{steps.fetch.body}}"}},
        ],
    },
]
