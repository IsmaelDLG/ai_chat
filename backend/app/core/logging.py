import json
import logging
import logging.config
import sys
import traceback
from datetime import datetime, timezone
from typing import Any

from app.core.config import Settings


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str, environment: str, version: str) -> None:
        super().__init__()
        self.service = service
        self.environment = environment
        self.version = version

    def format(self, record: logging.LogRecord) -> str:
        event: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "severity": record.levelname,
            "service": self.service,
            "environment": self.environment,
            "version": self.version,
            "event": getattr(record, "event_name", "application.log"),
        }

        for field in (
            "request_id",
            "route",
            "method",
            "status_code",
            "duration_ms",
            "reason",
        ):
            value = getattr(record, field, None)
            if value is not None:
                event[field] = value

        if record.exc_info:
            exception_type, _, tb = record.exc_info
            stacktrace = "".join(
                f'  File "{frame.filename}", line {frame.lineno}, in {frame.name}\n'
                for frame in traceback.extract_tb(tb)
            )
            event["exception"] = {
                "type": exception_type.__name__ if exception_type else "Exception",
                "stacktrace": stacktrace,
            }

        return json.dumps(event, separators=(",", ":"), ensure_ascii=True)


def configure_logging(settings: Settings) -> None:
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "handlers": {
                "json": {
                    "class": "logging.StreamHandler",
                    "stream": sys.stdout,
                    "formatter": "json",
                }
            },
            "formatters": {
                "json": {
                    "()": JsonFormatter,
                    "service": settings.app_name,
                    "environment": settings.environment,
                    "version": settings.app_version,
                }
            },
            "root": {"handlers": ["json"], "level": settings.log_level.upper()},
            "loggers": {
                "uvicorn": {
                    "handlers": ["json"],
                    "level": settings.log_level.upper(),
                    "propagate": False,
                },
                "uvicorn.error": {
                    "handlers": ["json"],
                    "level": settings.log_level.upper(),
                    "propagate": False,
                },
            },
        }
    )
    logging.getLogger("uvicorn.access").disabled = True
