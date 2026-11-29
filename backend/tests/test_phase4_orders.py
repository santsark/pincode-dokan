"""Phase 4 order lifecycle: state machine, stock restore, privacy, auto-cancel, cron."""
import os
import time
import uuid
import pytest
import requests
from pathlib import Path
from pymongo import MongoClient
from bson import ObjectId
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_MOBILE = "9000000001"
ADMIN_PASSWORD = "PararAdmin@2026"
CRON_SECRET = os.environ["WEBHOOK_CRON_SECRET"]
PIN = "700089"
PWD = "PararTest@2026"
TS = str(int(time.time()))[-6:]
MOBILES = {"buyer": f"74{TS}11", "buyer2": f"84{TS}12", "seller_a": f"94{TS}13", "seller_b": f"64{TS}14"}
S = {}


def mdb():
    return MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def H(t):
    return {"Authorization": f"Bearer {t}"}


def login(m, p):
    r = requests.post(f"{API}/auth/login", json={"mobile": m, "password": p})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def register(role, mobile, name):
    r = requests.post(f"{API}/auth/register", json={"name": name, "mobile": mobile, "password": PWD, "role": role})
    assert r.status_code == 200, r.text
    return r.json()["token"], r.json()["user"]["id"]


def make_seller(key, shop):
    tok, sid = register("seller", MOBILES[key], f"TEST_{shop}")
    r = requests.put(f"{API}/seller/profile", headers=H(tok), json={
        "shop_name": f"TEST_{shop}", "owner_name": "TEST Owner", "shop_address": "1 Test Lane", "shop_pincode": PIN,
        "category": "Grocery", "opening_time": "00:00", "closing_time": "23:59", "serviceable_pincodes": [PIN]})
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/admin/sellers/{sid}/approve", headers=H(S["admin"]))
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/seller/products", headers=H(tok), json={
        "name": f"TEST_{shop}_Rice", "category": "Grocery", "price": 50, "unit": "kg", "stock": 20, "is_active": True})
    assert r.status_code == 200, r.text
    return tok, sid, r.json()["id"]


def make_buyer(key, name):
    tok, bid = register("buyer", MOBILES[key], name)
    assert requests.put(f"{API}/buyer/pincode", headers=H(tok), json={"pincode": PIN}).status_code == 200
    r = requests.post(f"{API}/buyer/addresses", headers=H(tok), json={
        "name": name, "phone": "9812345602", "line1": "12 Test Street", "landmark": "Near Park", "pincode": PIN})
    assert r.status_code == 200, r.text
    return tok, bid, r.json()["id"]


def stock(pid):
    return mdb().products.find_one({"_id": ObjectId(pid)})["stock"]


def place(btok, addr, pid, qty=2):
    r = requests.post(f"{API}/buyer/cart/items", headers=H(btok), json={"product_id": pid, "quantity": qty, "replace_cart": True})
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/buyer/checkout", headers=H(btok), json={"address_id": addr})
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/buyer/payments/{r.json()['payment_id']}/mock-complete", headers=H(btok), json={"outcome": "success"})
    assert r.status_code == 200, r.text
    return r.json()["order"]["id"]


def tr(tok, oid, status, reason=None):
    body = {"status": status}
    if reason is not None:
        body["reason"] = reason
    return requests.post(f"{API}/orders/{oid}/status", headers=H(tok), json=body)


@pytest.fixture(scope="module", autouse=True)
def world():
    S["admin"] = login(ADMIN_MOBILE, ADMIN_PASSWORD)
    S["sa"], S["sa_id"], S["pa"] = make_seller("seller_a", "ShopA")
    S["sb"], S["sb_id"], S["pb"] = make_seller("seller_b", "ShopB")
    S["b"], S["b_id"], S["addr"] = make_buyer("buyer", "TEST_BuyerA")
    S["b2"], S["b2_id"], S["addr2"] = make_buyer("buyer2", "TEST_BuyerB")
    yield
    requests.patch(f"{API}/admin/settings", headers=H(S["admin"]), json={"order_accept_timeout_minutes": 15})
    db = mdb()
    db.settings.update_one({"key": "platform"}, {"$set": {"order_accept_timeout_minutes": 15}})
    ids = [str(u["_id"]) for u in db.users.find({"mobile": {"$in": list(MOBILES.values())}})]
    db.users.delete_many({"_id": {"$in": [ObjectId(i) for i in ids]}})
    db.seller_profiles.delete_many({"user_id": {"$in": ids}})
    db.products.delete_many({"seller_id": {"$in": ids}})
    for c in ("carts", "addresses", "payments", "orders"):
        db[c].delete_many({"buyer_id": {"$in": ids}})
    db.login_attempts.delete_many({"identifier": {"$in": list(MOBILES.values())}})
    db.cron_runs.delete_many({"_id": {"$regex": "^TEST_"}})
    if db.orders.count_documents({}) == 0:
        db.counters.delete_one({"_id": "order"})


