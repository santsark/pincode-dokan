"""Backend regression tests for Parar Dokan marketplace."""
import os
import time
import pytest
import requests
from pymongo import MongoClient
from bson import ObjectId

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://pincode-dokan.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_MOBILE = "9000000001"
ADMIN_PASSWORD = "PararAdmin@2026"

# Use timestamp-based mobile suffix to avoid lockouts/dupe users
TS = str(int(time.time()))[-6:]
BUYER_MOBILE = f"7{TS}0001"[:10].ljust(10, "0")
SELLER_MOBILE = f"8{TS}0002"[:10].ljust(10, "0")
DP_MOBILE = f"9{TS}0003"[:10].ljust(10, "0")

VALID_PINCODE = "700089"
INVALID_PINCODE = "700999"
NON6_PINCODE = "70089"

created_ids = []


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    yield s
    # Cleanup
    try:
        from motor.motor_asyncio import AsyncIOMotorClient  # noqa
    except Exception:
        pass
    try:
        mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
        db = mc[os.environ.get("DB_NAME", "test_database")]
        db.users.delete_many({"mobile": {"$in": [BUYER_MOBILE, SELLER_MOBILE, DP_MOBILE]}})
        db.login_attempts.delete_many({"identifier": {"$in": [BUYER_MOBILE, SELLER_MOBILE, DP_MOBILE]}})
        for cid in created_ids:
            try:
                db.users.delete_one({"_id": ObjectId(cid)})
            except Exception:
                pass
        mc.close()
    except Exception as e:
        print("cleanup failed", e)


def _register(session, role, mobile, pincodes=None):
    body = {"name": f"TEST_{role}", "mobile": mobile, "password": "TestPass@123", "role": role}
    if pincodes is not None:
        body["pincodes"] = pincodes
    r = session.post(f"{API}/auth/register", json=body)
    return r


# ---------- Pincodes ----------
def test_list_pincodes(session):
    r = session.get(f"{API}/pincodes")
    assert r.status_code == 200
    data = r.json()
    codes = {p["pincode"] for p in data}
    expected = {"700089", "700055", "700048", "700067", "700028", "700074", "700059", "700080"}
    assert expected.issubset(codes), f"Missing: {expected - codes}"


def test_validate_pincode_valid(session):
    r = session.post(f"{API}/pincodes/validate", json={"pincode": VALID_PINCODE})
    assert r.status_code == 200
    assert r.json()["pincode"] == VALID_PINCODE


def test_validate_pincode_non6(session):
    r = session.post(f"{API}/pincodes/validate", json={"pincode": NON6_PINCODE})
    assert r.status_code == 422
    assert "6 digits" in r.json()["detail"]


def test_validate_pincode_nonexistent(session):
    r = session.post(f"{API}/pincodes/validate", json={"pincode": INVALID_PINCODE})
    assert r.status_code == 400
    assert "serviceable" in r.json()["detail"].lower()


# ---------- Signup validation ----------
def test_signup_admin_rejected(session):
    r = session.post(f"{API}/auth/register", json={
        "name": "TEST_admin", "mobile": "7777000777", "password": "p@ssword", "role": "admin"})
    assert r.status_code == 422
    assert "admin" in r.json()["detail"].lower()


def test_signup_invalid_mobile_short(session):
    r = session.post(f"{API}/auth/register", json={
        "name": "TEST_a", "mobile": "12345", "password": "p@ssword", "role": "buyer"})
    assert r.status_code == 422


def test_signup_invalid_mobile_prefix(session):
    r = session.post(f"{API}/auth/register", json={
        "name": "TEST_a", "mobile": "5123456789", "password": "p@ssword", "role": "buyer"})
    assert r.status_code == 422


def test_signup_invalid_mobile_letters(session):
    r = session.post(f"{API}/auth/register", json={
        "name": "TEST_a", "mobile": "abcdefghij", "password": "p@ssword", "role": "buyer"})
    assert r.status_code == 422


def test_signup_seller_invalid_pincode(session):
    r = session.post(f"{API}/auth/register", json={
        "name": "TEST_s", "mobile": "7777000888", "password": "p@ssword",
        "role": "seller", "pincodes": [INVALID_PINCODE]})
    assert r.status_code == 400


