"""Phase 5 (delivery partner) + Phase 6 (admin ops) API tests. Isolated pincode 700099 (added + removed by test)."""
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from bson import ObjectId
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_MOBILE = "9000000001"
ADMIN_PASSWORD = "PararAdmin@2026"
PIN = "700099"
OTHER_PIN = "700055"
PWD = "PararTest@2026"
TS = str(int(time.time()))[-6:]
M = {"buyer": f"75{TS}21", "seller": f"95{TS}22", "p1": f"85{TS}23", "p2": f"65{TS}24", "p3": f"76{TS}25", "p4": f"86{TS}26"}
S = {}


def mdb():
    return MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def H(t):
    return {"Authorization": f"Bearer {t}"}


def register(role, mobile, name):
    r = requests.post(f"{API}/auth/register", json={"name": name, "mobile": mobile, "password": PWD, "role": role})
    assert r.status_code == 200, r.text
    S.setdefault("user_ids", []).append(r.json()["user"]["id"])
    return r.json()["token"], r.json()["user"]["id"]


def partner(key, pins, approve=True, online=True):
    tok, pid = register("delivery_partner", M[key], f"TEST_Partner_{key}")
    r = requests.put(f"{API}/delivery/profile", headers=H(tok), json={
        "full_name": f"TEST_Partner_{key}", "vehicle_type": "two_wheeler", "vehicle_reg": "WB02AB1234", "serviceable_pincodes": pins})
    assert r.status_code == 200, r.text
    if approve:
        assert requests.post(f"{API}/admin/partners/{pid}/approve", headers=H(S["admin"])).status_code == 200
    if online:
        r = requests.patch(f"{API}/delivery/availability", headers=H(tok), json={"is_online": True})
        assert r.status_code == 200, r.text
    return tok, pid


def place(qty=2):
    b = S["buyer"]
    r = requests.post(f"{API}/buyer/cart/items", headers=H(b), json={"product_id": S["product"], "quantity": qty, "replace_cart": True})
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/buyer/checkout", headers=H(b), json={"address_id": S["addr"]})
    assert r.status_code == 200, r.text
    pay = r.json()["payment_id"]
    r = requests.post(f"{API}/buyer/payments/{pay}/mock-complete", headers=H(b), json={"outcome": "success"})
    assert r.status_code == 200, r.text
    o = mdb().orders.find_one({"payment_id": pay}) or mdb().orders.find_one({"buyer_id": S["buyer_id"]}, sort=[("created_at", -1)])
    return str(o["_id"])


def seller_move(oid, *statuses):
    for st in statuses:
        r = requests.post(f"{API}/orders/{oid}/status", headers=H(S["seller"]), json={"status": st})
        assert r.status_code == 200, r.text


def ready_order(qty=1):
    oid = place(qty)
    seller_move(oid, "accepted", "ready_for_pickup")
    return oid


