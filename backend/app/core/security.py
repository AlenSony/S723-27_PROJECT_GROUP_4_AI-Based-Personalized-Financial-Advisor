"""
Security utilities: password hashing, JWT creation/verification, and the
``get_current_user`` FastAPI dependency.

Password hashing
    passlib with the bcrypt scheme — plaintext passwords are **never**
    stored or logged.

JWT tokens
    HS256 via ``python-jose``.  ``JWT_SECRET`` is read from the
    environment and must be set to a strong random value in production
    (e.g. ``openssl rand -hex 32``).

Dependency
    ``get_current_user`` decodes the Bearer token, loads the user from
    MongoDB, and raises ``HTTPException(401)`` with a specific message
    for each failure mode (missing token, expired, invalid signature,
    deleted user).

Future extension
    Refresh tokens are not implemented in this pass.  The current design
    uses access-token-only auth with a configurable expiry
    (``ACCESS_TOKEN_EXPIRE_MINUTES``, default 60).  Adding refresh tokens
    would involve a second ``/auth/refresh`` endpoint and a stored token
    family; this is deferred to a follow-up iteration.
"""

import os
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import ExpiredSignatureError, JWTError, jwt
from passlib.context import CryptContext

from app.core.exceptions import InvalidTokenError, TokenExpiredError
from app.db.mongo import get_database
from app.models.user import UserOut, user_doc_to_out

load_dotenv()

# ── Password hashing ─────────────────────────────────────────────────────────

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Return the bcrypt hash of *password*."""
    return _pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return ``True`` if *plain_password* matches *hashed_password*."""
    return _pwd_context.verify(plain_password, hashed_password)


# ── JWT helpers ───────────────────────────────────────────────────────────────

_ALGORITHM = "HS256"


def _get_secret() -> str:
    secret = os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY")
    environment = os.getenv("APP_ENV", "development").strip().lower()
    if secret:
        if environment in {"production", "prod"} and len(secret) < 32:
            raise RuntimeError("JWT_SECRET must contain at least 32 characters in production.")
        return secret
    if environment in {"production", "prod"}:
        raise RuntimeError("JWT_SECRET must be set in production (generate with: openssl rand -hex 32).")
    return "local-development-only-change-before-deployment-1234567890"


def _get_expire_minutes() -> int:
    return int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))


def create_access_token(
    user_id: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT containing ``sub=user_id`` and an ``exp`` claim."""
    expire = datetime.now(tz=timezone.utc) + (
        expires_delta if expires_delta is not None else timedelta(minutes=_get_expire_minutes())
    )
    payload = {"sub": user_id, "exp": expire}
    return jwt.encode(payload, _get_secret(), algorithm=_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT.

    Returns the payload dict on success.

    Raises
    ------
    TokenExpiredError
        If the token's ``exp`` claim is in the past.
    InvalidTokenError
        If the signature is invalid or the token is malformed.
    """
    try:
        payload = jwt.decode(token, _get_secret(), algorithms=[_ALGORITHM])
        return payload
    except ExpiredSignatureError as exc:
        raise TokenExpiredError("Access token has expired.") from exc
    except JWTError as exc:
        raise InvalidTokenError(f"Invalid token: {exc}") from exc


# ── FastAPI dependency ────────────────────────────────────────────────────────

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
) -> UserOut:
    """Decode the Bearer token, load the user from MongoDB, return ``UserOut``.

    Raises 401 with an appropriate message for each failure mode.
    """
    # 1. Decode token
    try:
        payload = decode_access_token(token)
    except TokenExpiredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 2. Extract user_id from the "sub" claim
    user_id: str | None = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Load user from MongoDB
    db = get_database()
    try:
        user_doc = await db.users.find_one({"_id": ObjectId(user_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user_doc is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found. The account may have been deleted.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user_doc_to_out(user_doc)
