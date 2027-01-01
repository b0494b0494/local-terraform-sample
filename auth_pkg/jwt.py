"""
JWT token functions (PyJWT, HS256 only)
"""
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta, timezone
import logging

import jwt as pyjwt

from auth_pkg.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRATION_HOURS

logger = logging.getLogger(__name__)


def create_jwt_token(user: str, roles: Optional[List[str]] = None) -> str:
    """Create a signed JWT token"""
    now = datetime.now(timezone.utc)
    payload = {
        'user': user,
        'roles': roles or ['user'],
        'iat': now,
        'exp': now + timedelta(hours=JWT_EXPIRATION_HOURS),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify signature and expiry; return None for any invalid token"""
    if not token:
        return None
    try:
        payload = pyjwt.decode(
            token, JWT_SECRET, algorithms=[JWT_ALGORITHM],
            options={'require': ['exp', 'iat']},
        )
    except pyjwt.PyJWTError as e:
        logger.warning(f"JWT verification failed: {type(e).__name__}")
        return None
    return {
        'user': payload.get('user'),
        'roles': payload.get('roles', []),
        'authenticated': True,
    }
