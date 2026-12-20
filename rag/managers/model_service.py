"""Opt in to host-managed llama.cpp on the same private loopback endpoints."""
import os
from time import monotonic, sleep

import requests


def managed_models():
    mode = os.getenv("STUDIO_MODEL_MODE", "local")
    if mode not in {"local", "service"}:
        raise RuntimeError("Unknown model mode. Choose local or service.")
    return mode == "service"


def service_ready(manager):
    if manager.SERVER_URL not in {"http://127.0.0.1:8080", "http://127.0.0.1:8081"}:
        return False
    try:
        with requests.Session() as client:
            client.trust_env = False
            for path in ("/health", "/v1/models"):
                response = client.get(manager.SERVER_URL + path, timeout=1, allow_redirects=False)
                if response.status_code != 200:
                    return False
            return response.json()["data"][0]["id"] == manager.MODEL.name
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
        return False


def wait_for_service(manager):
    deadline = monotonic() + 60
    while monotonic() < deadline:
        if service_ready(manager):
            return
        sleep(1)
    raise RuntimeError("Expected llama.cpp model unavailable on the private service.")
