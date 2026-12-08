"""Local API keys for optional cloud services.

Keys come from the process environment first, then from a git-ignored `.env` file in the repository root.
Values are never logged, returned by the API, or written to drafts and exports.
"""
import os
import re
from functools import lru_cache
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
LINE = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$")


@lru_cache(maxsize=4)
def _file_values(path: str, mtime: float) -> dict[str, str]:
    values = {}
    try:
        for raw in Path(path).read_text(encoding="utf-8").splitlines():
            match = LINE.match(raw)
            if match and not raw.lstrip().startswith("#"):
                value = re.split(r"\s+#", match.group(2), maxsplit=1)[0].strip().strip("'\"")
                if value:
                    values[match.group(1)] = value
    except OSError:
        pass
    return values


def secret(name: str, default: str = "") -> str:
    if value := os.environ.get(name, "").strip():
        return value
    try:
        mtime = ENV_FILE.stat().st_mtime
    except OSError:
        return default
    return _file_values(str(ENV_FILE), mtime).get(name, default)


def secret_list(name: str) -> list[str]:
    return [item.strip() for item in secret(name).split(",") if item.strip()]
