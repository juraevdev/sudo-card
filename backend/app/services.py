from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import (
    CARD_ACTIVE,
    CARD_REVOKED,
    ActivationCode,
    Card,
    FaceScan,
    Membership,
    utcnow,
)
from .schemas import CardResponse
from .security import build_live_qr_payload, new_activation_code, new_qr_token


class CardConflictError(Exception):
    pass


def today() -> date:
    return datetime.now(ZoneInfo(get_settings().timezone)).date()


def active_card(db: Session, membership: Membership) -> Card | None:
    return db.scalar(
        select(Card).where(Card.membership_id == membership.id, Card.status == CARD_ACTIVE)
    )


def issue_card(
    db: Session,
    membership: Membership,
    *,
    access_level: str | None = None,
    valid_days: int = 365,
    issue_date: date | None = None,
) -> Card:
    """Creates the membership's active card. Revoke the previous one first to reissue."""
    if active_card(db, membership) is not None:
        raise CardConflictError("Membership already has an active card")
    start = issue_date or today()
    card = Card(
        membership=membership,
        access_level=access_level or membership.holder_type.upper(),
        issue_date=start,
        valid_until=start + timedelta(days=valid_days),
        status=CARD_ACTIVE,
        qr_token=new_qr_token(),
    )
    db.add(card)
    db.flush()
    card.card_number = f"{membership.organization.card_prefix}-{start.year}-{card.id:05d}"
    return card


def revoke_card(card: Card, reason: str | None) -> None:
    card.status = CARD_REVOKED
    card.revoked_reason = reason
    card.revoked_at = utcnow()


def create_activation_code(db: Session, card: Card) -> str:
    display, code_hash = new_activation_code()
    expires = utcnow() + timedelta(hours=get_settings().activation_code_ttl_hours)
    db.add(
        ActivationCode(
            card_id=card.id,
            code_hash=code_hash,
            code_hint=display,
            expires_at=expires,
        )
    )
    return display


def card_response(card: Card, *, include_live_qr: bool = True) -> CardResponse:
    membership = card.membership
    person = membership.person
    settings = get_settings()
    return CardResponse(
        full_name=person.full_name,
        student_id=membership.member_code,
        card_id=card.card_number or "",
        organization=membership.organization.name,
        organization_slug=membership.organization.slug,
        holder_type=membership.holder_type,
        access=card.access_level,
        issue_date=card.issue_date,
        valid_until=card.valid_until,
        qr_payload=build_live_qr_payload(card.qr_token) if include_live_qr else "",
        qr_ttl_seconds=settings.qr_ttl_seconds,
        revoked=card.status == CARD_REVOKED,
        photo_url=f"/persons/{person.id}/photo" if person.face else None,
        attributes=membership.attributes or {},
    )


def purge_old_scans(db: Session) -> int:
    settings = get_settings()
    now = utcnow()
    deleted = 0
    pending = db.execute(
        delete(FaceScan).where(
            FaceScan.person_id.is_(None),
            FaceScan.created_at < now - timedelta(minutes=settings.pending_scan_ttl_minutes),
        )
    )
    deleted += pending.rowcount or 0
    if settings.matched_scan_retention_days > 0:
        matched = db.execute(
            delete(FaceScan).where(
                FaceScan.person_id.is_not(None),
                FaceScan.created_at
                < now - timedelta(days=settings.matched_scan_retention_days),
            )
        )
        deleted += matched.rowcount or 0
    if deleted:
        db.commit()
    return deleted
