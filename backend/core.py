import os
import re
from datetime import datetime, timezone, timedelta
from typing import Annotated, Any, Optional

import bcrypt
import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException, Request
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]

JWT_ALGORITHM = "HS256"
TOKEN_DAYS = 7
MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
PINCODE_RE = re.compile(r"^\d{6}$")

ROLES = ("buyer", "seller", "delivery_partner", "admin")
SIGNUP_ROLES = ("buyer", "seller", "delivery_partner")
APPROVAL_ROLES = ("seller", "delivery_partner")
APPROVAL_STATUSES = ("pending_approval", "approved", "rejected", "suspended")
BUYER_STATUSES = ("active", "suspended")

PyObjectId = Annotated[str, BeforeValidator(lambda v: str(v) if isinstance(v, ObjectId) else v)]


class BaseDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")
    id: Optional[PyObjectId] = Field(default=None, alias="_id")

    @classmethod
    def from_mongo(cls, doc: dict):
        return cls.model_validate(doc)

    def to_mongo(self) -> dict:
        data = self.model_dump(exclude={"id"})
        if self.id:
            data["_id"] = ObjectId(self.id)
        return data


class User(BaseDocument):
    name: str
    mobile: str
    email: Optional[str] = None
    password_hash: str
    role: str
    status: str
    pincodes: list[str] = []
    selected_pincode: Optional[str] = None
    status_reason: Optional[str] = None
    status_before_suspend: Optional[str] = None
    created_at: str
    updated_at: str

    def public(self) -> dict:
        return self.model_dump(exclude={"password_hash"})


class Pincode(BaseDocument):
    pincode: str
    area_name: str
    city: str
    state: str
    is_active: bool = True

    def public(self) -> dict:
        return self.model_dump(exclude={"id"})


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_mobile(v: str) -> str:
    v = (v or "").strip().replace(" ", "")
    if v.startswith("+91"):
        v = v[3:]
    if not MOBILE_RE.match(v):
        raise ValueError("Mobile number must be a valid 10-digit Indian number starting with 6, 7, 8 or 9")
    return v


def validate_pincode_format(v: str) -> str:
    v = (v or "").strip()
    if not PINCODE_RE.match(v):
        raise ValueError(f"Pincode '{v}' must be exactly 6 digits")
    return v


async def ensure_serviceable(pincodes: list[str]) -> list[str]:
    clean = []
    for p in pincodes:
        try:
            p = validate_pincode_format(p)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        if not await db.pincodes.find_one({"pincode": p, "is_active": True}):
            raise HTTPException(status_code=400, detail=f"Pincode {p} is not serviceable yet")
        if p not in clean:
            clean.append(p)
    return clean


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_token(user_id: str, role: str) -> str:
    payload = {"sub": user_id, "role": role, "type": "access",
               "exp": datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)}
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALGORITHM)


async def get_current_user(request: Request) -> User:
    token = request.cookies.get("access_token")
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        token = auth[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Please log in to continue")
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid session, please log in again")
    if payload.get("type") != "access" or not ObjectId.is_valid(payload.get("sub", "")):
        raise HTTPException(status_code=401, detail="Invalid session, please log in again")
    doc = await db.users.find_one({"_id": ObjectId(payload["sub"])})
    if not doc:
        raise HTTPException(status_code=401, detail="User not found")
    return User.from_mongo(doc)


def require_roles(*roles: str):
    async def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to access this resource")
        return user
    return checker


def clean_validation_errors(errors: list[Any]) -> str:
    msgs = []
    for e in errors:
        msg = str(e.get("msg", "Invalid input")).removeprefix("Value error, ")
        loc = e.get("loc", [])
        if e.get("type") == "missing" and loc:
            msg = f"{loc[-1]} is required"
        msgs.append(msg)
    return "; ".join(msgs)


async def log_decision(subject: dict, decision: str, reason: Optional[str], admin: "User"):
    await db.approval_decisions.insert_one({
        "subject_id": str(subject["_id"]), "subject_name": subject.get("name"), "subject_role": subject.get("role"),
        "decision": decision, "reason": reason, "admin_id": admin.id, "admin_name": admin.name, "at": now_iso()})
