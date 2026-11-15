import csv
import io
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from core import Pincode, User, db, log_decision, now_iso, require_roles, validate_pincode_format
from orders_routes import CANCELLED, apply_transition, load_order
from seller_routes import IST, ensure_files, get_profile
from delivery_routes import ACTIVE, get_partner

router = APIRouter(prefix="/api")
admin_only = require_roles("admin")
DISPUTE_TYPES = ("wrong_item", "missing_item", "damaged", "not_delivered", "other")
DISPUTE_WINDOW_HOURS = 48
RED = {"not_delivered", "otp_locked", "partner_issue"}


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class OptionalNoteIn(BaseModel):
    note: str = Field(default="", max_length=500)


class ReassignIn(BaseModel):
    partner_id: str


class DisputeIn(BaseModel):
    type: str
    note: str = Field(default="", max_length=1000)
    photo: Optional[str] = None

    @field_validator("type")
    @classmethod
    def type_ok(cls, v):
        if v not in DISPUTE_TYPES:
            raise ValueError(f"Problem type must be one of: {', '.join(DISPUTE_TYPES)}")
        return v


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class ResolveDisputeIn(BaseModel):
    decision: str
    amount: Optional[float] = None
    note: str = Field(default="", max_length=1000)


class FeeIn(BaseModel):
    fee: float = Field(ge=0, le=500)


class PincodeIn(BaseModel):
    pincode: str
    area_name: str = Field(min_length=2, max_length=80)
    city: str = Field(min_length=2, max_length=60)
    state: str = Field(min_length=2, max_length=60)

    @field_validator("pincode")
    @classmethod
    def pin_ok(cls, v):
        return validate_pincode_format(v)


class ActiveIn(BaseModel):
    is_active: bool


def oid(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(status_code=404, detail="Not found")
    return ObjectId(value)


async def platform() -> dict:
    return await db.settings.find_one({"key": "platform"}) or {}


# ---------- SLA flags ----------
def last_at(order: dict, status: str) -> Optional[str]:
    for h in reversed(order.get("history", [])):
        if h["to_status"] == status and not h.get("event"):
            return h["at"]
    return None


def compute_flags(o: dict, s: dict, now: datetime) -> list[str]:
    def mins(ts):
        return (now - datetime.fromisoformat(ts)).total_seconds() / 60 if ts else 0
    resolved = o.get("flags_resolved_at")
    quiet = resolved and o["updated_at"] <= resolved
    flags = []
    st = o["status"]
    if not quiet:
        if st == "placed" and mins(o["created_at"]) > s.get("sla_accept_minutes", 10):
            flags.append("not_accepted")
        if st == "ready_for_pickup" and not o.get("delivery_partner_id") and mins(last_at(o, "ready_for_pickup")) > s.get("sla_assign_minutes", 15):
            flags.append("unassigned")
        if st in ("picked_up", "out_for_delivery") and mins(last_at(o, "picked_up")) > s.get("sla_delivery_minutes", 60):
            flags.append("not_delivered")
    if o.get("otp_locked"):
        flags.append("otp_locked")
    if any(i["type"] != "otp_locked" and (not resolved or i["at"] > resolved) for i in o.get("issues", [])):
        flags.append("partner_issue")
    return flags


def severity(flags: list[str]) -> Optional[str]:
    return "red" if RED & set(flags) else "amber" if flags else None


def ist_bound(day: str, end: bool) -> str:
    try:
        d = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=IST)
    except ValueError:
        raise HTTPException(status_code=400, detail="Dates must be YYYY-MM-DD")
    return (d + timedelta(days=1 if end else 0)).astimezone(timezone.utc).isoformat()


