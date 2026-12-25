from datetime import timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import PersonalExam, ProgressActivity, QuizAttempt, QuizQuestion, RevisionReminder, TimetableEntry, UploadedFile, User
from app.schemas import GeneratedQuiz, GeneratedQuizOption, GeneratedQuizQuestion
from app.services import gemini


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def create_personal_user(role: str = "student") -> tuple[int, int | None, dict[str, str]]:
    db = SessionLocal()
    user = User(
        name="Personal test",
        email=f"{uuid4().hex}@example.com",
        password_hash="unused",
        role=role,
    )
    db.add(user)
    db.flush()
    file_id = None
    if role == "student":
        source = UploadedFile(
            owner_id=user.id,
            title="Python notes",
            original_name="python.txt",
            mime_type="text/plain",
            size_bytes=12,
            storage_path="unused",
            extracted_text="Python functions and loops.",
        )
        db.add(source)
        db.flush()
        file_id = source.id
    user_id = user.id
    db.commit()
    db.close()
    return user_id, file_id, {"Authorization": f"Bearer {create_access_token(str(user_id), role)}"}


def generated_quiz() -> GeneratedQuiz:
    return GeneratedQuiz(
        title="Python fundamentals",
        questions=[
            GeneratedQuizQuestion(
                prompt="Which is a Python construct?",
                options=[GeneratedQuizOption(id="a", text="Loop"), GeneratedQuizOption(id="b", text="Unknown")],
                correct_option_id="a",
                explanation="Loops are a Python construct.",
            ),
            GeneratedQuizQuestion(
                prompt="Which is another Python construct?",
                options=[GeneratedQuizOption(id="a", text="Function"), GeneratedQuizOption(id="b", text="Unknown")],
                correct_option_id="a",
                explanation="Functions are a Python construct.",
            ),
        ],
    )


def create_quiz(headers: dict[str, str], file_id: int) -> dict:
    response = client.post(
        "/api/learning/quizzes",
        headers=headers,
        json={"file_id": file_id, "topic": "Python", "difficulty": "easy", "question_count": 2},
    )
    assert response.status_code == 201
    return response.json()


