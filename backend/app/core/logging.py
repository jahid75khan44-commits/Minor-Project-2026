import logging
import re
from app.core.config import settings

_SECRET_PATTERNS = [
    re.compile(r"(key|api_key|apikey|token|password|authorization)=([^&\s]+)", re.IGNORECASE),
    re.compile(r"AIzaSy[A-Za-z0-9_\-]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
]


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for pat in _SECRET_PATTERNS:
            msg = pat.sub(lambda m: f"{m.group(1)}=[REDACTED]" if m.lastindex and m.lastindex >= 2 else "[REDACTED]", msg)
        record.msg = msg
        record.args = ()
        return True


def setup_logging() -> logging.Logger:
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    root_logger = logging.getLogger("weathergpt")
    root_logger.setLevel(level)
    if not any(isinstance(f, SecretRedactingFilter) for f in root_logger.filters):
        root_logger.addFilter(SecretRedactingFilter())
    return root_logger


logger = setup_logging()
