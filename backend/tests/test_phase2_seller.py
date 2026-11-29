"""Phase 2 backend tests: seller onboarding, product catalog, admin approvals, buyer visibility."""
import io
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
PWD = "TestPass@123"

TS = str(int(time.time()))[-5:]
SELLER_A = f"7{TS}11111"[:10]
SELLER_B = f"8{TS}22222"[:10]
BUYER = f"9{TS}33333"[:10]
DP = f"6{TS}44444"[:10]

VALID_PIN = "700089"
OTHER_PIN = "700055"
INVALID_PIN = "700999"

_cleanup_mobiles = [SELLER_A, SELLER_B, BUYER, DP]


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    yield sess
    try:
        mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
        db = mc[os.environ.get("DB_NAME", "test_database")]
        users = list(db.users.find({"mobile": {"$in": _cleanup_mobiles}}))
        uids = [str(u["_id"]) for u in users]
        db.seller_profiles.delete_many({"user_id": {"$in": uids}})
        db.products.delete_many({"seller_id": {"$in": uids}})
        db.files.delete_many({"owner_id": {"$in": uids}})
        db.users.delete_many({"mobile": {"$in": _cleanup_mobiles}})
        db.login_attempts.delete_many({"identifier": {"$in": _cleanup_mobiles}})
        mc.close()
    except Exception as e:
        print("cleanup err", e)


