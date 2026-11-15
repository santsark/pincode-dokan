from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

import os
import re
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.cors import CORSMiddleware

from core import (
    APPROVAL_ROLES, APPROVAL_STATUSES, BUYER_STATUSES, SIGNUP_ROLES, Pincode, User,
    clean_validation_errors, client, create_token, db, ensure_serviceable, get_current_user,
    hash_password, now_iso, require_roles, validate_mobile, validate_pincode_format, verify_password,
)

from seller_routes import router as seller_router, visible_sellers, get_profile
from storage import init_storage
from buyer_routes import router as buyer_router
from orders_routes import router as orders_router
from delivery_routes import router as delivery_router, get_partner
from admin_routes import router as admin_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Parar Dokan API")
api = APIRouter(prefix="/api")

SEED_PINCODES = [
    ("700089", "Lake Town / Kalindi"),
    ("700055", "Bangur Avenue"),
    ("700048", "Dakshindari / Sreebhumi"),
    ("700067", "Ultadanga / Kankurgachi"),
    ("700028", "Dum Dum"),
    ("700074", "Motijheel / Dum Dum"),
    ("700059", "Baguiati / Rajarhat"),
    ("700080", "Dum Dum Park / Nagerbazar"),
]
EXTRA_PINCODES = [("560001", "MG Road / Bengaluru GPO", "Bengaluru", "Karnataka")]
DEFAULT_COMMISSION = 10
DEFAULT_DELIVERY_FEE = 30
MAX_ATTEMPTS = 5
SETTING_DEFAULTS = {"order_accept_timeout_minutes": 15, "sla_accept_minutes": 10, "sla_assign_minutes": 15,
                    "sla_delivery_minutes": 60, "max_active_jobs": 3}
