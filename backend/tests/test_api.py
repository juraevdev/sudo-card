import itertools

import pytest
from pydantic import ValidationError

from app.config import DEV_SECRET_KEY, Settings

from .conftest import ADMIN, DEMO_SCANNER

_seq = itertools.count(1)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _verify(client, scanner_headers, qr_payload):
    res = client.post("/access/verify", headers=scanner_headers, json={"token": qr_payload})
    assert res.status_code == 200, res.text
    return res.json()


def _new_org(client, kind="library"):
    n = next(_seq)
    res = client.post(
        "/admin/organizations",
        headers=ADMIN,
        json={"slug": f"org-{n}", "name": f"Org {n}", "kind": kind, "cardPrefix": f"T{n}"},
    )
    assert res.status_code == 201, res.text
    return res.json()


def _new_scanner(client, org_id, mode="gate"):
    res = client.post(
        f"/admin/organizations/{org_id}/scanners",
        headers=ADMIN,
        json={"name": f"Scanner {next(_seq)}", "mode": mode},
    )
    assert res.status_code == 201, res.text
    return {"X-Scanner-Key": res.json()["apiKey"]}


def _new_member(client, org_id, **overrides):
    body = {
        "fullName": "Karimova Dilnoza",
        "holderType": "reader",
        "memberCode": f"R-{next(_seq)}",
        "password": "reader-pass-1",
        **overrides,
    }
    res = client.post(f"/admin/organizations/{org_id}/members", headers=ADMIN, json=body)
    assert res.status_code == 201, res.text
    return res.json()


def test_demo_login_and_card(client, demo_token):
    res = client.get("/card/me", headers=_auth(demo_token))
    assert res.status_code == 200, res.text
    card = res.json()
    assert card["studentId"] == "SA-104237"
    assert card["organization"] == "JizPi IT PARK"
    assert card["holderType"] == "student"
    assert card["cardId"].startswith("UZN-2026-")
    assert card["qrPayload"].startswith("UZN.")
    assert "Murodov" not in card["qrPayload"]


def test_wrong_password_rejected(client):
    res = client.post("/auth/login", json={"studentId": "SA-104237", "password": "wrong-pass"})
    assert res.status_code == 401


def test_demo_scanner_allows_demo_card(client, demo_token):
    card = client.get("/card/me", headers=_auth(demo_token)).json()
    result = _verify(client, DEMO_SCANNER, card["qrPayload"])
    assert result["allowed"] is True
    assert result["fullName"] == "Murodov Behruz"


def test_invalid_scanner_key(client):
    res = client.post("/access/verify", headers={"X-Scanner-Key": "nope"}, json={"token": "UZN.whatever"})
    assert res.status_code == 401


def test_bare_token_and_tampered_qr_denied(client, demo_token):
    card = client.get("/card/me", headers=_auth(demo_token)).json()
    bare = card["qrPayload"].split(".", 1)[1]
    assert _verify(client, DEMO_SCANNER, bare)["reason"] == "invalid_payload"
    assert _verify(client, DEMO_SCANNER, "UZN.does-not-exist-123")["reason"] == "invalid_payload"
    assert _verify(client, DEMO_SCANNER, card["qrPayload"] + "x")["reason"] == "invalid_payload"


def test_scanner_only_accepts_its_own_organization(client, demo_token):
    library = _new_org(client)
    library_scanner = _new_scanner(client, library["id"])

    park_card = client.get("/card/me", headers=_auth(demo_token)).json()
    denied = _verify(client, library_scanner, park_card["qrPayload"])
    assert denied["allowed"] is False
    assert denied["reason"] == "wrong_organization"
    assert denied["cardId"] is None
    assert denied["fullName"] is None

    reader = _new_member(client, library["id"])
    assert _verify(client, library_scanner, reader["card"]["qrPayload"])["allowed"] is True
    assert _verify(client, DEMO_SCANNER, reader["card"]["qrPayload"])["reason"] == "wrong_organization"


def test_enroll_only_scanner_cannot_verify(client):
    org = _new_org(client)
    enroll = _new_scanner(client, org["id"], mode="enroll")
    res = client.post("/access/verify", headers=enroll, json={"token": "UZN.whatever"})
    assert res.status_code == 403


