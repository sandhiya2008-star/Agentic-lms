from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.security import create_password_reset_token, password_reset_token_hash
from app.database import Base, SessionLocal
from app.demo_seed import (
    DEMO_ADMIN_EMAIL,
    DEMO_COURSE_CODE,
    DEMO_FILE_NAME,
    DEMO_GROUP_NAME,
    DEMO_STUDENT_EMAIL,
    seed_demo_data,
)
from app.main import app
from app.models import (
    Course,
    CourseEnrollment,
    LearningGroup,
    PasswordResetToken,
    ProgressActivity,
    QuizAttempt,
    UploadedFile,
    User,
)


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_demo_student_login():
    response = client.post(
        "/api/auth/login",
        json={"email": "student@demo.com", "password": "Student123!"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "student"
    assert response.json()["access_token"]


def test_demo_admin_login_and_list_students():
    login = client.post(
        "/api/auth/login",
        json={"email": "admin@demo.com", "password": "Admin123!"},
    )
    token = login.json()["access_token"]
    response = client.get(
        "/api/admin/students",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_password_reset_flow():
    forgot = client.post("/api/auth/forgot-password", json={"email": "student@demo.com"})
    assert forgot.status_code == 200
    db = SessionLocal()
    user = db.query(User).filter(User.email == "student@demo.com").first()
    db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
    db.commit()
    token = create_password_reset_token(str(user.id))
    db.add(PasswordResetToken(
        user_id=user.id,
        token_hash=password_reset_token_hash(token),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    ))
    db.commit()
    db.close()
    reset = client.post(
        "/api/auth/reset-password",
        json={"token": token, "password": "Student123!"},
    )
    assert reset.status_code == 200
    reused = client.post(
        "/api/auth/reset-password",
        json={"token": token, "password": "Another123!"},
    )
    assert reused.status_code == 400


def test_change_password_requires_current_password():
    login = client.post(
        "/api/auth/login",
        json={"email": "student@demo.com", "password": "Student123!"},
    )
    token = login.json()["access_token"]
    response = client.put(
        "/api/users/me/password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "wrong", "new_password": "NewStudent123!"},
    )
    assert response.status_code == 400


def test_demo_seed_creates_sample_data_once_without_fabricated_results():
    with TemporaryDirectory() as temp_dir:
        engine = create_engine("sqlite://")
        Base.metadata.create_all(bind=engine)
        with Session(engine) as db:
            seed_demo_data(db, Path(temp_dir) / "uploads")
            student = db.scalar(select(User).where(User.email == DEMO_STUDENT_EMAIL))
            admin = db.scalar(select(User).where(User.email == DEMO_ADMIN_EMAIL))
            assert student is not None and student.role == "student"
            assert admin is not None and admin.role == "admin"

            student.name = "Preserve this student name"
            student.profile.course = "Preserve this course"
            db.commit()
            seed_demo_data(db, Path(temp_dir) / "uploads")

            assert student.name == "Preserve this student name"
            assert student.profile.course == "Preserve this course"
            course = db.scalar(select(Course).where(Course.code == DEMO_COURSE_CODE))
            assert course is not None and course.name == "DEMO - Cell Biology"
            assert course.syllabus is not None
            assert Path(course.syllabus.storage_path).is_file()
            assert "DEMO SYLLABUS" in course.syllabus.extracted_text
            assert len(db.scalars(select(CourseEnrollment).where(
                CourseEnrollment.student_id == student.id,
                CourseEnrollment.course_id == course.id,
            )).all()) == 1

            groups = db.scalars(select(LearningGroup).where(
                LearningGroup.owner_id == student.id,
                LearningGroup.name == DEMO_GROUP_NAME,
            )).all()
            files = db.scalars(select(UploadedFile).where(
                UploadedFile.owner_id == student.id,
                UploadedFile.original_name == DEMO_FILE_NAME,
            )).all()
            assert len(groups) == 1
            assert len(files) == 1
            assert files[0].group_id == groups[0].id
            assert Path(files[0].storage_path).is_file()
            assert "DEMO EDUCATIONAL MATERIAL" in files[0].extracted_text
            assert db.scalars(select(QuizAttempt).where(QuizAttempt.owner_id == student.id)).all() == []
            assert db.scalars(select(ProgressActivity).where(ProgressActivity.owner_id == student.id)).all() == []
        engine.dispose()
