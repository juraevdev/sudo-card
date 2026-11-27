from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..models import CARD_ACTIVE, Card, Location, Membership, Organization, Person, Scanner
from ..schemas import (
    CardResponse,
    LocationCreate,
    LocationOut,
    MemberCreate,
    MemberOut,
    OrganizationCreate,
    OrganizationOut,
    RevokeRequest,
    ScannerCreate,
    ScannerCreated,
    ScannerOut,
)
from ..security import hash_password, new_scanner_key
from ..services import (
    CardConflictError,
    active_card,
    card_response,
    create_activation_code,
    issue_card,
    revoke_card,
)

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _commit_or_conflict(db: Session, detail: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail) from exc


def _get_org(db: Session, org_id: int) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization not found")
    return org


# --- Organizations & locations ----------------------------------------------


@router.post("/organizations", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
def create_organization(body: OrganizationCreate, db: Session = Depends(get_db)) -> Organization:
    org = Organization(**body.model_dump(by_alias=False))
    db.add(org)
    _commit_or_conflict(db, "Slug or card prefix already in use")
    return org


@router.get("/organizations", response_model=list[OrganizationOut])
def list_organizations(db: Session = Depends(get_db)) -> list[Organization]:
    return list(db.scalars(select(Organization).order_by(Organization.id)))


@router.post(
    "/organizations/{org_id}/locations",
    response_model=LocationOut,
    status_code=status.HTTP_201_CREATED,
)
def create_location(org_id: int, body: LocationCreate, db: Session = Depends(get_db)) -> Location:
    location = Location(organization=_get_org(db, org_id), name=body.name)
    db.add(location)
    _commit_or_conflict(db, "Location name already exists in this organization")
    return location


@router.get("/organizations/{org_id}/locations", response_model=list[LocationOut])
def list_locations(org_id: int, db: Session = Depends(get_db)) -> list[Location]:
    return list(_get_org(db, org_id).locations)


# --- Scanners ---------------------------------------------------------------


@router.post(
    "/organizations/{org_id}/scanners",
    response_model=ScannerCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_scanner(org_id: int, body: ScannerCreate, db: Session = Depends(get_db)) -> ScannerCreated:
    org = _get_org(db, org_id)
    if body.location_id is not None:
        location = db.get(Location, body.location_id)
        if location is None or location.organization_id != org.id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Location does not belong to this organization")
    raw, prefix, key_hash = new_scanner_key()
    scanner = Scanner(
        organization=org,
        location_id=body.location_id,
        name=body.name,
        mode=body.mode,
        key_prefix=prefix,
        key_hash=key_hash,
    )
    db.add(scanner)
    db.commit()
    return ScannerCreated(**ScannerOut.model_validate(scanner).model_dump(by_alias=False), api_key=raw)


@router.get("/organizations/{org_id}/scanners", response_model=list[ScannerOut])
def list_scanners(org_id: int, db: Session = Depends(get_db)) -> list[Scanner]:
    return list(_get_org(db, org_id).scanners)


@router.post("/scanners/{scanner_id}/deactivate", response_model=ScannerOut)
def deactivate_scanner(scanner_id: int, db: Session = Depends(get_db)) -> Scanner:
    scanner = db.get(Scanner, scanner_id)
    if scanner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scanner not found")
    scanner.is_active = False
    db.commit()
    return scanner


# --- Members & cards --------------------------------------------------------


@router.post(
    "/organizations/{org_id}/members",
    response_model=MemberOut,
    status_code=status.HTTP_201_CREATED,
)
def create_member(org_id: int, body: MemberCreate, db: Session = Depends(get_db)) -> MemberOut:
    """Registers a holder in the organization and issues the first card.

    A person already known by phone (e.g. a student who is also a library reader)
    is reused, so one human has one identity across organizations.
    """
    org = _get_org(db, org_id)
    person = db.scalar(select(Person).where(Person.phone == body.phone)) if body.phone else None
    if person is None:
        person = Person(full_name=body.full_name, phone=body.phone)
        db.add(person)
    if body.password:
        person.password_hash = hash_password(body.password)

    membership = Membership(
        person=person,
        organization=org,
        holder_type=body.holder_type,
        member_code=body.member_code.strip(),
        attributes=body.attributes,
    )
    db.add(membership)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Member code already used, or this person is already a member",
        ) from exc
    card = issue_card(db, membership, access_level=body.access_level, valid_days=body.valid_days)
    activation = create_activation_code(db, card)
    db.commit()
    return MemberOut(
        person_id=person.id,
        membership_id=membership.id,
        card=card_response(card),
        activation_code=activation,
    )


@router.post("/cards/{card_id}/revoke", response_model=CardResponse)
def revoke(card_id: int, body: RevokeRequest, db: Session = Depends(get_db)) -> CardResponse:
    card = db.get(Card, card_id)
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Card not found")
    if card.status == CARD_ACTIVE:
        revoke_card(card, body.reason)
        db.commit()
    return card_response(card)


@router.post(
    "/memberships/{membership_id}/cards",
    response_model=CardResponse,
    status_code=status.HTTP_201_CREATED,
)
def reissue_card(membership_id: int, db: Session = Depends(get_db)) -> CardResponse:
    """Revokes the current card (lost phone, compromised QR, ...) and issues a new one."""
    membership = db.get(Membership, membership_id)
    if membership is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")
    current = active_card(db, membership)
    if current is not None:
        revoke_card(current, "reissued")
        db.flush()
    try:
        card = issue_card(db, membership, access_level=current.access_level if current else None)
    except CardConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    create_activation_code(db, card)
    db.commit()
    return card_response(card)
