"""In-process scheduler: fires cron workflows and purges old executions."""
import json
import logging
import threading
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from backend import config
from backend.cron import Cron
from backend.database import SessionLocal
from backend.models import Workflow
from backend.service import runner

log = logging.getLogger("autologik.scheduler")


class Scheduler:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_fired: dict[str, str] = {}
        self._last_purge = 0.0

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="autologik-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(10):
            try:
                self.tick(datetime.now(timezone.utc))
            except Exception:  # noqa: BLE001
                log.exception("scheduler tick failed")

    def tick(self, now_utc: datetime) -> int:
        """Fire every schedule workflow whose cron matches this minute. Returns number fired."""
        fired = 0
        with SessionLocal() as db:
            for wf in db.query(Workflow).filter(Workflow.is_active.is_(True), Workflow.trigger_type == "schedule"):
                cfg = json.loads(wf.trigger_config or "{}")
                try:
                    tz = ZoneInfo(cfg.get("timezone") or "UTC")
                    local = now_utc.astimezone(tz).replace(second=0, microsecond=0)
                    if not Cron(cfg.get("cron", "")).matches(local):
                        continue
                except Exception:  # noqa: BLE001 - bad config never kills the loop
                    continue
                key = local.isoformat()
                if self._last_fired.get(wf.id) == key:
                    continue
                self._last_fired[wf.id] = key
                ex = runner.create(db, wf, "schedule", {"scheduled_for": key})
                runner.submit(ex.id)
                fired += 1
        now = now_utc.timestamp()
        if now - self._last_purge > 3600:
            self._last_purge = now
            runner.purge_old(config.RETENTION_DAYS)
        return fired


scheduler = Scheduler()
