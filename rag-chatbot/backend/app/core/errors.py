"""Turn low-level exceptions into (code, user-friendly message). Details stay in the logs."""
from google.genai import errors as genai_errors

BUSY_MESSAGE = "Our model is experiencing too many requests right now. Please try again in a little while."
TIMEOUT_MESSAGE = "This is taking longer than expected. Please try again."
GENERIC_MESSAGE = "Something went wrong. Please try again."

_RETRYABLE = {429, 500, 503, 504}


def classify(exc: BaseException) -> tuple[str, str]:
    if isinstance(exc, TimeoutError):  # asyncio.TimeoutError is the same class on 3.11+
        return "timeout", TIMEOUT_MESSAGE
    if isinstance(exc, genai_errors.APIError):
        if exc.code in _RETRYABLE:
            return "busy", BUSY_MESSAGE
        return "llm_error", "The AI service had a problem. Please try again."
    return "error", GENERIC_MESSAGE


def http_status(code: str) -> int:
    return {"busy": 503, "timeout": 504}.get(code, 502)
