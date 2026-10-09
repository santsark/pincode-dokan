import re
import uuid
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, field_validator, model_validator

from core import BaseDocument, PyObjectId, User, db, ensure_serviceable, now_iso, require_roles, validate_pincode_format
from storage import APP_NAME, get_object, put_object

router = APIRouter(prefix="/api")

SHOP_CATEGORIES = ["Grocery", "Bakery", "Pharmacy-OTC", "Fruits & Vegetables", "Dairy", "Household", "Stationery", "Other"]
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def _category(v: str) -> str:
    if v not in SHOP_CATEGORIES:
        raise ValueError(f"Category must be one of: {', '.join(SHOP_CATEGORIES)}")
    return v


# ---------- Models ----------
class SellerProfile(BaseDocument):
    user_id: str
    shop_name: str
    owner_name: str
    shop_address: str
    shop_pincode: str
    category: str
    gstin: Optional[str] = None
    shop_photo: Optional[str] = None
    opening_time: str
    closing_time: str
    serviceable_pincodes: list[str]
    rejection_reason: Optional[str] = None
    submitted_at: str
    reviewed_at: Optional[str] = None

    def public(self) -> dict:
        return self.model_dump(exclude={"id"})


class Product(BaseDocument):
    seller_id: str
    name: str
    description: str = ""
    category: str
    price: float
    mrp: Optional[float] = None
    unit: str
    stock: int
    photos: list[str] = []
    is_active: bool = True
    is_deleted: bool = False
    created_at: str
    updated_at: str

    def public(self) -> dict:
        return self.model_dump(exclude={"is_deleted"})


