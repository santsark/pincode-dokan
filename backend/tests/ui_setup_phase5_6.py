"""UI helper for phase 5/6: `python ui_setup_phase5_6.py` -> creates pincode 700099, seller+product, buyer+address, 1 ready order. Writes /tmp/ui56.json"""
import json
import requests
from bson import ObjectId
import test_phase5_6_delivery_admin as T

T.M.update({"seller": "9322233301", "buyer": "7322233302"})
r = requests.post(f"{T.API}/auth/login", json={"mobile": T.ADMIN_MOBILE, "password": T.ADMIN_PASSWORD})
T.S["admin"] = r.json()["token"]
T.TestPhase56().test_00_setup.__func__  # noqa
# replicate setup without re-login
t = T.TestPhase56()
t.test_00_setup()
ready = T.ready_order(2)
placed = T.place(1)
st = {k: T.S[k] for k in ("admin", "seller", "seller_id", "buyer", "buyer_id", "product", "addr")}
st.update(ready=ready, placed=placed, ready_no=T.mdb().orders.find_one({"_id": ObjectId(ready)})["order_number"],
          placed_no=T.mdb().orders.find_one({"_id": ObjectId(placed)})["order_number"])
json.dump(st, open("/tmp/ui56.json", "w"))
print(json.dumps({k: v for k, v in st.items() if k not in ("admin", "seller", "buyer")}, indent=1))
