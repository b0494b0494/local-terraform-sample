"""Test environment: random credentials per run, no real secrets."""
import os
import secrets

os.environ.setdefault("JWT_SECRET", secrets.token_urlsafe(48))
os.environ.setdefault("DEMO_ADMIN_PASSWORD", secrets.token_urlsafe(16))
os.environ.setdefault("DEMO_USER_PASSWORD", secrets.token_urlsafe(16))

# test_redis_cache.py needs a running server on :8080; set RUN_LIVE_TESTS=1 to include it.
collect_ignore = [] if os.getenv("RUN_LIVE_TESTS") else ["test_redis_cache.py"]
