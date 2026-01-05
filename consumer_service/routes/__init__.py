"""API routes for consumer service"""

from .webhook import create_webhook_blueprint

__all__ = ["create_webhook_blueprint"]
