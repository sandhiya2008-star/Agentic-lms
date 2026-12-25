from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models import LearningGroup, UploadedFile, User
from app.schemas import LearningGroupResponse, LearningGroupWriteRequest, MessageResponse

router = APIRouter(prefix="/api/groups", tags=["learning groups"])


def require_student(user: User) -> None:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")


@router.get("/", response_model=list[LearningGroupResponse])
def list_groups(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    return db.scalars(
        select(LearningGroup).where(LearningGroup.owner_id == user.id).order_by(LearningGroup.name)
    ).all()


@router.post("/", response_model=LearningGroupResponse, status_code=201)
def create_group(
    payload: LearningGroupWriteRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    group = LearningGroup(owner_id=user.id, name=payload.name.strip())
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


@router.patch("/{group_id}", response_model=LearningGroupResponse)
def rename_group(
    group_id: int,
    payload: LearningGroupWriteRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    group = db.scalar(select(LearningGroup).where(
        LearningGroup.id == group_id,
        LearningGroup.owner_id == user.id,
    ))
    if not group:
        raise HTTPException(status_code=404, detail="Learning group not found")
    group.name = payload.name.strip()
    db.commit()
    db.refresh(group)
    return group


@router.delete("/{group_id}", response_model=MessageResponse)
def delete_group(
    group_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    group = db.scalar(select(LearningGroup).where(
        LearningGroup.id == group_id,
        LearningGroup.owner_id == user.id,
    ))
    if not group:
        raise HTTPException(status_code=404, detail="Learning group not found")
    db.execute(update(UploadedFile).where(UploadedFile.group_id == group.id).values(group_id=None))
    db.delete(group)
    db.commit()
    return {"message": "Group deleted; its files are now ungrouped"}
