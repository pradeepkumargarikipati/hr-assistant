"""Logging utilities."""
from backend.config.settings import LOG_LEVEL


def log_debug(message: str):
    """Log debug level messages."""
    if LOG_LEVEL == "debug":
        print(f"[DEBUG] {message}")


def log_info(message: str):
    """Log info level messages (for DB actions)."""
    if LOG_LEVEL in ["debug", "normal"]:
        print(f"[INFO] {message}")

