from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ActivationCode, Device, Membership, Person, utcnow
from ..schemas import ActivateRequest, ActivateResponse, LoginRequest, TokenResponse
from ..security import create_access_token, hash_activation_code, hash_password, verify_password
from ..services import card_response

router = APIRouter(prefix="/auth", tags=["auth"])

_DUMMY_HASH = hash_password("dummy-password-for-timing")


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    persons = db.scalars(
        select(Person)
        .join(Membership, Membership.person_id == Person.id)
        .where(Membership.member_code == body.student_id.strip())
        .distinct()
    ).all()
    candidates = [p for p in persons if p.password_hash]
    if not candidates:
        verify_password(body.password, _DUMMY_HASH)
    person = next((p for p in candidates if verify_password(body.password, p.password_hash)), None)
    if person is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid ID or password")
    if not person.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")
    return TokenResponse(access_token=create_access_token(str(person.id)))


@router.post("/activate", response_model=ActivateResponse)
def activate(body: ActivateRequest, db: Session = Depends(get_db)) -> ActivateResponse:
    """Binds the card to this phone using a one-time activation code from the scanner."""
    code_hash = hash_activation_code(body.code)
    row = db.scalar(select(ActivationCode).where(ActivationCode.code_hash == code_hash))
    if row is None or row.used_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Faollashtirish kodi noto'g'ri yoki ishlatilgan")
    expires = row.expires_at
    now = utcnow()
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
    if now > expires:
        raise HTTPException(status.HTTP_410_GONE, "Faollashtirish kodi muddati tugagan")

    card = row.card
    person = card.membership.person
    if not person.is_active or card.status != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Karta yoki hisob faol emas")

    device = Device(
        person_id=person.id,
        name=body.device_name.strip() or "Phone",
        platform=body.platform.strip().lower() or "android",
        last_seen_at=utcnow(),
    )
    db.add(device)
    db.flush()
    card.device_id = device.id
    row.used_at = utcnow()
    db.commit()
    return ActivateResponse(
        access_token=create_access_token(str(person.id)),
        card=card_response(card),
    )
