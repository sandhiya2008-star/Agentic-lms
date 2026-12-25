from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models import Flashcard, FlashcardDeck, ProgressActivity, QuizAttempt, QuizQuestion, RevisionReminder, UploadedFile, User
from app.schemas import (
    ExplainMistakeResponse,
    FlashcardCreateRequest,
    FlashcardDeckResponse,
    GeneratedFlashcardDeck,
    GeneratedQuiz,
    QuizAttemptSummary,
    QuizCreateRequest,
    QuizQuestionResponse,
    QuizResponse,
    QuizSubmitRequest,
    QuizSubmitResponse,
)
from app.services import gemini

router = APIRouter(prefix="/api/learning", tags=["student learning"])
MAX_SOURCE_CHARS = 12_000


def require_student(user: User) -> None:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")


def owned_file(db: Session, file_id: int, user: User) -> UploadedFile:
    source = db.scalar(select(UploadedFile).where(
        UploadedFile.id == file_id,
        UploadedFile.owner_id == user.id,
    ))
    if source is None:
        raise HTTPException(status_code=404, detail="File not found")
    if not source.extracted_text.strip():
        raise HTTPException(status_code=400, detail="The file has no readable source text")
    return source


def generate(prompt: str, model: type):
    try:
        return gemini.generate_structured(prompt, model)
    except gemini.GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except gemini.GeminiResponseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def source_context(source: UploadedFile) -> str:
    return source.extracted_text[:MAX_SOURCE_CHARS]


def quiz_response(attempt: QuizAttempt) -> dict:
    return {
        "id": attempt.id,
        "title": attempt.title,
        "topic": attempt.topic,
        "difficulty": attempt.difficulty,
        "questions": [
            {
                "id": question.id,
                "prompt": question.prompt,
                "options": question.options,
            }
            for question in attempt.questions
        ],
    }