def test_deactivated_scanner_rejected(client):
    org = _new_org(client)
    res = client.post(
        f"/admin/organizations/{org['id']}/scanners", headers=ADMIN, json={"name": "Lost tablet"}
    )
    scanner = res.json()
    client.post(f"/admin/scanners/{scanner['id']}/deactivate", headers=ADMIN)
    res = client.post(
        "/access/verify", headers={"X-Scanner-Key": scanner["apiKey"]}, json={"token": "UZN.whatever"}
    )
    assert res.status_code == 401


def test_revoke_and_reissue(client):
    org = _new_org(client, kind="university")
    scanner = _new_scanner(client, org["id"])
    member = _new_member(client, org["id"], holderType="student", memberCode="ST-777")
    old_qr = member["card"]["qrPayload"]

    res = client.post(f"/admin/memberships/{member['membershipId']}/cards", headers=ADMIN)
    assert res.status_code == 201, res.text
    new_card = res.json()
    assert new_card["cardId"] != member["card"]["cardId"]

    assert _verify(client, scanner, old_qr)["reason"] == "revoked"
    assert _verify(client, scanner, new_card["qrPayload"])["allowed"] is True

    token = client.post("/auth/login", json={"studentId": "ST-777", "password": "reader-pass-1"}).json()
    mine = client.get("/card/me", headers=_auth(token["accessToken"])).json()
    assert mine["cardId"] == new_card["cardId"]
    assert mine["revoked"] is False


def test_one_person_many_organizations(client):
    university = _new_org(client, kind="university")
    library = _new_org(client, kind="library")
    phone = "+998 90 111 22 33"
    first = _new_member(client, university["id"], holderType="student", phone=phone, memberCode="U-1")
    second = _new_member(client, library["id"], holderType="reader", phone=phone, memberCode="L-1")
    assert first["personId"] == second["personId"]

    token = client.post("/auth/login", json={"studentId": "U-1", "password": "reader-pass-1"}).json()
    cards = client.get("/cards/me", headers=_auth(token["accessToken"])).json()
    assert {c["organizationSlug"] for c in cards} == {university["slug"], library["slug"]}


def test_duplicate_member_code_conflict(client):
    org = _new_org(client)
    _new_member(client, org["id"], memberCode="DUP-1")
    res = client.post(
        f"/admin/organizations/{org['id']}/members",
        headers=ADMIN,
        json={"fullName": "Boshqa Odam", "memberCode": "DUP-1"},
    )
    assert res.status_code == 409


def test_admin_requires_key(client):
    assert client.get("/admin/organizations").status_code == 401
    assert client.get("/admin/organizations", headers={"X-Admin-Key": "wrong"}).status_code == 401


@pytest.mark.parametrize("secret", [DEV_SECRET_KEY, "too-short"])
def test_prod_rejects_weak_secret(secret):
    with pytest.raises(ValidationError):
        Settings(environment="prod", secret_key=secret, admin_api_key="", _env_file=None)


def test_prod_disables_demo_seed():
    settings = Settings(
        environment="prod", secret_key="x" * 40, admin_api_key="", seed_demo=True, _env_file=None
    )
    assert settings.seed_demo is False


def test_activation_code_binds_device(client):
    org = _new_org(client)
    member = _new_member(client, org["id"], memberCode="ACT-1", password="reader-pass-1")
    code = member["activationCode"]
    assert code and "-" in code

    res = client.post(
        "/auth/activate",
        json={"code": code, "deviceName": "Pixel", "platform": "android"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["accessToken"]
    assert body["card"]["cardId"] == member["card"]["cardId"]

    # Code is one-time.
    again = client.post("/auth/activate", json={"code": code, "deviceName": "Other"})
    assert again.status_code == 404


def test_qr_refresh_endpoint(client, demo_token):
    first = client.get("/card/me", headers=_auth(demo_token)).json()["qrPayload"]
    second = client.get("/card/me/qr", headers=_auth(demo_token)).json()["qrPayload"]
    assert first.startswith("UZN.")
    assert second.startswith("UZN.")
    assert _verify(client, DEMO_SCANNER, second)["allowed"] is True