def order_query(status=None, pincode=None, seller_id=None, date_from=None, date_to=None, q=None) -> dict:
    query = {}
    if status and status != "flagged":
        query["status"] = status
    if pincode:
        query["address.pincode"] = pincode
    if seller_id:
        query["seller_id"] = seller_id
    if date_from or date_to:
        query["created_at"] = {}
        if date_from:
            query["created_at"]["$gte"] = ist_bound(date_from, False)
        if date_to:
            query["created_at"]["$lt"] = ist_bound(date_to, True)
    if q and q.strip():
        query["order_number"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    return query


async def monitored_orders(**filters) -> list[dict]:
    s = await platform()
    now = datetime.now(timezone.utc)
    docs = await db.orders.find(order_query(**filters)).sort("created_at", -1).to_list(2000)
    rows = []
    for d in docs:
        flags = compute_flags(d, s, now)
        if filters.get("status") == "flagged" and not flags:
            continue
        rows.append({"id": str(d["_id"]), "order_number": d["order_number"], "status": d["status"], "shop_name": d["shop_name"],
                     "seller_id": d["seller_id"], "buyer_name": d["address"]["name"], "pincode": d["address"]["pincode"],
                     "item_total": d["item_total"], "delivery_fee": d["delivery_fee"], "grand_total": d["grand_total"],
                     "commission_amount": d.get("commission_amount", 0), "payment_status": d["payment_status"],
                     "refund_due": d.get("refund_due", False), "delivery_partner_id": d.get("delivery_partner_id"),
                     "created_at": d["created_at"], "flags": flags, "severity": severity(flags)})
    rank = {"red": 0, "amber": 1, None: 2}
    return sorted(rows, key=lambda r: rank[r["severity"]])


# ---------- Orders ----------
@router.get("/admin/orders")
async def admin_orders(status: Optional[str] = None, pincode: Optional[str] = None, seller_id: Optional[str] = None,
                       date_from: Optional[str] = None, date_to: Optional[str] = None, q: Optional[str] = None,
                       _: User = Depends(admin_only)):
    return await monitored_orders(status=status, pincode=pincode, seller_id=seller_id, date_from=date_from, date_to=date_to, q=q)


@router.get("/admin/orders/export")
async def export_orders(status: Optional[str] = None, pincode: Optional[str] = None, seller_id: Optional[str] = None,
                        date_from: Optional[str] = None, date_to: Optional[str] = None, q: Optional[str] = None,
                        _: User = Depends(admin_only)):
    rows = await monitored_orders(status=status, pincode=pincode, seller_id=seller_id, date_from=date_from, date_to=date_to, q=q)
    cols = ["order_number", "created_at", "status", "shop_name", "buyer_name", "pincode", "item_total", "delivery_fee",
            "grand_total", "commission_amount", "payment_status", "refund_due", "flags"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow([";".join(r[c]) if c == "flags" else r[c] for c in cols])
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=parar-dokan-orders.csv"})


async def person(user_id: Optional[str]) -> Optional[dict]:
    if not user_id:
        return None
    u = await db.users.find_one({"_id": ObjectId(user_id)}, {"name": 1, "mobile": 1, "email": 1, "status": 1, "role": 1})
    return {"id": user_id, **{k: u.get(k) for k in ("name", "mobile", "email", "status", "role")}} if u else None


@router.get("/admin/orders/{order_id}")
async def admin_order(order_id: str, _: User = Depends(admin_only)):
    d = await load_order(order_id)
    shop = await get_profile(d["seller_id"])
    partner = await person(d.get("delivery_partner_id"))
    if partner:
        pp = await get_partner(partner["id"])
        partner["vehicle_type"] = pp.vehicle_type if pp else None
    o = {k: v for k, v in d.items() if k not in ("_id", "delivery_otp")}
    dispute = await db.disputes.find_one({"order_id": order_id}, {"_id": 1, "status": 1})
    return {**o, "id": order_id, "flags": compute_flags(d, await platform(), datetime.now(timezone.utc)),
            "buyer": await person(d["buyer_id"]), "seller": {**(await person(d["seller_id"]) or {}), "shop_name": d["shop_name"],
            "shop_address": f"{shop.shop_address}, {shop.shop_pincode}" if shop else ""}, "partner": partner,
            "dispute": {"id": str(dispute["_id"]), "status": dispute["status"]} if dispute else None}


@router.post("/admin/orders/{order_id}/cancel")
async def admin_cancel(order_id: str, body: ReasonIn, admin: User = Depends(admin_only)):
    await apply_transition(await load_order(order_id), "cancelled_by_admin", "admin", admin.id, body.reason)
    return await admin_order(order_id, admin)


@router.post("/admin/orders/{order_id}/reassign")
async def admin_reassign(order_id: str, body: ReassignIn, admin: User = Depends(admin_only)):
    order = await load_order(order_id)
    if order["status"] not in ACTIVE:
        raise HTTPException(status_code=400, detail="Only orders waiting for pickup or in delivery can be reassigned")
    p = await db.users.find_one({"_id": oid(body.partner_id), "role": "delivery_partner", "status": "approved"})
    if not p or not await get_partner(body.partner_id):
        raise HTTPException(status_code=400, detail="Choose an approved delivery partner")
    if p["_id"] == ObjectId(order["delivery_partner_id"]) if order.get("delivery_partner_id") else False:
        raise HTTPException(status_code=400, detail="This partner is already assigned")
    ts = now_iso()
    entry = {"from_status": order["status"], "to_status": order["status"], "event": "reassigned", "actor_role": "admin",
             "actor_id": admin.id, "reason": f"Assigned to {p['name']}", "at": ts}
    await db.orders.update_one({"_id": order["_id"], "status": order["status"]},
                               {"$set": {"delivery_partner_id": body.partner_id, "assigned_at": ts, "updated_at": ts}, "$push": {"history": entry}})
    return await admin_order(order_id, admin)


@router.post("/admin/orders/{order_id}/resolve")
async def admin_resolve(order_id: str, body: OptionalNoteIn, admin: User = Depends(admin_only)):
    order = await load_order(order_id)
    ts = now_iso()
    entry = {"from_status": order["status"], "to_status": order["status"], "event": "resolved", "actor_role": "admin",
             "actor_id": admin.id, "reason": body.note.strip() or None, "at": ts}
    await db.orders.update_one({"_id": order["_id"]}, {"$set": {"flags_resolved_at": ts, "updated_at": ts, "flagged": False,
                                                                 "otp_locked": False, "otp_attempts": 0}, "$push": {"history": entry}})
    return await admin_order(order_id, admin)


@router.get("/admin/partners/available")
async def available_partners(_: User = Depends(admin_only)):
    users = await db.users.find({"role": "delivery_partner", "status": "approved"}, {"name": 1, "mobile": 1}).to_list(500)
    out = []
    for u in users:
        p = await get_partner(str(u["_id"]))
        if p:
            out.append({"id": str(u["_id"]), "name": u["name"], "mobile": u["mobile"], "is_online": p.is_online,
                        "serviceable_pincodes": p.serviceable_pincodes})
    return out


# ---------- Disputes ----------
def dispute_public(d: dict, internal: bool) -> dict:
    out = {**{k: v for k, v in d.items() if k != "_id"}, "id": str(d["_id"])}
    if not internal:
        out.pop("notes", None)
    return out


@router.post("/buyer/orders/{order_id}/dispute")
async def open_dispute(order_id: str, body: DisputeIn, user: User = Depends(require_roles("buyer"))):
    order = await load_order(order_id)
    if order["buyer_id"] != user.id:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["status"] != "delivered":
        raise HTTPException(status_code=400, detail="You can report a problem only on delivered orders")
    delivered = datetime.fromisoformat(order.get("delivered_at") or order["updated_at"])
    if datetime.now(timezone.utc) - delivered > timedelta(hours=DISPUTE_WINDOW_HOURS):
        raise HTTPException(status_code=400, detail="Problems can be reported only within 48 hours of delivery")
    if await db.disputes.find_one({"order_id": order_id}):
        raise HTTPException(status_code=400, detail="A problem has already been reported for this order")
    note = body.note.strip()
    if body.type == "other" and len(note) < 3:
        raise HTTPException(status_code=400, detail="Please describe the problem (at least 3 characters)")
    if body.photo:
        await ensure_files([body.photo], user)
    doc = {"order_id": order_id, "order_number": order["order_number"], "buyer_id": user.id, "seller_id": order["seller_id"],
           "shop_name": order["shop_name"], "order_total": order["grand_total"], "type": body.type, "note": note or None,
           "photo": body.photo, "status": "open", "notes": [], "outcome": None, "created_at": now_iso()}
    res = await db.disputes.insert_one(doc)
    doc["_id"] = res.inserted_id
    return dispute_public(doc, False)


@router.get("/buyer/orders/{order_id}/dispute")
async def my_dispute(order_id: str, user: User = Depends(require_roles("buyer"))):
    d = await db.disputes.find_one({"order_id": order_id, "buyer_id": user.id})
    return {"dispute": dispute_public(d, False) if d else None}


@router.get("/admin/disputes")
async def admin_disputes(status: Optional[str] = None, _: User = Depends(admin_only)):
    docs = await db.disputes.find({"status": status} if status else {}).sort("created_at", -1).to_list(500)
    return [dispute_public(d, True) for d in docs]


@router.get("/admin/disputes/{dispute_id}")
async def admin_dispute(dispute_id: str, _: User = Depends(admin_only)):
    d = await db.disputes.find_one({"_id": oid(dispute_id)})
    if not d:
        raise HTTPException(status_code=404, detail="Dispute not found")
    return {**dispute_public(d, True), "buyer": await person(d["buyer_id"])}


@router.post("/admin/disputes/{dispute_id}/notes")
async def add_note(dispute_id: str, body: NoteIn, admin: User = Depends(admin_only)):
    note = {"text": body.text.strip(), "admin_id": admin.id, "admin_name": admin.name, "at": now_iso()}
    res = await db.disputes.update_one({"_id": oid(dispute_id)}, {"$push": {"notes": note}})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Dispute not found")
    return await admin_dispute(dispute_id, admin)


@router.post("/admin/disputes/{dispute_id}/resolve")
async def resolve_dispute(dispute_id: str, body: ResolveDisputeIn, admin: User = Depends(admin_only)):
    d = await db.disputes.find_one({"_id": oid(dispute_id)})
    if not d:
        raise HTTPException(status_code=404, detail="Dispute not found")
    if d["status"] == "resolved":
        raise HTTPException(status_code=400, detail="This dispute is already resolved")
    total = d["order_total"]
    if body.decision == "refund_full":
        amount = total
    elif body.decision == "refund_partial":
        if body.amount is None or not (0 < body.amount < total):
            raise HTTPException(status_code=400, detail=f"Partial refund must be more than ₹0 and less than ₹{total:g}")
        amount = round(body.amount, 2)
    elif body.decision == "no_refund":
        amount = 0
    else:
        raise HTTPException(status_code=400, detail="Decision must be refund_full, refund_partial or no_refund")
    outcome = {"decision": body.decision, "amount": amount, "note": body.note.strip() or None,
               "admin_id": admin.id, "admin_name": admin.name, "at": now_iso()}
    await db.disputes.update_one({"_id": d["_id"]}, {"$set": {"status": "resolved", "outcome": outcome}})
    if amount > 0:
        await db.orders.update_one({"_id": ObjectId(d["order_id"])}, {"$set": {"refund_due": True, "refund_amount": amount}})
    return await admin_dispute(dispute_id, admin)


# ---------- Users ----------
@router.get("/admin/users/{user_id}")
async def admin_user(user_id: str, _: User = Depends(admin_only)):
    u = await db.users.find_one({"_id": oid(user_id)})
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    user = User.from_mongo(u)
    field = {"buyer": "buyer_id", "seller": "seller_id", "delivery_partner": "delivery_partner_id"}.get(user.role)
    orders = await db.orders.find({field: user_id}).sort("created_at", -1).to_list(50) if field else []
    profile = await get_profile(user_id) if user.role == "seller" else await get_partner(user_id) if user.role == "delivery_partner" else None
    return {"user": user.public(), "profile": profile.public() if profile else None,
            "orders": [{"id": str(o["_id"]), "order_number": o["order_number"], "status": o["status"], "shop_name": o["shop_name"],
                        "grand_total": o["grand_total"], "created_at": o["created_at"]} for o in orders]}


@router.post("/admin/users/{user_id}/suspend")
async def suspend_user(user_id: str, body: ReasonIn, admin: User = Depends(admin_only)):
    u = await db.users.find_one({"_id": oid(user_id)})
    if not u or u["role"] == "admin":
        raise HTTPException(status_code=400 if u else 404, detail="Admin accounts cannot be suspended" if u else "User not found")
    if u["status"] == "suspended":
        raise HTTPException(status_code=400, detail="User is already suspended")
    await db.users.update_one({"_id": u["_id"]}, {"$set": {"status": "suspended", "status_before_suspend": u["status"],
                                                           "status_reason": body.reason.strip(), "updated_at": now_iso()}})
    await db.partner_profiles.update_one({"user_id": user_id}, {"$set": {"is_online": False}})
    await log_decision(u, "suspended", body.reason.strip(), admin)
    return await admin_user(user_id, admin)


@router.post("/admin/users/{user_id}/unsuspend")
async def unsuspend_user(user_id: str, body: OptionalNoteIn, admin: User = Depends(admin_only)):
    u = await db.users.find_one({"_id": oid(user_id)})
    if not u or u["status"] != "suspended":
        raise HTTPException(status_code=400, detail="User is not suspended")
    restored = u.get("status_before_suspend") or ("active" if u["role"] == "buyer" else "approved")
    await db.users.update_one({"_id": u["_id"]}, {"$set": {"status": restored, "status_reason": None, "status_before_suspend": None,
                                                           "updated_at": now_iso()}})
    await log_decision(u, "unsuspended", body.note.strip() or None, admin)
    return await admin_user(user_id, admin)


@router.get("/admin/approvals/history")
async def approvals_history(_: User = Depends(admin_only)):
    docs = await db.approval_decisions.find({}, {"_id": 0}).sort("at", -1).to_list(300)
    return docs


# ---------- Settings: fees & pincodes ----------
@router.put("/admin/delivery-fees/{pincode}")
async def set_fee(pincode: str, body: FeeIn, _: User = Depends(admin_only)):
    if not await db.pincodes.find_one({"pincode": pincode}):
        raise HTTPException(status_code=404, detail="Pincode not found")
    await db.delivery_fees.update_one({"pincode": pincode}, {"$set": {"pincode": pincode, "fee": body.fee}}, upsert=True)
    return {"pincode": pincode, "fee": body.fee}


@router.post("/admin/pincodes")
async def add_pincode(body: PincodeIn, _: User = Depends(admin_only)):
    if await db.pincodes.find_one({"pincode": body.pincode}):
        raise HTTPException(status_code=400, detail="This pincode already exists")
    await db.pincodes.insert_one({**body.model_dump(), "is_active": True})
    s = await platform()
    await db.delivery_fees.update_one({"pincode": body.pincode}, {"$setOnInsert": {"pincode": body.pincode, "fee": s.get("default_delivery_fee", 30)}}, upsert=True)
    return Pincode.from_mongo(await db.pincodes.find_one({"pincode": body.pincode})).public()


@router.patch("/admin/pincodes/{pincode}")
async def toggle_pincode(pincode: str, body: ActiveIn, _: User = Depends(admin_only)):
    res = await db.pincodes.update_one({"pincode": pincode}, {"$set": {"is_active": body.is_active}})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Pincode not found")
    return {"pincode": pincode, "is_active": body.is_active}


# ---------- Analytics ----------
@router.get("/admin/analytics")
async def analytics(pincode: Optional[str] = None, date_from: Optional[str] = None, date_to: Optional[str] = None,
                    _: User = Depends(admin_only)):
    docs = await db.orders.find(order_query(pincode=pincode, date_from=date_from, date_to=date_to)).to_list(10000)
    total = len(docs)
    delivered = [d for d in docs if d["status"] == "delivered"]
    cancelled = [d for d in docs if d["status"] in CANCELLED]
    durations = [(datetime.fromisoformat(d.get("delivered_at") or d["updated_at"]) - datetime.fromisoformat(d["created_at"])).total_seconds() / 60 for d in delivered]
    per_buyer = {}
    for d in docs:
        per_buyer[d["buyer_id"]] = per_buyer.get(d["buyer_id"], 0) + 1
    by_status, daily = {}, {}
    for d in docs:
        by_status[d["status"]] = by_status.get(d["status"], 0) + 1
        day = datetime.fromisoformat(d["created_at"]).astimezone(IST).strftime("%Y-%m-%d")
        row = daily.setdefault(day, {"date": day, "orders": 0, "gmv": 0})
        row["orders"] += 1
        if d["status"] == "delivered":
            row["gmv"] = round(row["gmv"] + d["item_total"], 2)
    pin_filter = {"serviceable_pincodes": pincode} if pincode else {}
    seller_ids = [p["user_id"] for p in await db.seller_profiles.find(pin_filter, {"user_id": 1}).to_list(5000)]
    partner_docs = await db.partner_profiles.find(pin_filter, {"user_id": 1, "is_online": 1}).to_list(5000)
    approved = lambda ids: db.users.count_documents({"_id": {"$in": [ObjectId(i) for i in ids]}, "status": "approved"})
    online_ids = [p["user_id"] for p in partner_docs if p.get("is_online")]
    return {
        "orders": total, "delivered": len(delivered), "cancelled": len(cancelled), "by_status": by_status,
        "gmv": round(sum(d["item_total"] for d in delivered), 2),
        "active_sellers": await approved(seller_ids), "active_partners": await approved([p["user_id"] for p in partner_docs]),
        "online_partners": await approved(online_ids),
        "avg_delivery_minutes": round(sum(durations) / len(durations), 1) if durations else None,
        "cancellation_rate": round(len(cancelled) / total * 100, 1) if total else 0,
        "repeat_buyer_rate": round(sum(1 for c in per_buyer.values() if c >= 2) / len(per_buyer) * 100, 1) if per_buyer else 0,
        "unique_buyers": len(per_buyer), "daily": sorted(daily.values(), key=lambda r: r["date"]),
    }
