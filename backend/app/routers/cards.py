from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_person
from ..models import CARD_ACTIVE, Card, FaceTemplate, Membership, Organization, Person
from ..schemas import CardResponse, QrRefreshResponse
from ..security import build_live_qr_payload
from ..services import card_response

router = APIRouter(tags=["card"])


def _visible_cards(db: Session, person: Person) -> list[Card]:
    cards = db.scalars(
        select(Card)
        .join(Membership, Card.membership_id == Membership.id)
        .join(Organization, Membership.organization_id == Organization.id)
        .where(
            Membership.person_id == person.id,
            Membership.is_active.is_(True),
            Organization.is_active.is_(True),
        )
        .order_by(Card.id.desc())
    ).all()
    latest: dict[int, Card] = {}
    for card in cards:
        current = latest.get(card.membership_id)
        if current is None or (card.status == CARD_ACTIVE and current.status != CARD_ACTIVE):
            latest[card.membership_id] = card
    return sorted(latest.values(), key=lambda c: (c.status != CARD_ACTIVE, -c.id))


@router.get("/cards/me", response_model=list[CardResponse])
def my_cards(person: Person = Depends(get_current_person), db: Session = Depends(get_db)) -> list[CardResponse]:
    return [card_response(c) for c in _visible_cards(db, person)]


@router.get("/card/me", response_model=CardResponse)
def my_card(person: Person = Depends(get_current_person), db: Session = Depends(get_db)) -> CardResponse:
    cards = _visible_cards(db, person)
    if not cards:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No access card issued")
    return card_response(cards[0])


@router.get("/card/me/qr", response_model=QrRefreshResponse)
def refresh_qr(person: Person = Depends(get_current_person), db: Session = Depends(get_db)) -> QrRefreshResponse:
    cards = _visible_cards(db, person)
    if not cards or cards[0].status != CARD_ACTIVE:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active card")
    settings = get_settings()
    payload = build_live_qr_payload(cards[0].qr_token)
    return QrRefreshResponse(
        qr_payload=payload,
        qr_ttl_seconds=settings.qr_ttl_seconds,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.qr_ttl_seconds),
    )


@router.get("/persons/{person_id}/photo")
def person_photo(
    person_id: int,
    person: Person = Depends(get_current_person),
    db: Session = Depends(get_db),
):
    # Holders may only fetch their own photo from the mobile app.
    if person.id != person_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Forbidden")
    face = db.scalar(select(FaceTemplate).where(FaceTemplate.person_id == person_id))
    if face is None or not face.photo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rasm topilmadi")
    return Response(face.photo, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})
