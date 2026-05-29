"""Account lockout: 5 failures → 15-minute lock, tracked in Redis."""
from django.core.cache import cache

LOCKOUT_MAX_ATTEMPTS = 5
LOCKOUT_DURATION_SECONDS = 15 * 60
ATTEMPT_WINDOW_SECONDS = 15 * 60


def _attempt_key(identifier: str) -> str:
    return f"login_attempts:{identifier}"


def _lockout_key(identifier: str) -> str:
    return f"login_lockout:{identifier}"


def is_locked_out(identifier: str) -> tuple:
    """Returns (is_locked: bool, seconds_remaining: int)."""
    ttl = cache.ttl(_lockout_key(identifier))
    if ttl and ttl > 0:
        return True, ttl
    return False, 0


def record_failed_attempt(identifier: str) -> tuple:
    """Increments counter. Returns (locked_out: bool, seconds_remaining: int)."""
    key = _attempt_key(identifier)
    attempts = (cache.get(key) or 0) + 1
    cache.set(key, attempts, timeout=ATTEMPT_WINDOW_SECONDS)
    if attempts >= LOCKOUT_MAX_ATTEMPTS:
        cache.set(_lockout_key(identifier), True, timeout=LOCKOUT_DURATION_SECONDS)
        cache.delete(key)
        return True, LOCKOUT_DURATION_SECONDS
    return False, 0


def clear_failed_attempts(identifier: str) -> None:
    """Clears on successful login."""
    cache.delete(_attempt_key(identifier))
    cache.delete(_lockout_key(identifier))
