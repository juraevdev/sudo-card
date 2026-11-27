from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

OrgKind = Literal["university", "college", "school", "library", "it_park", "coworking", "other"]
HolderType = Literal["student", "teacher", "staff", "reader", "member", "guest"]
ScannerMode = Literal["gate", "enroll", "both"]


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
        from_attributes=True,
    )


class LoginRequest(CamelModel):
    student_id: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class ActivateRequest(CamelModel):
    code: str = Field(min_length=8, max_length=20)
    device_name: str = Field(default="Phone", min_length=1, max_length=120)
    platform: str = Field(default="android", max_length=16)


class TokenResponse(CamelModel):
    access_token: str
    token_type: str = "bearer"


class ActivateResponse(CamelModel):
    access_token: str
    token_type: str = "bearer"
    card: "CardResponse"


class CardResponse(CamelModel):
    full_name: str
    student_id: str
    card_id: str
    organization: str
    organization_slug: str
    holder_type: str
    access: str
    issue_date: date
    valid_until: date
    qr_payload: str
    qr_ttl_seconds: int = 30
    revoked: bool
    photo_url: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class QrRefreshResponse(CamelModel):
    qr_payload: str
    qr_ttl_seconds: int
    expires_at: datetime


class VerifyRequest(CamelModel):
    token: str = Field(min_length=8, max_length=2048, description="Raw QR contents")


class VerifyResponse(CamelModel):
    allowed: bool
    reason: str
    card_id: str | None = None
    student_id: str | None = None
    full_name: str | None = None
    holder_type: str | None = None
    access: str | None = None
    photo_url: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str


class OrganizationCreate(CamelModel):
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    name: str = Field(min_length=2, max_length=200)
    kind: OrgKind = "other"
    card_prefix: str = Field(min_length=2, max_length=8, pattern=r"^[A-Z0-9]+$")


class OrganizationOut(CamelModel):
    id: int
    slug: str
    name: str
    kind: str
    card_prefix: str
    is_active: bool


class LocationCreate(CamelModel):
    name: str = Field(min_length=2, max_length=120)


class LocationOut(CamelModel):
    id: int
    organization_id: int
    name: str
    is_active: bool


class ScannerCreate(CamelModel):
    name: str = Field(min_length=2, max_length=120)
    mode: ScannerMode = "gate"
    location_id: int | None = None


class ScannerOut(CamelModel):
    id: int
    organization_id: int
    location_id: int | None
    name: str
    mode: str
    key_prefix: str
    is_active: bool
    last_seen_at: datetime | None


class ScannerCreated(ScannerOut):
    api_key: str


class ScannerInfo(CamelModel):
    id: int
    name: str
    mode: str
    organization: str
    organization_slug: str
    location: str | None = None


class MemberCreate(CamelModel):
    full_name: str
    phone: str | None = None
    holder_type: HolderType = "student"
    member_code: str = Field(min_length=2, max_length=64)
    attributes: dict[str, Any] = Field(default_factory=dict)
    access_level: str | None = Field(default=None, max_length=32)
    valid_days: int = Field(default=365, ge=1, le=3650)
    password: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def _full_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3 or len(v) > 200:
            raise ValueError("Full name must be 3-200 characters")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        if v is None:
            return None
        digits = re.sub(r"\D", "", v)
        if len(digits) == 9:
            digits = "998" + digits
        if not re.fullmatch(r"998\d{9}", digits):
            raise ValueError("Phone must look like +998 XX XXX XX XX")
        return f"+{digits}"


class MemberOut(CamelModel):
    person_id: int
    membership_id: int
    card: CardResponse
    activation_code: str | None = None


class RevokeRequest(CamelModel):
    reason: str | None = Field(default=None, max_length=255)


class EnrollRegisterIn(CamelModel):
    scan_token: str = Field(min_length=10, max_length=64)
    full_name: str
    phone: str | None = None
    holder_type: HolderType = "student"
    member_code: str | None = Field(default=None, max_length=64)
    attributes: dict[str, Any] = Field(default_factory=dict)
    age: int | None = Field(default=None, ge=14, le=100)
    faculty: str | None = None

    @field_validator("full_name")
    @classmethod
    def _full_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 5 or len(v) > 200 or len(v.split(" ")) < 2:
            raise ValueError("Ism va familiyani to'liq kiriting")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return MemberCreate._phone(v)


class ScanResponse(CamelModel):
    status: Literal["matched", "new", "no_face", "multiple_faces", "too_far"]
    message: str
    scan_token: str | None = None
    similarity: float | None = None
    student: MemberOut | None = None
