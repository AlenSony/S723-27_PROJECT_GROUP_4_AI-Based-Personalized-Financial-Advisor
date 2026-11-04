"""
Pydantic models for user accounts.

Three tiers:
- ``UserCreate``  — inbound registration payload (email, password, name).
- ``UserOut``     — outbound API response (id, email, name, created_at).
                    **Never** includes ``hashed_password``.
- ``UserInDB``    — internal representation that adds ``hashed_password``;
                    used only inside the auth service layer, never returned
                    from any endpoint.

ObjectId handling
-----------------
MongoDB's native ``_id`` is a ``bson.ObjectId``.  ``PyObjectId`` provides a
Pydantic-compatible wrapper that validates incoming strings as valid ObjectIds
and serialises them back to plain ``str`` in JSON responses — no raw ObjectId
objects ever leak into the API.
"""

from datetime import datetime, timezone
from typing import Annotated, Any

from bson import ObjectId
from pydantic import BaseModel, Field, field_validator, GetCoreSchemaHandler
from pydantic_core import core_schema


# ── PyObjectId — Pydantic v2 compatible ObjectId type ─────────────────────────


class PyObjectId(ObjectId):
    """ObjectId subclass that Pydantic v2 can validate and serialise."""

    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source_type: Any, _handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        return core_schema.no_info_plain_validator_function(
            cls.validate,
            serialization=core_schema.to_string_ser_schema(),
        )

    @classmethod
    def validate(cls, v: Any) -> "PyObjectId":
        if isinstance(v, ObjectId):
            return cls(str(v))
        if isinstance(v, str) and ObjectId.is_valid(v):
            return cls(v)
        raise ValueError(f"Invalid ObjectId: {v!r}")


# ── Inbound: registration payload ────────────────────────────────────────────


class UserCreate(BaseModel):
    """Payload accepted by ``POST /auth/register``."""

    email: str
    password: str
    name: str

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        return v

    @field_validator("email")
    @classmethod
    def email_must_be_nonempty(cls, v: str) -> str:
        v = v.strip().lower()
        if not v or "@" not in v:
            raise ValueError("A valid email address is required.")
        return v


# ── Outbound: API response (safe — no password hash) ─────────────────────────


class UserOut(BaseModel):
    """User data returned by API endpoints.  **Never** contains the password hash."""

    id: str
    email: str
    name: str
    created_at: datetime
    current_balance_override: float | None = None

    model_config = {"from_attributes": True}


# ── Internal: includes password hash (never returned to clients) ──────────────


class UserInDB(BaseModel):
    """Full user record including the hashed password.

    Used only internally by the auth service layer to verify login
    credentials.  **Never** returned from any API endpoint.
    """

    id: str
    email: str
    name: str
    hashed_password: str
    created_at: datetime
    current_balance_override: float | None = None

    model_config = {"from_attributes": True}


# ── Helpers — convert a raw MongoDB document to Pydantic model ────────────────


def user_doc_to_out(doc: dict) -> UserOut:
    """Convert a raw MongoDB user document to a ``UserOut`` response model."""
    return UserOut(
        id=str(doc["_id"]),
        email=doc["email"],
        name=doc["name"],
        created_at=doc["created_at"],
        current_balance_override=doc.get("current_balance_override"),
    )


def user_doc_to_indb(doc: dict) -> UserInDB:
    """Convert a raw MongoDB user document to a ``UserInDB`` model."""
    return UserInDB(
        id=str(doc["_id"]),
        email=doc["email"],
        name=doc["name"],
        hashed_password=doc["hashed_password"],
        created_at=doc["created_at"],
        current_balance_override=doc.get("current_balance_override"),
    )
