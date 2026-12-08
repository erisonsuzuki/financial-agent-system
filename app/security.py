import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from fastapi import HTTPException, status
import jwt
from jwt import InvalidTokenError
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

pwd_hasher = PasswordHasher()

_jwt_secret = os.getenv("JWT_SECRET_KEY")
if not _jwt_secret or len(_jwt_secret.strip().encode("utf-8")) < 32:
    raise RuntimeError("JWT_SECRET_KEY must be at least 32 bytes")
JWT_SECRET_KEY: str = _jwt_secret
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_PURPOSE = "access"
PASSWORD_SETUP_TOKEN_PURPOSE = "password_setup"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
PENDING_PASSWORD_PREFIX = "__MAGIC_LINK_PENDING__"

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        pwd_hasher.verify(hashed_password, plain_password)
        return True
    except (InvalidHashError, VerificationError):
        return False

def get_password_hash(password: str) -> str:
    return pwd_hasher.hash(password)


def get_pending_password_placeholder() -> str:
    return f"{PENDING_PASSWORD_PREFIX}{secrets.token_urlsafe(24)}"


def has_usable_password(password_hash: str | None) -> bool:
    if not password_hash:
        return False
    return not password_hash.startswith(PENDING_PASSWORD_PREFIX)

def create_access_token(data: Dict[str, Any], expires_delta: timedelta | None = None) -> str:
    to_encode = {"purpose": ACCESS_TOKEN_PURPOSE, **data}
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=JWT_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)

def decode_token(token: str) -> Dict[str, Any]:
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM], options={"require": ["exp", "sub"]})
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        ) from exc