# ---------- Signup success ----------
@pytest.fixture(scope="module")
def buyer_token(session):
    r = _register(session, "buyer", BUYER_MOBILE)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user"]["role"] == "buyer"
    assert data["user"]["status"] == "active"
    created_ids.append(data["user"]["id"])
    return data["token"]


@pytest.fixture(scope="module")
def seller_token(session):
    r = _register(session, "seller", SELLER_MOBILE, pincodes=[VALID_PINCODE])
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user"]["status"] == "pending_approval"
    assert VALID_PINCODE in data["user"]["pincodes"]
    created_ids.append(data["user"]["id"])
    return data["token"]


@pytest.fixture(scope="module")
def dp_token(session):
    r = _register(session, "delivery_partner", DP_MOBILE, pincodes=[VALID_PINCODE])
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user"]["status"] == "pending_approval"
    created_ids.append(data["user"]["id"])
    return data["token"]


def test_duplicate_mobile_rejected(session, buyer_token):
    r = _register(session, "buyer", BUYER_MOBILE)
    assert r.status_code == 400
    assert "registered" in r.json()["detail"].lower()


# ---------- Login ----------
def test_login_buyer(session, buyer_token):
    r = session.post(f"{API}/auth/login", json={"mobile": BUYER_MOBILE, "password": "TestPass@123"})
    assert r.status_code == 200
    assert r.json()["user"]["mobile"] == BUYER_MOBILE


def test_login_admin(session):
    r = session.post(f"{API}/auth/login", json={"mobile": ADMIN_MOBILE, "password": ADMIN_PASSWORD})
    assert r.status_code == 200
    data = r.json()
    assert data["user"]["role"] == "admin"
    assert data["user"]["status"] == "active"


@pytest.fixture(scope="module")
def admin_token(session):
    r = session.post(f"{API}/auth/login", json={"mobile": ADMIN_MOBILE, "password": ADMIN_PASSWORD})
    assert r.status_code == 200
    return r.json()["token"]


# ---------- RBAC ----------
def _h(token):
    return {"Authorization": f"Bearer {token}"}


def test_no_token_401(session):
    r = session.get(f"{API}/buyer/home")
    assert r.status_code == 401


def test_buyer_cannot_access_seller(session, buyer_token):
    r = session.get(f"{API}/seller/dashboard", headers=_h(buyer_token))
    assert r.status_code == 403


def test_buyer_cannot_access_delivery(session, buyer_token):
    r = session.get(f"{API}/delivery/dashboard", headers=_h(buyer_token))
    assert r.status_code == 403


def test_buyer_cannot_access_admin_users(session, buyer_token):
    r = session.get(f"{API}/admin/users", headers=_h(buyer_token))
    assert r.status_code == 403


def test_buyer_cannot_patch_admin(session, buyer_token):
    r = session.patch(f"{API}/admin/users/aaaaaaaaaaaaaaaaaaaaaaaa/status",
                      json={"status": "approved"}, headers=_h(buyer_token))
    assert r.status_code == 403


def test_buyer_cannot_get_settings(session, buyer_token):
    r = session.get(f"{API}/admin/settings", headers=_h(buyer_token))
    assert r.status_code == 403


def test_seller_cannot_access_buyer(session, seller_token):
    r = session.get(f"{API}/buyer/home", headers=_h(seller_token))
    assert r.status_code == 403


def test_seller_cannot_access_admin(session, seller_token):
    r = session.get(f"{API}/admin/users", headers=_h(seller_token))
    assert r.status_code == 403


# ---------- Buyer flow ----------
def test_buyer_home_no_pincode(session, buyer_token):
    r = session.get(f"{API}/buyer/home", headers=_h(buyer_token))
    assert r.status_code == 200
    data = r.json()
    assert data["selected_pincode"] is None
    assert data["delivery_fee"] is None
    assert data["sellers"] == []


