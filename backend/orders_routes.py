import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from core import User, db, get_current_user, now_iso, require_roles
from buyer_routes import Order

router = APIRouter(prefix="/api")
DEFAULT_ACCEPT_TIMEOUT = 15

ADMIN_CANCEL = {"cancelled_by_admin": ("admin", True)}
# to_status -> (allowed actor role, reason required)
TRANSITIONS = {
    "placed": {"accepted": ("seller", False), "rejected_by_seller": ("seller", True),
               "cancelled_by_buyer": ("buyer", False), "cancelled_auto": ("system", False), **ADMIN_CANCEL},
    "accepted": {"ready_for_pickup": ("seller", False), "cancelled_by_seller": ("seller", True), **ADMIN_CANCEL},
    "ready_for_pickup": {"picked_up": ("delivery_partner", False), "cancelled_by_seller": ("seller", True), **ADMIN_CANCEL},
    "picked_up": {"out_for_delivery": ("delivery_partner", False), **ADMIN_CANCEL},
    "out_for_delivery": {"delivered": ("delivery_partner", False), **ADMIN_CANCEL},
}
CANCELLED = {"rejected_by_seller", "cancelled_by_buyer", "cancelled_by_seller", "cancelled_auto", "cancelled_by_admin"}


class TransitionIn(BaseModel):
    status: str
    reason: Optional[str] = Field(default=None, max_length=500)


class SettingsPatch(BaseModel):
    order_accept_timeout_minutes: Optional[int] = Field(default=None, ge=1, le=240)
    platform_commission_percent: Optional[float] = Field(default=None, ge=0, le=50)
    default_delivery_fee: Optional[float] = Field(default=None, ge=0, le=500)
    sla_accept_minutes: Optional[int] = Field(default=None, ge=1, le=240)
    sla_assign_minutes: Optional[int] = Field(default=None, ge=1, le=240)
    sla_delivery_minutes: Optional[int] = Field(default=None, ge=1, le=600)
    max_active_jobs: Optional[int] = Field(default=None, ge=1, le=10)


async def accept_timeout() -> int:
    doc = await db.settings.find_one({"key": "platform"}) or {}
    return doc.get("order_accept_timeout_minutes", DEFAULT_ACCEPT_TIMEOUT)


async def apply_transition(order: dict, to: str, actor_role: str, actor_id: Optional[str], reason: Optional[str] = None) -> dict:
    current = order["status"]
    allowed = TRANSITIONS.get(current, {})
    if to not in allowed:
        raise HTTPException(status_code=400, detail=f"Cannot change order from {current} to {to}")
    role, needs_reason = allowed[to]
    if role != actor_role:
        raise HTTPException(status_code=403, detail="You are not allowed to make this change")
    reason = (reason or "").strip() or None
    if needs_reason and (not reason or len(reason) < 3):
        raise HTTPException(status_code=400, detail="Please give a reason (at least 3 characters)")
    ts = now_iso()
    entry = {"from_status": current, "to_status": to, "actor_role": actor_role, "actor_id": actor_id, "reason": reason, "at": ts}
    update = {"$set": {"status": to, "updated_at": ts}, "$push": {"history": entry}}
    if to in CANCELLED:
        update["$set"].update({"refund_due": True, "cancel_reason": reason})
    res = await db.orders.find_one_and_update({"_id": order["_id"], "status": current}, update, return_document=True)
    if not res:
        raise HTTPException(status_code=409, detail="This order was just updated. Please refresh")
    if to in CANCELLED:
        for item in order["items"]:
            await db.products.update_one({"_id": ObjectId(item["product_id"])}, {"$inc": {"stock": item["quantity"]}})
    return res


async def expire_stale_orders() -> int:
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=await accept_timeout())).isoformat()
    count = 0
    for order in await db.orders.find({"status": "placed", "created_at": {"$lt": cutoff}}).to_list(500):
        try:
            await apply_transition(order, "cancelled_auto", "system", None, "Not accepted by the shop in time")
            count += 1
        except HTTPException:
            pass
    return count


def mask_phone(phone: str) -> str:
    return f"{phone[:2]}XXXXXX{phone[-2:]}"


