"""Phase 3 buyer flow regression: pincode gate, waitlist, discovery, cart, checkout, mock payment, orders, RBAC."""
import os
import time
import re
import pytest
import requests
from pathlib import Path
from pymongo import MongoClient
from bson import ObjectId
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://pincode-dokan.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_MOBILE = "9000000001"
ADMIN_PASSWORD = "PararAdmin@2026"

TS = str(int(time.time()))[-6:]
BLR = "560001"   # Bengaluru (seeded)
KOL = "700089"   # Kolkata (seeded)
NON_MASTER = "110001"


def mob(prefix):
    """10-digit mobile starting 6-9."""
    base = f"{prefix}{TS}0000000"
    return base[:10]


MOBILES = {
    "buyer": mob("7"),
    "buyer2": mob("8"),
    "seller_a": mob("9"),
    "seller_b": mob("6"),
    "seller_c": mob("7") [:-2] + "11",
    "seller_d": mob("8") [:-2] + "22",
    "delivery": mob("9") [:-2] + "33",
}

PWD = "PararTest@2026"
state = {}  # shared mutable


@pytest.fixture(scope="module", autouse=True)
def mongo_cleanup():
    yield
    mc = MongoClient(os.environ["MONGO_URL"])
    db = mc[os.environ["DB_NAME"]]
    user_ids = []
    mobiles = list(MOBILES.values())
    for u in db.users.find({"mobile": {"$in": mobiles}}):
        user_ids.append(str(u["_id"]))
    db.users.delete_many({"mobile": {"$in": mobiles}})
    db.seller_profiles.delete_many({"user_id": {"$in": user_ids}})
    db.products.delete_many({"seller_id": {"$in": user_ids}})
    db.carts.delete_many({"buyer_id": {"$in": user_ids}})
    db.addresses.delete_many({"buyer_id": {"$in": user_ids}})
    db.payments.delete_many({"buyer_id": {"$in": user_ids}})
    db.orders.delete_many({"buyer_id": {"$in": user_ids}})
    db.waitlist.delete_many({"pincode": NON_MASTER})
    db.login_attempts.delete_many({"identifier": {"$in": mobiles}})
    mc.close()


