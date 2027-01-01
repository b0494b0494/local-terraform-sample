"""
Failed-login throttling (per process; use a shared store across replicas)
"""
import threading
import time

MAX_FAILURES = 10  # per client and username
MAX_CLIENT_FAILURES = 100  # per client, against trying many usernames
WINDOW_SECONDS = 300
MAX_TRACKED = 10000

_failures = {}
_lock = threading.Lock()


def _recent(key: tuple, now: float) -> list:
    return [t for t in _failures.get(key, []) if t > now - WINDOW_SECONDS]


def _keys(client: str, username) -> tuple:
    return (client, str(username)[:64]), (client, None)


def is_blocked(client: str, username) -> bool:
    now = time.monotonic()
    user_key, client_key = _keys(client, username)
    with _lock:
        return (len(_recent(user_key, now)) >= MAX_FAILURES
                or len(_recent(client_key, now)) >= MAX_CLIENT_FAILURES)


def record_failure(client: str, username) -> None:
    with _lock:
        now = time.monotonic()
        for key in _keys(client, username):
            if key not in _failures and len(_failures) >= MAX_TRACKED:
                _failures.pop(next(iter(_failures)))
            _failures[key] = _recent(key, now) + [now]


def reset() -> None:
    with _lock:
        _failures.clear()
