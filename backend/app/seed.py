from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Location, Membership, Organization, Person, Scanner
from .security import hash_api_key, hash_password
from .services import issue_card

DEMO_SCANNER_KEY = "dev-scanner-key"


def seed_demo(db: Session) -> None:
    """Dev-only demo data. Never runs when ENVIRONMENT=prod."""
    if db.scalar(select(Organization.id).limit(1)) is not None:
        return

    org = Organization(slug="jizpi-it-park", name="JizPi IT PARK", kind="it_park", card_prefix="UZN")
    entrance = Location(organization=org, name="Asosiy kirish")
    db.add_all(
        [
            org,
            entrance,
            Scanner(
                organization=org,
                location=entrance,
                name="Demo skaner",
                mode="both",
                key_prefix="dev",
                key_hash=hash_api_key(DEMO_SCANNER_KEY),
            ),
        ]
    )

    person = Person(full_name="Murodov Behruz", password_hash=hash_password("park2026"))
    membership = Membership(
        person=person,
        organization=org,
        holder_type="student",
        member_code="SA-104237",
        attributes={},
    )
    db.add_all([person, membership])
    db.flush()
    issue_card(db, membership, issue_date=date(2026, 10, 5), valid_days=365)
    db.commit()
