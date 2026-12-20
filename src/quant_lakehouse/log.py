"""모든 모듈이 공유하는 JSON 로깅 설정.

진입점에서 configure_logging()을 한 번 호출하고, 각 모듈은 get_logger(__name__)로 로거를 얻는다.
로그 형식과 필드는 docs/plan.md §2④를 따른다.
"""

import json
import logging
import os
import re
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

_MASK = "***"
_MIN_SECRET_LENGTH = 8
_SECRET_ENV_SUFFIXES = ("_KEY", "_TOKEN", "_SECRET", "_PASSWORD")
_SECRET_PARAM = re.compile(
    r"(?i)\b(api_?key|crtfc_key|access_token|token|password|secret)=([^&\s\"'\\]+)"
)
_RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime"}

_secrets: set[str] = set()
_context = {"run_id": "unset", "component": "unset"}


def register_secret(value: str) -> None:
    """환경변수 밖에서 얻은 비밀값(예: Secret Manager)을 마스킹 대상에 추가한다."""
    if len(value) >= _MIN_SECRET_LENGTH:
        _secrets.add(value)
        _secrets.add(json.dumps(value)[1:-1])


def mask(text: str) -> str:
    """등록된 비밀값과 URL의 키 파라미터 값을 가린다."""
    for secret in sorted(_secrets, key=len, reverse=True):
        text = text.replace(secret, _MASK)
    return _SECRET_PARAM.sub(lambda m: f"{m.group(1)}={_MASK}", text)


class JsonFormatter(logging.Formatter):
    """LogRecord 하나를 JSON 한 줄로 바꾸고, 비밀값을 가린다."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
            "severity": record.levelname,
            "message": record.getMessage(),
            "component": _context["component"],
            "run_id": _context["run_id"],
            "event": "log",
            "logger": record.name,
        }
        entry.update({k: v for k, v in vars(record).items() if k not in _RESERVED})
        if record.exc_info and record.exc_info[0] is not None:
            exc_type, exc, _ = record.exc_info
            entry.setdefault("error_type", exc_type.__name__)
            entry.setdefault("error", str(exc))
            entry["traceback"] = self.formatException(record.exc_info)
        return mask(json.dumps(entry, ensure_ascii=False, default=str))


def configure_logging(
    component: str,
    *,
    run_id: str | None = None,
    level: str | None = None,
    log_dir: str | None = None,
) -> str:
    """루트 로거를 JSON 출력으로 설정하고, 이번 실행의 run_id를 돌려준다."""
    run_id = run_id or os.environ.get("RUN_ID") or _new_run_id()
    _context["run_id"] = run_id
    _context["component"] = component
    for name, value in os.environ.items():
        if name.upper().endswith(_SECRET_ENV_SUFFIXES):
            register_secret(value)

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    log_dir = os.environ.get("LOG_DIR", "logs") if log_dir is None else log_dir
    if log_dir:
        path = Path(log_dir) / f"{_safe_filename(run_id)}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(path, encoding="utf-8"))

    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
        handler.close()
    formatter = JsonFormatter()
    for handler in handlers:
        handler.setFormatter(formatter)
        root.addHandler(handler)
    root.setLevel((level or os.environ.get("LOG_LEVEL", "INFO")).upper())
    logging.captureWarnings(True)
    return run_id


def get_logger(name: str) -> logging.Logger:
    """모듈용 로거. 설정은 하지 않고 루트 로거로 전달만 한다."""
    return logging.getLogger(name)


def _new_run_id() -> str:
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"


def _safe_filename(run_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", run_id)
