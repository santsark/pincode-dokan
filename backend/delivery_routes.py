import re
from datetime import datetime, timedelta
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from pymongo import ReturnDocument

from core import BaseDocument, User, db, ensure_serviceable, log_decision, now_iso, require_roles
from buyer_routes import Order
from orders_routes import apply_transition, expire_stale_orders, load_order
from seller_routes import IST, RejectIn, get_profile

router = APIRouter(prefix="/api")
VEHICLES = ("bicycle", "two_wheeler", "three_wheeler")
REG_RE = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{1,4}$")
MAX_OTP_ATTEMPTS = 5
ISSUE_TYPES = ("shop_closed", "buyer_unreachable", "other")
ACTIVE = ("ready_for_pickup", "picked_up", "out_for_delivery")


class PartnerProfile(BaseDocument):
    user_id: str
    full_name: str
    vehicle_type: str
    vehicle_reg: Optional[str] = None
    serviceable_pincodes: list[str]
    is_online: bool = False
    rejection_reason: Optional[str] = None
    submitted_at: str
    reviewed_at: Optional[str] = None

    def public(self) -> dict:
        return self.model_dump(exclude={"id"})


class PartnerProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=80)
    vehicle_type: str
    vehicle_reg: Optional[str] = None
    serviceable_pincodes: list[str]

    @field_validator("vehicle_type")
    @classmethod
    def vehicle_ok(cls, v):
        if v not in VEHICLES:
            raise ValueError("Vehicle type must be bicycle, two-wheeler or three-wheeler")
        return v

    @field_validator("vehicle_reg")
    @classmethod
    def reg_clean(cls, v):
        return re.sub(r"[\s-]", "", v).upper() or None if v else None

    @field_validator("serviceable_pincodes")
    @classmethod
    def pins_ok(cls, v):
        if not v:
            raise ValueError("Select at least one serviceable pincode")
        return v


class AvailabilityIn(BaseModel):
    is_online: bool


class OtpIn(BaseModel):
    otp: str


class IssueIn(BaseModel):
    type: str
    note: str = Field(default="", max_length=500)

    @field_validator("type")
    @classmethod
    def type_ok(cls, v):
        if v not in ISSUE_TYPES:
            raise ValueError("Issue type must be shop_closed, buyer_unreachable or other")
        return v


partner_only = require_roles("delivery_partner")


async def get_partner(user_id: str) -> Optional[PartnerProfile]:
    doc = await db.partner_profiles.find_one({"user_id": user_id})
    return PartnerProfile.from_mongo(doc) if doc else None


async def approved_partner(user: User = Depends(partner_only)) -> tuple[User, PartnerProfile]:
    profile = await get_partner(user.id)
    if not profile:
        raise HTTPException(status_code=403, detail="Please complete your partner profile first")
    if user.status != "approved":
        raise HTTPException(status_code=403, detail="Your account must be approved to take jobs")
    return user, profile


async def my_job(order_id: str, user: User) -> dict:
    order = await load_order(order_id)
    if order.get("delivery_partner_id") != user.id:
        raise HTTPException(status_code=404, detail="Job not found")
    return order


def maps_url(address: str) -> str:
    from urllib.parse import quote
    return f"https://www.google.com/maps/search/?api=1&query={quote(address)}"


# ---------- Profile ----------
@router.get("/delivery/profile")
async def read_profile(user: User = Depends(partner_only)):
    p = await get_partner(user.id)
    return {"status": user.status, "profile": p.public() if p else None}


@router.put("/delivery/profile")
async def submit_profile(body: PartnerProfileIn, user: User = Depends(partner_only)):
    if user.status in ("approved", "suspended"):
        raise HTTPException(status_code=400, detail="Your profile can't be edited right now. Please contact support")
    if body.vehicle_type != "bicycle":
        if not body.vehicle_reg:
            raise HTTPException(status_code=400, detail="Vehicle registration number is required (not needed for bicycles)")
        if not REG_RE.match(body.vehicle_reg):
            raise HTTPException(status_code=400, detail="Enter a valid registration number, e.g. WB02AB1234")
    pins = await ensure_serviceable(body.serviceable_pincodes)
    existing = await get_partner(user.id)
    ts = now_iso()
    data = {**body.model_dump(), "vehicle_reg": body.vehicle_reg if body.vehicle_type != "bicycle" else None,
            "serviceable_pincodes": pins, "user_id": user.id, "rejection_reason": None, "reviewed_at": None,
            "submitted_at": ts, "is_online": existing.is_online if existing else False}
    await db.partner_profiles.update_one({"user_id": user.id}, {"$set": data}, upsert=True)
    await db.users.update_one({"_id": ObjectId(user.id)}, {"$set": {"status": "pending_approval", "pincodes": pins, "updated_at": ts}})
    return {"status": "pending_approval", "profile": (await get_partner(user.id)).public()}


