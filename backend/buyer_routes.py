import re
import secrets
from typing import Optional

import requests
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, field_validator
from pymongo import ReturnDocument

from core import BaseDocument, User, db, ensure_serviceable, now_iso, require_roles, validate_mobile, validate_pincode_format
from payments import GATEWAY
from seller_routes import Product, get_profile, seller_card, visible_sellers

router = APIRouter(prefix="/api")
ORDER_PREFIX = "LK"


# ---------- Models ----------
class Order(BaseDocument):
    order_number: str
    buyer_id: str
    seller_id: str
    shop_name: str
    items: list[dict]
    item_total: float
    delivery_fee: float
    grand_total: float
    commission_percent: float
    commission_amount: float
    address: dict
    status: str
    payment_status: str
    payment_id: str
    delivery_otp: str
    history: list[dict] = []
    refund_due: bool = False
    cancel_reason: Optional[str] = None
    delivery_partner_id: Optional[str] = None
    assigned_at: Optional[str] = None
    delivered_at: Optional[str] = None
    otp_attempts: int = 0
    otp_locked: bool = False
    flagged: bool = False
    issues: list[dict] = []
    partner_payout_status: Optional[str] = None
    flags_resolved_at: Optional[str] = None
    created_at: str
    updated_at: str


class Address(BaseDocument):
    buyer_id: str
    name: str
    phone: str
    line1: str
    line2: str = ""
    landmark: str = ""
    pincode: str
    created_at: str


class CartItemIn(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1)
    replace_cart: bool = False


class QtyIn(BaseModel):
    quantity: int = Field(ge=0)


class AddressIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    line1: str = Field(min_length=3, max_length=200)
    line2: str = Field(default="", max_length=200)
    landmark: str = Field(default="", max_length=120)
    pincode: str

    @field_validator("phone")
    @classmethod
    def phone_ok(cls, v):
        return validate_mobile(v)

    @field_validator("pincode")
    @classmethod
    def pin_ok(cls, v):
        return validate_pincode_format(v)


class CheckoutIn(BaseModel):
    address_id: str


class MockOutcomeIn(BaseModel):
    outcome: str

    @field_validator("outcome")
    @classmethod
    def outcome_ok(cls, v):
        if v not in ("success", "failure"):
            raise ValueError("Outcome must be success or failure")
        return v


class WaitlistIn(BaseModel):
    pincode: str
    contact: str

    @field_validator("pincode")
    @classmethod
    def pin_ok(cls, v):
        return validate_pincode_format(v)

    @field_validator("contact")
    @classmethod
    def contact_ok(cls, v):
        v = v.strip().lower()
        if re.match(r"^\S+@\S+\.\S+$", v):
            return v
        try:
            return validate_mobile(v)
        except ValueError:
            raise ValueError("Enter a valid email or 10-digit mobile number")


# ---------- Helpers ----------
async def active_buyer(user: User = Depends(require_roles("buyer"))) -> User:
    if user.status == "suspended":
        raise HTTPException(status_code=403, detail="Your account is suspended")
    return user


def need_pincode(user: User) -> str:
    if not user.selected_pincode:
        raise HTTPException(status_code=400, detail="Please choose your pincode first")
    return user.selected_pincode


async def eligible_ids(pincode: str) -> set[str]:
    return {s["seller_id"] for s in await visible_sellers(pincode)}


async def delivery_fee_for(pincode: str) -> float:
    fee = await db.delivery_fees.find_one({"pincode": pincode})
    if fee:
        return fee["fee"]
    return (await db.settings.find_one({"key": "platform"}))["default_delivery_fee"]


async def shop_name_of(seller_id: str) -> str:
    profile = await get_profile(seller_id)
    return profile.shop_name if profile else "another shop"


def check_stock(p: Product, qty: int):
    if p.stock <= 0:
        raise HTTPException(status_code=400, detail=f"{p.name} is out of stock")
    if qty > p.stock:
        raise HTTPException(status_code=400, detail=f"Only {p.stock} of {p.name} in stock")


async def visible_product(product_id: str, user: User) -> Product:
    pincode = need_pincode(user)
    doc = None
    if ObjectId.is_valid(product_id):
        doc = await db.products.find_one({"_id": ObjectId(product_id), "is_active": True, "is_deleted": False})
    if not doc or doc["seller_id"] not in await eligible_ids(pincode):
        raise HTTPException(status_code=404, detail="This product is not available in your area")
    return Product.from_mongo(doc)


