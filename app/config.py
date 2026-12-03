"""Environment-backed application configuration and logging setup."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@dataclass(frozen=True)
class AppConfig:
    """Validated runtime settings for the analyser."""

    openai_api_key: str
    openai_model: str


def load_config() -> AppConfig:
    """Load and validate OpenAI settings from environment variables or `.env`."""
    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY is missing. Set it in the environment or local .env file."
        )
    if (
        not api_key.startswith("sk-")
        or len(api_key) <= len("sk-")
        or any(character.isspace() for character in api_key)
    ):
        raise ValueError(
            "OPENAI_API_KEY has an invalid format. Provide a valid OpenAI API key."
        )

    model = os.getenv("OPENAI_MODEL", "").strip() or "gpt-4o-mini"
    return AppConfig(openai_api_key=api_key, openai_model=model)
