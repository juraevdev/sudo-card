from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from .config import get_settings


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(plain: str, hashed: str) -> bool:
    try:
        scheme, salt, digest_hex = hashed.split("$", 2)
    except ValueError:
        return False
    if scheme != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(digest.hex(), digest_hex)


def create_access_token(subject: str) -> str:
    """`subject` is the Person id as a string."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": subject, "exp": expire},
        settings.secret_key,
        algorithm=settings.algorithm,
    )


def decode_access_token(token: str) -> str | None:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.PyJWTError:
        return None
    sub = payload.get("sub")
    return sub if isinstance(sub, str) else None


def new_qr_token() -> str:
    """Long-lived card secret. Never put this alone in a QR."""
    return secrets.token_urlsafe(24)


def build_live_qr_payload(qr_token: str) -> str:
    """Short-lived signed QR: UZN.<jwt>. Screenshot expires after qr_ttl_seconds."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(seconds=settings.qr_ttl_seconds)
    token = jwt.encode(
        {"tok": qr_token, "exp": expire, "typ": "qr"},
        settings.secret_key,
        algorithm=settings.algorithm,
    )
    return f"{settings.qr_prefix}.{token}"


def parse_qr_payload(raw: str) -> str | None:
    """Validate a live QR and return the underlying card qr_token."""
    value = raw.strip()
    settings = get_settings()
    prefix = f"{settings.qr_prefix}."
    if not value.startswith(prefix):
        return None
    token = value[len(prefix) :]
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "qr":
        return None
    tok = payload.get("tok")
    return tok if isinstance(tok, str) and tok else None


# Backwards-compatible alias used by services during migration of static payloads.
def build_qr_payload(token: str) -> str:
    return build_live_qr_payload(token)


def hash_api_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def new_scanner_key() -> tuple[str, str, str]:
    """Returns (raw key shown once, display prefix, stored hash)."""
    prefix = secrets.token_hex(4)
    raw = f"sk_{prefix}_{secrets.token_urlsafe(32)}"
    return raw, f"sk_{prefix}", hash_api_key(raw)


def new_activation_code() -> tuple[str, str]:
    """Returns (display code AB12-CD34, sha256 hash)."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(8))
    display = f"{raw[:4]}-{raw[4:]}"
    return display, hash_api_key(display.replace("-", "").upper())


def hash_activation_code(code: str) -> str:
    cleaned = "".join(ch for ch in code.upper() if ch.isalnum())
    return hash_api_key(cleaned)
