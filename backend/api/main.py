"""Compatibility ASGI entrypoint re-exporting the FastAPI app from ``backend.main``."""

from backend.main import app

__all__ = ["app"]