class TestPhase56:
    # ---------- Setup ----------
    def test_00_setup(self):
        r = requests.post(f"{API}/auth/login", json={"mobile": ADMIN_MOBILE, "password": ADMIN_PASSWORD})
        assert r.status_code == 200
        S["admin"] = r.json()["token"]
        r = requests.post(f"{API}/admin/pincodes", headers=H(S["admin"]), json={"pincode": PIN, "area_name": "TEST Area", "city": "Kolkata", "state": "West Bengal"})
        assert r.status_code == 200, r.text
        assert r.json()["is_active"] is True
        tok, sid = register("seller", M["seller"], "TEST_Shop")
        r = requests.put(f"{API}/seller/profile", headers=H(tok), json={
            "shop_name": "TEST_Shop", "owner_name": "TEST Owner", "shop_address": "1 Test Lane", "shop_pincode": PIN,
            "category": "Grocery", "opening_time": "00:00", "closing_time": "23:59", "serviceable_pincodes": [PIN]})
        assert r.status_code == 200, r.text
        assert requests.post(f"{API}/admin/sellers/{sid}/approve", headers=H(S["admin"])).status_code == 200
        r = requests.post(f"{API}/seller/products", headers=H(tok), json={
            "name": "TEST_Rice", "category": "Grocery", "price": 50, "unit": "kg", "stock": 100, "is_active": True})
        assert r.status_code == 200, r.text
        S.update(seller=tok, seller_id=sid, product=r.json()["id"])
        tok, bid = register("buyer", M["buyer"], "TEST_Buyer")
        assert requests.put(f"{API}/buyer/pincode", headers=H(tok), json={"pincode": PIN}).status_code == 200
        r = requests.post(f"{API}/buyer/addresses", headers=H(tok), json={
            "name": "TEST_Buyer", "phone": "9812345602", "line1": "12 Test Street", "landmark": "Near Park", "pincode": PIN})
        assert r.status_code == 200, r.text
        S.update(buyer=tok, buyer_id=bid, addr=r.json()["id"])

    # ---------- Partner onboarding ----------
    def test_01_partner_profile_validation_and_pending(self):
        tok, pid = register("delivery_partner", M["p1"], "TEST_Partner_p1")
        S.update(p1=tok, p1_id=pid)
        base = {"full_name": "TEST_Partner_p1", "serviceable_pincodes": [PIN]}
        r = requests.put(f"{API}/delivery/profile", headers=H(tok), json={**base, "vehicle_type": "two_wheeler"})
        assert r.status_code == 400 and "registration" in r.text.lower()
        r = requests.put(f"{API}/delivery/profile", headers=H(tok), json={**base, "vehicle_type": "car"})
        assert r.status_code in (400, 422)
        r = requests.put(f"{API}/delivery/profile", headers=H(tok), json={**base, "vehicle_type": "bicycle", "serviceable_pincodes": []})
        assert r.status_code in (400, 422)
        r = requests.put(f"{API}/delivery/profile", headers=H(tok), json={**base, "vehicle_type": "bicycle"})
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "pending_approval" and r.json()["profile"]["vehicle_reg"] is None
        r = requests.put(f"{API}/delivery/profile", headers=H(tok), json={**base, "vehicle_type": "two_wheeler", "vehicle_reg": "wb 02 ab 1234"})
        assert r.status_code == 200 and r.json()["profile"]["vehicle_reg"] == "WB02AB1234"
        r = requests.patch(f"{API}/delivery/availability", headers=H(tok), json={"is_online": True})
        assert r.status_code == 403
        assert requests.get(f"{API}/delivery/jobs", headers=H(tok)).status_code == 403

    def test_02_admin_partner_approvals_and_history(self):
        r = requests.get(f"{API}/admin/approvals/partners", headers=H(S["admin"]))
        assert r.status_code == 200
        assert any(x["user"]["id"] == S["p1_id"] for x in r.json())
        r = requests.post(f"{API}/admin/partners/{S['p1_id']}/approve", headers=H(S["admin"]))
        assert r.status_code == 200 and r.json()["status"] == "approved"
        # reject another with reason
        tok, pid = register("delivery_partner", M["p4"], "TEST_Partner_p4")
        requests.put(f"{API}/delivery/profile", headers=H(tok), json={"full_name": "TEST_Partner_p4", "vehicle_type": "bicycle", "serviceable_pincodes": [PIN]})
        r = requests.post(f"{API}/admin/partners/{pid}/reject", headers=H(S["admin"]), json={"reason": "TEST blurry docs"})
        assert r.status_code == 200 and r.json()["status"] == "rejected"
        r = requests.get(f"{API}/admin/approvals/history", headers=H(S["admin"]))
        assert r.status_code == 200
        hist = r.json()
        mine = [h for h in hist if h.get("user_id") in (S["p1_id"], pid) or h.get("subject_id") in (S["p1_id"], pid)]
        print("history sample:", hist[:1])
        assert len(mine) >= 2, hist[:3]
        assert all(h.get("admin_name") and h.get("at") for h in mine)
        r = requests.patch(f"{API}/delivery/availability", headers=H(S["p1"]), json={"is_online": True})
        assert r.status_code == 200 and r.json()["is_online"] is True

    # ---------- Job pool / pincode / concurrency ----------
    def test_03_job_pool_pincode_filter_and_concurrent_accept(self):
        S["p2"], S["p2_id"] = partner("p2", [PIN])
        S["p3"], S["p3_id"] = partner("p3", [OTHER_PIN])
        oid = place(2)
        assert all(j["id"] != oid for j in requests.get(f"{API}/delivery/jobs", headers=H(S["p1"])).json()["jobs"])  # placed not in pool
        seller_move(oid, "accepted", "ready_for_pickup")
        S["o1"] = oid
        r = requests.get(f"{API}/delivery/jobs", headers=H(S["p1"]))
        job = next(j for j in r.json()["jobs"] if j["id"] == oid)
        assert job["shop_name"] == "TEST_Shop" and job["shop_address"] == "1 Test Lane"
        assert job["drop_pincode"] == PIN and job["drop_area"] == "TEST Area"
        assert job["delivery_fee"] == 30 and job["item_count"] == 2
        assert all(j["id"] != oid for j in requests.get(f"{API}/delivery/jobs", headers=H(S["p3"])).json()["jobs"])
        assert requests.post(f"{API}/delivery/jobs/{oid}/accept", headers=H(S["p3"])).status_code == 404
        results = []
        barrier = threading.Barrier(2)

        def go(tok):
            barrier.wait()
            results.append(requests.post(f"{API}/delivery/jobs/{oid}/accept", headers=H(tok)))
        ts = [threading.Thread(target=go, args=(t,)) for t in (S["p1"], S["p2"])]
        [t.start() for t in ts]
        [t.join() for t in ts]
        codes = sorted(r.status_code for r in results)
        assert codes == [200, 409], [r.text for r in results]
        assert "Job already taken" in next(r for r in results if r.status_code == 409).text
        winner = mdb().orders.find_one({"_id": ObjectId(oid)})["delivery_partner_id"]
        assert winner in (S["p1_id"], S["p2_id"])
        S["winner"] = S["p1"] if winner == S["p1_id"] else S["p2"]
        S["loser"] = S["p2"] if winner == S["p1_id"] else S["p1"]
        S["winner_id"] = winner
        # offline returns online false
        requests.patch(f"{API}/delivery/availability", headers=H(S["p3"]), json={"is_online": False})
        r = requests.get(f"{API}/delivery/jobs", headers=H(S["p3"]))
        assert r.json() == {"online": False, "jobs": []}

    def test_04_max_active_jobs(self):
        assert requests.patch(f"{API}/admin/settings", headers=H(S["admin"]), json={"max_active_jobs": 1}).status_code == 200
        try:
            oid = ready_order()
            S["o_extra"] = oid
            r = requests.post(f"{API}/delivery/jobs/{oid}/accept", headers=H(S["winner"]))
            assert r.status_code == 400 and "at most 1" in r.text
        finally:
            requests.patch(f"{API}/admin/settings", headers=H(S["admin"]), json={"max_active_jobs": 3})

    # ---------- Active job / OTP ----------
    def test_05_active_job_flow_and_otp(self):
        oid, tok = S["o1"], S["winner"]
        r = requests.get(f"{API}/delivery/active", headers=H(tok))
        job = next(j for j in r.json() if j["id"] == oid)
        assert "delivery_otp" not in job
        assert job["pickup"]["maps_url"].startswith("https://www.google.com/maps") and job["pickup"]["phone"] == M["seller"]
        assert job["drop"]["name"] == "TEST_Buyer" and job["drop"]["landmark"] == "Near Park" and job["drop"]["phone"] == "9812345602"
        assert requests.post(f"{API}/orders/{oid}/status", headers=H(S["loser"]), json={"status": "picked_up"}).status_code == 404
        r = requests.post(f"{API}/delivery/jobs/{oid}/deliver", headers=H(tok), json={"otp": "0000"})
        assert r.status_code == 400 and "Start delivery" in r.text
        for st in ("picked_up", "out_for_delivery"):
            r = requests.post(f"{API}/orders/{oid}/status", headers=H(tok), json={"status": st})
            assert r.status_code == 200, r.text
        assert requests.post(f"{API}/orders/{oid}/status", headers=H(tok), json={"status": "delivered"}).status_code == 400
        otp = mdb().orders.find_one({"_id": ObjectId(oid)})["delivery_otp"]
        assert requests.get(f"{API}/buyer/orders/{oid}", headers=H(S["buyer"])).json()["delivery_otp"] == otp
        wrong = "1234" if otp != "1234" else "4321"
        r = requests.post(f"{API}/delivery/jobs/{oid}/deliver", headers=H(tok), json={"otp": wrong})
        assert r.status_code == 400 and "Wrong OTP. 4 attempts left" in r.text
        r = requests.post(f"{API}/delivery/jobs/{oid}/deliver", headers=H(tok), json={"otp": otp})
        assert r.status_code == 200 and r.json()["status"] == "delivered" and r.json()["fee_earned"] == 30
        assert requests.get(f"{API}/buyer/orders/{oid}", headers=H(S["buyer"])).json()["status"] == "delivered"

    def test_06_otp_lockout_flags_red(self):
        oid = S["o_extra"]
        tok = S["winner"]
        assert requests.post(f"{API}/delivery/jobs/{oid}/accept", headers=H(tok)).status_code == 200
        for st in ("picked_up", "out_for_delivery"):
            assert requests.post(f"{API}/orders/{oid}/status", headers=H(tok), json={"status": st}).status_code == 200
        otp = mdb().orders.find_one({"_id": ObjectId(oid)})["delivery_otp"]
        wrong = "1234" if otp != "1234" else "4321"
        codes = [requests.post(f"{API}/delivery/jobs/{oid}/deliver", headers=H(tok), json={"otp": wrong}).status_code for _ in range(5)]
        assert codes == [400, 400, 400, 400, 423]
        assert requests.post(f"{API}/delivery/jobs/{oid}/deliver", headers=H(tok), json={"otp": otp}).status_code == 423
        d = mdb().orders.find_one({"_id": ObjectId(oid)})
        assert d["otp_locked"] is True and d["flagged"] is True
        rows = requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"pincode": PIN}).json()
        row = next(r for r in rows if r["id"] == oid)
        assert "otp_locked" in row["flags"] and row["severity"] == "red"
        assert rows[0]["severity"] == "red"
        # mark resolved clears
        r = requests.post(f"{API}/admin/orders/{oid}/resolve", headers=H(S["admin"]), json={"note": "TEST verified"})
        assert r.status_code == 200 and "otp_locked" not in r.json()["flags"]
        assert mdb().orders.find_one({"_id": ObjectId(oid)})["otp_locked"] is False
        assert requests.post(f"{API}/delivery/jobs/{oid}/deliver", headers=H(tok), json={"otp": otp}).status_code == 200

    def test_07_report_issue(self):
        oid = ready_order()
        S["o_issue"] = oid
        tok = S["winner"]
        assert requests.post(f"{API}/delivery/jobs/{oid}/accept", headers=H(tok)).status_code == 200
        assert requests.post(f"{API}/delivery/jobs/{oid}/issue", headers=H(tok), json={"type": "other", "note": ""}).status_code == 400
        assert requests.post(f"{API}/delivery/jobs/{oid}/issue", headers=H(tok), json={"type": "bogus"}).status_code in (400, 422)
        assert requests.post(f"{API}/delivery/jobs/{oid}/issue", headers=H(S["loser"]), json={"type": "shop_closed"}).status_code == 404
        r = requests.post(f"{API}/delivery/jobs/{oid}/issue", headers=H(tok), json={"type": "shop_closed"})
        assert r.status_code == 200
        assert mdb().orders.find_one({"_id": ObjectId(oid)})["flagged"] is True
        row = next(r for r in requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"status": "flagged"}).json() if r["id"] == oid)
        assert "partner_issue" in row["flags"] and row["severity"] == "red"

    def test_08_reassign_and_admin_cancel(self):
        oid = S["o_issue"]
        r = requests.post(f"{API}/admin/orders/{oid}/reassign", headers=H(S["admin"]), json={"partner_id": S["winner_id"]})
        assert r.status_code == 400
        other_id = S["p2_id"] if S["winner_id"] == S["p1_id"] else S["p1_id"]
        r = requests.post(f"{API}/admin/orders/{oid}/reassign", headers=H(S["admin"]), json={"partner_id": other_id})
        assert r.status_code == 200 and r.json()["partner"]["id"] == other_id
        assert any(j["id"] == oid for j in requests.get(f"{API}/delivery/active", headers=H(S["loser"])).json())
        before = mdb().products.find_one({"_id": ObjectId(S["product"])})["stock"]
        assert requests.post(f"{API}/admin/orders/{oid}/cancel", headers=H(S["admin"]), json={"reason": ""}).status_code in (400, 422)
        r = requests.post(f"{API}/admin/orders/{oid}/cancel", headers=H(S["admin"]), json={"reason": "TEST admin cancel"})
        assert r.status_code == 200, r.text
        d = mdb().orders.find_one({"_id": ObjectId(oid)})
        assert d["status"] == "cancelled_by_admin" and d["refund_due"] is True
        assert mdb().products.find_one({"_id": ObjectId(S["product"])})["stock"] == before + 1
        det = requests.get(f"{API}/admin/orders/{oid}", headers=H(S["admin"])).json()
        assert det["buyer"]["name"] == "TEST_Buyer" and det["seller"]["shop_name"] == "TEST_Shop" and "delivery_otp" not in det
        assert len(det["history"]) >= 4

    def test_09_sla_not_accepted_flag_and_filters(self):
        oid = place(1)
        S["o_placed"] = oid
        old = (datetime.now(timezone.utc) - timedelta(minutes=11)).isoformat()
        mdb().orders.update_one({"_id": ObjectId(oid)}, {"$set": {"created_at": old}})
        rows = requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"status": "flagged"}).json()
        row = next(r for r in rows if r["id"] == oid)
        assert row["flags"] == ["not_accepted"] and row["severity"] == "amber"
        num = row["order_number"]
        r = requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"q": num}).json()
        assert [x["id"] for x in r] == [oid]
        assert all(x["status"] == "delivered" for x in requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"status": "delivered"}).json())
        assert all(x["seller_id"] == S["seller_id"] for x in requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"seller_id": S["seller_id"]}).json())
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
        assert len(requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"pincode": PIN, "date_from": today, "date_to": today}).json()) >= 4
        assert requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"pincode": PIN, "date_from": "2020-01-01", "date_to": "2020-01-02"}).json() == []
        assert requests.get(f"{API}/admin/orders", headers=H(S["admin"]), params={"date_from": "bad"}).status_code == 400
        r = requests.get(f"{API}/admin/orders/export", headers=H(S["admin"]), params={"pincode": PIN})
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
        assert r.text.splitlines()[0].startswith("order_number") and num in r.text
        # cancel so it doesn't linger
        requests.post(f"{API}/orders/{oid}/status", headers=H(S["buyer"]), json={"status": "cancelled_by_buyer", "reason": "TEST"})

    # ---------- Earnings ----------
    def test_10_earnings(self):
        r = requests.get(f"{API}/delivery/earnings", headers=H(S["winner"]))
        e = r.json()
        assert e["today"] == 60 and e["week"] == 60 and e["all_time"] == 60
        assert len(e["deliveries"]) == 2 and all(x["fee"] == 30 and x["payout_status"] == "pending" for x in e["deliveries"])

    # ---------- Disputes ----------
    def test_11_disputes(self):
        b = S["buyer"]
        oid = S["o1"]
        assert requests.post(f"{API}/buyer/orders/{S['o_issue']}/dispute", headers=H(b), json={"type": "damaged"}).status_code == 400
        assert requests.post(f"{API}/buyer/orders/{oid}/dispute", headers=H(b), json={"type": "other", "note": ""}).status_code == 400
        r = requests.post(f"{API}/buyer/orders/{oid}/dispute", headers=H(b), json={"type": "missing_item", "note": "TEST one missing"})
        assert r.status_code == 200 and r.json()["status"] == "open" and "notes" not in r.json()
        did = r.json()["id"]
        S["dispute"] = did
        assert requests.post(f"{API}/buyer/orders/{oid}/dispute", headers=H(b), json={"type": "damaged"}).status_code == 400
        # 48h window on second delivered order
        o2 = S["o_extra"]
        old = (datetime.now(timezone.utc) - timedelta(hours=49)).isoformat()
        real = mdb().orders.find_one({"_id": ObjectId(o2)})["delivered_at"]
        mdb().orders.update_one({"_id": ObjectId(o2)}, {"$set": {"delivered_at": old}})
        try:
            r = requests.post(f"{API}/buyer/orders/{o2}/dispute", headers=H(b), json={"type": "damaged"})
            assert r.status_code == 400 and "48" in r.text
        finally:
            mdb().orders.update_one({"_id": ObjectId(o2)}, {"$set": {"delivered_at": real}})
        assert any(d["id"] == did for d in requests.get(f"{API}/admin/disputes", headers=H(S["admin"]), params={"status": "open"}).json())
        r = requests.post(f"{API}/admin/disputes/{did}/notes", headers=H(S["admin"]), json={"text": "TEST called buyer"})
        assert r.status_code == 200 and r.json()["notes"][-1]["admin_name"]
        assert "notes" not in requests.get(f"{API}/buyer/orders/{oid}/dispute", headers=H(b)).json()["dispute"]
        total = mdb().orders.find_one({"_id": ObjectId(oid)})["grand_total"]
        assert requests.post(f"{API}/admin/disputes/{did}/resolve", headers=H(S["admin"]), json={"decision": "refund_partial", "amount": total}).status_code == 400
        r = requests.post(f"{API}/admin/disputes/{did}/resolve", headers=H(S["admin"]), json={"decision": "refund_partial", "amount": 25})
        assert r.status_code == 200 and r.json()["status"] == "resolved" and r.json()["outcome"]["amount"] == 25
        d = mdb().orders.find_one({"_id": ObjectId(oid)})
        assert d["refund_due"] is True and d["refund_amount"] == 25
        assert requests.post(f"{API}/admin/disputes/{did}/resolve", headers=H(S["admin"]), json={"decision": "no_refund"}).status_code == 400

    # ---------- Analytics ----------
    def test_12_analytics_match_manual_count(self):
        docs = list(mdb().orders.find({"address.pincode": PIN}))
        delivered = [d for d in docs if d["status"] == "delivered"]
        cancelled = [d for d in docs if d["status"].startswith("cancelled") or d["status"] == "rejected_by_seller"]
        r = requests.get(f"{API}/admin/analytics", headers=H(S["admin"]), params={"pincode": PIN})
        a = r.json()
        print("analytics:", {k: a[k] for k in ("orders", "delivered", "cancelled", "gmv", "cancellation_rate", "repeat_buyer_rate", "avg_delivery_minutes", "active_sellers", "active_partners")})
        assert a["orders"] == len(docs) == 4
        assert a["delivered"] == len(delivered) == 2
        assert a["gmv"] == sum(d["item_total"] for d in delivered) == 150
        assert a["cancelled"] == len(cancelled) == 2
        assert a["cancellation_rate"] == 50.0
        assert a["repeat_buyer_rate"] == 100.0
        assert a["avg_delivery_minutes"] is not None and a["avg_delivery_minutes"] >= 0
        assert a["active_sellers"] == 1
        assert a["active_partners"] == 2  # p1, p2 approved in PIN (p4 rejected)
        assert requests.get(f"{API}/admin/analytics", headers=H(S["admin"]), params={"pincode": PIN, "date_from": "2020-01-01", "date_to": "2020-01-01"}).json()["orders"] == 0

    # ---------- Fee change applies to new orders only ----------
    def test_13_fee_change_new_orders_only(self):
        r = requests.put(f"{API}/admin/delivery-fees/{PIN}", headers=H(S["admin"]), json={"fee": 45})
        assert r.status_code == 200
        try:
            assert mdb().orders.find_one({"_id": ObjectId(S["o1"])})["delivery_fee"] == 30
            oid = place(1)
            S["o_fee"] = oid
            assert mdb().orders.find_one({"_id": ObjectId(oid)})["delivery_fee"] == 45
            requests.post(f"{API}/orders/{oid}/status", headers=H(S["buyer"]), json={"status": "cancelled_by_buyer", "reason": "TEST"})
        finally:
            requests.put(f"{API}/admin/delivery-fees/{PIN}", headers=H(S["admin"]), json={"fee": 30})
        assert requests.put(f"{API}/admin/delivery-fees/999999", headers=H(S["admin"]), json={"fee": 10}).status_code == 404

    # ---------- Suspend ----------
    def test_14_suspend_seller_and_partner(self):
        a = H(S["admin"])
        assert any(s.get("seller_id") == S["seller_id"] or s.get("id") == S["seller_id"] for s in requests.get(f"{API}/buyer/home", headers=H(S["buyer"])).json()["sellers"])
        r = requests.post(f"{API}/admin/users/{S['seller_id']}/suspend", headers=a, json={"reason": "TEST fraud check"})
        assert r.status_code == 200 and r.json()["user"]["status"] == "suspended"
        assert not any(s.get("seller_id") == S["seller_id"] or s.get("id") == S["seller_id"] for s in requests.get(f"{API}/buyer/home", headers=H(S["buyer"])).json()["sellers"])
        assert requests.get(f"{API}/buyer/sellers/{S['seller_id']}", headers=H(S["buyer"])).status_code == 404
        me = requests.get(f"{API}/auth/me", headers=H(S["seller"]))
        print("suspended seller /me:", me.status_code, me.text[:200])
        r = requests.post(f"{API}/admin/users/{S['seller_id']}/unsuspend", headers=a, json={})
        assert r.status_code == 200 and r.json()["user"]["status"] == "approved"
        assert requests.get(f"{API}/buyer/sellers/{S['seller_id']}", headers=H(S["buyer"])).status_code == 200
        # partner
        r = requests.post(f"{API}/admin/users/{S['p2_id']}/suspend", headers=a, json={"reason": "TEST partner"})
        assert r.status_code == 200
        assert requests.get(f"{API}/delivery/jobs", headers=H(S["p2"])).status_code == 403
        assert mdb().partner_profiles.find_one({"user_id": S["p2_id"]})["is_online"] is False
        assert requests.post(f"{API}/admin/users/{S['p2_id']}/unsuspend", headers=a, json={}).json()["user"]["status"] == "approved"
        # admin can't be suspended
        admin_id = requests.get(f"{API}/auth/me", headers=a).json()
        admin_id = admin_id.get("id") or admin_id.get("user", {}).get("id")
        assert requests.post(f"{API}/admin/users/{admin_id}/suspend", headers=a, json={"reason": "TEST"}).status_code == 400
        det = requests.get(f"{API}/admin/users/{S['buyer_id']}", headers=a).json()
        assert len(det["orders"]) == 5

    # ---------- RBAC ----------
    def test_15_rbac_admin_endpoints(self):
        oid = S["o1"]
        calls = [("get", "/admin/orders", None), ("get", f"/admin/orders/{oid}", None), ("post", f"/admin/orders/{oid}/cancel", {"reason": "xxxx"}),
                 ("post", f"/admin/orders/{oid}/resolve", {}), ("get", "/admin/disputes", None), ("post", f"/admin/users/{S['buyer_id']}/suspend", {"reason": "xxxx"}),
                 ("patch", "/admin/settings", {"max_active_jobs": 5}), ("put", f"/admin/delivery-fees/{PIN}", {"fee": 1}),
                 ("post", "/admin/pincodes", {"pincode": "700098", "area_name": "xx", "city": "xx", "state": "xx"}), ("patch", f"/admin/pincodes/{PIN}", {"is_active": False}),
                 ("get", "/admin/analytics", None), ("get", "/admin/orders/export", None), ("get", "/admin/approvals/partners", None),
                 ("get", "/admin/approvals/history", None), ("get", "/admin/partners/available", None), ("get", f"/admin/users/{S['buyer_id']}", None)]
        bad = []
        for tok in (S["buyer"], S["seller"], S["p1"]):
            for m, p, body in calls:
                r = getattr(requests, m)(f"{API}{p}", headers=H(tok), json=body)
                if r.status_code != 403:
                    bad.append((p, r.status_code))
        assert requests.get(f"{API}/admin/orders").status_code == 401
        assert bad == []

    def test_16_settings_validation(self):
        a = H(S["admin"])
        assert requests.patch(f"{API}/admin/settings", headers=a, json={"platform_commission_percent": 99}).status_code == 422
        assert requests.patch(f"{API}/admin/settings", headers=a, json={"max_active_jobs": 0}).status_code == 422
        s = requests.get(f"{API}/admin/settings", headers=a).json()
        assert s["max_active_jobs"] == 3 and s["platform_commission_percent"] == 10 and s["sla_accept_minutes"] == 10
        assert requests.post(f"{API}/admin/pincodes", headers=a, json={"pincode": PIN, "area_name": "dup", "city": "xx", "state": "xx"}).status_code == 400
        r = requests.patch(f"{API}/admin/pincodes/{PIN}", headers=a, json={"is_active": False})
        assert r.status_code == 200 and r.json()["is_active"] is False
        assert requests.post(f"{API}/pincodes/validate", json={"pincode": PIN}).json().get("serviceable") in (False, None)