def test_buyer_set_valid_pincode(session, buyer_token):
    r = session.put(f"{API}/buyer/pincode", json={"pincode": VALID_PINCODE}, headers=_h(buyer_token))
    assert r.status_code == 200
    data = r.json()
    assert data["selected_pincode"] == VALID_PINCODE
    assert data["delivery_fee"] == 30


def test_buyer_set_invalid_pincode_non6(session, buyer_token):
    r = session.put(f"{API}/buyer/pincode", json={"pincode": NON6_PINCODE}, headers=_h(buyer_token))
    assert r.status_code == 422


def test_buyer_set_nonexistent_pincode(session, buyer_token):
    r = session.put(f"{API}/buyer/pincode", json={"pincode": INVALID_PINCODE}, headers=_h(buyer_token))
    assert r.status_code == 400


# ---------- Seller / DP dashboard ----------
def test_seller_dashboard(session, seller_token):
    r = session.get(f"{API}/seller/dashboard", headers=_h(seller_token))
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "pending_approval"
    assert data["orders"] == []  # products key removed in phase 2 (products have own endpoint)


def test_delivery_dashboard(session, dp_token):
    r = session.get(f"{API}/delivery/dashboard", headers=_h(dp_token))
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "pending_approval"
    assert "profile" in data  # phase5: dashboard returns partner profile (jobs via /delivery/jobs)


# ---------- Admin settings ----------
def test_admin_settings(session, admin_token):
    r = session.get(f"{API}/admin/settings", headers=_h(admin_token))
    assert r.status_code == 200
    data = r.json()
    assert data["platform_commission_percent"] == 10
    assert data["default_delivery_fee"] == 30
    assert data["delivery_fees"].get(VALID_PINCODE) == 30
    assert len(data["delivery_fees"]) >= 8


# ---------- Admin status change ----------
def test_admin_approve_seller(session, admin_token, seller_token):
    # find seller id
    r = session.get(f"{API}/admin/users?role=seller", headers=_h(admin_token))
    assert r.status_code == 200
    sellers = r.json()
    target = next(s for s in sellers if s["mobile"] == SELLER_MOBILE)
    r = session.patch(f"{API}/admin/users/{target['id']}/status",
                      json={"status": "approved"}, headers=_h(admin_token))
    assert r.status_code == 200
    assert r.json()["status"] == "approved"
    # verify
    r = session.get(f"{API}/seller/dashboard", headers=_h(seller_token))
    assert r.json()["status"] == "approved"


def test_admin_reject_dp(session, admin_token, dp_token):
    r = session.get(f"{API}/admin/users?role=delivery_partner", headers=_h(admin_token))
    target = next(s for s in r.json() if s["mobile"] == DP_MOBILE)
    r = session.patch(f"{API}/admin/users/{target['id']}/status",
                      json={"status": "rejected"}, headers=_h(admin_token))
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"


def test_admin_suspend_buyer(session, admin_token, buyer_token):
    r = session.get(f"{API}/admin/users?role=buyer", headers=_h(admin_token))
    target = next(s for s in r.json() if s["mobile"] == BUYER_MOBILE)
    r = session.patch(f"{API}/admin/users/{target['id']}/status",
                      json={"status": "suspended"}, headers=_h(admin_token))
    assert r.status_code == 200
    # restore
    r = session.patch(f"{API}/admin/users/{target['id']}/status",
                      json={"status": "active"}, headers=_h(admin_token))
    assert r.status_code == 200


def test_admin_invalid_status_for_buyer(session, admin_token):
    r = session.get(f"{API}/admin/users?role=buyer", headers=_h(admin_token))
    target = next(s for s in r.json() if s["mobile"] == BUYER_MOBILE)
    r = session.patch(f"{API}/admin/users/{target['id']}/status",
                      json={"status": "pending_approval"}, headers=_h(admin_token))
    assert r.status_code == 400


def test_admin_cannot_change_admin(session, admin_token):
    r = session.get(f"{API}/admin/users?role=admin", headers=_h(admin_token))
    target = r.json()[0]
    r = session.patch(f"{API}/admin/users/{target['id']}/status",
                      json={"status": "suspended"}, headers=_h(admin_token))
    assert r.status_code == 400
