"""
Authentication configuration
"""
import os
import secrets
import logging

logger = logging.getLogger(__name__)

# Set JWT_SECRET (32+ chars). Without it each process generates its own secret,
# so tokens are not accepted across gunicorn workers or replicas.
JWT_SECRET = os.getenv('JWT_SECRET') or ''
if len(JWT_SECRET) < 32:
    logger.warning("JWT_SECRET is unset or shorter than 32 chars; using a random per-process secret")
    JWT_SECRET = secrets.token_urlsafe(48)
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = int(os.getenv('JWT_EXPIRATION_HOURS', '24'))
