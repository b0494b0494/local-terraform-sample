"""
User management functions
"""
from typing import Optional, Dict, Any
import os
import logging

import bcrypt

from auth_pkg.config import JWT_EXPIRATION_HOURS

logger = logging.getLogger(__name__)

# Demo users with hashed passwords (in production, store in database)
# Format: {username: {password_hash: str, roles: [role1, role2]}}
DEMO_USERS = {}

# bcrypt cannot hash more than 72 bytes
MAX_PASSWORD_BYTES = 72


def get_user(username: str) -> Optional[Dict[str, Any]]:
    """Get user data by username (in production, query database)"""
    return DEMO_USERS.get(username)


def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate a user with username and password"""
    if not isinstance(username, str) or not isinstance(password, str):
        return None
    user = get_user(username)
    if not user:
        return None
    
    if verify_password(password, user['password_hash']):
        return {
            'username': username,
            'roles': user['roles']
        }
    return None


def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against a hash"""
    if len(password.encode('utf-8')) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    except Exception as e:
        logger.error(f"Password verification error: {e}")
        return False


def _init_demo_users() -> None:
    """Create demo users only for passwords supplied via the environment"""
    for username, env_name, roles in (
        ('admin', 'DEMO_ADMIN_PASSWORD', ['admin', 'user']),
        ('user', 'DEMO_USER_PASSWORD', ['user']),
    ):
        password = os.getenv(env_name)
        if password and len(password.encode('utf-8')) > MAX_PASSWORD_BYTES:
            logger.error(f"{env_name} exceeds {MAX_PASSWORD_BYTES} bytes; demo user '{username}' is disabled")
        elif password:
            DEMO_USERS[username] = {'password_hash': hash_password(password), 'roles': roles}
        else:
            logger.info(f"{env_name} not set; demo user '{username}' is disabled")


# Initialize on module load
_init_demo_users()