class ProfileIn(BaseModel):
    shop_name: str = Field(min_length=2, max_length=100)
    owner_name: str = Field(min_length=2, max_length=80)
    shop_address: str = Field(min_length=5, max_length=300)
    shop_pincode: str
    category: str
    gstin: Optional[str] = None
    shop_photo: Optional[str] = None
    opening_time: str
    closing_time: str
    serviceable_pincodes: list[str]

    @field_validator("shop_pincode")
    @classmethod
    def pin_ok(cls, v):
        return validate_pincode_format(v)

    @field_validator("category")
    @classmethod
    def cat_ok(cls, v):
        return _category(v)

    @field_validator("gstin")
    @classmethod
    def gstin_ok(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip().upper()
        if not GSTIN_RE.match(v):
            raise ValueError("GSTIN must be a valid 15-character format, e.g. 19ABCDE1234F1Z5")
        return v

    @field_validator("opening_time", "closing_time")
    @classmethod
    def time_ok(cls, v):
        if not TIME_RE.match(v or ""):
            raise ValueError("Opening hours must be in HH:MM format")
        return v

    @field_validator("serviceable_pincodes")
    @classmethod
    def pins_ok(cls, v):
        if not v:
            raise ValueError("Select at least one serviceable pincode")
        return v


class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    category: str
    price: float
    mrp: Optional[float] = None
    unit: str = Field(min_length=1, max_length=30)
    stock: int
    photos: list[str] = []
    is_active: bool = True

    @field_validator("category")
    @classmethod
    def cat_ok(cls, v):
        return _category(v)

    @field_validator("price")
    @classmethod
    def price_ok(cls, v):
        if v <= 0:
            raise ValueError("Price must be greater than ₹0")
        return round(v, 2)

    @field_validator("stock")
    @classmethod
    def stock_ok(cls, v):
        if v < 0:
            raise ValueError("Stock must be 0 or more")
        return v

    @field_validator("photos")
    @classmethod
    def photos_ok(cls, v):
        if len(v) > 3:
            raise ValueError("You can add up to 3 photos")
        return v

    @model_validator(mode="after")
    def mrp_ok(self):
        if self.mrp is not None and self.mrp < self.price:
            raise ValueError("MRP must be greater than or equal to the price")
        return self


class ProductPatch(BaseModel):
    stock: Optional[int] = None
    is_active: Optional[bool] = None

    @field_validator("stock")
    @classmethod
    def stock_ok(cls, v):
        if v is not None and v < 0:
            raise ValueError("Stock must be 0 or more")
        return v


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


# ---------- Helpers ----------
seller_only = require_roles("seller")


async def get_profile(user_id: str) -> Optional[SellerProfile]:
    doc = await db.seller_profiles.find_one({"user_id": user_id})
    return SellerProfile.from_mongo(doc) if doc else None


async def require_profile(user: User = Depends(seller_only)) -> User:
    if not await get_profile(user.id):
        raise HTTPException(status_code=403, detail="Please complete your shop profile first")
    if user.status == "suspended":
        raise HTTPException(status_code=403, detail="Your account is suspended")
    return user


async def owned_product(product_id: str, user: User) -> Product:
    doc = None
    if ObjectId.is_valid(product_id):
        doc = await db.products.find_one({"_id": ObjectId(product_id), "seller_id": user.id, "is_deleted": False})
    if not doc:
        raise HTTPException(status_code=404, detail="Product not found")
    return Product.from_mongo(doc)


async def ensure_files(ids: list[str], user: User):
    for fid in ids:
        if not ObjectId.is_valid(fid) or not await db.files.find_one({"_id": ObjectId(fid), "owner_id": user.id, "is_deleted": False}):
            raise HTTPException(status_code=400, detail="One of the photos is invalid. Please upload it again")


# ---------- Uploads ----------
@router.post("/uploads")
async def upload_image(file: UploadFile = File(...), user: User = Depends(seller_only)):
    ext = IMAGE_TYPES.get(file.content_type)
    if not ext:
        raise HTTPException(status_code=400, detail="Only JPG, PNG or WEBP images are allowed")
    data = await file.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Image must be smaller than 5 MB")
    path = f"{APP_NAME}/uploads/{user.id}/{uuid.uuid4()}.{ext}"
    try:
        result = await run_in_threadpool(put_object, path, data, file.content_type)
    except Exception:
        raise HTTPException(status_code=502, detail="Could not upload the image. Please try again")
    res = await db.files.insert_one({
        "storage_path": result["path"], "owner_id": user.id, "content_type": file.content_type,
        "original_filename": file.filename, "size": len(data), "is_deleted": False, "created_at": now_iso()})
    return {"id": str(res.inserted_id)}


@router.get("/files/{file_id}")
async def get_file(file_id: str):
    doc = await db.files.find_one({"_id": ObjectId(file_id), "is_deleted": False}) if ObjectId.is_valid(file_id) else None
    if not doc:
        raise HTTPException(status_code=404, detail="File not found")
    data = await run_in_threadpool(get_object, doc["storage_path"])
    return Response(content=data, media_type=doc["content_type"], headers={"Cache-Control": "public, max-age=86400"})


# ---------- Seller profile ----------
@router.get("/seller/categories")
async def categories():
    return SHOP_CATEGORIES


@router.get("/seller/profile")
async def read_profile(user: User = Depends(seller_only)):
    profile = await get_profile(user.id)
    return {"status": user.status, "profile": profile.public() if profile else None}


@router.put("/seller/profile")
async def submit_profile(body: ProfileIn, user: User = Depends(seller_only)):
    if user.status in ("approved", "suspended"):
        raise HTTPException(status_code=400, detail="Your profile can't be edited right now. Please contact support")
    await ensure_serviceable([body.shop_pincode])
    pins = await ensure_serviceable(body.serviceable_pincodes)
    if body.shop_photo:
        await ensure_files([body.shop_photo], user)
    ts = now_iso()
    data = {**body.model_dump(), "serviceable_pincodes": pins, "user_id": user.id,
            "rejection_reason": None, "reviewed_at": None, "submitted_at": ts}
    await db.seller_profiles.update_one({"user_id": user.id}, {"$set": data}, upsert=True)
    await db.users.update_one({"_id": ObjectId(user.id)},
                              {"$set": {"status": "pending_approval", "pincodes": pins, "updated_at": ts}})
    return {"status": "pending_approval", "profile": (await get_profile(user.id)).public()}


# ---------- Products ----------
@router.get("/seller/products")
async def list_products(q: Optional[str] = None, user: User = Depends(require_profile)):
    query = {"seller_id": user.id, "is_deleted": False}
    if q and q.strip():
        query["name"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    docs = await db.products.find(query).sort("created_at", -1).to_list(1000)
    return [Product.from_mongo(d).public() for d in docs]


@router.post("/seller/products")
async def create_product(body: ProductIn, user: User = Depends(require_profile)):
    await ensure_files(body.photos, user)
    ts = now_iso()
    product = Product(seller_id=user.id, created_at=ts, updated_at=ts, **body.model_dump())
    res = await db.products.insert_one(product.to_mongo())
    product.id = str(res.inserted_id)
    return product.public()


@router.get("/seller/products/{product_id}")
async def get_product(product_id: str, user: User = Depends(require_profile)):
    return (await owned_product(product_id, user)).public()


@router.put("/seller/products/{product_id}")
async def update_product(product_id: str, body: ProductIn, user: User = Depends(require_profile)):
    product = await owned_product(product_id, user)
    await ensure_files(body.photos, user)
    update = {**body.model_dump(), "updated_at": now_iso()}
    await db.products.update_one({"_id": ObjectId(product.id)}, {"$set": update})
    return product.model_copy(update=update).public()


@router.patch("/seller/products/{product_id}")
async def patch_product(product_id: str, body: ProductPatch, user: User = Depends(require_profile)):
    product = await owned_product(product_id, user)
    update = {k: v for k, v in body.model_dump().items() if v is not None}
    update["updated_at"] = now_iso()
    await db.products.update_one({"_id": ObjectId(product.id)}, {"$set": update})
    return product.model_copy(update=update).public()


@router.delete("/seller/products/{product_id}")
async def delete_product(product_id: str, user: User = Depends(require_profile)):
    product = await owned_product(product_id, user)
    await db.products.update_one({"_id": ObjectId(product.id)}, {"$set": {"is_deleted": True, "updated_at": now_iso()}})
    return {"ok": True}


# ---------- Buyer visibility ----------
async def visible_sellers(pincode: str) -> list[dict]:
    profiles = await db.seller_profiles.find({"serviceable_pincodes": pincode}).to_list(500)
    ids = [ObjectId(p["user_id"]) for p in profiles]
    approved = {str(u["_id"]) for u in await db.users.find({"_id": {"$in": ids}, "role": "seller", "status": "approved"}, {"_id": 1}).to_list(500)}
    out = []
    for p in profiles:
        if p["user_id"] not in approved:
            continue
        count = await db.products.count_documents({"seller_id": p["user_id"], "is_active": True, "is_deleted": False})
        prof = SellerProfile.from_mongo(p)
        out.append({"seller_id": prof.user_id, "shop_name": prof.shop_name, "category": prof.category,
                    "shop_photo": prof.shop_photo, "opening_time": prof.opening_time,
                    "closing_time": prof.closing_time, "product_count": count})
    return out


@router.get("/buyer/sellers/{seller_id}/products")
async def buyer_seller_products(seller_id: str, user: User = Depends(require_roles("buyer"))):
    if not user.selected_pincode:
        raise HTTPException(status_code=400, detail="Please choose your pincode first")
    if seller_id not in {s["seller_id"] for s in await visible_sellers(user.selected_pincode)}:
        raise HTTPException(status_code=404, detail="Seller not available in your pincode")
    docs = await db.products.find({"seller_id": seller_id, "is_active": True, "is_deleted": False}).sort("name", 1).to_list(1000)
    return [Product.from_mongo(d).public() for d in docs]


# ---------- Admin approvals ----------
admin_only = require_roles("admin")


@router.get("/admin/approvals/sellers")
async def pending_sellers(_: User = Depends(admin_only)):
    users = await db.users.find({"role": "seller", "status": "pending_approval"}).sort("updated_at", 1).to_list(500)
    out = []
    for u in users:
        profile = await get_profile(str(u["_id"]))
        if profile:
            usr = User.from_mongo(u)
            out.append({"user": usr.public(), "profile": profile.public()})
    return out


async def pending_seller(seller_id: str) -> User:
    doc = await db.users.find_one({"_id": ObjectId(seller_id), "role": "seller"}) if ObjectId.is_valid(seller_id) else None
    if not doc:
        raise HTTPException(status_code=404, detail="Seller not found")
    if doc["status"] != "pending_approval" or not await get_profile(seller_id):
        raise HTTPException(status_code=400, detail="This seller is not waiting for review")
    return User.from_mongo(doc)


async def review(seller_id: str, status: str, reason: Optional[str]):
    await pending_seller(seller_id)
    ts = now_iso()
    await db.users.update_one({"_id": ObjectId(seller_id)}, {"$set": {"status": status, "updated_at": ts}})
    await db.seller_profiles.update_one({"user_id": seller_id}, {"$set": {"rejection_reason": reason, "reviewed_at": ts}})
    return {"status": status, "rejection_reason": reason}


@router.post("/admin/sellers/{seller_id}/approve")
async def approve_seller(seller_id: str, _: User = Depends(admin_only)):
    return await review(seller_id, "approved", None)


@router.post("/admin/sellers/{seller_id}/reject")
async def reject_seller(seller_id: str, body: RejectIn, _: User = Depends(admin_only)):
    return await review(seller_id, "rejected", body.reason.strip())