LOCKOUT_MIN = 15


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": clean_validation_errors(exc.errors())})


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    mobile: str
    password: str = Field(min_length=6, max_length=128)
    email: Optional[str] = None
    role: str
    pincodes: list[str] = []

    @field_validator("mobile")
    @classmethod
    def mobile_ok(cls, v):
        return validate_mobile(v)

    @field_validator("role")
    @classmethod
    def role_ok(cls, v):
        if v not in SIGNUP_ROLES:
            raise ValueError("Role must be buyer, seller or delivery_partner. Admin accounts cannot be self-created")
        return v

    @field_validator("email")
    @classmethod
    def email_ok(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Please enter a valid email address or leave it empty")
        return v


class LoginIn(BaseModel):
    mobile: str
    password: str = Field(min_length=1)

    @field_validator("mobile")
    @classmethod
    def mobile_ok(cls, v):
        return validate_mobile(v)


class PincodeIn(BaseModel):
    pincode: str

    @field_validator("pincode")
    @classmethod
    def pincode_ok(cls, v):
        return validate_pincode_format(v)


class StatusIn(BaseModel):
    status: str


def auth_response(user: User) -> dict:
    return {"token": create_token(user.id, user.role), "user": user.public()}


async def get_settings() -> dict:
    doc = await db.settings.find_one({"key": "platform"}, {"_id": 0, "key": 0})
    fees = await db.delivery_fees.find({}, {"_id": 0}).to_list(1000)
    return {**SETTING_DEFAULTS, **doc, "delivery_fees": {f["pincode"]: f["fee"] for f in fees}}


# ---------- Auth ----------
@api.post("/auth/register")
async def register(body: RegisterIn):
    if await db.users.find_one({"mobile": body.mobile}):
        raise HTTPException(status_code=400, detail="This mobile number is already registered. Please log in")
    if body.email and await db.users.find_one({"email": body.email}):
        raise HTTPException(status_code=400, detail="This email is already registered")
    pincodes = await ensure_serviceable(body.pincodes) if body.role in APPROVAL_ROLES else []
    ts = now_iso()
    user = User(
        name=body.name.strip(), mobile=body.mobile, email=body.email,
        password_hash=hash_password(body.password), role=body.role,
        status="pending_approval" if body.role in APPROVAL_ROLES else "active",
        pincodes=pincodes, created_at=ts, updated_at=ts,
    )
    res = await db.users.insert_one(user.to_mongo())
    user.id = str(res.inserted_id)
    return auth_response(user)


@api.post("/auth/login")
async def login(body: LoginIn):
    attempt = await db.login_attempts.find_one({"identifier": body.mobile})
    if attempt and attempt.get("count", 0) >= MAX_ATTEMPTS:
        locked_until = datetime.fromisoformat(attempt["last"]) + timedelta(minutes=LOCKOUT_MIN)
        if datetime.now(timezone.utc) < locked_until:
            raise HTTPException(status_code=429, detail="Too many failed attempts. Please try again in 15 minutes")
        await db.login_attempts.delete_one({"identifier": body.mobile})
    doc = await db.users.find_one({"mobile": body.mobile})
    if not doc or not verify_password(body.password, doc["password_hash"]):
        await db.login_attempts.update_one(
            {"identifier": body.mobile}, {"$inc": {"count": 1}, "$set": {"last": now_iso()}}, upsert=True)
        raise HTTPException(status_code=401, detail="Incorrect mobile number or password")
    await db.login_attempts.delete_one({"identifier": body.mobile})
    return auth_response(User.from_mongo(doc))


@api.get("/auth/me")
async def me(user: User = Depends(get_current_user)):
    return user.public()


@api.post("/auth/logout")
async def logout(user: User = Depends(get_current_user)):
    return {"ok": True}


# ---------- Pincodes (public) ----------
@api.get("/pincodes")
async def list_pincodes():
    docs = await db.pincodes.find({"is_active": True}).sort("pincode", 1).to_list(1000)
    return [Pincode.from_mongo(d).public() for d in docs]


@api.post("/pincodes/validate")
async def validate_pincode(body: PincodeIn):
    await ensure_serviceable([body.pincode])
    doc = await db.pincodes.find_one({"pincode": body.pincode})
    return Pincode.from_mongo(doc).public()


# ---------- Buyer ----------
@api.get("/buyer/home")
async def buyer_home(user: User = Depends(require_roles("buyer"))):
    settings = await get_settings()
    fee = settings["delivery_fees"].get(user.selected_pincode, settings["default_delivery_fee"]) if user.selected_pincode else None
    sellers = await visible_sellers(user.selected_pincode) if user.selected_pincode else []
    return {"status": user.status, "selected_pincode": user.selected_pincode, "delivery_fee": fee, "sellers": sellers}


@api.put("/buyer/pincode")
async def buyer_set_pincode(body: PincodeIn, user: User = Depends(require_roles("buyer"))):
    await ensure_serviceable([body.pincode])
    await db.users.update_one({"_id": ObjectId(user.id)},
                              {"$set": {"selected_pincode": body.pincode, "updated_at": now_iso()}})
    return await buyer_home(user.model_copy(update={"selected_pincode": body.pincode}))


# ---------- Seller ----------
@api.get("/seller/dashboard")
async def seller_dashboard(user: User = Depends(require_roles("seller"))):
    profile = await get_profile(user.id)
    return {"status": user.status, "pincodes": user.pincodes, "profile": profile.public() if profile else None, "orders": []}


# ---------- Delivery partner ----------
@api.get("/delivery/dashboard")
async def delivery_dashboard(user: User = Depends(require_roles("delivery_partner"))):
    profile = await get_partner(user.id)
    return {"status": user.status, "pincodes": user.pincodes, "profile": profile.public() if profile else None}


# ---------- Admin ----------
@api.get("/admin/users")
async def admin_users(role: Optional[str] = None, status: Optional[str] = None, q: Optional[str] = None,
                      _: User = Depends(require_roles("admin"))):
    query = {k: v for k, v in {"role": role, "status": status}.items() if v}
    if q and q.strip():
        rx = {"$regex": re.escape(q.strip()), "$options": "i"}
        query["$or"] = [{"name": rx}, {"mobile": rx}, {"email": rx}]
    docs = await db.users.find(query).sort("created_at", -1).to_list(1000)
    return [User.from_mongo(d).public() for d in docs]


@api.patch("/admin/users/{user_id}/status")
async def admin_set_status(user_id: str, body: StatusIn, admin: User = Depends(require_roles("admin"))):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=404, detail="User not found")
    doc = await db.users.find_one({"_id": ObjectId(user_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="User not found")
    target = User.from_mongo(doc)
    if target.role == "admin":
        raise HTTPException(status_code=400, detail="Admin accounts cannot be changed here")
    allowed = APPROVAL_STATUSES if target.role in APPROVAL_ROLES else BUYER_STATUSES
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status for {target.role} must be one of: {', '.join(allowed)}")
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"status": body.status, "updated_at": now_iso()}})
    return target.model_copy(update={"status": body.status}).public()


