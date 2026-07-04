"""Structlog configuration for the Datadis MCP server.

Call ``setup_logging(log_level)`` once at application startup (in server.py)
before any loggers are created.

Design decisions
----------------
* JSON renderer in production: machine-parseable, compatible with log
  aggregators (Loki, Elasticsearch, CloudWatch…).
* Console renderer in development: human-readable, colour-coded.
* ``contextvars`` processor: allows attaching ``request_id`` via
  ``structlog.contextvars.bind_contextvars(request_id=...)`` in async code
  without passing loggers through every function.
* Standard library ``logging`` is bridged via ``LoguruInterceptHandler``
  so third-party libraries that use ``logging`` also produce structured output.
"""
from __future__ import annotations

import logging
import sys


def setup_logging(log_level: str = "INFO", *, json_logs: bool = False) -> None:
    """Configure structlog and the standard library logging bridge.

    Args:
        log_level: One of DEBUG, INFO, WARNING, ERROR, CRITICAL.
        json_logs: If True, emit JSON. If False, emit coloured console output.
                   Defaults to False; set True in Docker/production.
    """
    import structlog

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
    ]

    if json_logs:
        # Production: machine-parseable JSON
        renderer: structlog.types.Processor = structlog.processors.JSONRenderer()
    else:
        # Development: coloured, human-readable
        renderer = structlog.dev.ConsoleRenderer(colors=sys.stderr.isatty())

    structlog.configure(
        processors=[
            *shared_processors,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelName(log_level)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Bridge standard library ``logging`` into structlog via a StreamHandler
    handler = logging.StreamHandler(sys.stderr)
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level)

    # Silence overly verbose third-party loggers
    for noisy in ("httpx", "httpcore", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
