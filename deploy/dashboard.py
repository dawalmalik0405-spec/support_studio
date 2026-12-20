"""Serve the built operator dashboard over a local SSH forward only."""
from starlette.applications import Starlette
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

app = TrustedHostMiddleware(
    Starlette(routes=[Mount("/", app=StaticFiles(directory="dist", html=True))]),
    allowed_hosts=["localhost", "127.0.0.1"],
)
