"""UI test helper for phase 4: `python ui_setup_phase4.py setup|cleanup`. Writes /tmp/ui_state.json."""
import json
import sys
import requests
from bson import ObjectId
import test_phase4_orders as T

MOB = {"seller_a": "9311122201", "seller_b": "6311122202", "buyer": "7311122203", "buyer2": "8311122204"}


def setup():
    T.MOBILES.update(MOB)
    T.S["admin"] = T.login(T.ADMIN_MOBILE, T.ADMIN_PASSWORD)
    sa, sa_id, pa = T.make_seller("seller_a", "UIShopA")
    b, b_id, addr = T.make_buyer("buyer", "TEST_UIBuyer")
    orders = [T.place(b, addr, pa, 1) for _ in range(4)]
    T.mdb().orders.update_one({"_id": ObjectId(orders[3])}, {"$set": {"status": "out_for_delivery"}})
    requests.post(f"{T.API}/buyer/cart/items", headers=T.H(b), json={"product_id": pa, "quantity": 1, "replace_cart": True})
    pay = requests.post(f"{T.API}/buyer/checkout", headers=T.H(b), json={"address_id": addr}).json()["payment_id"]
    st = {"sa": sa, "b": b, "pa": pa, "orders": orders, "payment": pay, "stock": T.stock(pa)}
    json.dump(st, open("/tmp/ui_state.json", "w"))
    print(json.dumps(st, indent=1))


def cleanup():
    db = T.mdb()
    ids = [str(u["_id"]) for u in db.users.find({"$or": [{"mobile": {"$in": list(MOB.values())}}, {"name": {"$regex": "^TEST_"}}]})]
    db.users.delete_many({"_id": {"$in": [ObjectId(i) for i in ids]}})
    db.seller_profiles.delete_many({"user_id": {"$in": ids}})
    db.products.delete_many({"seller_id": {"$in": ids}})
    for c in ("carts", "addresses", "payments", "orders"):
        db[c].delete_many({"buyer_id": {"$in": ids}})
    db.login_attempts.delete_many({"identifier": {"$in": list(MOB.values())}})
    db.cron_runs.delete_many({"_id": {"$regex": "^TEST_"}})
    db.settings.update_one({"key": "platform"}, {"$set": {"order_accept_timeout_minutes": 15}})
    if db.orders.count_documents({}) == 0:
        db.counters.delete_one({"_id": "order"})
    print("cleaned", len(ids))


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