# ---- state machine ----
def test_happy_path_and_history():
    before = stock(S["pa"])
    oid = place(S["b"], S["addr"], S["pa"], 2)
    assert stock(S["pa"]) == before - 2
    S["o1"] = oid
    r = tr(S["sa"], oid, "delivered")
    assert r.status_code == 400  # phase5: generic 'delivered' blocked (OTP required)
    r = tr(S["sa"], oid, "accepted")
    assert r.status_code == 200 and r.json()["status"] == "accepted"
    r = tr(S["sa"], oid, "ready_for_pickup")
    assert r.status_code == 200 and r.json()["status"] == "ready_for_pickup"
    h = r.json()["history"]
    assert [x["to_status"] for x in h] == ["placed", "accepted", "ready_for_pickup"]
    for x in h[1:]:
        assert x["actor_role"] == "seller" and x["actor_id"] == S["sa_id"] and x["at"] and "from_status" in x
    assert "delivery_otp" not in r.json()


def test_seller_cannot_pickup_and_buyer_cannot_cancel_late():
    r = tr(S["sa"], S["o1"], "picked_up")
    assert r.status_code == 403
    r = tr(S["b"], S["o1"], "cancelled_by_buyer")
    assert r.status_code == 400


def test_cancel_by_seller_from_ready_requires_reason_restores_stock():
    before = stock(S["pa"])
    assert tr(S["sa"], S["o1"], "cancelled_by_seller").status_code == 400
    assert tr(S["sa"], S["o1"], "cancelled_by_seller", "  ").status_code == 400
    r = tr(S["sa"], S["o1"], "cancelled_by_seller", "Shop closing early")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "cancelled_by_seller" and d["refund_due"] is True and d["cancel_reason"] == "Shop closing early"
    assert stock(S["pa"]) == before + 2
    # terminal state
    assert tr(S["sa"], S["o1"], "accepted").status_code == 400


def test_cancel_by_seller_from_accepted():
    oid = place(S["b"], S["addr"], S["pa"], 1)
    before = stock(S["pa"])
    assert tr(S["sa"], oid, "accepted").status_code == 200
    r = tr(S["sa"], oid, "cancelled_by_seller", "Out of rice")
    assert r.status_code == 200 and r.json()["refund_due"] is True
    assert stock(S["pa"]) == before + 1


def test_reject_requires_reason_and_restores_stock():
    before = stock(S["pa"])
    oid = place(S["b"], S["addr"], S["pa"], 3)
    assert stock(S["pa"]) == before - 3
    assert tr(S["sa"], oid, "rejected_by_seller").status_code == 400
    r = tr(S["sa"], oid, "rejected_by_seller", "No stock really")
    assert r.status_code == 200 and r.json()["refund_due"] is True and r.json()["cancel_reason"] == "No stock really"
    assert stock(S["pa"]) == before


def test_buyer_cancel_placed_restores_stock():
    before = stock(S["pa"])
    oid = place(S["b"], S["addr"], S["pa"], 2)
    r = tr(S["b"], oid, "cancelled_by_buyer")
    assert r.status_code == 200 and r.json()["status"] == "cancelled_by_buyer" and r.json()["refund_due"] is True
    assert r.json()["history"][-1]["actor_role"] == "buyer"
    assert stock(S["pa"]) == before
    # buyer cannot accept
    oid2 = place(S["b"], S["addr"], S["pa"], 1)
    S["o_placed"] = oid2
    assert tr(S["b"], oid2, "accepted").status_code == 403


def test_invalid_status_value():
    r = tr(S["sa"], S["o_placed"], "bogus")
    assert r.status_code == 400


# ---- privacy ----
def test_seller_privacy_and_masking():
    lst = requests.get(f"{API}/seller/orders", headers=H(S["sa"])).json()
    o = next(x for x in lst if x["id"] == S["o_placed"])
    assert o["address"]["phone"] == "98XXXXXX02"
    assert set(o["address"].keys()) == {"pincode", "area_name", "phone"}
    assert o["address"]["area_name"]
    assert "delivery_otp" not in o and "accept_by" in o
    for x in lst:
        assert x["seller_id"] == S["sa_id"] and "delivery_otp" not in x
    # seller B
    lb = requests.get(f"{API}/seller/orders", headers=H(S["sb"])).json()
    assert all(x["seller_id"] == S["sb_id"] for x in lb)
    assert not any(x["id"] == S["o_placed"] for x in lb)
    assert tr(S["sb"], S["o_placed"], "accepted").status_code == 404
    # accept -> full address
    r = tr(S["sa"], S["o_placed"], "accepted")
    assert r.status_code == 200
    assert r.json()["address"]["phone"] == "9812345602" and r.json()["address"]["line1"] == "12 Test Street"