@router.patch("/delivery/availability")
async def set_availability(body: AvailabilityIn, user: User = Depends(partner_only)):
    if not await get_partner(user.id):
        raise HTTPException(status_code=403, detail="Please complete your partner profile first")
    if body.is_online and user.status != "approved":
        raise HTTPException(status_code=403, detail="You can go online once your account is approved")
    await db.partner_profiles.update_one({"user_id": user.id}, {"$set": {"is_online": body.is_online}})
    return {"is_online": body.is_online}


# ---------- Job pool ----------
async def shops_by_id(seller_ids: list[str]) -> dict:
    docs = await db.seller_profiles.find({"user_id": {"$in": seller_ids}}).to_list(1000)
    return {d["user_id"]: d for d in docs}


async def area_of(pincode: str) -> str:
    pin = await db.pincodes.find_one({"pincode": pincode})
    return pin["area_name"] if pin else ""


@router.get("/delivery/jobs")
async def job_pool(ctx=Depends(approved_partner)):
    user, profile = ctx
    if not profile.is_online:
        return {"online": False, "jobs": []}
    await expire_stale_orders()
    sellers = await db.seller_profiles.find({"shop_pincode": {"$in": profile.serviceable_pincodes}}, {"user_id": 1}).to_list(1000)
    shops = await shops_by_id([s["user_id"] for s in sellers])
    docs = await db.orders.find({"status": "ready_for_pickup", "delivery_partner_id": None,
                                 "seller_id": {"$in": list(shops)}}).sort("updated_at", 1).to_list(100)
    jobs = []
    for d in docs:
        shop = shops[d["seller_id"]]
        jobs.append({"id": str(d["_id"]), "order_number": d["order_number"], "shop_name": shop["shop_name"],
                     "shop_address": shop["shop_address"], "shop_pincode": shop["shop_pincode"],
                     "drop_pincode": d["address"]["pincode"], "drop_area": await area_of(d["address"]["pincode"]),
                     "delivery_fee": d["delivery_fee"], "item_count": sum(i["quantity"] for i in d["items"])})
    return {"online": True, "jobs": jobs}


@router.post("/delivery/jobs/{order_id}/accept")
async def accept_job(order_id: str, ctx=Depends(approved_partner)):
    user, profile = ctx
    if not profile.is_online:
        raise HTTPException(status_code=400, detail="Go online to accept jobs")
    order = await load_order(order_id)
    shop = await get_profile(order["seller_id"])
    if not shop or shop.shop_pincode not in profile.serviceable_pincodes:
        raise HTTPException(status_code=404, detail="Job not found")
    limit = ((await db.settings.find_one({"key": "platform"})) or {}).get("max_active_jobs", 3)
    if await db.orders.count_documents({"delivery_partner_id": user.id, "status": {"$in": list(ACTIVE)}}) >= limit:
        raise HTTPException(status_code=400, detail=f"You can hold at most {limit} active jobs at a time")
    ts = now_iso()
    entry = {"from_status": "ready_for_pickup", "to_status": "ready_for_pickup", "event": "assigned",
             "actor_role": "delivery_partner", "actor_id": user.id, "reason": None, "at": ts}
    won = await db.orders.find_one_and_update(
        {"_id": order["_id"], "status": "ready_for_pickup", "delivery_partner_id": None},
        {"$set": {"delivery_partner_id": user.id, "assigned_at": ts, "updated_at": ts}, "$push": {"history": entry}},
        return_document=ReturnDocument.AFTER)
    if not won:
        raise HTTPException(status_code=409, detail="Job already taken")
    return await job_view(won)


# ---------- Active jobs ----------
async def job_view(d: dict) -> dict:
    o = Order.from_mongo(d).model_dump(exclude={"delivery_otp", "payment_id", "commission_amount", "commission_percent"})
    shop = await get_profile(d["seller_id"])
    seller = await db.users.find_one({"_id": ObjectId(d["seller_id"])}, {"mobile": 1})
    a = d["address"]
    shop_addr = f"{shop.shop_address}, {shop.shop_pincode}" if shop else ""
    drop_addr = ", ".join(x for x in [a["line1"], a.get("line2"), a.get("landmark"), a["pincode"]] if x)
    o["pickup"] = {"shop_name": d["shop_name"], "address": shop_addr, "phone": seller["mobile"] if seller else "", "maps_url": maps_url(shop_addr)}
    o["drop"] = {"name": a["name"], "address": ", ".join(x for x in [a["line1"], a.get("line2")] if x), "landmark": a.get("landmark", ""),
                 "pincode": a["pincode"], "phone": a["phone"], "maps_url": maps_url(drop_addr)}
    o["otp_attempts_left"] = max(0, MAX_OTP_ATTEMPTS - d.get("otp_attempts", 0))
    return o


@router.get("/delivery/active")
async def active_jobs(user: User = Depends(partner_only)):
    docs = await db.orders.find({"delivery_partner_id": user.id, "status": {"$in": list(ACTIVE)}}).sort("assigned_at", 1).to_list(50)
    return [await job_view(d) for d in docs]


