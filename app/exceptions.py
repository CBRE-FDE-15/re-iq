"""Shared domain exceptions for RE-IQ."""


class REIQError(Exception):
    """Base class for expected application errors."""


class ConfigurationError(REIQError):
    """Raised when required environment configuration is missing or malformed."""


class InvalidRequestError(REIQError):
    """Raised when maintenance request text is empty, oversized, or invalid."""


class LLMServiceError(REIQError):
    """Raised when the OpenAI service fails after bounded retries."""


class LLMRefusalError(REIQError):
    """Raised when the model refuses or returns no parsed analysis."""