@api.get("/admin/pincodes")
async def admin_pincodes(_: User = Depends(require_roles("admin"))):
    docs = await db.pincodes.find().sort("pincode", 1).to_list(1000)
    return [Pincode.from_mongo(d).public() for d in docs]


@api.get("/admin/settings")
async def admin_settings(_: User = Depends(require_roles("admin"))):
    return await get_settings()


app.include_router(api)
app.include_router(seller_router)
app.include_router(buyer_router)
app.include_router(orders_router)
app.include_router(delivery_router)
app.include_router(admin_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ["CORS_ORIGINS"].split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await db.users.create_index("mobile", unique=True)
    await db.users.create_index("email", unique=True, partialFilterExpression={"email": {"$type": "string"}})
    await db.users.create_index([("role", 1), ("status", 1)])
    await db.pincodes.create_index("pincode", unique=True)
    await db.settings.create_index("key", unique=True)
    await db.delivery_fees.create_index("pincode", unique=True)
    await db.login_attempts.create_index("identifier")
    await db.seller_profiles.create_index("user_id", unique=True)
    await db.seller_profiles.create_index("serviceable_pincodes")
    await db.products.create_index([("seller_id", 1), ("is_deleted", 1)])
    await db.carts.create_index("buyer_id", unique=True)
    await db.addresses.create_index("buyer_id")
    await db.orders.create_index("order_number", unique=True)
    await db.orders.create_index([("buyer_id", 1), ("created_at", -1)])
    await db.payments.create_index("buyer_id")
    await db.waitlist.create_index([("pincode", 1), ("contact", 1)], unique=True)
    try:
        init_storage()
    except Exception as e:
        logger.error(f"Storage init failed: {e}")

    for code, area, city, state in [(c, a, "Kolkata", "West Bengal") for c, a in SEED_PINCODES] + EXTRA_PINCODES:
        await db.pincodes.update_one(
            {"pincode": code},
            {"$setOnInsert": {"pincode": code, "area_name": area, "city": city,
                              "state": state, "is_active": True}}, upsert=True)
        await db.delivery_fees.update_one(
            {"pincode": code}, {"$setOnInsert": {"pincode": code, "fee": DEFAULT_DELIVERY_FEE}}, upsert=True)
    await db.settings.update_one(
        {"key": "platform"},
        {"$setOnInsert": {"key": "platform", "platform_commission_percent": DEFAULT_COMMISSION,
                          "default_delivery_fee": DEFAULT_DELIVERY_FEE}}, upsert=True)
    for k, v in SETTING_DEFAULTS.items():
        await db.settings.update_one({"key": "platform", k: {"$exists": False}}, {"$set": {k: v}})
    await db.orders.create_index([("seller_id", 1), ("created_at", -1)])
    await db.orders.create_index([("delivery_partner_id", 1), ("status", 1)])
    await db.partner_profiles.create_index("user_id", unique=True)
    await db.orders.create_index([("status", 1), ("created_at", 1)])

    mobile, password = os.environ["ADMIN_MOBILE"], os.environ["ADMIN_PASSWORD"]
    existing = await db.users.find_one({"mobile": mobile})
    if not existing:
        ts = now_iso()
        admin = User(name="Parar Dokan Admin", mobile=mobile, email=os.environ.get("ADMIN_EMAIL") or None,
                     password_hash=hash_password(password), role="admin", status="active",
                     created_at=ts, updated_at=ts)
        await db.users.insert_one(admin.to_mongo())
    elif not verify_password(password, existing["password_hash"]):
        await db.users.update_one({"mobile": mobile}, {"$set": {"password_hash": hash_password(password)}})


@app.on_event("shutdown")
async def shutdown():
    client.close()