def _hdr(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _login(mobile, pwd=PWD):
    r = requests.post(f"{API}/auth/login", json={"mobile": mobile, "password": pwd})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _register(role, mobile, name, pincodes=None):
    body = {"name": name, "mobile": mobile, "password": PWD, "role": role}
    if pincodes:
        body["pincodes"] = pincodes
    r = requests.post(f"{API}/auth/register", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _submit_profile(token, shop, pincodes):
    body = {
        "shop_name": shop, "owner_name": "TEST Owner", "shop_address": "123 Test Lane",
        "shop_pincode": pincodes[0], "category": "Grocery",
        "opening_time": "00:00", "closing_time": "23:59",
        "serviceable_pincodes": pincodes,
    }
    r = requests.put(f"{API}/seller/profile", json=body, headers=_hdr(token))
    assert r.status_code == 200, r.text
    return r.json()


def _approve_seller(admin_tok, sid):
    r = requests.post(f"{API}/admin/sellers/{sid}/approve", headers=_hdr(admin_tok))
    assert r.status_code == 200, r.text


def _add_product(token, name, price, stock, active=True):
    body = {"name": name, "category": "Grocery", "price": price, "unit": "pc", "stock": stock, "is_active": active}
    r = requests.post(f"{API}/seller/products", json=body, headers=_hdr(token))
    assert r.status_code == 200, r.text
    return r.json()


# -------- Setup fixture ----------
@pytest.fixture(scope="module")
def setup_world():
    # Admin login
    admin_tok = _login(ADMIN_MOBILE, ADMIN_PASSWORD)
    state["admin"] = admin_tok

    # Buyer in 560001
    br = _register("buyer", MOBILES["buyer"], "TEST_Buyer1")
    buyer_tok = br["token"]
    state["buyer_tok"] = buyer_tok
    state["buyer_id"] = br["user"]["id"]
    # Second buyer (no pincode yet)
    br2 = _register("buyer", MOBILES["buyer2"], "TEST_Buyer2")
    state["buyer2_tok"] = br2["token"]
    state["buyer2_id"] = br2["user"]["id"]

    # Set buyer1 pincode
    r = requests.put(f"{API}/buyer/pincode", json={"pincode": BLR}, headers=_hdr(buyer_tok))
    assert r.status_code == 200

    # Seller A: approved, serves 560001
    sr = _register("seller", MOBILES["seller_a"], "TEST_SellerA", pincodes=[BLR])
    tokA = sr["token"]; idA = sr["user"]["id"]
    _submit_profile(tokA, "TEST_ShopA", [BLR])
    _approve_seller(admin_tok, idA)
    pA1 = _add_product(tokA, "TEST_Rice", 100.0, 5)
    pA_oos = _add_product(tokA, "TEST_Dal", 50.0, 0)  # out of stock
    pA_inactive = _add_product(tokA, "TEST_Hidden", 20.0, 10, active=False)
    state["sellerA"] = {"token": tokA, "id": idA, "p_rice": pA1["id"], "p_oos": pA_oos["id"], "p_inactive": pA_inactive["id"]}

    # Seller B: approved, serves 700089 only (NOT buyer's pincode)
    sr = _register("seller", MOBILES["seller_b"], "TEST_SellerB", pincodes=[KOL])
    tokB = sr["token"]; idB = sr["user"]["id"]
    _submit_profile(tokB, "TEST_ShopB", [KOL])
    _approve_seller(admin_tok, idB)
    state["sellerB"] = {"token": tokB, "id": idB}

    # Seller C: pending, serves 560001
    sr = _register("seller", MOBILES["seller_c"], "TEST_SellerC", pincodes=[BLR])
    tokC = sr["token"]; idC = sr["user"]["id"]
    _submit_profile(tokC, "TEST_ShopC", [BLR])
    state["sellerC"] = {"token": tokC, "id": idC}

    # Seller D: approved then suspended, serves 560001
    sr = _register("seller", MOBILES["seller_d"], "TEST_SellerD", pincodes=[BLR])
    tokD = sr["token"]; idD = sr["user"]["id"]
    _submit_profile(tokD, "TEST_ShopD", [BLR])
    _approve_seller(admin_tok, idD)
    r = requests.patch(f"{API}/admin/users/{idD}/status", json={"status": "suspended"}, headers=_hdr(admin_tok))
    assert r.status_code == 200
    state["sellerD"] = {"id": idD}

    # Second eligible seller for cross-seller test — approved serving 560001
    sr = _register("delivery_partner", MOBILES["delivery"], "TEST_DP", pincodes=[BLR])
    state["dp_tok"] = sr["token"]
    state["dp_id"] = sr["user"]["id"]
    return state


# ---------- Pincode gate / waitlist / geo ----------
def test_buyer_without_pincode_home(setup_world):
    # buyer2 has no pincode set — /buyer/home must still 200 with sellers=[]
    r = requests.get(f"{API}/buyer/home", headers=_hdr(state["buyer2_tok"]))
    assert r.status_code == 200
    d = r.json()
    assert d["selected_pincode"] is None
    assert d["sellers"] == []


def test_pincode_invalid_format():
    tok = state["buyer2_tok"]
    r = requests.put(f"{API}/buyer/pincode", json={"pincode": "12"}, headers=_hdr(tok))
    assert r.status_code == 422
    assert "6 digits" in r.json()["detail"]


def test_pincode_non_master_blocked():
    tok = state["buyer2_tok"]
    r = requests.put(f"{API}/buyer/pincode", json={"pincode": NON_MASTER}, headers=_hdr(tok))
    assert r.status_code == 400
    assert "not serviceable" in r.json()["detail"]


def test_waitlist_add_and_dedupe():
    r = requests.post(f"{API}/waitlist", json={"pincode": NON_MASTER, "contact": "test@example.com"})
    assert r.status_code == 200
    # Dupe should be upsert no-op
    r = requests.post(f"{API}/waitlist", json={"pincode": NON_MASTER, "contact": "test@example.com"})
    assert r.status_code == 200
    # mobile contact
    r = requests.post(f"{API}/waitlist", json={"pincode": NON_MASTER, "contact": "9876543210"})
    assert r.status_code == 200
    # bad contact
    r = requests.post(f"{API}/waitlist", json={"pincode": NON_MASTER, "contact": "not-contact"})
    assert r.status_code == 422


def test_valid_pincode_persists():
    r = requests.get(f"{API}/buyer/home", headers=_hdr(state["buyer_tok"]))
    assert r.json()["selected_pincode"] == BLR


def test_geo_pincode_requires_buyer():
    # seller token should 403
    r = requests.get(f"{API}/geo/pincode?lat=22.6&lon=88.4", headers=_hdr(state["sellerA"]["token"]))
    assert r.status_code == 403


# ---------- Discovery ----------
def test_sellers_near_only_shows_approved_eligible():
    r = requests.get(f"{API}/buyer/home", headers=_hdr(state["buyer_tok"]))
    assert r.status_code == 200
    sellers = r.json()["sellers"]
    ids = {s["seller_id"] for s in sellers}
    assert state["sellerA"]["id"] in ids
    assert state["sellerB"]["id"] not in ids  # wrong pincode
    assert state["sellerC"]["id"] not in ids  # pending
    assert state["sellerD"]["id"] not in ids  # suspended
    # cards have required keys
    a = next(s for s in sellers if s["seller_id"] == state["sellerA"]["id"])
    assert "is_open" in a and "rating" in a and "shop_name" in a


def test_seller_page_404_for_ineligible():
    tok = state["buyer_tok"]
    for sid in [state["sellerB"]["id"], state["sellerC"]["id"], state["sellerD"]["id"]]:
        r = requests.get(f"{API}/buyer/sellers/{sid}", headers=_hdr(tok))
        assert r.status_code == 404, f"{sid} should 404"


def test_seller_page_products_only_active():
    tok = state["buyer_tok"]
    r = requests.get(f"{API}/buyer/sellers/{state['sellerA']['id']}/products", headers=_hdr(tok))
    assert r.status_code == 200
    products = r.json()
    pids = {p["id"] for p in products}
    assert state["sellerA"]["p_rice"] in pids
    assert state["sellerA"]["p_oos"] in pids       # out of stock still visible
    assert state["sellerA"]["p_inactive"] not in pids  # inactive hidden


def test_global_search_only_eligible():
    tok = state["buyer_tok"]
    r = requests.get(f"{API}/buyer/search", params={"q": "TEST"}, headers=_hdr(tok))
    assert r.status_code == 200
    results = r.json()
    sellers_in_results = {p["seller_id"] for p in results}
    assert state["sellerA"]["id"] in sellers_in_results
    assert state["sellerB"]["id"] not in sellers_in_results


# ---------- Cart ----------
def test_add_to_cart_and_qty_cap():
    tok = state["buyer_tok"]
    pid = state["sellerA"]["p_rice"]
    r = requests.post(f"{API}/buyer/cart/items", json={"product_id": pid, "quantity": 2}, headers=_hdr(tok))
    assert r.status_code == 200
    d = r.json()
    assert d["item_count"] == 2
    assert d["delivery_fee"] == 30
    assert d["item_total"] == 200.0

    # exceed stock (stock=5, already 2, add 4 more)
    r = requests.post(f"{API}/buyer/cart/items", json={"product_id": pid, "quantity": 4}, headers=_hdr(tok))
    assert r.status_code == 400
    assert "Only 5" in r.json()["detail"]


def test_oos_cannot_be_added():
    tok = state["buyer_tok"]
    r = requests.post(f"{API}/buyer/cart/items", json={"product_id": state["sellerA"]["p_oos"], "quantity": 1}, headers=_hdr(tok))
    assert r.status_code == 400
    assert "out of stock" in r.json()["detail"].lower()


def test_cross_seller_409_then_replace():
    """Approve seller C to make it eligible, then add product to trigger cross-seller 409."""
    # Approve seller C so it becomes a 2nd eligible seller
    _approve_seller(state["admin"], state["sellerC"]["id"])
    pC = _add_product(state["sellerC"]["token"], "TEST_Bread", 40.0, 3)
    state["p_bread"] = pC["id"]

    tok = state["buyer_tok"]
    # cart has seller A items from previous test
    r = requests.post(f"{API}/buyer/cart/items", json={"product_id": pC["id"], "quantity": 1}, headers=_hdr(tok))
    assert r.status_code == 409
    det = r.json()["detail"]
    assert isinstance(det, dict)
    assert det["code"] == "different_seller"
    assert "TEST_ShopA" in det["shop_name"] or det["shop_name"] == "TEST_ShopA"

    # Now cancel: still seller A in cart
    r = requests.get(f"{API}/buyer/cart", headers=_hdr(tok))
    assert r.json()["seller"]["shop_name"] == "TEST_ShopA"

    # Replace — should succeed
    r = requests.post(f"{API}/buyer/cart/items", json={"product_id": pC["id"], "quantity": 1, "replace_cart": True}, headers=_hdr(tok))
    assert r.status_code == 200
    assert r.json()["seller"]["shop_name"] == "TEST_ShopC"

    # Put seller A product back for subsequent tests
    requests.delete(f"{API}/buyer/cart", headers=_hdr(tok))
    r = requests.post(f"{API}/buyer/cart/items", json={"product_id": state["sellerA"]["p_rice"], "quantity": 2}, headers=_hdr(tok))
    assert r.status_code == 200


# ---------- Addresses & Checkout ----------
def test_address_validation():
    tok = state["buyer_tok"]
    bad = {"name": "T", "phone": "123", "line1": "x", "pincode": "x"}
    r = requests.post(f"{API}/buyer/addresses", json=bad, headers=_hdr(tok))
    assert r.status_code == 422


def test_address_non_master_pincode():
    tok = state["buyer_tok"]
    r = requests.post(f"{API}/buyer/addresses", json={
        "name": "TEST Buyer", "phone": "9876543210", "line1": "123 Lane", "pincode": NON_MASTER,
    }, headers=_hdr(tok))
    assert r.status_code == 400


def test_add_address_blr_and_kol():
    tok = state["buyer_tok"]
    r = requests.post(f"{API}/buyer/addresses", json={
        "name": "TEST Buyer", "phone": "9876543210", "line1": "123 BLR", "pincode": BLR,
    }, headers=_hdr(tok))
    assert r.status_code == 200
    state["addr_blr"] = r.json()["id"]

    r = requests.post(f"{API}/buyer/addresses", json={
        "name": "TEST Buyer", "phone": "9876543210", "line1": "123 KOL", "pincode": KOL,
    }, headers=_hdr(tok))
    assert r.status_code == 200
    state["addr_kol"] = r.json()["id"]


def test_checkout_wrong_address_pincode_blocked():
    tok = state["buyer_tok"]
    r = requests.post(f"{API}/buyer/checkout", json={"address_id": state["addr_kol"]}, headers=_hdr(tok))
    assert r.status_code == 400
    assert "does not deliver" in r.json()["detail"]


def test_successful_checkout_creates_payment():
    tok = state["buyer_tok"]
    r = requests.post(f"{API}/buyer/checkout", json={"address_id": state["addr_blr"]}, headers=_hdr(tok))
    assert r.status_code == 200
    d = r.json()
    assert d["provider"] == "mock"
    assert d["amount"] == 230.0  # 2*100 + 30
    state["payment_id"] = d["payment_id"]


# ---------- Mock payment ----------
def test_simulate_failure_then_retry():
    tok = state["buyer_tok"]
    pid = state["payment_id"]
    r = requests.post(f"{API}/buyer/payments/{pid}/mock-complete", json={"outcome": "failure"}, headers=_hdr(tok))
    assert r.status_code == 200
    assert r.json()["status"] == "failed"
    # cart must still exist
    r = requests.get(f"{API}/buyer/cart", headers=_hdr(tok))
    assert r.json()["items"]
    # Retry via /checkout again
    r = requests.post(f"{API}/buyer/checkout", json={"address_id": state["addr_blr"]}, headers=_hdr(tok))
    assert r.status_code == 200
    state["payment_id"] = r.json()["payment_id"]


def test_simulate_success_creates_order():
    tok = state["buyer_tok"]
    pid = state["payment_id"]
    r = requests.post(f"{API}/buyer/payments/{pid}/mock-complete", json={"outcome": "success"}, headers=_hdr(tok))
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "paid"
    order = d["order"]
    assert re.match(r"^LK-\d{6}$", order["order_number"])
    assert "delivery_otp" not in order  # phase 4: OTP only exposed when out_for_delivery
    assert order["status"] == "placed"
    assert order["payment_status"] == "paid_mock"
    assert order["item_total"] == 200.0
    assert order["delivery_fee"] == 30.0
    assert order["grand_total"] == 230.0
    assert order["commission_percent"] == 10
    assert abs(order["commission_amount"] - 20.0) < 0.01
    assert order["items"][0]["name"] == "TEST_Rice"
    assert order["items"][0]["unit_price"] == 100.0
    assert order["items"][0]["quantity"] == 2
    state["order_number"] = order["order_number"]


def test_pay_twice_rejected():
    tok = state["buyer_tok"]
    r = requests.post(f"{API}/buyer/payments/{state['payment_id']}/mock-complete",
                      json={"outcome": "success"}, headers=_hdr(tok))
    assert r.status_code == 400


def test_stock_decremented():
    r = requests.get(f"{API}/buyer/sellers/{state['sellerA']['id']}/products", headers=_hdr(state['buyer_tok']))
    rice = next(p for p in r.json() if p["id"] == state["sellerA"]["p_rice"])
    assert rice["stock"] == 3  # started 5, bought 2


def test_cart_cleared_after_success():
    r = requests.get(f"{API}/buyer/cart", headers=_hdr(state["buyer_tok"]))
    assert r.json()["items"] == []


def test_my_orders_lists_order():
    r = requests.get(f"{API}/buyer/orders", headers=_hdr(state["buyer_tok"]))
    assert r.status_code == 200
    orders = r.json()
    assert any(o["order_number"] == state["order_number"] for o in orders)


# ---------- RBAC ----------
def test_rbac_seller_blocked_on_buyer_endpoints():
    tok = state["sellerA"]["token"]
    for path in ["/buyer/cart", "/buyer/orders"]:
        r = requests.get(f"{API}{path}", headers=_hdr(tok))
        assert r.status_code == 403
    r = requests.post(f"{API}/buyer/checkout", json={"address_id": "x"}, headers=_hdr(tok))
    assert r.status_code == 403


def test_rbac_delivery_blocked():
    tok = state["dp_tok"]
    r = requests.get(f"{API}/buyer/cart", headers=_hdr(tok))
    assert r.status_code == 403


def test_rbac_admin_blocked_on_buyer():
    tok = state["admin"]
    r = requests.get(f"{API}/buyer/cart", headers=_hdr(tok))
    assert r.status_code == 403


def test_buyer_cannot_see_other_buyers_payment():
    # buyer2 tries to fetch buyer1's payment
    # need pincode for buyer2 first (though endpoint only checks ownership)
    tok = state["buyer2_tok"]
    r = requests.get(f"{API}/buyer/payments/{state['payment_id']}", headers=_hdr(tok))
    assert r.status_code == 404
