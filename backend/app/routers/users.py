from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.core.dependencies import get_current_user
from app.core.security import hash_password, verify_password
from app.database import get_db
from app.models import StudentProfile, User
from app.routers.auth import to_user_response
from app.schemas import ChangePasswordRequest, ProfileUpdateRequest, UserResponse

router = APIRouter(prefix="/api/users", tags=["users"])


@router.put("/me", response_model=UserResponse)
def update_profile(payload: ProfileUpdateRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.name = payload.name.strip()
    if user.profile is None:
        user.profile = StudentProfile(user_id=user.id)
    user.profile.course = payload.course
    user.profile.year_level = payload.year_level
    db.commit()
    db.refresh(user)
    return to_user_response(user)


@router.put("/me/password")
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password changed successfully"}
