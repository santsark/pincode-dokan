"""Cleanup for phase 5/6 test data: TEST_ users created by this agent run (by id), their related docs, pincode 700099.
Usage: python cleanup_phase5_6.py [--keep-pincode]"""
import os
import sys
from pathlib import Path

from bson import ObjectId
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PIN = "700099"
PROTECTED = {"9988776655", "9988776633", "9988776644", "9000000001"}

users = [u for u in db.users.find({"name": {"$regex": "^TEST_"}}) if u["mobile"] not in PROTECTED]
ids = [str(u["_id"]) for u in users]
mobiles = [u["mobile"] for u in users]
orders = list(db.orders.find({"$or": [{"buyer_id": {"$in": ids}}, {"seller_id": {"$in": ids}}]}, {"_id": 1}))
oids = [str(o["_id"]) for o in orders]
print("users", len(ids), "orders", len(oids))
db.disputes.delete_many({"order_id": {"$in": oids}})
db.orders.delete_many({"_id": {"$in": [o["_id"] for o in orders]}})
for coll, field in [("seller_profiles", "user_id"), ("partner_profiles", "user_id"), ("products", "seller_id"), ("carts", "buyer_id"),
                    ("addresses", "buyer_id"), ("payments", "buyer_id"), ("files", "owner_id"), ("approval_decisions", "subject_id")]:
    r = db[coll].delete_many({field: {"$in": ids}})
    print(coll, r.deleted_count)
db.carts.delete_many({"user_id": {"$in": ids}})
db.addresses.delete_many({"user_id": {"$in": ids}})
db.payments.delete_many({"user_id": {"$in": ids}})
db.files.delete_many({"uploaded_by": {"$in": ids}})
db.login_attempts.delete_many({"mobile": {"$in": mobiles}})
db.users.delete_many({"_id": {"$in": [ObjectId(i) for i in ids]}})
if "--keep-pincode" not in sys.argv:
    db.pincodes.delete_many({"pincode": PIN})
    db.delivery_fees.delete_many({"pincode": PIN})
    db.waitlist.delete_many({"pincode": PIN})
db.delivery_fees.update_many({}, {"$set": {"fee": 30}})
db.settings.update_one({"key": "platform"}, {"$set": {"platform_commission_percent": 10, "default_delivery_fee": 30, "order_accept_timeout_minutes": 15,
                                                      "sla_accept_minutes": 10, "sla_assign_minutes": 15, "sla_delivery_minutes": 60, "max_active_jobs": 3}})
if db.orders.count_documents({}) == 0:
    db.counters.delete_one({"_id": "order"})
print("remaining orders", db.orders.count_documents({}), "users", db.users.count_documents({}))