def _register(s, role, mobile, pincodes=None):
    body = {"name": f"TEST_{role}_{mobile[-4:]}", "mobile": mobile, "password": PWD, "role": role}
    if pincodes is not None:
        body["pincodes"] = pincodes
    r = s.post(f"{API}/auth/register", json=body)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def admin_tok(s):
    r = s.post(f"{API}/auth/login", json={"mobile": ADMIN_MOBILE, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def seller_a(s):
    d = _register(s, "seller", SELLER_A, pincodes=[VALID_PIN])
    return d  # has token + user


@pytest.fixture(scope="module")
def seller_b(s):
    d = _register(s, "seller", SELLER_B, pincodes=[VALID_PIN])
    return d


@pytest.fixture(scope="module")
def buyer(s):
    return _register(s, "buyer", BUYER)


@pytest.fixture(scope="module")
def dp(s):
    return _register(s, "delivery_partner", DP, pincodes=[VALID_PIN])


# ---------- role enforcement on new endpoints ----------
def test_buyer_cannot_access_seller_profile(s, buyer):
    r = s.get(f"{API}/seller/profile", headers=_h(buyer["token"]))
    assert r.status_code == 403


def test_buyer_upload_requires_file(s, buyer):
    # phase6: buyers may upload dispute photos; missing file -> 422
    r = s.post(f"{API}/uploads", headers=_h(buyer["token"]))
    assert r.status_code == 422


def test_buyer_cannot_list_approvals(s, buyer):
    r = s.get(f"{API}/admin/approvals/sellers", headers=_h(buyer["token"]))
    assert r.status_code == 403


def test_dp_cannot_list_products(s, dp):
    r = s.get(f"{API}/seller/products", headers=_h(dp["token"]))
    assert r.status_code == 403


def test_seller_cannot_approve(s, seller_a):
    r = s.post(f"{API}/admin/sellers/aaaaaaaaaaaaaaaaaaaaaaaa/approve", headers=_h(seller_a["token"]))
    assert r.status_code == 403


# ---------- product endpoints require profile ----------
def test_products_blocked_without_profile(s, seller_a):
    r = s.get(f"{API}/seller/products", headers=_h(seller_a["token"]))
    assert r.status_code == 403
    assert "profile" in r.json()["detail"].lower()


def test_create_product_blocked_without_profile(s, seller_a):
    r = s.post(f"{API}/seller/products", headers=_h(seller_a["token"]), json={
        "name": "X", "category": "Grocery", "price": 10, "unit": "pc", "stock": 1})
    assert r.status_code == 403


# ---------- categories ----------
def test_categories_list(s, seller_a):
    r = s.get(f"{API}/seller/categories", headers=_h(seller_a["token"]))
    assert r.status_code == 200
    cats = r.json()
    assert "Grocery" in cats and "Pharmacy-OTC" in cats and len(cats) == 8


# ---------- profile validation ----------
PROFILE_OK = {
    "shop_name": "TEST_Shop", "owner_name": "Owner", "shop_address": "12 MG Road, Kolkata",
    "shop_pincode": VALID_PIN, "category": "Grocery", "gstin": None, "shop_photo": None,
    "opening_time": "08:00", "closing_time": "21:00", "serviceable_pincodes": [VALID_PIN],
}


def test_profile_bad_gstin(s, seller_a):
    body = {**PROFILE_OK, "gstin": "bad"}
    r = s.put(f"{API}/seller/profile", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 422
    assert "gstin" in r.json()["detail"].lower() or "15" in r.json()["detail"]


def test_profile_empty_serviceable(s, seller_a):
    body = {**PROFILE_OK, "serviceable_pincodes": []}
    r = s.put(f"{API}/seller/profile", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 422


def test_profile_bad_shop_pincode(s, seller_a):
    body = {**PROFILE_OK, "shop_pincode": INVALID_PIN}
    r = s.put(f"{API}/seller/profile", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 400
    assert "serviceable" in r.json()["detail"].lower()


def test_profile_bad_category(s, seller_a):
    body = {**PROFILE_OK, "category": "Hardware"}
    r = s.put(f"{API}/seller/profile", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 422


def test_profile_bad_time(s, seller_a):
    body = {**PROFILE_OK, "opening_time": "25:00"}
    r = s.put(f"{API}/seller/profile", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 422


# ---------- successful profile submission ----------
def test_profile_submit_ok(s, seller_a):
    r = s.put(f"{API}/seller/profile", json=PROFILE_OK, headers=_h(seller_a["token"]))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "pending_approval"
    assert data["profile"]["shop_name"] == "TEST_Shop"
    assert data["profile"]["gstin"] is None
    # GET verifies persistence
    r2 = s.get(f"{API}/seller/profile", headers=_h(seller_a["token"]))
    assert r2.status_code == 200
    assert r2.json()["profile"]["shop_pincode"] == VALID_PIN


def test_profile_submit_seller_b(s, seller_b):
    body = {**PROFILE_OK, "shop_name": "TEST_ShopB"}
    r = s.put(f"{API}/seller/profile", json=body, headers=_h(seller_b["token"]))
    assert r.status_code == 200


def test_dashboard_shows_pending(s, seller_a):
    r = s.get(f"{API}/seller/dashboard", headers=_h(seller_a["token"]))
    assert r.status_code == 200
    assert r.json()["status"] == "pending_approval"
    assert r.json()["profile"]["shop_name"] == "TEST_Shop"


# ---------- uploads ----------
def test_upload_rejects_non_image(s, seller_a):
    files = {"file": ("x.txt", b"hello", "text/plain")}
    r = requests.post(f"{API}/uploads", headers=_h(seller_a["token"]), files=files)
    assert r.status_code == 400


def test_upload_rejects_large_image(s, seller_a):
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (6 * 1024 * 1024)
    files = {"file": ("big.png", big, "image/png")}
    r = requests.post(f"{API}/uploads", headers=_h(seller_a["token"]), files=files)
    assert r.status_code == 400


# Note: Successful upload touches external object storage; we skip to avoid flaky external deps.


# ---------- product creation / validation ----------
PRODUCT_OK = {"name": "TEST_Milk", "description": "1L", "category": "Dairy",
              "price": 60, "mrp": 65, "unit": "pack", "stock": 10, "photos": [], "is_active": True}


def test_product_create_ok(s, seller_a):
    r = s.post(f"{API}/seller/products", json=PRODUCT_OK, headers=_h(seller_a["token"]))
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["seller_id"] and p["price"] == 60 and p["stock"] == 10
    assert "is_deleted" not in p
    # GET
    r2 = s.get(f"{API}/seller/products/{p['id']}", headers=_h(seller_a["token"]))
    assert r2.status_code == 200
    assert r2.json()["name"] == "TEST_Milk"


def test_product_create_5_products_while_pending(s, seller_a):
    for i in range(4):
        body = {**PRODUCT_OK, "name": f"TEST_Item{i}"}
        r = s.post(f"{API}/seller/products", json=body, headers=_h(seller_a["token"]))
        assert r.status_code == 200
    r = s.get(f"{API}/seller/products", headers=_h(seller_a["token"]))
    assert r.status_code == 200
    assert len(r.json()) >= 5


def test_product_price_zero(s, seller_a):
    body = {**PRODUCT_OK, "price": 0}
    r = s.post(f"{API}/seller/products", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 422


def test_product_mrp_less_than_price(s, seller_a):
    body = {**PRODUCT_OK, "price": 60, "mrp": 50}
    r = s.post(f"{API}/seller/products", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 422
    assert "mrp" in r.json()["detail"].lower()


def test_product_negative_stock(s, seller_a):
    body = {**PRODUCT_OK, "stock": -1}
    r = s.post(f"{API}/seller/products", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 422


def test_product_bad_photo_id(s, seller_a):
    body = {**PRODUCT_OK, "photos": ["aaaaaaaaaaaaaaaaaaaaaaaa"]}
    r = s.post(f"{API}/seller/products", json=body, headers=_h(seller_a["token"]))
    assert r.status_code == 400


# ---------- search / patch / delete ----------
def test_product_search(s, seller_a):
    r = s.get(f"{API}/seller/products", params={"q": "Milk"}, headers=_h(seller_a["token"]))
    assert r.status_code == 200
    names = [p["name"] for p in r.json()]
    assert any("Milk" in n for n in names)


def test_product_patch_stock(s, seller_a):
    r = s.get(f"{API}/seller/products", headers=_h(seller_a["token"]))
    pid = r.json()[0]["id"]
    r2 = s.patch(f"{API}/seller/products/{pid}", json={"stock": 0}, headers=_h(seller_a["token"]))
    assert r2.status_code == 200
    assert r2.json()["stock"] == 0
    # GET verify
    r3 = s.get(f"{API}/seller/products/{pid}", headers=_h(seller_a["token"]))
    assert r3.json()["stock"] == 0


def test_product_patch_active_toggle(s, seller_a):
    r = s.get(f"{API}/seller/products", headers=_h(seller_a["token"]))
    pid = r.json()[0]["id"]
    r2 = s.patch(f"{API}/seller/products/{pid}", json={"is_active": False}, headers=_h(seller_a["token"]))
    assert r2.status_code == 200
    assert r2.json()["is_active"] is False
    s.patch(f"{API}/seller/products/{pid}", json={"is_active": True}, headers=_h(seller_a["token"]))


def test_product_soft_delete(s, seller_a):
    r = s.post(f"{API}/seller/products", json={**PRODUCT_OK, "name": "TEST_ToDelete"}, headers=_h(seller_a["token"]))
    pid = r.json()["id"]
    r2 = s.delete(f"{API}/seller/products/{pid}", headers=_h(seller_a["token"]))
    assert r2.status_code == 200
    # soft delete: GET returns 404 but DB record kept
    r3 = s.get(f"{API}/seller/products/{pid}", headers=_h(seller_a["token"]))
    assert r3.status_code == 404
    # verify in mongo
    mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
    db = mc[os.environ.get("DB_NAME", "test_database")]
    doc = db.products.find_one({"_id": ObjectId(pid)})
    assert doc is not None and doc["is_deleted"] is True
    mc.close()


# ---------- cross-seller isolation ----------
def test_seller_b_cannot_see_a_products(s, seller_a, seller_b):
    r = s.get(f"{API}/seller/products", headers=_h(seller_b["token"]))
    assert r.status_code == 200
    names = [p["name"] for p in r.json()]
    assert not any(n.startswith("TEST_Milk") or n.startswith("TEST_Item") for n in names)


def test_seller_b_cannot_access_a_product(s, seller_a, seller_b):
    r = s.get(f"{API}/seller/products", headers=_h(seller_a["token"]))
    pid = r.json()[0]["id"]
    for method, path, body in [
        ("GET", f"{API}/seller/products/{pid}", None),
        ("PATCH", f"{API}/seller/products/{pid}", {"stock": 1}),
        ("DELETE", f"{API}/seller/products/{pid}", None),
        ("PUT", f"{API}/seller/products/{pid}", PRODUCT_OK),
    ]:
        rr = s.request(method, path, headers=_h(seller_b["token"]), json=body)
        assert rr.status_code == 404, f"{method} returned {rr.status_code}"


# ---------- admin approval flow ----------
def test_admin_sees_pending(s, admin_tok, seller_a):
    r = s.get(f"{API}/admin/approvals/sellers", headers=_h(admin_tok))
    assert r.status_code == 200
    mobiles = [x["user"]["mobile"] for x in r.json()]
    assert SELLER_A in mobiles
    found = next(x for x in r.json() if x["user"]["mobile"] == SELLER_A)
    assert found["profile"]["shop_name"] == "TEST_Shop"


def test_reject_requires_reason(s, admin_tok, seller_b):
    r = s.get(f"{API}/admin/users?role=seller", headers=_h(admin_tok))
    sid = next(u for u in r.json() if u["mobile"] == SELLER_B)["id"]
    rr = s.post(f"{API}/admin/sellers/{sid}/reject", json={"reason": "no"}, headers=_h(admin_tok))
    assert rr.status_code == 422  # min_length 3
    rr = s.post(f"{API}/admin/sellers/{sid}/reject", json={"reason": "Shop photo unclear, please resubmit"}, headers=_h(admin_tok))
    assert rr.status_code == 200
    assert rr.json()["status"] == "rejected"


def test_rejected_seller_sees_reason_and_can_resubmit(s, seller_b):
    r = s.get(f"{API}/seller/dashboard", headers=_h(seller_b["token"]))
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"
    assert r.json()["profile"]["rejection_reason"].startswith("Shop photo")
    # resubmit
    body = {**PROFILE_OK, "shop_name": "TEST_ShopB2"}
    r = s.put(f"{API}/seller/profile", json=body, headers=_h(seller_b["token"]))
    assert r.status_code == 200
    assert r.json()["status"] == "pending_approval"


def test_approve_seller(s, admin_tok, seller_a):
    r = s.get(f"{API}/admin/users?role=seller", headers=_h(admin_tok))
    sid = next(u for u in r.json() if u["mobile"] == SELLER_A)["id"]
    rr = s.post(f"{API}/admin/sellers/{sid}/approve", headers=_h(admin_tok))
    assert rr.status_code == 200
    assert rr.json()["status"] == "approved"
    # dashboard reflects
    r2 = s.get(f"{API}/seller/dashboard", headers=_h(seller_a["token"]))
    assert r2.json()["status"] == "approved"


def test_approved_seller_cannot_edit_profile(s, seller_a):
    r = s.put(f"{API}/seller/profile", json=PROFILE_OK, headers=_h(seller_a["token"]))
    assert r.status_code == 400


def test_approve_nonexistent_404(s, admin_tok):
    r = s.post(f"{API}/admin/sellers/aaaaaaaaaaaaaaaaaaaaaaaa/approve", headers=_h(admin_tok))
    assert r.status_code == 404


# ---------- buyer visibility ----------
def test_buyer_sees_approved_seller(s, buyer, seller_a):
    s.put(f"{API}/buyer/pincode", json={"pincode": VALID_PIN}, headers=_h(buyer["token"]))
    r = s.get(f"{API}/buyer/home", headers=_h(buyer["token"]))
    assert r.status_code == 200
    sids = [x["seller_id"] for x in r.json()["sellers"]]
    assert seller_a["user"]["id"] in sids


def test_buyer_does_not_see_pending_seller(s, buyer, seller_b):
    r = s.get(f"{API}/buyer/home", headers=_h(buyer["token"]))
    sids = [x["seller_id"] for x in r.json()["sellers"]]
    assert seller_b["user"]["id"] not in sids


def test_buyer_products_for_pending_seller_404(s, buyer, seller_b):
    r = s.get(f"{API}/buyer/sellers/{seller_b['user']['id']}/products", headers=_h(buyer["token"]))
    assert r.status_code == 404


def test_buyer_products_only_active_non_deleted(s, buyer, seller_a):
    # seller_a is approved. Toggle one product inactive, confirm filtered out.
    sa_tok = seller_a["token"]
    r = s.get(f"{API}/seller/products", headers=_h(sa_tok))
    pid = r.json()[0]["id"]
    s.patch(f"{API}/seller/products/{pid}", json={"is_active": False}, headers=_h(sa_tok))
    r2 = s.get(f"{API}/buyer/sellers/{seller_a['user']['id']}/products", headers=_h(buyer["token"]))
    assert r2.status_code == 200
    returned_ids = [p["id"] for p in r2.json()]
    assert pid not in returned_ids
    # None has is_deleted true
    assert all("is_deleted" not in p for p in r2.json())
    # restore
    s.patch(f"{API}/seller/products/{pid}", json={"is_active": True}, headers=_h(sa_tok))


def test_buyer_wrong_pincode_cannot_view(s, buyer, seller_a):
    s.put(f"{API}/buyer/pincode", json={"pincode": OTHER_PIN}, headers=_h(buyer["token"]))
    r = s.get(f"{API}/buyer/sellers/{seller_a['user']['id']}/products", headers=_h(buyer["token"]))
    assert r.status_code == 404
