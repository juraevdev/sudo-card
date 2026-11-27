from __future__ import annotations

import logging
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import require_scanner
from ..face import FaceEngine, InvalidImageError, best_match, embedding_from_bytes, embedding_to_bytes
from ..models import FaceScan, FaceTemplate, Membership, Person, Scanner, utcnow
from ..rate_limit import check_scan_rate
from ..schemas import EnrollRegisterIn, MemberOut, ScanResponse, ScannerInfo
from ..services import card_response, create_activation_code, issue_card, purge_old_scans

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/enroll", tags=["enroll"])

SCAN_MESSAGES = {
    "no_face": "Yuz topilmadi. Kameraga to'g'ri qarang",
    "multiple_faces": "Kadrda faqat bitta yuz bo'lishi kerak",
    "too_far": "Kameraga yaqinroq keling",
    "matched": "Karta egasi topildi",
    "new": "Yangi yuz. Ro'yxatdan o'ting",
}

_ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "application/octet-stream",
    "",
    None,
}


def get_face_engine(request: Request) -> FaceEngine:
    engine = getattr(request.app.state, "face_engine", None)
    if engine is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Yuz moduli yuklanmagan")
    return engine


def _closest_person(db: Session, embedding) -> tuple[int, float] | None:
    settings = get_settings()
    candidates = [
        (row.person_id, row.embedding)
        for row in db.scalars(select(FaceTemplate).where(FaceTemplate.model == settings.face_model_name))
    ]
    match = best_match(embedding, candidates)
    if match is None or match[1] < settings.face_match_threshold:
        return None
    return match


def _member_out(db: Session, person: Person, org_id: int, *, activation_code: str | None = None) -> MemberOut:
    membership = db.scalar(
        select(Membership).where(
            Membership.person_id == person.id,
            Membership.organization_id == org_id,
            Membership.is_active.is_(True),
        )
    )
    if membership is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Karta topilmadi")
    card = next((c for c in membership.cards if c.status == "active"), None)
    if card is None and membership.cards:
        card = membership.cards[-1]
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Karta topilmadi")
    return MemberOut(
        person_id=person.id,
        membership_id=membership.id,
        card=card_response(card),
        activation_code=activation_code,
    )


@router.get("/me", response_model=ScannerInfo)
def scanner_info(scanner: Scanner = Depends(require_scanner("gate", "enroll"))) -> ScannerInfo:
    return ScannerInfo(
        id=scanner.id,
        name=scanner.name,
        mode=scanner.mode,
        organization=scanner.organization.name,
        organization_slug=scanner.organization.slug,
        location=scanner.location.name if scanner.location else None,
    )


@router.post("/scan", response_model=ScanResponse)
def scan_face(
    request: Request,
    image: UploadFile = File(...),
    scanner: Scanner = Depends(require_scanner("enroll")),
    db: Session = Depends(get_db),
    face_engine: FaceEngine = Depends(get_face_engine),
):
    check_scan_rate(request)
    if secrets.randbelow(50) == 0:
        try:
            purge_old_scans(db)
        except Exception:
            logger.exception("face_scans cleanup failed")
            db.rollback()

    settings = get_settings()
    content_type = (image.content_type or "").split(";")[0].strip().lower()
    if content_type not in _ALLOWED_IMAGE_TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Faqat rasm fayli qabul qilinadi")

    data = image.file.read(settings.max_upload_bytes + 1)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rasm yuborilmadi")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Rasm hajmi juda katta")

    try:
        analysis = face_engine.analyze(data)
    except InvalidImageError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    if analysis.status != "ok":
        return ScanResponse(
            status=analysis.status,
            message=SCAN_MESSAGES.get(analysis.status, "Yuz topilmadi"),
        )

    scan = FaceScan(
        token=secrets.token_urlsafe(24),
        scanner_id=scanner.id,
        model=settings.face_model_name,
        embedding=embedding_to_bytes(analysis.embedding),
        photo=analysis.photo_jpeg,
    )
    match = _closest_person(db, analysis.embedding)
    if match is None:
        db.add(scan)
        db.commit()
        return ScanResponse(status="new", message=SCAN_MESSAGES["new"], scan_token=scan.token)

    person = db.get(Person, match[0])
    if person is None or not person.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Odam topilmadi")

    membership = db.scalar(
        select(Membership).where(
            Membership.person_id == person.id,
            Membership.organization_id == scanner.organization_id,
        )
    )
    activation = None
    if membership is None:
        db.add(scan)
        db.commit()
        return ScanResponse(status="new", message=SCAN_MESSAGES["new"], scan_token=scan.token)

    if not any(c.status == "active" for c in membership.cards):
        card = issue_card(db, membership)
        activation = create_activation_code(db, card)

    scan.person_id = person.id
    db.add(scan)
    db.commit()
    return ScanResponse(
        status="matched",
        message=SCAN_MESSAGES["matched"],
        similarity=round(match[1], 4),
        student=_member_out(db, person, scanner.organization_id, activation_code=activation),
    )