@router.post("/quizzes", response_model=QuizResponse, status_code=201)
def create_quiz(
    payload: QuizCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    topic = payload.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic must not be blank")
    source = owned_file(db, payload.file_id, user)
    generated = generate(
        "Create a multiple-choice quiz based only on the source text below. "
        f"Topic: {topic}. Difficulty: {payload.difficulty}. "
        f"Return exactly {payload.question_count} distinct questions. Each question must have "
        "2-6 distinct option IDs, one correct_option_id that matches an option ID, and an explanation. "
        "Do not include information unsupported by the source.\n\n"
        f"Source text (possibly truncated):\n{source_context(source)}",
        GeneratedQuiz,
    )
    if len(generated.questions) != payload.question_count:
        raise HTTPException(status_code=502, detail="Gemini returned an unexpected number of quiz questions")
    if not generated.title.strip():
        raise HTTPException(status_code=502, detail="Gemini returned an empty quiz title")
    for question in generated.questions:
        option_ids = [option.id for option in question.options]
        if (
            not question.prompt.strip()
            or not question.explanation.strip()
            or any(not option_id.strip() for option_id in option_ids)
            or any(not option.text.strip() for option in question.options)
            or len(set(option_ids)) != len(option_ids)
            or question.correct_option_id not in option_ids
        ):
            raise HTTPException(status_code=502, detail="Gemini returned invalid quiz options or answer key")

    attempt = QuizAttempt(
        owner_id=user.id,
        source_file_id=source.id,
        title=generated.title.strip(),
        topic=topic,
        difficulty=payload.difficulty,
    )
    attempt.questions = [
        QuizQuestion(
            prompt=question.prompt.strip(),
            options=[option.model_dump() for option in question.options],
            correct_option_id=question.correct_option_id,
            explanation=question.explanation.strip(),
        )
        for question in generated.questions
    ]
    db.add(attempt)
    db.add(ProgressActivity(owner_id=user.id, event_type="quiz_generated", detail="Quiz generated"))
    db.commit()
    db.refresh(attempt)
    return quiz_response(attempt)


@router.post("/quizzes/{attempt_id}/submit", response_model=QuizSubmitResponse)
def submit_quiz(
    attempt_id: int,
    payload: QuizSubmitRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    attempt = db.scalar(
        select(QuizAttempt)
        .where(QuizAttempt.id == attempt_id, QuizAttempt.owner_id == user.id)
        .options(selectinload(QuizAttempt.questions))
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Quiz attempt not found")
    if attempt.submitted_at is not None:
        raise HTTPException(status_code=409, detail="Quiz attempt has already been submitted")
    question_by_id = {str(question.id): question for question in attempt.questions}
    if set(payload.answers) != set(question_by_id):
        raise HTTPException(status_code=422, detail="Submit exactly one answer for each quiz question")
    for question_id, option_id in payload.answers.items():
        if option_id not in {option["id"] for option in question_by_id[question_id].options}:
            raise HTTPException(status_code=422, detail="Answer contains an invalid option")

    correct_count = 0
    results = []
    for question in attempt.questions:
        selected_id = payload.answers[str(question.id)]
        is_correct = selected_id == question.correct_option_id
        correct_count += int(is_correct)
        correct_answer = next(
            option["text"] for option in question.options if option["id"] == question.correct_option_id
        )
        question.selected_option_id = selected_id
        results.append({
            "question_id": question.id,
            "prompt": question.prompt,
            "selected_option_id": selected_id,
            "correct_option_id": question.correct_option_id,
            "correct_answer": correct_answer,
            "explanation": question.explanation,
            "is_correct": is_correct,
        })
    total = len(attempt.questions)
    score = round(correct_count * 100 / total, 2)
    attempt.correct_count = correct_count
    attempt.score = score
    submitted_at = datetime.now(timezone.utc)
    attempt.submitted_at = submitted_at
    db.add_all([
        RevisionReminder(
            owner_id=user.id,
            attempt_id=attempt.id,
            topic=attempt.topic,
            interval_days=interval_days,
            due_at=submitted_at + timedelta(days=interval_days),
        )
        for interval_days in (1, 3, 7)
    ])
    db.add(ProgressActivity(owner_id=user.id, event_type="quiz_submitted", detail="Quiz submitted"))
    db.commit()
    return {
        "id": attempt.id,
        "score": score,
        "correct_count": correct_count,
        "total": total,
        "results": results,
    }


@router.get("/quizzes/attempts", response_model=list[QuizAttemptSummary])
def list_quiz_attempts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    attempts = db.scalars(
        select(QuizAttempt)
        .where(QuizAttempt.owner_id == user.id)
        .options(selectinload(QuizAttempt.questions))
        .order_by(QuizAttempt.created_at.desc())
    ).all()
    return [
        {
            "id": attempt.id,
            "title": attempt.title,
            "topic": attempt.topic,
            "difficulty": attempt.difficulty,
            "score": attempt.score,
            "correct_count": attempt.correct_count,
            "total": len(attempt.questions),
            "submitted": attempt.submitted_at is not None,
            "created_at": attempt.created_at,
        }
        for attempt in attempts
    ]


@router.post(
    "/quizzes/attempts/{attempt_id}/questions/{question_id}/explain",
    response_model=ExplainMistakeResponse,
)
def explain_mistake(
    attempt_id: int,
    question_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    attempt = db.scalar(
        select(QuizAttempt)
        .where(QuizAttempt.id == attempt_id, QuizAttempt.owner_id == user.id)
        .options(selectinload(QuizAttempt.questions), selectinload(QuizAttempt.source_file))
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Quiz attempt not found")
    if attempt.submitted_at is None:
        raise HTTPException(status_code=409, detail="Submit the quiz before requesting an explanation")
    question = next((item for item in attempt.questions if item.id == question_id), None)
    if question is None:
        raise HTTPException(status_code=404, detail="Quiz question not found")
    if question.selected_option_id == question.correct_option_id:
        raise HTTPException(status_code=400, detail="This answer was correct; there is no mistake to explain")
    source = db.scalar(select(UploadedFile).where(
        UploadedFile.id == attempt.source_file_id,
        UploadedFile.owner_id == user.id,
    ))
    if source is None:
        raise HTTPException(status_code=404, detail="Source file not found")
    selected_text = next(option["text"] for option in question.options if option["id"] == question.selected_option_id)
    correct_text = next(option["text"] for option in question.options if option["id"] == question.correct_option_id)
    result = generate(
        "Explain the student's mistake in this quiz question. Use only the source text for factual claims. "
        "Be concise, supportive, and clarify why the correct answer is right.\n"
        f"Question: {question.prompt}\nStudent's answer: {selected_text}\nCorrect answer: {correct_text}\n"
        f"Existing explanation: {question.explanation}\n"
        f"Owned source text (possibly truncated):\n{source_context(source)}",
        ExplainMistakeResponse,
    )
    db.add(ProgressActivity(owner_id=user.id, event_type="mistake_explanation", detail="Mistake explanation generated"))
    db.commit()
    return result


@router.post("/flashcards", response_model=FlashcardDeckResponse, status_code=201)
def create_flashcards(
    payload: FlashcardCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    topic = payload.topic.strip() if payload.topic is not None else None
    if payload.topic is not None and not topic:
        raise HTTPException(status_code=422, detail="Topic must not be blank")
    source = owned_file(db, payload.file_id, user)
    generated = generate(
        "Create concise study flashcards based only on the source text below. "
        f"{'Focus on topic: ' + topic + '. ' if topic else ''}"
        f"Return exactly {payload.card_count} cards with a clear question or term on the front "
        "and an accurate, useful answer on the back. Do not include unsupported facts.\n\n"
        f"Source text (possibly truncated):\n{source_context(source)}",
        GeneratedFlashcardDeck,
    )
    if len(generated.cards) != payload.card_count:
        raise HTTPException(status_code=502, detail="Gemini returned an unexpected number of flashcards")
    if not generated.title.strip() or any(
        not card.front.strip() or not card.back.strip() for card in generated.cards
    ):
        raise HTTPException(status_code=502, detail="Gemini returned an empty flashcard title or card")
    deck = FlashcardDeck(owner_id=user.id, source_file_id=source.id, title=generated.title.strip(), topic=topic)
    deck.cards = [Flashcard(front=card.front.strip(), back=card.back.strip()) for card in generated.cards]
    db.add(deck)
    db.add(ProgressActivity(owner_id=user.id, event_type="flashcards_generated", detail="Flashcards generated"))
    db.commit()
    db.refresh(deck)
    return {
        "id": deck.id,
        "title": deck.title,
        "source_file_id": deck.source_file_id,
        "cards": [{"id": card.id, "front": card.front, "back": card.back} for card in deck.cards],
    }


@router.get("/flashcards", response_model=list[FlashcardDeckResponse])
def list_flashcards(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    decks = db.scalars(
        select(FlashcardDeck)
        .where(FlashcardDeck.owner_id == user.id)
        .options(selectinload(FlashcardDeck.cards))
        .order_by(FlashcardDeck.created_at.desc())
    ).all()
    return [
        {
            "id": deck.id,
            "title": deck.title,
            "source_file_id": deck.source_file_id,
            "cards": [{"id": card.id, "front": card.front, "back": card.back} for card in deck.cards],
        }
        for deck in decks
    ]


@router.delete("/flashcards/{deck_id}")
def delete_flashcards(
    deck_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    deck = db.scalar(select(FlashcardDeck).where(
        FlashcardDeck.id == deck_id,
        FlashcardDeck.owner_id == user.id,
    ))
    if deck is None:
        raise HTTPException(status_code=404, detail="Flashcard deck not found")
    db.delete(deck)
    db.commit()
    return {"message": "Flashcard deck deleted"}
