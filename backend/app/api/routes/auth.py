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
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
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
    name: Optional[str] = None
    current_balance_override: Optional[float] = None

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
    
    if payload.name is not None:
        update_data["name"] = payload.name
        
    # We allow explicit None to clear the override
    if "current_balance_override" in payload.model_fields_set:
        update_data["current_balance_override"] = payload.current_balance_override
        
    if update_data:
        from bson import ObjectId
        await db.users.update_one(
            {"_id": ObjectId(current_user.id)},
            {"$set": update_data}
        )
        
    updated_doc = await db.users.find_one({"_id": ObjectId(current_user.id)})
    return user_doc_to_out(updated_doc)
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
