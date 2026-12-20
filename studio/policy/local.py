"""Restrict dashboard HTTP tests to explicitly entered loopback origins."""
import re
from urllib.parse import urlsplit

from fastapi import HTTPException


def port(base):
    if not isinstance(base, str) or len(base) > 128:
        return None
    try:
        url = urlsplit(base)
        number = url.port
    except ValueError:
        return None
    if (url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost")
            or number is None or not 1024 <= number <= 65535 or number in (5173, 8000)
            or url.path not in ("", "/") or url.query or url.fragment or url.username or url.password):
        return None
    return number


def available(op):
    """Local dashboard execution accepts declared REST operations only."""
    return op["method"] in ("GET", "POST", "PUT", "PATCH", "DELETE")


def matches(base):
    return port(base) is not None


def check(base, path):
    number = port(base)
    if (number is None or not isinstance(path, str) or len(path) > 2048
            or not path.startswith("/") or path.startswith("//") or not path.isascii()
            or re.search(r"[\r\n\x00]", path)):
        raise HTTPException(403, "Local test destination is invalid.")
    return number
