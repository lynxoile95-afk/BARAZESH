from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken
import jwt
import pyotp

from .config import settings


_ph = PasswordHasher(time_cost=2, memory_cost=32768, parallelism=2)
_fernet = Fernet(settings.effective_fernet_key)

PERSIAN_ARABIC_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize_digits(text: str) -> str:
    return (text or "").translate(PERSIAN_ARABIC_DIGITS)


def normalize_phone(phone: str) -> str:
    cleaned = normalize_digits(phone).strip()
    cleaned = re.sub(r"[\s\-\(\)]", "", cleaned)
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    if cleaned.startswith("09") and len(cleaned) == 11:
        cleaned = "+98" + cleaned[1:]
    if not cleaned.startswith("+") and cleaned.isdigit():
        cleaned = "+" + cleaned
    return cleaned


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def encrypt_pii(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_pii(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return ""


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet.encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    return _fernet.decrypt(data)


def blind_index(value: str) -> str:
    normalized = normalize_digits(value).strip().lower()
    return hmac.new(
        settings.app_secret_key.encode("utf-8"),
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def mask_identifier(plain: str) -> str:
    s = normalize_digits(plain).strip()
    if len(s) <= 4:
        return "****"
    return f"{s[:2]}{'*' * max(3, len(s) - 5)}{s[-3:]}"


def mask_phone(plain: str) -> str:
    s = normalize_phone(plain)
    if len(s) <= 6:
        return "******"
    return f"{s[:4]}{'*' * max(4, len(s) - 7)}{s[-3:]}"


def create_access_token(user_id: int, role: str, org_id: int | None) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "org_id": org_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_access_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.app_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "refresh",
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=settings.jwt_refresh_expire_days)).timestamp()),
    }
    return jwt.encode(payload, settings.app_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any] | None:
    try:
        payload = jwt.decode(
            token,
            settings.app_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        if payload.get("type") != expected_type:
            return None
        return payload
    except jwt.PyJWTError:
        return None


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    return pyotp.totp.TOTP(secret).provisioning_uri(name=email, issuer_name="ZAGROUS Trade")


def verify_totp_code(secret: str, code: str) -> bool:
    cleaned = normalize_digits(code).strip()
    if not cleaned or not secret:
        return False
    totp = pyotp.TOTP(secret)
    return bool(totp.verify(cleaned, valid_window=1))


class LoginRateLimiter:
    """Sliding-window rate limiter: max 5 failed login attempts in 15 minutes."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 900) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now_ts: float) -> deque[float]:
        q = self._buckets[key]
        cutoff = now_ts - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        return q

    def is_blocked(self, key: str) -> bool:
        now_ts = datetime.now(timezone.utc).timestamp()
        q = self._prune(key, now_ts)
        return len(q) >= self.max_attempts

    def record_failure(self, key: str) -> None:
        now_ts = datetime.now(timezone.utc).timestamp()
        q = self._prune(key, now_ts)
        q.append(now_ts)

    def clear(self, key: str) -> None:
        self._buckets.pop(key, None)


login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=900)