async def cart_view(user: User, pincode: Optional[str] = None) -> dict:
    cart = await db.carts.find_one({"buyer_id": user.id})
    if not cart or not cart.get("items"):
        return {"seller": None, "items": [], "item_count": 0, "item_total": 0, "delivery_fee": 0, "grand_total": 0, "can_checkout": False}
    ids = [ObjectId(i["product_id"]) for i in cart["items"]]
    products = {str(d["_id"]): Product.from_mongo(d) for d in await db.products.find({"_id": {"$in": ids}}).to_list(100)}
    lines, total = [], 0.0
    for i in cart["items"]:
        p = products.get(i["product_id"])
        issue = None
        if not p or p.is_deleted or not p.is_active:
            issue = "unavailable"
        elif p.stock <= 0:
            issue = "out_of_stock"
        elif i["quantity"] > p.stock:
            issue = "insufficient_stock"
        line_total = round(p.price * i["quantity"], 2) if p else 0
        if not issue:
            total += line_total
        lines.append({"product_id": i["product_id"], "name": p.name if p else "Unavailable item", "unit": p.unit if p else "",
                      "photo": (p.photos or [None])[0] if p else None, "unit_price": p.price if p else 0,
                      "quantity": i["quantity"], "stock": p.stock if p else 0, "line_total": line_total, "issue": issue})
    profile = await get_profile(cart["seller_id"])
    seller_ok = bool(user.selected_pincode) and cart["seller_id"] in await eligible_ids(user.selected_pincode)
    fee = await delivery_fee_for(pincode or user.selected_pincode) if (pincode or user.selected_pincode) else 0
    total = round(total, 2)
    return {
        "seller": {**seller_card(profile, 0), "available": seller_ok} if profile else None,
        "items": lines, "item_count": sum(i["quantity"] for i in cart["items"]),
        "item_total": total, "delivery_fee": fee, "grand_total": round(total + fee, 2),
        "can_checkout": seller_ok and all(not line["issue"] for line in lines),
    }


async def save_cart(user: User, seller_id: str, items: list[dict]):
    if not items:
        await db.carts.delete_one({"buyer_id": user.id})
        return
    await db.carts.update_one({"buyer_id": user.id},
                              {"$set": {"buyer_id": user.id, "seller_id": seller_id, "items": items, "updated_at": now_iso()}}, upsert=True)


# ---------- Discovery ----------
@router.get("/buyer/sellers/{seller_id}")
async def buyer_seller(seller_id: str, user: User = Depends(active_buyer)):
    for s in await visible_sellers(need_pincode(user)):
        if s["seller_id"] == seller_id:
            return s
    raise HTTPException(status_code=404, detail="This shop doesn't deliver to your pincode")


@router.get("/buyer/sellers/{seller_id}/products")
async def buyer_seller_products(seller_id: str, user: User = Depends(active_buyer)):
    if seller_id not in await eligible_ids(need_pincode(user)):
        raise HTTPException(status_code=404, detail="Seller not available in your pincode")
    docs = await db.products.find({"seller_id": seller_id, "is_active": True, "is_deleted": False}).sort("name", 1).to_list(1000)
    return [Product.from_mongo(d).public() for d in docs]


@router.get("/buyer/search")
async def buyer_search(q: str = Query(min_length=1), user: User = Depends(active_buyer)):
    sellers = {s["seller_id"]: s for s in await visible_sellers(need_pincode(user))}
    docs = await db.products.find({"seller_id": {"$in": list(sellers)}, "is_active": True, "is_deleted": False,
                                   "name": {"$regex": re.escape(q.strip()), "$options": "i"}}).sort("name", 1).to_list(200)
    return [{**Product.from_mongo(d).public(), "shop_name": sellers[d["seller_id"]]["shop_name"]} for d in docs]


# ---------- Cart ----------
@router.get("/buyer/cart")
async def get_cart(pincode: Optional[str] = None, user: User = Depends(active_buyer)):
    if pincode:
        try:
            pincode = validate_pincode_format(pincode)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    return await cart_view(user, pincode)


@router.post("/buyer/cart/items")
async def add_to_cart(body: CartItemIn, user: User = Depends(active_buyer)):
    p = await visible_product(body.product_id, user)
    cart = await db.carts.find_one({"buyer_id": user.id})
    if cart and cart.get("items") and cart["seller_id"] != p.seller_id:
        if not body.replace_cart:
            shop = await shop_name_of(cart["seller_id"])
            raise HTTPException(status_code=409, detail={
                "msg": f"Your cart has items from {shop}. Clear cart and add this?", "code": "different_seller", "shop_name": shop})
        cart = None
    items = list(cart["items"]) if cart else []
    existing = next((i for i in items if i["product_id"] == p.id), None)
    qty = (existing["quantity"] if existing else 0) + body.quantity
    check_stock(p, qty)
    if existing:
        existing["quantity"] = qty
    else:
        items.append({"product_id": p.id, "quantity": qty})
    await save_cart(user, p.seller_id, items)
    return await cart_view(user)


