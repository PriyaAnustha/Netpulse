import logging
import sys
from typing import Any

import structlog


SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}


def redact_sensitive_fields(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    for field in tuple(event_dict):
        if isinstance(field, str) and field.lower() in SENSITIVE_FIELDS:
            event_dict[field] = "***"
    return event_dict


def _shared_processors() -> list[Any]:
    return [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        redact_sensitive_fields,
        structlog.processors.format_exc_info,
    ]


def configure_logging() -> None:
    app_logger = logging.getLogger("app")
    if getattr(app_logger, "_netpulse_logging_configured", False):
        for handler in app_logger.handlers:
            if getattr(handler, "_netpulse_handler", False):
                handler.stream = sys.stderr
                break
        return

    processors = _shared_processors()
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(formatter)
    handler.setLevel(logging.INFO)
    setattr(handler, "_netpulse_handler", True)

    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
    setattr(app_logger, "_netpulse_logging_configured", True)

    structlog.configure(
        processors=[
            *processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )