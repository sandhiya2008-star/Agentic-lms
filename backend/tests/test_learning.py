from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import FlashcardDeck, ProgressActivity, QuizAttempt, UploadedFile, User
from app.schemas import (
    GeneratedFlashcard,
    GeneratedFlashcardDeck,
    GeneratedQuiz,
    GeneratedQuizOption,
    GeneratedQuizQuestion,
    ExplainMistakeResponse,
)
from app.services import gemini


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def create_user_and_file(role: str = "student") -> tuple[int, int, dict[str, str]]:
    db = SessionLocal()
    user = User(
        name="Learning test",
        email=f"{uuid4().hex}@example.com",
        password_hash="unused",
        role=role,
    )
    db.add(user)
    db.flush()
    source = UploadedFile(
        owner_id=user.id,
        title="Biology notes",
        original_name="biology.txt",
        mime_type="text/plain",
        size_bytes=23,
        storage_path="unused",
        extracted_text="Cells contain a nucleus and DNA.",
    )
    db.add(source)
    db.commit()
    user_id, file_id = user.id, source.id
    db.close()
    token = create_access_token(str(user_id), role)
    return user_id, file_id, {"Authorization": f"Bearer {token}"}


def quiz_data() -> GeneratedQuiz:
    return GeneratedQuiz(
        title="Cell biology",
        questions=[
            GeneratedQuizQuestion(
                prompt="Which structure contains DNA?",
                options=[
                    GeneratedQuizOption(id="a", text="Nucleus"),
                    GeneratedQuizOption(id="b", text="Cell wall"),
                ],
                correct_option_id="a",
                explanation="The source says DNA is in the nucleus.",
            ),
            GeneratedQuizQuestion(
                prompt="What contains a nucleus?",
                options=[
                    GeneratedQuizOption(id="a", text="Cell"),
                    GeneratedQuizOption(id="b", text="Rock"),
                ],
                correct_option_id="a",
                explanation="The source describes cells as containing a nucleus.",
            ),
        ],
    )


def test_quiz_generation_submission_and_private_attempts(monkeypatch):
    owner_id, file_id, owner_headers = create_user_and_file()
    other_id, other_file_id, other_headers = create_user_and_file()

    def generate(prompt, model):
        if model is ExplainMistakeResponse:
            assert "Cells contain a nucleus and DNA." in prompt
            assert "Student's answer: Cell wall" in prompt
            return ExplainMistakeResponse(explanation="DNA is stored in the nucleus.")
        return quiz_data()

    monkeypatch.setattr(gemini, "generate_structured", generate)

    created = client.post(
        "/api/learning/quizzes",
        headers=owner_headers,
        json={"file_id": file_id, "topic": "Cells", "difficulty": "easy", "question_count": 2},
    )
    assert created.status_code == 201
    quiz = created.json()
    assert len(quiz["questions"]) == 2
    assert "correct_option_id" not in str(quiz)
    attempt_id = quiz["id"]
    ids = [str(question["id"]) for question in quiz["questions"]]

    denied = client.post(
        f"/api/learning/quizzes/{attempt_id}/submit",
        headers=other_headers,
        json={"answers": {ids[0]: "a", ids[1]: "a"}},
    )
    assert denied.status_code == 404
    assert client.get("/api/learning/quizzes/attempts", headers=other_headers).json() == []
    assert client.post("/api/learning/quizzes/attempts/999999/questions/999999/explain", headers=other_headers).status_code == 404

    submitted = client.post(
        f"/api/learning/quizzes/{attempt_id}/submit",
        headers=owner_headers,
        json={"answers": {ids[0]: "b", ids[1]: "a"}},
    )
    assert submitted.status_code == 200
    result = submitted.json()
    assert result["correct_count"] == 1
    assert result["total"] == 2
    assert result["score"] == 50
    assert result["results"][0]["correct_answer"] == "Nucleus"
    assert result["results"][0]["is_correct"] is False
    explained = client.post(
        f"/api/learning/quizzes/attempts/{attempt_id}/questions/{ids[0]}/explain",
        headers=owner_headers,
    )
    assert explained.status_code == 200
    assert explained.json()["explanation"] == "DNA is stored in the nucleus."
    events = client.get("/api/progress/activity", headers=owner_headers).json()
    assert {event["event_type"] for event in events} == {
        "quiz_generated", "quiz_submitted", "mistake_explanation",
    }
    assert all("Cell wall" not in event["detail"] for event in events)
    assert client.get("/api/learning/quizzes/attempts", headers=owner_headers).json()[0]["id"] == attempt_id
    assert client.post(
        f"/api/learning/quizzes/{attempt_id}/submit",
        headers=owner_headers,
        json={"answers": {ids[0]: "a", ids[1]: "a"}},
    ).status_code == 409

    assert client.post(
        "/api/learning/quizzes",
        headers=owner_headers,
        json={"file_id": file_id, "topic": "Cells", "difficulty": "impossible", "question_count": 2},
    ).status_code == 422

    db = SessionLocal()
    db.query(ProgressActivity).filter(ProgressActivity.owner_id.in_([owner_id, other_id])).delete(synchronize_session=False)
    attempt = db.get(QuizAttempt, attempt_id)
    if attempt:
        db.delete(attempt)
    db.query(UploadedFile).filter(UploadedFile.id == file_id).delete()
    db.query(UploadedFile).filter(UploadedFile.id == other_file_id).delete()
    db.query(User).filter(User.id.in_([owner_id, other_id])).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_generation_requires_owned_file_and_valid_generated_count(monkeypatch):
    owner_id, file_id, owner_headers = create_user_and_file()
    other_id, other_file_id, other_headers = create_user_and_file()
    calls = []

    def generate(prompt, model):
        calls.append(prompt)
        return GeneratedQuiz(title="One question", questions=quiz_data().questions[:1])

    monkeypatch.setattr(gemini, "generate_structured", generate)
    assert client.post(
        "/api/learning/quizzes",
        headers=owner_headers,
        json={"file_id": other_file_id, "topic": "Cells", "difficulty": "easy", "question_count": 1},
    ).status_code == 404
    assert not calls
    wrong_count = client.post(
        "/api/learning/quizzes",
        headers=owner_headers,
        json={"file_id": file_id, "topic": "Cells", "difficulty": "easy", "question_count": 2},
    )
    assert wrong_count.status_code == 502
    assert "unexpected number" in wrong_count.json()["detail"]

    malformed = quiz_data().questions[0].model_copy(update={"correct_option_id": "missing"})
    monkeypatch.setattr(
        gemini,
        "generate_structured",
        lambda prompt, model: GeneratedQuiz(title="Malformed", questions=[malformed]),
    )
    invalid_answer_key = client.post(
        "/api/learning/quizzes",
        headers=owner_headers,
        json={"file_id": file_id, "topic": "Cells", "difficulty": "easy", "question_count": 1},
    )
    assert invalid_answer_key.status_code == 502
    assert "invalid quiz options" in invalid_answer_key.json()["detail"]
    assert client.get("/api/progress/activity", headers=owner_headers).json() == []

    db = SessionLocal()
    db.query(QuizAttempt).filter(QuizAttempt.owner_id.in_([owner_id, other_id])).delete(synchronize_session=False)
    db.query(UploadedFile).filter(UploadedFile.owner_id == owner_id).delete()
    db.query(UploadedFile).filter(UploadedFile.owner_id == other_id).delete()
    db.query(User).filter(User.id.in_([owner_id, other_id])).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_gemini_not_configured_is_clear_and_student_only(monkeypatch):
    user_id, file_id, headers = create_user_and_file()
    admin_id, admin_file_id, admin_headers = create_user_and_file(role="admin")

    def not_configured(prompt, model):
        raise gemini.GeminiNotConfiguredError(
            "Gemini is not configured. Set GEMINI_API_KEY in the backend environment."
        )

    monkeypatch.setattr(gemini, "generate_structured", not_configured)
    response = client.post(
        "/api/learning/quizzes",
        headers=headers,
        json={"file_id": file_id, "topic": "Cells", "difficulty": "easy", "question_count": 1},
    )
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]
    assert client.get("/api/learning/flashcards", headers=admin_headers).status_code == 403

    db = SessionLocal()
    db.query(UploadedFile).filter(UploadedFile.id.in_([file_id, admin_file_id])).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_([user_id, admin_id])).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_flashcards_are_owned_and_deletable(monkeypatch):
    owner_id, file_id, owner_headers = create_user_and_file()
    other_id, _, other_headers = create_user_and_file()

    cards = GeneratedFlashcardDeck(
        title="Cell cards",
        cards=[GeneratedFlashcard(front="What contains DNA?", back="The nucleus.")],
    )

    monkeypatch.setattr(gemini, "generate_structured", lambda prompt, model: cards)
    created = client.post(
        "/api/learning/flashcards",
        headers=owner_headers,
        json={"file_id": file_id, "topic": "Cells", "card_count": 1},
    )
    assert created.status_code == 201
    deck_id = created.json()["id"]
    events = client.get("/api/progress/activity", headers=owner_headers).json()
    assert [event["event_type"] for event in events] == ["flashcards_generated"]
    assert len(client.get("/api/learning/flashcards", headers=owner_headers).json()) == 1
    assert client.get("/api/learning/flashcards", headers=other_headers).json() == []
    assert client.delete(f"/api/learning/flashcards/{deck_id}", headers=other_headers).status_code == 404
    assert client.delete("/api/learning/flashcards/999999", headers=owner_headers).status_code == 404
    assert client.delete(f"/api/learning/flashcards/{deck_id}", headers=owner_headers).status_code == 200

    db = SessionLocal()
    db.query(ProgressActivity).filter(ProgressActivity.owner_id.in_([owner_id, other_id])).delete(synchronize_session=False)
    db.query(FlashcardDeck).filter(FlashcardDeck.owner_id == owner_id).delete()
    db.query(UploadedFile).filter(UploadedFile.owner_id.in_([owner_id, other_id])).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_([owner_id, other_id])).delete(synchronize_session=False)
    db.commit()
    db.close()
