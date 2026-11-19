"""
Authentication endpoints.

  POST /auth/register  — create a new user account
  POST /auth/login     — obtain an access token
  GET  /auth/me        — return the current user's profile

Registration returns ``UserOut`` only (HTTP 201); the client must call
``/auth/login`` separately to obtain a token.

Login returns a generic "Invalid email or password" on failure — it does
**not** reveal whether the email exists or the password was wrong, to
avoid leaking account existence.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.mongo import get_database
from app.models.user import UserCreate, UserOut, user_doc_to_out, user_doc_to_indb

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Request/response schemas ─────────────────────────────────────────────────


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ── POST /auth/register ──────────────────────────────────────────────────────


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(payload: UserCreate):
    """Create a new user.

    Returns the created user profile (HTTP 201).  A separate login call
    is required to obtain an access token.

    - **409 Conflict** if the email is already registered.
    - **422 Unprocessable Entity** if validation fails (e.g. password
      too short).
    """
    db = get_database()

    # Explicit uniqueness check — also serves as a guard for mock MongoDB
    # drivers (e.g. mongomock) that may not enforce unique indexes.
    existing = await db.users.find_one({"email": payload.email})
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user_doc = {
        "email": payload.email,
        "name": payload.name,
        "hashed_password": hash_password(payload.password),
        "created_at": datetime.now(tz=timezone.utc),
    }

    try:
        result = await db.users.insert_one(user_doc)
    except DuplicateKeyError:
        # Safety net for real MongoDB race conditions (concurrent registrations
        # between the find_one check and the insert_one call).
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user_doc["_id"] = result.inserted_id
    logger.info("Registered new user %s (%s)", result.inserted_id, payload.email)
    return user_doc_to_out(user_doc)


# ── POST /auth/login ─────────────────────────────────────────────────────────


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Log in and obtain an access token",
)
async def login(payload: LoginRequest):
    """Verify credentials and return a JWT access token.

    Returns 401 with a generic message on failure — does **not** reveal
    whether the email exists or the password was wrong.
    """
    db = get_database()
    _credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password.",
    )

    user_doc = await db.users.find_one({"email": payload.email.strip().lower()})
    if user_doc is None:
        raise _credentials_exception

    user_in_db = user_doc_to_indb(user_doc)
    if not verify_password(payload.password, user_in_db.hashed_password):
        raise _credentials_exception

    access_token = create_access_token(user_id=user_in_db.id)

    return LoginResponse(
        access_token=access_token,
        user=user_doc_to_out(user_doc),
    )


# ── GET /auth/me ──────────────────────────────────────────────────────────────


@router.get(
    "/me",
    response_model=UserOut,
    summary="Get the current user's profile",
)
async def me(current_user: UserOut = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return current_user

class UserUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, max_length=254)
    current_password: Optional[str] = None
    current_balance_override: Optional[float] = None

    @field_validator("name", "email", mode="before")
    @classmethod
    def trim_details(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("A valid email address is required.")
        return value.lower()


class AccountRemoval(BaseModel):
    current_password: str


async def _require_password(user_id: str, password: str | None) -> dict:
    doc = await get_database().users.find_one({"_id": ObjectId(user_id)})
    if not doc or not password or not verify_password(password, doc["hashed_password"]):
        raise HTTPException(403, "Enter your correct current password.")
    return doc


@router.patch(
    "/me",
    response_model=UserOut,
    summary="Update the current user's profile",
)
async def update_me(
    payload: UserUpdate,
    current_user: UserOut = Depends(get_current_user)
):
    """Update user profile fields."""
    db = get_database()
    update_data = {}
    selector = {"_id": ObjectId(current_user.id)}
    
    if payload.name is not None:
        update_data["name"] = payload.name
    if payload.email is not None and payload.email != current_user.email:
        doc = await _require_password(current_user.id, payload.current_password)
        selector["hashed_password"] = doc["hashed_password"]
        update_data["email"] = payload.email
        
    # We allow explicit None to clear the override
    if "current_balance_override" in payload.model_fields_set:
        update_data["current_balance_override"] = payload.current_balance_override
        
    try:
        updated_doc = (
            await db.users.find_one_and_update(
                selector, {"$set": update_data}, return_document=ReturnDocument.AFTER
            )
            if update_data else await db.users.find_one(selector)
        )
    except DuplicateKeyError:
        raise HTTPException(409, "An account with this email address already exists.")
    if not updated_doc:
        raise HTTPException(404, "Account not found.")
    return user_doc_to_out(updated_doc)


@router.delete("/me", status_code=204, response_class=Response)
async def delete_me(
    payload: AccountRemoval, current_user: UserOut = Depends(get_current_user)
):
    """Remove the sign-in account and its profile details."""
    doc = await _require_password(current_user.id, payload.current_password)
    result = await get_database().users.delete_one(
        {"_id": doc["_id"], "hashed_password": doc["hashed_password"]}
    )
    if not result.deleted_count:
        raise HTTPException(409, "Account changed. Please try again.")
    return Response(status_code=204)
# ── GET /auth/me/financial-overview ──────────────────────────────────────────


@router.get(
    "/me/financial-overview",
    summary="Get the user's cached monthly summaries and payee profiles",
)
async def financial_overview(current_user: UserOut = Depends(get_current_user)):
    """Return directly from the normalized cache collections."""
    from app.db.monthly_summaries_repository import get_monthly_summaries
    from app.db.payee_profiles_repository import get_payee_profiles

    summaries = await get_monthly_summaries(current_user.id)
    profiles = await get_payee_profiles(current_user.id)
    
    # We must sanitize ObjectIds for JSON serialization
    for s in summaries:
        s.pop("_id", None)
        s["user_id"] = str(s.get("user_id", ""))
        
    for p in profiles:
        p.pop("_id", None)
        p["user_id"] = str(p.get("user_id", ""))
        
    # We want profiles keyed by payee_id
    profiles_dict = {p["payee_id"]: p for p in profiles}

    return {
        "monthly": summaries,
        "transfer_payee_labels": profiles_dict
    }
