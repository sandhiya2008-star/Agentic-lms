from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.security import create_access_token
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import (
    Course,
    CourseEnrollment,
    ProgressActivity,
    QuizAttempt,
    QuizQuestion,
    UploadedFile,
    User,
)


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def _user(role: str = "student") -> tuple[int, dict[str, str]]:
    db = SessionLocal()
    max_user_id = db.scalar(select(func.max(User.id))) or 0
    max_activity_owner_id = db.scalar(select(func.max(ProgressActivity.owner_id))) or 0
    user = User(
        id=max(max_user_id, max_activity_owner_id) + 1,
        name=f"Progress test {uuid4().hex[:8]}",
        email=f"{uuid4().hex}@example.com",
        password_hash="unused",
        role=role,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id, {"Authorization": f"Bearer {create_access_token(str(user_id), role)}"}


def test_progress_is_derived_owned_streak_badges_and_report_pdf():
    owner_id, owner_headers = _user()
    other_id, other_headers = _user()
    admin_id, admin_headers = _user("admin")
    db = SessionLocal()
    source = UploadedFile(
        owner_id=owner_id,
        title="Private file",
        original_name="private.txt",
        mime_type="text/plain",
        size_bytes=1,
        storage_path="unused",
        extracted_text="private source",
    )
    db.add(source)
    db.flush()
    today = datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)
    attempts = []
    for index in range(5):
        attempt = QuizAttempt(
            owner_id=owner_id,
            source_file_id=source.id,
            title="Private quiz",
            topic="PrivateOnlyTopic",
            difficulty="easy",
            score=100.0 if index < 4 else 0.0,
            correct_count=1 if index < 4 else 0,
            submitted_at=today,
        )
        attempt.questions = [QuizQuestion(
            prompt="Private prompt",
            options=[{"id": "a", "text": "Private answer"}, {"id": "b", "text": "Other"}],
            correct_option_id="a",
            explanation="Private explanation",
            selected_option_id="a" if index < 4 else "b",
        )]
        attempts.append(attempt)
    pending = QuizAttempt(
        owner_id=owner_id,
        source_file_id=source.id,
        title="Unsubmitted quiz",
        topic="Unsubmitted topic",
        difficulty="easy",
    )
    pending.questions = [QuizQuestion(
        prompt="Not submitted",
        options=[{"id": "a", "text": "A"}, {"id": "b", "text": "B"}],
        correct_option_id="a",
        explanation="Not submitted",
    )]
    db.add_all(attempts + [pending])
    db.flush()
    db.add_all([
        ProgressActivity(owner_id=owner_id, event_type="flashcards_generated", detail="Flashcards generated", created_at=today),
        ProgressActivity(owner_id=owner_id, event_type="quiz_submitted", detail="Quiz submitted", created_at=today),
        ProgressActivity(owner_id=owner_id, event_type="quiz_submitted", detail="Quiz submitted", created_at=today - timedelta(days=1)),
        ProgressActivity(owner_id=owner_id, event_type="chat_response", detail="Study chat response generated", created_at=today - timedelta(days=2)),
    ])
    db.commit()
    attempt_ids = {attempt.id for attempt in attempts}
    db.close()

    progress = client.get("/api/progress", headers=owner_headers)
    assert progress.status_code == 200
    data = progress.json()
    assert data["total_attempts"] == 5
    assert data["overall_accuracy"] == 80.0
    assert data["current_streak"] == 3
    assert {row["attempt_id"] for row in data["quiz_scores"]} == attempt_ids
    assert {row["score"] for row in data["quiz_scores"]} == {0.0, 100.0}
    counts_by_date = {row["date"]: row["count"] for row in data["daily_activity"]}
    assert counts_by_date == {
        today.date().isoformat(): 6,
        (today - timedelta(days=1)).date().isoformat(): 1,
        (today - timedelta(days=2)).date().isoformat(): 1,
    }
    assert {badge["id"] for badge in data["badges"]} == {
        "first-quiz", "five-quizzes", "three-day-streak", "accuracy-80",
    }

    assert client.get("/api/progress", headers=other_headers).json() == {
        "total_attempts": 0,
        "overall_accuracy": None,
        "current_streak": 0,
        "quiz_scores": [],
        "daily_activity": [],
        "badges": [],
    }
    activity = client.get("/api/progress/activity", headers=owner_headers)
    assert activity.status_code == 200
    assert len(activity.json()) == 4
    assert "PrivateOnlyTopic" not in str(activity.json())
    assert client.get("/api/progress/activity", headers=other_headers).json() == []
    assert client.get("/api/progress/activity", headers=admin_headers).status_code == 403
    assert client.get("/api/progress", headers=admin_headers).status_code == 403

    report = client.get("/api/progress/report.pdf", headers=owner_headers)
    assert report.status_code == 200
    assert report.headers["content-type"] == "application/pdf"
    assert report.content.startswith(b"%PDF-")
    with pymupdf.open(stream=report.content, filetype="pdf") as document:
        report_text = "\n".join(page.get_text() for page in document)
    assert "PrivateOnlyTopic" in report_text
    assert "80.00%" in report_text
    other_report = client.get("/api/progress/report.pdf", headers=other_headers)
    assert other_report.content.startswith(b"%PDF-")
    with pymupdf.open(stream=other_report.content, filetype="pdf") as document:
        assert "PrivateOnlyTopic" not in "\n".join(page.get_text() for page in document)
    assert client.get("/api/progress/report.pdf", headers=admin_headers).status_code == 403

    db = SessionLocal()
    db.query(ProgressActivity).filter(ProgressActivity.owner_id == owner_id).delete(synchronize_session=False)
    attempt_ids = [
        row[0] for row in db.query(QuizAttempt.id).filter(QuizAttempt.owner_id == owner_id).all()
    ]
    if attempt_ids:
        db.query(QuizQuestion).filter(QuizQuestion.attempt_id.in_(attempt_ids)).delete(synchronize_session=False)
    db.query(QuizAttempt).filter(QuizAttempt.owner_id == owner_id).delete(synchronize_session=False)
    db.query(UploadedFile).filter(UploadedFile.owner_id == owner_id).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_([owner_id, other_id, admin_id])).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_admin_analytics_is_admin_only_and_aggregate_only():
    student_id, student_headers = _user()
    admin_id, admin_headers = _user("admin")
    db = SessionLocal()
    course = Course(name="Private course name", code=f"P{uuid4().hex[:8]}", description="Private")
    db.add(course)
    db.flush()
    db.add(CourseEnrollment(student_id=student_id, course_id=course.id))
    course_id = course.id
    db.commit()
    response = client.get("/api/admin/analytics", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert set(data) == {
        "total_students", "active_students", "total_courses", "enrollments",
        "total_files", "submitted_quizzes", "average_score",
    }
    assert data["total_students"] >= 1
    assert data["total_courses"] >= 1
    assert data["enrollments"] >= 1
    assert "Private course name" not in response.text
    assert "Private course" not in response.text
    assert client.get("/api/admin/analytics", headers=student_headers).status_code == 403
    db = SessionLocal()
    db.query(CourseEnrollment).filter(CourseEnrollment.student_id == student_id).delete(synchronize_session=False)
    db.query(Course).filter(Course.id == course_id).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_([student_id, admin_id])).delete(synchronize_session=False)
    db.commit()
    db.close()