@router.put("/buyer/cart/items/{product_id}")
async def set_cart_qty(product_id: str, body: QtyIn, user: User = Depends(active_buyer)):
    cart = await db.carts.find_one({"buyer_id": user.id})
    if not cart or not any(i["product_id"] == product_id for i in cart["items"]):
        raise HTTPException(status_code=404, detail="Item is not in your cart")
    items = [i for i in cart["items"] if i["product_id"] != product_id]
    if body.quantity > 0:
        doc = await db.products.find_one({"_id": ObjectId(product_id), "is_deleted": False})
        if not doc:
            raise HTTPException(status_code=404, detail="This product is no longer available")
        check_stock(Product.from_mongo(doc), body.quantity)
        items = [{**i, "quantity": body.quantity} if i["product_id"] == product_id else i for i in cart["items"]]
    await save_cart(user, cart["seller_id"], items)
    return await cart_view(user)


@router.delete("/buyer/cart")
async def clear_cart(user: User = Depends(active_buyer)):
    await db.carts.delete_one({"buyer_id": user.id})
    return await cart_view(user)


# ---------- Addresses ----------
@router.get("/buyer/addresses")
async def list_addresses(user: User = Depends(active_buyer)):
    docs = await db.addresses.find({"buyer_id": user.id}).sort("created_at", -1).to_list(50)
    return [Address.from_mongo(d).model_dump() for d in docs]


@router.post("/buyer/addresses")
async def add_address(body: AddressIn, user: User = Depends(active_buyer)):
    await ensure_serviceable([body.pincode])
    addr = Address(buyer_id=user.id, created_at=now_iso(), **body.model_dump())
    res = await db.addresses.insert_one(addr.to_mongo())
    addr.id = str(res.inserted_id)
    return addr.model_dump()


