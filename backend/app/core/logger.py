"""
IntelliClaim - Structured JSON Logging Framework
================================================
Emits single-line JSON log events for high-throughput enterprise observability
compatible with Datadog, AWS CloudWatch, ELK, and Grafana Loki.
"""

import json
import logging
import sys
import datetime
from typing import Any, Dict


class JSONLogFormatter(logging.Formatter):
    """Formats log records as structured single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: Dict[str, Any] = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
        }

        # Include custom extra attributes if present
        if hasattr(record, "extra_fields"):
            log_obj.update(record.extra_fields)

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_obj)


def setup_structured_logger(name: str = "intelliclaim", level: int = logging.INFO) -> logging.Logger:
    """Configures and returns a structured JSON logger."""
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Prevent duplicate handlers
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONLogFormatter())
        logger.addHandler(handler)

    logger.propagate = False
    return logger


# Global application logger singleton
app_logger = setup_structured_logger("intelliclaim.app")
