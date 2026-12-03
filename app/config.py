"""Environment-backed settings and idempotent logging configuration."""

from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import load_dotenv

from app.exceptions import ConfigurationError

_LOG_FILE_PATH = Path(__file__).resolve().parents[1] / "logs" / "reiq.log"
_LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
_PLACEHOLDER_PREFIXES = (
    "your_",
    "your-",
    "replace_",
    "replace-",
    "placeholder",
    "change_me",
    "changeme",
    "insert_",
    "example",
    "xxx",
    "dummy",
)


@dataclass(frozen=True)
class Settings:
    """Validated runtime configuration."""

    openai_api_key: str
    openai_model: str = "gpt-4o-mini"
    max_retries: int = 3
    request_timeout: float = 30.0
    log_level: str = "INFO"


def get_settings() -> Settings:
    """Load and validate settings from the environment and local `.env` file."""
    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    placeholder_candidate = api_key.casefold()
    if placeholder_candidate.startswith("sk-"):
        placeholder_candidate = placeholder_candidate[3:]
    if (
        not api_key
        or any(character.isspace() for character in api_key)
        or placeholder_candidate.startswith(_PLACEHOLDER_PREFIXES)
    ):
        raise ConfigurationError(
            "OPENAI_API_KEY is missing or is still set to a placeholder value."
        )

    model = os.getenv("OPENAI_MODEL", "").strip() or "gpt-4o-mini"
    if any(character.isspace() for character in model):
        raise ConfigurationError("OPENAI_MODEL must not contain whitespace.")

    try:
        max_retries = int(os.getenv("OPENAI_MAX_RETRIES", "3"))
    except ValueError as exc:
        raise ConfigurationError("OPENAI_MAX_RETRIES must be a non-negative integer.") from exc
    if max_retries < 0:
        raise ConfigurationError("OPENAI_MAX_RETRIES must be a non-negative integer.")

    try:
        request_timeout = float(os.getenv("OPENAI_TIMEOUT_SECONDS", "30.0"))
    except ValueError as exc:
        raise ConfigurationError("OPENAI_TIMEOUT_SECONDS must be a positive number.") from exc
    if not math.isfinite(request_timeout) or request_timeout <= 0:
        raise ConfigurationError("OPENAI_TIMEOUT_SECONDS must be a positive number.")

    log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"
    if log_level not in logging.getLevelNamesMapping():
        raise ConfigurationError(
            "LOG_LEVEL must be a valid Python logging level, such as INFO or DEBUG."
        )

    return Settings(
        openai_api_key=api_key,
        openai_model=model,
        max_retries=max_retries,
        request_timeout=request_timeout,
        log_level=log_level,
    )


def setup_logging(log_level: str | None = None) -> None:
    """Configure one console and one rotating file handler on the root logger."""
    if log_level is None:
        load_dotenv()
        log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"
    else:
        log_level = log_level.strip().upper() or "INFO"

    numeric_level = logging.getLevelNamesMapping().get(log_level)
    if numeric_level is None:
        raise ConfigurationError(
            "LOG_LEVEL must be a valid Python logging level, such as INFO or DEBUG."
        )

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    formatter = logging.Formatter(_LOG_FORMAT)
    handlers_by_role: dict[str, logging.Handler] = {}

    for handler in list(root_logger.handlers):
        role = getattr(handler, "_reiq_handler_role", None)
        if role not in {"console", "file"}:
            continue
        if role in handlers_by_role:
            root_logger.removeHandler(handler)
            handler.close()
        else:
            handlers_by_role[role] = handler

    if "console" not in handlers_by_role:
        console_handler = logging.StreamHandler()
        console_handler._reiq_handler_role = "console"
        root_logger.addHandler(console_handler)
        handlers_by_role["console"] = console_handler

    if "file" not in handlers_by_role:
        _LOG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            _LOG_FILE_PATH,
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler._reiq_handler_role = "file"
        root_logger.addHandler(file_handler)
        handlers_by_role["file"] = file_handler

    for handler in handlers_by_role.values():
        handler.setLevel(numeric_level)
        handler.setFormatter(formatter)