async def seller_view(doc: dict) -> dict:
    o = Order.from_mongo(doc).model_dump(exclude={"delivery_otp", "payment_id"})
    if not any(h["to_status"] == "accepted" for h in o["history"]):
        pin = await db.pincodes.find_one({"pincode": o["address"]["pincode"]})
        o["address"] = {"pincode": o["address"]["pincode"], "area_name": pin["area_name"] if pin else "", "phone": mask_phone(o["address"]["phone"])}
    return o


def buyer_view(doc: dict) -> dict:
    o = Order.from_mongo(doc).model_dump()
    if o["status"] != "out_for_delivery":
        o["delivery_otp"] = None
    return o


async def load_order(order_id: str) -> dict:
    doc = await db.orders.find_one({"_id": ObjectId(order_id)}) if ObjectId.is_valid(order_id) else None
    if not doc:
        raise HTTPException(status_code=404, detail="Order not found")
    return doc


def owns(order: dict, user: User) -> bool:
    return {"buyer": order["buyer_id"], "seller": order["seller_id"],
            "delivery_partner": order.get("delivery_partner_id")}.get(user.role) == user.id


# ---------- Generic transition ----------
@router.post("/orders/{order_id}/status")
async def change_status(order_id: str, body: TransitionIn,
                        user: User = Depends(require_roles("buyer", "seller", "delivery_partner"))):
    if user.status == "suspended":
        raise HTTPException(status_code=403, detail="Your account is suspended")
    if body.status == "delivered":
        raise HTTPException(status_code=400, detail="Enter the buyer's OTP to mark the order delivered")
    if user.role == "delivery_partner" and user.status != "approved":
        raise HTTPException(status_code=403, detail="Your account must be approved to update jobs")
    order = await load_order(order_id)
    if not owns(order, user):
        raise HTTPException(status_code=404, detail="Order not found")
    await expire_stale_orders()
    order = await load_order(order_id)
    updated = await apply_transition(order, body.status, user.role, user.id, body.reason)
    return await seller_view(updated) if user.role == "seller" else buyer_view(updated) if user.role == "buyer" else Order.from_mongo(updated).model_dump(exclude={"delivery_otp"})


# ---------- Seller ----------
@router.get("/seller/orders")
async def seller_orders(user: User = Depends(require_roles("seller"))):
    await expire_stale_orders()
    timeout = await accept_timeout()
    docs = await db.orders.find({"seller_id": user.id}).sort("created_at", -1).to_list(500)
    out = []
    for d in docs:
        o = await seller_view(d)
        o["accept_by"] = (datetime.fromisoformat(d["created_at"]) + timedelta(minutes=timeout)).isoformat()
        out.append(o)
    return out


# ---------- Buyer ----------
@router.get("/buyer/orders")
async def buyer_orders(user: User = Depends(require_roles("buyer"))):
    await expire_stale_orders()
    docs = await db.orders.find({"buyer_id": user.id}).sort("created_at", -1).to_list(200)
    return [buyer_view(d) for d in docs]


@router.get("/buyer/orders/{order_id}")
async def buyer_order(order_id: str, user: User = Depends(require_roles("buyer"))):
    await expire_stale_orders()
    order = await load_order(order_id)
    if order["buyer_id"] != user.id:
        raise HTTPException(status_code=404, detail="Order not found")
    return buyer_view(order)


# ---------- Admin settings ----------
@router.patch("/admin/settings")
async def patch_settings(body: SettingsPatch, _: User = Depends(require_roles("admin"))):
    update = body.model_dump(exclude_none=True)
    if update:
        await db.settings.update_one({"key": "platform"}, {"$set": update})
    return update


# ---------- Cron ----------
@router.post("/cron/expire-orders")
async def cron_expire_orders(request: Request, background: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    auth = request.headers.get("Authorization", "")
    secret = os.environ["WEBHOOK_CRON_SECRET"]
    if not auth.startswith("Bearer ") or not hmac.compare_digest(auth[7:], secret):
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Invalid body")
    run_id = request.headers.get("X-Webhook-Id") or body.get("run_id")
    if run_id:
        try:
            await db.cron_runs.insert_one({"_id": run_id, "job": "expire-orders", "at": now_iso()})
        except DuplicateKeyError:
            return {"ok": True, "duplicate": True}
    background.add_task(expire_stale_orders)
    return {"ok": True}