@router.post("/register", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def register_member(
    payload: EnrollRegisterIn,
    scanner: Scanner = Depends(require_scanner("enroll")),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    scan = db.scalar(select(FaceScan).where(FaceScan.token == payload.scan_token))
    if scan is None or scan.person_id is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Skaner ma'lumoti topilmadi, qayta skanerlang")

    created = scan.created_at
    if created.tzinfo is None:
        age = utcnow().replace(tzinfo=None) - created
    else:
        age = utcnow() - created
    if age > timedelta(minutes=settings.pending_scan_ttl_minutes):
        raise HTTPException(status.HTTP_410_GONE, "Skaner muddati tugagan, qayta skanerlang")

    try:
        embedding = embedding_from_bytes(scan.embedding)
    except InvalidImageError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    attrs = dict(payload.attributes)
    if payload.age is not None:
        attrs.setdefault("age", payload.age)
    if payload.faculty:
        attrs.setdefault("faculty", payload.faculty.strip())

    person = None
    if payload.phone:
        person = db.scalar(select(Person).where(Person.phone == payload.phone))
    if person is None:
        existing = _closest_person(db, embedding)
        if existing is not None:
            person = db.get(Person, existing[0])
    if person is None:
        person = Person(full_name=payload.full_name, phone=payload.phone)
        db.add(person)
        db.flush()
        db.add(
            FaceTemplate(
                person_id=person.id,
                model=settings.face_model_name,
                embedding=scan.embedding,
                photo=scan.photo,
            )
        )
    elif person.face is None:
        db.add(
            FaceTemplate(
                person_id=person.id,
                model=settings.face_model_name,
                embedding=scan.embedding,
                photo=scan.photo,
            )
        )

    membership = db.scalar(
        select(Membership).where(
            Membership.person_id == person.id,
            Membership.organization_id == scanner.organization_id,
        )
    )
    if membership is None:
        member_code = (payload.member_code or "").strip() or f"M-{person.id:06d}"
        membership = Membership(
            person=person,
            organization=scanner.organization,
            holder_type=payload.holder_type,
            member_code=member_code,
            attributes=attrs,
        )
        db.add(membership)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "A'zolik kodi band") from exc
    else:
        membership.attributes = {**(membership.attributes or {}), **attrs}

    card = next((c for c in membership.cards if c.status == "active"), None)
    if card is None:
        card = issue_card(db, membership)

    activation = create_activation_code(db, card)
    scan.person_id = person.id
    person_id = person.id
    org_id = scanner.organization_id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ro'yxatdan o'tishda konflikt") from exc

    person = db.get(Person, person_id)
    if person is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Ro'yxatdan o'tish yakunlanmadi")
    return _member_out(db, person, org_id, activation_code=activation)