def test_buyer_view_otp_and_isolation():
    r = requests.get(f"{API}/buyer/orders/{S['o_placed']}", headers=H(S["b"]))
    assert r.status_code == 200 and r.json()["delivery_otp"] is None
    assert requests.get(f"{API}/buyer/orders/{S['o_placed']}", headers=H(S["b2"])).status_code == 404
    assert tr(S["b2"], S["o_placed"], "cancelled_by_buyer").status_code == 404
    mdb().orders.update_one({"_id": ObjectId(S["o_placed"])}, {"$set": {"status": "out_for_delivery"}})
    d = requests.get(f"{API}/buyer/orders/{S['o_placed']}", headers=H(S["b"])).json()
    assert d["delivery_otp"] and len(d["delivery_otp"]) == 4
    lst = requests.get(f"{API}/buyer/orders", headers=H(S["b"])).json()
    assert next(x for x in lst if x["id"] == S["o_placed"])["delivery_otp"] == d["delivery_otp"]
    so = requests.get(f"{API}/seller/orders", headers=H(S["sa"])).json()
    assert "delivery_otp" not in next(x for x in so if x["id"] == S["o_placed"])
    # seller can't deliver
    assert tr(S["sa"], S["o_placed"], "delivered").status_code in (400, 403)  # phase5: delivered requires OTP endpoint
    mdb().orders.update_one({"_id": ObjectId(S["o_placed"])}, {"$set": {"status": "accepted"}})


def test_bad_order_id():
    assert tr(S["sa"], "notanid", "accepted").status_code == 404
    assert requests.get(f"{API}/buyer/orders/{ObjectId()}", headers=H(S["b"])).status_code == 404


# ---- settings & cron ----
def test_settings_validation():
    assert requests.patch(f"{API}/admin/settings", headers=H(S["admin"]), json={"order_accept_timeout_minutes": 0}).status_code == 422
    assert requests.patch(f"{API}/admin/settings", headers=H(S["sa"]), json={"order_accept_timeout_minutes": 5}).status_code == 403


def test_cron_auth():
    assert requests.post(f"{API}/cron/expire-orders").status_code == 401
    assert requests.post(f"{API}/cron/expire-orders", headers={"Authorization": "Bearer wrong"}).status_code == 401
    wid = f"TEST_{uuid.uuid4().hex}"
    h = {"Authorization": f"Bearer {CRON_SECRET}", "X-Webhook-Id": wid}
    r1 = requests.post(f"{API}/cron/expire-orders", headers=h)
    assert r1.status_code == 200 and r1.json().get("ok") is True and not r1.json().get("duplicate")
    r2 = requests.post(f"{API}/cron/expire-orders", headers=h)
    assert r2.status_code == 200 and r2.json().get("duplicate") is True


def test_auto_cancel_lazy_and_cron():
    r = requests.patch(f"{API}/admin/settings", headers=H(S["admin"]), json={"order_accept_timeout_minutes": 1})
    assert r.status_code == 200
    assert requests.get(f"{API}/admin/settings", headers=H(S["admin"])).json()["order_accept_timeout_minutes"] == 1
    before = stock(S["pa"])
    o_lazy = place(S["b"], S["addr"], S["pa"], 2)
    before_b = stock(S["pb"])
    o_cron = place(S["b2"], S["addr2"], S["pb"], 1)
    assert stock(S["pa"]) == before - 2
    time.sleep(66)
    # cron path first (for o_cron) — but lazy reads could also do it; trigger cron then check DB directly
    wid = f"TEST_{uuid.uuid4().hex}"
    r = requests.post(f"{API}/cron/expire-orders", headers={"Authorization": f"Bearer {CRON_SECRET}", "X-Webhook-Id": wid})
    assert r.status_code == 200
    time.sleep(2)
    dc = mdb().orders.find_one({"_id": ObjectId(o_cron)})
    assert dc["status"] == "cancelled_auto", dc["status"]
    assert dc["history"][-1]["actor_role"] == "system" and dc["refund_due"] is True
    assert stock(S["pb"]) == before_b
    d = requests.get(f"{API}/buyer/orders/{o_lazy}", headers=H(S["b"])).json()
    assert d["status"] == "cancelled_auto" and d["refund_due"] is True
    assert stock(S["pa"]) == before
    # accepted order must not be auto-cancelled
    assert mdb().orders.find_one({"_id": ObjectId(S["o_placed"])})["status"] == "accepted"
    r = requests.patch(f"{API}/admin/settings", headers=H(S["admin"]), json={"order_accept_timeout_minutes": 15})
    assert r.status_code == 200
    assert requests.get(f"{API}/admin/settings", headers=H(S["admin"])).json()["order_accept_timeout_minutes"] == 15


def test_auto_cancel_lazy_seller_list():
    """Lazy expiry via GET /seller/orders with direct backdate."""
    oid = place(S["b"], S["addr"], S["pa"], 1)
    before = stock(S["pa"])
    old = "2020-01-01T00:00:00+00:00"
    mdb().orders.update_one({"_id": ObjectId(oid)}, {"$set": {"created_at": old}})
    lst = requests.get(f"{API}/seller/orders", headers=H(S["sa"])).json()
    o = next(x for x in lst if x["id"] == oid)
    assert o["status"] == "cancelled_auto"
    assert stock(S["pa"]) == before + 1
