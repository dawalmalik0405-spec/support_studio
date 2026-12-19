"""Process-only opt-in for dashboard checks against fixed loopback paths."""
import re

from fastapi import HTTPException

_base = None
_paths = frozenset()


def configure(port, paths):
    global _base, _paths
    if not 1024 <= port <= 65535 or port in (5173, 8000) or not paths or any(
        not re.fullmatch(r"(?:/[A-Za-z0-9_-]+)+", path) for path in paths
    ):
        raise ValueError("Choose a separate unprivileged port and exact GET paths.")
    _base = f"http://127.0.0.1:{port}"
    _paths = frozenset(paths)


def available(op):
    if op["method"] == "GET" and op["path"] in _paths and not op["parameters"] and not op["security"]:
        return _base
    return None


def matches(base):
    return bool(_base and base == _base)


def check(base, path):
    if not matches(base) or path not in _paths:
        raise HTTPException(403, "This local test destination is not configured.")
    return int(base.rsplit(":", 1)[1])
