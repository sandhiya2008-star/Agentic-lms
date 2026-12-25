from datetime import datetime, timedelta, timezone
from hashlib import sha256
from jose import jwt
from passlib.context import CryptContext
from app.core.config import settings

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def create_access_token(subject: str, role: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "role": role, "exp": expires}, settings.secret_key, algorithm="HS256")


def create_password_reset_token(subject: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=15)
    return jwt.encode({"sub": subject, "purpose": "password-reset", "exp": expires}, settings.secret_key, algorithm="HS256")


def decode_password_reset_token(token: str) -> str:
    from jose import JWTError
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    if payload.get("purpose") != "password-reset":
        raise JWTError("Invalid reset token")
    return str(payload["sub"])


def password_reset_token_hash(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()
