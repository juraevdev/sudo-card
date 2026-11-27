from __future__ import annotations

import secrets
from collections.abc import Callable

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import Person, Scanner, utcnow
from .security import decode_access_token, hash_api_key

bearer = HTTPBearer(auto_error=False)


def get_current_person(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Person:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    subject = decode_access_token(creds.credentials)
    if not subject or not subject.isdigit():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    person = db.get(Person, int(subject))
    if person is None or not person.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found or inactive")
    return person


def require_scanner(*modes: str) -> Callable[..., Scanner]:
    """Authenticates a scanner by its own key and checks it may act in one of `modes`.

    Scanners with mode `both` are accepted for any endpoint.
    """

    def dependency(
        x_scanner_key: str | None = Header(default=None, alias="X-Scanner-Key"),
        db: Session = Depends(get_db),
    ) -> Scanner:
        scanner = None
        if x_scanner_key:
            scanner = db.scalar(select(Scanner).where(Scanner.key_hash == hash_api_key(x_scanner_key)))
        if scanner is None or not scanner.is_active or not scanner.organization.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid scanner key")
        if scanner.mode != "both" and scanner.mode not in modes:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Scanner mode not allowed here")
        scanner.last_seen_at = utcnow()
        return scanner

    return dependency


def require_admin(x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")) -> None:
    expected = get_settings().admin_api_key
    if not expected:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Admin API disabled")
    if not x_admin_key or not secrets.compare_digest(x_admin_key, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin key")