def test_personal_analysis_recommendations_roadmap_and_revision_reminders(monkeypatch):
    owner_id, file_id, owner_headers = create_personal_user()
    other_id, other_file_id, other_headers = create_personal_user()
    admin_id, _, admin_headers = create_personal_user(role="admin")
    monkeypatch.setattr(gemini, "generate_structured", lambda prompt, model: generated_quiz())

    empty = client.get("/api/personal/analysis", headers=other_headers)
    assert empty.status_code == 200
    assert empty.json() == {"total_attempts": 0, "overall_accuracy": None, "topics": []}
    assert client.get("/api/personal/recommendations", headers=other_headers).json() == []
    assert client.get("/api/personal/roadmap", headers=other_headers).json() == []

    submitted_attempt_ids = []
    for answers in (("b", "a"), ("b", "b")):
        quiz = create_quiz(owner_headers, file_id)
        question_ids = [str(question["id"]) for question in quiz["questions"]]
        submitted_attempt_ids.append(quiz["id"])
        submitted = client.post(
            f"/api/learning/quizzes/{quiz['id']}/submit",
            headers=owner_headers,
            json={"answers": dict(zip(question_ids, answers))},
        )
        assert submitted.status_code == 200
    pending_quiz = create_quiz(owner_headers, file_id)

    analysis = client.get("/api/personal/analysis", headers=owner_headers)
    assert analysis.status_code == 200
    assert analysis.json() == {
        "total_attempts": 2,
        "overall_accuracy": 25.0,
        "topics": [{
            "topic": "Python",
            "attempts": 2,
            "question_count": 4,
            "correct_count": 1,
            "accuracy": 25.0,
            "classification": "weak",
        }],
    }
    recommendations = client.get("/api/personal/recommendations", headers=owner_headers)
    assert recommendations.status_code == 200
    assert recommendations.json() == [{
        "topic": "Python",
        "title": "Python Tutorial",
        "url": "https://docs.python.org/3/tutorial/",
        "provider": "Python Documentation",
    }]
    roadmap = client.get("/api/personal/roadmap", headers=owner_headers)
    assert roadmap.status_code == 200
    assert roadmap.json() == [{
        "id": "topic-python",
        "topic": "Python",
        "priority": "medium",
        "accuracy": 25.0,
        "suggestion": "Review missed questions on Python, then retake a quiz.",
        "source_attempt_ids": submitted_attempt_ids,
    }]
    assert client.get("/api/personal/analysis", headers=other_headers).json() == {
        "total_attempts": 0,
        "overall_accuracy": None,
        "topics": [],
    }
    assert client.get("/api/personal/recommendations", headers=other_headers).json() == []
    assert client.get("/api/personal/roadmap", headers=other_headers).json() == []

    reminders = client.get("/api/personal/reminders", headers=owner_headers)
    assert reminders.status_code == 200
    assert isinstance(reminders.json(), list)
    assert len(reminders.json()) == 6
    assert {item["interval_days"] for item in reminders.json()} == {1, 3, 7}
    db = SessionLocal()
    db.query(ProgressActivity).filter(ProgressActivity.owner_id.in_([owner_id, other_id])).delete(synchronize_session=False)
    attempts = {attempt.id: attempt for attempt in db.query(QuizAttempt).filter(
        QuizAttempt.id.in_(submitted_attempt_ids)
    )}
    rows = db.query(RevisionReminder).filter(RevisionReminder.owner_id == owner_id).all()
    assert len(rows) == 6
    for reminder in rows:
        submitted_at = attempts[reminder.attempt_id].submitted_at
        if submitted_at.tzinfo is None:
            submitted_at = submitted_at.replace(tzinfo=timezone.utc)
        due_at = reminder.due_at
        if due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=timezone.utc)
        assert due_at == submitted_at + timedelta(days=reminder.interval_days)
    reminder_id = next(item["id"] for item in reminders.json() if item["attempt_id"] == submitted_attempt_ids[0])
    db.close()

    assert client.get("/api/personal/reminders", headers=other_headers).json() == []
    assert client.post(f"/api/personal/reminders/{reminder_id}/complete", headers=other_headers).status_code == 404
    completed = client.post(f"/api/personal/reminders/{reminder_id}/complete", headers=owner_headers)
    assert completed.status_code == 200
    assert completed.json()["completed_at"] is not None
    assert completed.json()["is_due"] is False
    assert client.post(f"/api/personal/reminders/{reminder_id}/complete", headers=admin_headers).status_code == 403
    assert client.get("/api/personal/analysis", headers=admin_headers).status_code == 403
    assert client.get("/api/personal/recommendations", headers=admin_headers).status_code == 403
    assert client.get("/api/personal/roadmap", headers=admin_headers).status_code == 403

    db = SessionLocal()
    db.query(RevisionReminder).filter(RevisionReminder.owner_id == owner_id).delete()
    db.query(QuizQuestion).filter(QuizQuestion.attempt_id.in_(submitted_attempt_ids + [pending_quiz["id"]])).delete(synchronize_session=False)
    db.query(QuizAttempt).filter(QuizAttempt.id == pending_quiz["id"]).delete()
    db.query(QuizAttempt).filter(QuizAttempt.id.in_(submitted_attempt_ids)).delete(synchronize_session=False)
    db.query(UploadedFile).filter(UploadedFile.id.in_([file_id, other_file_id])).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_([owner_id, other_id, admin_id])).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_personal_timetable_exam_crud_and_owner_isolation():
    owner_id, file_id, owner_headers = create_personal_user()
    other_id, other_file_id, other_headers = create_personal_user()
    admin_id, _, admin_headers = create_personal_user(role="admin")

    assert client.get("/api/personal/timetable", headers=owner_headers).json() == []
    created_entry = client.post(
        "/api/personal/timetable",
        headers=owner_headers,
        json={"day_of_week": 2, "start_time": "09:30", "duration_minutes": 45, "topic": " Algebra "},
    )
    assert created_entry.status_code == 201
    entry = created_entry.json()
    assert entry == {
        "id": entry["id"],
        "day_of_week": 2,
        "start_time": "09:30",
        "duration_minutes": 45,
        "topic": "Algebra",
    }
    assert client.get("/api/personal/timetable", headers=owner_headers).json() == [entry]
    assert client.get("/api/personal/timetable", headers=other_headers).json() == []
    assert client.patch(
        f"/api/personal/timetable/{entry['id']}",
        headers=other_headers,
        json={"day_of_week": 3, "start_time": "11:15", "duration_minutes": 60, "topic": "Calculus"},
    ).status_code == 404
    updated = client.patch(
        f"/api/personal/timetable/{entry['id']}",
        headers=owner_headers,
        json={"day_of_week": 3, "start_time": "11:15", "duration_minutes": 60, "topic": "Calculus"},
    )
    assert updated.status_code == 200
    assert updated.json() == {
        "id": entry["id"],
        "day_of_week": 3,
        "start_time": "11:15",
        "duration_minutes": 60,
        "topic": "Calculus",
    }
    assert client.post(
        "/api/personal/timetable",
        headers=owner_headers,
        json={"day_of_week": 7, "start_time": "25:00", "duration_minutes": 10, "topic": ""},
    ).status_code == 422
    assert client.delete(f"/api/personal/timetable/{entry['id']}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/personal/timetable/{entry['id']}", headers=owner_headers).status_code == 200

    assert client.get("/api/personal/exams", headers=owner_headers).json() == []
    created_exam = client.post(
        "/api/personal/exams",
        headers=owner_headers,
        json={"title": "Final exam", "exam_date": "2027-06-15"},
    )
    assert created_exam.status_code == 201
    exam = created_exam.json()
    assert exam == {"id": exam["id"], "title": "Final exam", "exam_date": "2027-06-15"}
    assert client.get("/api/personal/exams", headers=owner_headers).json() == [exam]
    assert client.get("/api/personal/exams", headers=other_headers).json() == []
    assert client.delete(f"/api/personal/exams/{exam['id']}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/personal/exams/{exam['id']}", headers=owner_headers).status_code == 200

    for path in ("/api/personal/timetable", "/api/personal/exams", "/api/personal/reminders"):
        assert client.get(path, headers=admin_headers).status_code == 403

    db = SessionLocal()
    db.query(TimetableEntry).filter(TimetableEntry.owner_id == owner_id).delete()
    db.query(PersonalExam).filter(PersonalExam.owner_id == owner_id).delete()
    db.query(UploadedFile).filter(UploadedFile.id.in_([file_id, other_file_id])).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_([owner_id, other_id, admin_id])).delete(synchronize_session=False)
    db.commit()
    db.close()
