from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.dependencies import require_admin
from app.database import get_db
from app.models import (
    Course, CourseEnrollment, ProgressActivity, QuizAttempt, UploadedFile, User, utcnow,
)
from app.routers.auth import to_user_response
from app.schemas import AdminAnalyticsResponse, MessageResponse, UserResponse

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/students", response_model=list[UserResponse])
def list_students(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    users = db.scalars(select(User).where(User.role == "student").order_by(User.created_at.desc())).all()
    return [to_user_response(user) for user in users]


@router.patch("/students/{student_id}/status", response_model=UserResponse)
def set_student_status(
    student_id: int,
    active: bool,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    student = db.get(User, student_id)
    if not student or student.role != "student":
        raise HTTPException(status_code=404, detail="Student not found")
    student.is_active = active
    db.commit()
    db.refresh(student)
    return to_user_response(student)


@router.get("/analytics", response_model=AdminAnalyticsResponse)
def get_analytics(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    since = utcnow() - timedelta(days=30)
    active_students = db.scalar(
        select(func.count(func.distinct(ProgressActivity.owner_id)))
        .join(User, User.id == ProgressActivity.owner_id)
        .where(User.role == "student", User.is_active.is_(True), ProgressActivity.created_at >= since)
    ) or 0
    average_score = db.scalar(
        select(func.avg(QuizAttempt.score))
        .where(QuizAttempt.submitted_at.is_not(None))
    )
    return {
        "total_students": db.scalar(select(func.count(User.id)).where(User.role == "student")) or 0,
        "active_students": active_students,
        "total_courses": db.scalar(select(func.count(Course.id))) or 0,
        "enrollments": db.scalar(select(func.count(CourseEnrollment.id))) or 0,
        "total_files": db.scalar(select(func.count(UploadedFile.id))) or 0,
        "submitted_quizzes": db.scalar(
            select(func.count(QuizAttempt.id)).where(QuizAttempt.submitted_at.is_not(None))
        ) or 0,
        "average_score": round(float(average_score), 2) if average_score is not None else None,
    }
