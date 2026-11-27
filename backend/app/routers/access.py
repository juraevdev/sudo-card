from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_scanner
from ..models import CARD_REVOKED, AccessEvent, Card, FaceTemplate, Scanner
from ..schemas import VerifyRequest, VerifyResponse
from ..security import parse_qr_payload
from ..services import today

router = APIRouter(prefix="/access", tags=["access"])


@router.get("/persons/{person_id}/photo")
def gate_photo(
    person_id: int,
    scanner: Scanner = Depends(require_scanner("gate")),
    db: Session = Depends(get_db),
):
    face = db.scalar(select(FaceTemplate).where(FaceTemplate.person_id == person_id))
    if face is None or not face.photo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rasm topilmadi")
    return Response(face.photo, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60"})


@router.post("/verify", response_model=VerifyResponse)
def verify_access(
    body: VerifyRequest,
    scanner: Scanner = Depends(require_scanner("gate")),
    db: Session = Depends(get_db),
) -> VerifyResponse:
    token = parse_qr_payload(body.token)
    if not token:
        return _deny(db, scanner, None, None, "invalid_payload", "Could not parse QR payload")

    card = db.scalar(select(Card).where(Card.qr_token == token))
    if card is None:
        return _deny(db, scanner, None, token, "unknown_card")

    membership = card.membership
    # Don't reveal anything about another organization's card.
    if membership.organization_id != scanner.organization_id:
        return _deny(db, scanner, None, token, "wrong_organization", f"card_id={card.id}")
    if card.status == CARD_REVOKED:
        return _deny(db, scanner, card, token, "revoked", card.revoked_reason)
    if not membership.is_active:
        return _deny(db, scanner, card, token, "membership_inactive")
    if not membership.person.is_active:
        return _deny(db, scanner, card, token, "person_inactive")

    now = today()
    if now < card.issue_date:
        return _deny(db, scanner, card, token, "not_yet_valid")
    if now > card.valid_until:
        return _deny(db, scanner, card, token, "expired")

    _log(db, scanner, card, token, True, "ok")
    person = membership.person
    return VerifyResponse(
        allowed=True,
        reason="ok",
        card_id=card.card_number,
        student_id=membership.member_code,
        full_name=person.full_name,
        holder_type=membership.holder_type,
        access=card.access_level,
        photo_url=f"/access/persons/{person.id}/photo" if person.face else None,
    )


def _deny(
    db: Session,
    scanner: Scanner,
    card: Card | None,
    token: str | None,
    reason: str,
    detail: str | None = None,
) -> VerifyResponse:
    _log(db, scanner, card, token, False, reason, detail)
    return VerifyResponse(allowed=False, reason=reason, card_id=card.card_number if card else None)


def _log(
    db: Session,
    scanner: Scanner,
    card: Card | None,
    token: str | None,
    allowed: bool,
    reason: str,
    detail: str | None = None,
) -> None:
    db.add(
        AccessEvent(
            organization_id=scanner.organization_id,
            scanner_id=scanner.id,
            location_id=scanner.location_id,
            card_id=card.id if card else None,
            person_id=card.membership.person_id if card else None,
            method="qr",
            allowed=allowed,
            reason=reason,
            token_prefix=token[:8] if token else None,
            detail=detail,
        )
    )
    db.commit()
