import re
from datetime import datetime, timedelta, timezone
from uuid import UUID

import bcrypt
import jwt
from fastapi import HTTPException
from sqlalchemy import select

from app.models.model import User
from core.config import settings
from database import SessionLocal

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_email(email: str) -> str:
    normalized = normalize_email(email)
    if not _EMAIL_PATTERN.match(normalized):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    return normalized


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> UUID:
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials.")

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(status_code=401, detail="Could not validate credentials.")

    try:
        return UUID(subject)
    except ValueError:
        raise HTTPException(status_code=401, detail="Could not validate credentials.")


def get_user_by_id(user_id: UUID) -> User | None:
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if user is not None:
            db.expunge(user)
        return user


def get_user_by_email(email: str) -> User | None:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            db.expunge(user)
        return user


def register_user(email: str, password: str, display_name: str | None) -> User:
    normalized_email = validate_email(email)
    name = display_name.strip() if display_name else None
    if name == "":
        name = None

    if get_user_by_email(normalized_email) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    with SessionLocal.begin() as db:
        user = User(
            email=normalized_email,
            password_hash=hash_password(password),
            display_name=name,
        )
        db.add(user)
        db.flush()
        db.refresh(user)
        db.expunge(user)
        return user


def authenticate_user(email: str, password: str) -> User:
    normalized_email = validate_email(email)
    user = get_user_by_email(normalized_email)
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return user