@router.post("/delivery/jobs/{order_id}/deliver")
async def deliver(order_id: str, body: OtpIn, ctx=Depends(approved_partner)):
    user, _ = ctx
    order = await my_job(order_id, user)
    if order["status"] != "out_for_delivery":
        raise HTTPException(status_code=400, detail="Start delivery before marking it delivered")
    if order.get("otp_locked"):
        raise HTTPException(status_code=423, detail="Too many wrong OTP attempts. This order is flagged for admin review")
    if body.otp.strip() != order["delivery_otp"]:
        flag = {"type": "otp_locked", "note": "5 wrong OTP attempts", "by": user.id, "at": now_iso()}
        res = await db.orders.find_one_and_update({"_id": order["_id"]}, {"$inc": {"otp_attempts": 1}}, return_document=ReturnDocument.AFTER)
        left = MAX_OTP_ATTEMPTS - res["otp_attempts"]
        if left <= 0:
            await db.orders.update_one({"_id": order["_id"]}, {"$set": {"otp_locked": True, "flagged": True}, "$push": {"issues": flag}})
            raise HTTPException(status_code=423, detail="Too many wrong OTP attempts. This order is flagged for admin review")
        raise HTTPException(status_code=400, detail=f"Wrong OTP. {left} attempt{'s' if left != 1 else ''} left")
    updated = await apply_transition(order, "delivered", "delivery_partner", user.id)
    await db.orders.update_one({"_id": order["_id"]}, {"$set": {"delivered_at": updated["updated_at"], "partner_payout_status": "pending"}})
    return {"status": "delivered", "order_number": updated["order_number"], "fee_earned": updated["delivery_fee"]}


@router.post("/delivery/jobs/{order_id}/issue")
async def report_issue(order_id: str, body: IssueIn, user: User = Depends(partner_only)):
    order = await my_job(order_id, user)
    note = body.note.strip()
    if body.type == "other" and len(note) < 3:
        raise HTTPException(status_code=400, detail="Please describe the issue (at least 3 characters)")
    issue = {"type": body.type, "note": note or None, "by": user.id, "at": now_iso()}
    await db.orders.update_one({"_id": order["_id"]}, {"$set": {"flagged": True}, "$push": {"issues": issue}})
    return {"ok": True}


# ---------- Earnings ----------
@router.get("/delivery/earnings")
async def earnings(user: User = Depends(partner_only)):
    docs = await db.orders.find({"delivery_partner_id": user.id, "status": "delivered"}).sort("delivered_at", -1).to_list(1000)
    now = datetime.now(IST)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = day_start - timedelta(days=day_start.weekday())
    today = week = total = 0.0
    rows = []
    for d in docs:
        at = datetime.fromisoformat(d.get("delivered_at") or d["updated_at"])
        fee = d["delivery_fee"]
        total += fee
        week += fee if at >= week_start else 0
        today += fee if at >= day_start else 0
        rows.append({"order_number": d["order_number"], "delivered_at": at.isoformat(), "fee": fee,
                     "payout_status": d.get("partner_payout_status", "pending")})
    return {"today": round(today, 2), "week": round(week, 2), "all_time": round(total, 2), "deliveries": rows}


# ---------- Admin approvals ----------
admin_only = require_roles("admin")


@router.get("/admin/approvals/partners")
async def pending_partners(_: User = Depends(admin_only)):
    users = await db.users.find({"role": "delivery_partner", "status": "pending_approval"}).sort("updated_at", 1).to_list(500)
    out = []
    for u in users:
        p = await get_partner(str(u["_id"]))
        if p:
            out.append({"user": User.from_mongo(u).public(), "profile": p.public()})
    return out


async def review_partner(partner_id: str, status: str, reason: Optional[str], admin: User):
    doc = await db.users.find_one({"_id": ObjectId(partner_id), "role": "delivery_partner"}) if ObjectId.is_valid(partner_id) else None
    if not doc:
        raise HTTPException(status_code=404, detail="Delivery partner not found")
    if doc["status"] != "pending_approval" or not await get_partner(partner_id):
        raise HTTPException(status_code=400, detail="This partner is not waiting for review")
    ts = now_iso()
    await db.users.update_one({"_id": doc["_id"]}, {"$set": {"status": status, "updated_at": ts}})
    await db.partner_profiles.update_one({"user_id": partner_id}, {"$set": {"rejection_reason": reason, "reviewed_at": ts}})
    await log_decision(doc, status, reason, admin)
    return {"status": status, "rejection_reason": reason}


@router.post("/admin/partners/{partner_id}/approve")
async def approve_partner(partner_id: str, admin: User = Depends(admin_only)):
    return await review_partner(partner_id, "approved", None, admin)


@router.post("/admin/partners/{partner_id}/reject")
async def reject_partner(partner_id: str, body: RejectIn, admin: User = Depends(admin_only)):
    return await review_partner(partner_id, "rejected", body.reason.strip(), admin)