@router.delete("/buyer/addresses/{address_id}")
async def delete_address(address_id: str, user: User = Depends(active_buyer)):
    if not ObjectId.is_valid(address_id):
        raise HTTPException(status_code=404, detail="Address not found")
    res = await db.addresses.delete_one({"_id": ObjectId(address_id), "buyer_id": user.id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Address not found")
    return {"ok": True}


# ---------- Checkout & payment ----------
async def own_doc(collection, doc_id: str, user: User, label: str) -> dict:
    doc = await collection.find_one({"_id": ObjectId(doc_id), "buyer_id": user.id}) if ObjectId.is_valid(doc_id) else None
    if not doc:
        raise HTTPException(status_code=404, detail=f"{label} not found")
    return doc


@router.post("/buyer/checkout")
async def checkout(body: CheckoutIn, user: User = Depends(active_buyer)):
    addr = Address.from_mongo(await own_doc(db.addresses, body.address_id, user, "Address"))
    cart = await cart_view(user, addr.pincode)
    if not cart["items"]:
        raise HTTPException(status_code=400, detail="Your cart is empty")
    seller = cart["seller"]
    if not seller or not seller["available"]:
        raise HTTPException(status_code=400, detail="This shop is not delivering to your pincode right now")
    if addr.pincode not in seller["serviceable_pincodes"]:
        raise HTTPException(status_code=400, detail=f"{seller['shop_name']} does not deliver to pincode {addr.pincode}. Please choose another address")
    if not cart["can_checkout"]:
        raise HTTPException(status_code=400, detail="Some items are unavailable or exceed stock. Please update your cart")
    settings = await db.settings.find_one({"key": "platform"})
    payment = {
        "buyer_id": user.id, "seller_id": seller["seller_id"], "address_id": addr.id, "provider": GATEWAY.name,
        "status": "pending", "amount": cart["grand_total"], "created_at": now_iso(),
        "snapshot": {
            "shop_name": seller["shop_name"],
            "items": [{k: i[k] for k in ("product_id", "name", "unit", "unit_price", "quantity", "line_total")} for i in cart["items"]],
            "item_total": cart["item_total"], "delivery_fee": cart["delivery_fee"], "grand_total": cart["grand_total"],
            "commission_percent": settings["platform_commission_percent"],
        },
        "address": addr.model_dump(exclude={"id", "buyer_id", "created_at"}),
    }
    payment["session"] = GATEWAY.create_session(payment)
    res = await db.payments.insert_one(payment)
    return {"payment_id": str(res.inserted_id), "amount": payment["amount"], "provider": GATEWAY.name, "session": payment["session"]}


def payment_public(p: dict) -> dict:
    return {"id": str(p["_id"]), "status": p["status"], "amount": p["amount"], "provider": p["provider"],
            "shop_name": p["snapshot"]["shop_name"], "address_id": p["address_id"], "order_id": p.get("order_id"),
            "failure_reason": p.get("failure_reason")}


@router.get("/buyer/payments/{payment_id}")
async def get_payment(payment_id: str, user: User = Depends(active_buyer)):
    return payment_public(await own_doc(db.payments, payment_id, user, "Payment"))


async def next_order_number() -> str:
    doc = await db.counters.find_one_and_update({"_id": "order"}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    return f"{ORDER_PREFIX}-{doc['seq']:06d}"


async def finalize_payment(payment: dict, success: bool) -> dict:
    """Gateway-agnostic: called by any provider once payment outcome is known."""
    pid = payment["_id"]
    if not success:
        await db.payments.update_one({"_id": pid}, {"$set": {"status": "failed", "failure_reason": "payment_failed", "updated_at": now_iso()}})
        return {"status": "failed", "order": None}
    snap = payment["snapshot"]
    reserved = []
    for item in snap["items"]:
        res = await db.products.update_one(
            {"_id": ObjectId(item["product_id"]), "stock": {"$gte": item["quantity"]}, "is_deleted": False, "is_active": True},
            {"$inc": {"stock": -item["quantity"]}})
        if not res.modified_count:
            for r in reserved:
                await db.products.update_one({"_id": ObjectId(r["product_id"])}, {"$inc": {"stock": r["quantity"]}})
            await db.payments.update_one({"_id": pid}, {"$set": {"status": "failed", "failure_reason": "stock", "updated_at": now_iso()}})
            raise HTTPException(status_code=409, detail=f"{item['name']} just went out of stock. Your cart is saved; please update it and try again")
        reserved.append(item)
    ts = now_iso()
    order = Order(
        order_number=await next_order_number(), buyer_id=payment["buyer_id"], seller_id=payment["seller_id"],
        shop_name=snap["shop_name"], items=snap["items"], item_total=snap["item_total"], delivery_fee=snap["delivery_fee"],
        grand_total=snap["grand_total"], commission_percent=snap["commission_percent"],
        commission_amount=round(snap["item_total"] * snap["commission_percent"] / 100, 2),
        address=payment["address"], status="placed", payment_status=GATEWAY.paid_status, payment_id=str(pid),
        delivery_otp=f"{secrets.randbelow(10000):04d}", created_at=ts, updated_at=ts,
        history=[{"from_status": None, "to_status": "placed", "actor_role": "buyer", "actor_id": payment["buyer_id"], "reason": None, "at": ts}])
    res = await db.orders.insert_one(order.to_mongo())
    order.id = str(res.inserted_id)
    await db.payments.update_one({"_id": pid}, {"$set": {"status": "paid", "order_id": order.id, "updated_at": ts}})
    await db.carts.delete_one({"buyer_id": payment["buyer_id"]})
    return {"status": "paid", "order": order.model_dump(exclude={"delivery_otp"})}


@router.post("/buyer/payments/{payment_id}/mock-complete")
async def mock_complete(payment_id: str, body: MockOutcomeIn, user: User = Depends(active_buyer)):
    payment = await own_doc(db.payments, payment_id, user, "Payment")
    if payment["provider"] != "mock":
        raise HTTPException(status_code=400, detail="This payment cannot be simulated")
    claimed = await db.payments.find_one_and_update({"_id": payment["_id"], "status": "pending"},
                                                    {"$set": {"status": "processing"}}, return_document=ReturnDocument.AFTER)
    if not claimed:
        raise HTTPException(status_code=400, detail="This payment has already been completed")
    return await finalize_payment(claimed, body.outcome == "success")


# ---------- Waitlist & location ----------
@router.post("/waitlist")
async def join_waitlist(body: WaitlistIn):
    await db.waitlist.update_one({"pincode": body.pincode, "contact": body.contact},
                                 {"$setOnInsert": {"pincode": body.pincode, "contact": body.contact, "created_at": now_iso()}}, upsert=True)
    return {"ok": True}


def _reverse_geocode(lat: float, lon: float) -> Optional[str]:
    resp = requests.get("https://nominatim.openstreetmap.org/reverse",
                        params={"format": "json", "lat": lat, "lon": lon, "zoom": 18, "addressdetails": 1},
                        headers={"User-Agent": "PararDokan/1.0"}, timeout=8)
    resp.raise_for_status()
    code = re.sub(r"\D", "", resp.json().get("address", {}).get("postcode", ""))
    return code if len(code) == 6 else None


@router.get("/geo/pincode")
async def geo_pincode(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180), _: User = Depends(require_roles("buyer"))):
    try:
        code = await run_in_threadpool(_reverse_geocode, lat, lon)
    except Exception:
        code = None
    if not code:
        raise HTTPException(status_code=404, detail="We couldn't detect your pincode. Please enter it manually")
    return {"pincode": code}
