from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.dependencies import get_current_user
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    decode_password_reset_token,
    hash_password,
    verify_password,
    password_reset_token_hash,
)
from app.database import get_db
from app.models import PasswordResetToken, StudentProfile, User
from app.schemas import (
    LoginRequest,
    PasswordResetRequest,
    RegisterRequest,
    ResetRequest,
    TokenResponse,
    UserResponse,
)
from jose import JWTError

router = APIRouter(prefix="/api/auth", tags=["authentication"])


def to_user_response(user: User) -> UserResponse:
    profile = user.profile
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        course=profile.course if profile else None,
        year_level=profile.year_level if profile else None,
        is_active=user.is_active,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.flush()
    user.profile = StudentProfile(course=payload.course, year_level=payload.year_level)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(str(user.id), user.role), user=to_user_response(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is inactive")
    return TokenResponse(access_token=create_access_token(str(user.id), user.role), user=to_user_response(user))


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return to_user_response(user)


@router.post("/forgot-password")
def forgot_password(payload: ResetRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user:
        token = create_password_reset_token(str(user.id))
        from datetime import datetime, timedelta, timezone
        db.add(PasswordResetToken(
            user_id=user.id,
            token_hash=password_reset_token_hash(token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        ))
        db.commit()
        reset_link = f"http://localhost:5173/reset-password?token={token}"
        print(f"[PASSWORD RESET] {reset_link}")
    return {"message": "If the account exists, reset instructions have been sent"}


@router.post("/reset-password")
def reset_password(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    try:
        user_id = int(decode_password_reset_token(payload.token))
    except (JWTError, KeyError, ValueError, TypeError):
        raise HTTPException(status_code=400, detail="The reset link is invalid or has expired")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="The account is unavailable")
    token_hash = password_reset_token_hash(payload.token)
    reset_record = db.scalar(select(PasswordResetToken).where(
        PasswordResetToken.token_hash == token_hash,
        PasswordResetToken.user_id == user.id,
    ))
    if not reset_record:
        raise HTTPException(status_code=400, detail="The reset link is invalid")
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    if reset_record.used_at is not None:
        raise HTTPException(status_code=400, detail="The reset link has already been used")
    expires_at = reset_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=400, detail="The reset link has expired")
    user.password_hash = hash_password(payload.password)
    reset_record.used_at = now
    db.commit()
    return {"message": "Password updated successfully"}
