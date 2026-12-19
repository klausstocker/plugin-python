"""Logging for LeTTo apps."""

import logging
import os
import time
from logging import Logger
from logging.handlers import RotatingFileHandler
from typing import List

from fastapi import FastAPI, Request

TRACE_LOG_LEVEL = 5
logging.addLevelName(TRACE_LOG_LEVEL, "TRACE")


IGNORE_PATHS = [
    "/open/pluginlist",
    "/open/generalinfolist",
    "/version",
    "/ping",
]

class HealthcheckFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        return not any(path in msg for path in IGNORE_PATHS)

def configure_logging(name: str, filename: str | None, level_env: str) -> Logger:
    log_handlers: List[logging.Handler] = [logging.StreamHandler()]
    log_level_name = os.getenv(level_env, "INFO").upper()
    resolved_log_level = (
        TRACE_LOG_LEVEL
        if log_level_name == "TRACE"
        else logging.getLevelName(log_level_name)
    )
    if not isinstance(resolved_log_level, int):
        resolved_log_level = logging.INFO
    if filename:
        try:
            os.makedirs("/log", exist_ok=True)
            log_handlers.append(
                RotatingFileHandler(
                    filename,
                    maxBytes=2 * 1024 * 1024,
                    backupCount=3,
                    encoding="utf-8",
                )
            )
        except Exception as ex:
            # Falls /log nicht beschreibbar ist, bleiben Logs auf stdout/stderr verfügbar.
            logging.getLogger(__name__).warning("Could not configure %s file logging: %s", filename, ex)

    logging.basicConfig(
        level=resolved_log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=log_handlers,
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    access_logger = logging.getLogger("uvicorn.access")
    access_logger.addFilter(HealthcheckFilter())

    # httpx-Request-Zeilen unterdrücken
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpx2").setLevel(logging.WARNING)

    return logging.getLogger(name)




def install_request_logging(app: FastAPI, logger: Logger) -> None:
    @app.middleware("http")
    async def log_http_requests(request: Request, call_next):
        start = time.perf_counter()
        logger.info("HTTP request started: %s %s", request.method, request.url.path)
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - start) * 1000
            logger.exception(
                "HTTP request failed: %s %s after %.1f ms",
                request.method,
                request.url.path,
                duration_ms,
            )
            raise

        duration_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "HTTP request completed: %s %s -> %s in %.1f ms",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response
