import json
import logging
import re
from datetime import datetime, timezone

_DSN_PASSWORD_RE = re.compile(r"(postgres(?:ql)?(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)", re.IGNORECASE)
_SENSITIVE_KEY_RE = re.compile(
    r'("(?:password|encrypted_password|token|access_token|refresh_token|secret|authorization)"\s*:\s*")([^"]+)(")',
    re.IGNORECASE,
)


def redact_sensitive_text(message: str) -> str:
    masked = _DSN_PASSWORD_RE.sub(r"\1***\3", message)
    masked = _SENSITIVE_KEY_RE.sub(r"\1***\3", masked)
    return masked


class SensitiveDataFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            sanitized_args = []
            for arg in record.args if isinstance(record.args, tuple) else (record.args,):
                sanitized_args.append(redact_sensitive_text(arg) if isinstance(arg, str) else arg)
            record.args = tuple(sanitized_args)
        return True


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload)


def configure_logging(level: str = "INFO") -> None:
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    handler.addFilter(SensitiveDataFilter())

    root_logger.handlers.clear()
    root_logger.addHandler(handler)
