from collections import Counter
from datetime import date, datetime, timedelta, timezone
from textwrap import wrap

import pymupdf
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models import ProgressActivity, QuizAttempt, User
from app.schemas import ProgressActivityResponse, ProgressResponse

router = APIRouter(prefix="/api/progress", tags=["student progress"])
ACTIVITY_LIMIT = 30


def _require_student(user: User) -> None:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")


def _utc_date(value: datetime) -> date:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).date()


def _progress_data(db: Session, user_id: int) -> dict:
    attempts = db.scalars(
        select(QuizAttempt)
        .where(QuizAttempt.owner_id == user_id, QuizAttempt.submitted_at.is_not(None))
        .options(selectinload(QuizAttempt.questions))
        .order_by(QuizAttempt.submitted_at.desc(), QuizAttempt.id.desc())
    ).all()
    total_questions = 0
    correct_answers = 0
    quiz_scores = []
    for attempt in attempts:
        attempt_correct = sum(
            question.selected_option_id == question.correct_option_id
            for question in attempt.questions
        )
        total_questions += len(attempt.questions)
        correct_answers += attempt_correct
        if attempt.questions and attempt.submitted_at is not None:
            quiz_scores.append({
                "attempt_id": attempt.id,
                "topic": attempt.topic,
                "score": round(attempt_correct * 100 / len(attempt.questions), 2),
                "submitted_at": attempt.submitted_at,
            })

    activity = db.scalars(
        select(ProgressActivity)
        .where(ProgressActivity.owner_id == user_id)
        .order_by(ProgressActivity.created_at, ProgressActivity.id)
    ).all()
    counts = Counter(_utc_date(item.created_at) for item in activity if item.event_type != "quiz_submitted")
    logged_submissions = Counter(
        _utc_date(item.created_at) for item in activity if item.event_type == "quiz_submitted"
    )
    submitted_by_day = Counter(_utc_date(attempt.submitted_at) for attempt in attempts if attempt.submitted_at)
    for day in set(logged_submissions) | set(submitted_by_day):
        counts[day] += max(logged_submissions[day], submitted_by_day[day])
    today = datetime.now(timezone.utc).date()
    streak_anchor = today if counts[today] else today - timedelta(days=1)
    current_streak = 0
    while counts[streak_anchor - timedelta(days=current_streak)]:
        current_streak += 1

    accuracy = round(correct_answers * 100 / total_questions, 2) if total_questions else None
    badges = []
    if attempts:
        badges.append({"id": "first-quiz", "title": "First Steps", "description": "Submitted your first quiz."})
    if len(attempts) >= 5:
        badges.append({"id": "five-quizzes", "title": "Quiz Explorer", "description": "Submitted five quizzes."})
    if current_streak >= 3:
        badges.append({"id": "three-day-streak", "title": "Consistent Learner", "description": "Studied on three consecutive days."})
    if accuracy is not None and accuracy >= 80:
        badges.append({"id": "accuracy-80", "title": "Accurate Thinker", "description": "Reached at least 80% question accuracy."})
    return {
        "total_attempts": len(attempts),
        "overall_accuracy": accuracy,
        "current_streak": current_streak,
        "quiz_scores": quiz_scores,
        "daily_activity": [{"date": day, "count": counts[day]} for day in sorted(counts)],
        "badges": badges,
    }


@router.get("", response_model=ProgressResponse)
def get_progress(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_student(user)
    return _progress_data(db, user.id)


@router.get("/activity", response_model=list[ProgressActivityResponse])
def get_activity(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_student(user)
    return db.scalars(
        select(ProgressActivity)
        .where(ProgressActivity.owner_id == user.id)
        .order_by(ProgressActivity.created_at.desc(), ProgressActivity.id.desc())
        .limit(ACTIVITY_LIMIT)
    ).all()


@router.get("/report.pdf")
def get_progress_report(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_student(user)
    data = _progress_data(db, user.id)
    lines = [
        "Agentic LMS — Student Progress Report",
        "",
        f"Submitted quizzes: {data['total_attempts']}",
        f"Overall question accuracy: {data['overall_accuracy']:.2f}%" if data["overall_accuracy"] is not None else "Overall question accuracy: No submitted answers",
        f"Current study streak: {data['current_streak']} day(s)",
        "",
        "Recent quiz scores:",
    ]
    lines.extend(
        f"{item['submitted_at'].strftime('%Y-%m-%d')} | {item['topic']} | {item['score']:.2f}%"
        for item in data["quiz_scores"][:30]
    )
    if not data["quiz_scores"]:
        lines.append("No submitted quizzes.")
    lines.extend(["", "Badges:"])
    lines.extend(f"{badge['title']} — {badge['description']}" for badge in data["badges"])
    if not data["badges"]:
        lines.append("No badges earned yet.")

    wrapped_lines = [
        wrapped or ""
        for line in lines
        for wrapped in (wrap(line, width=90) if line else [""])
    ]
    document = pymupdf.open()
    for start in range(0, len(wrapped_lines), 40):
        page = document.new_page()
        rectangle = pymupdf.Rect(48, 48, page.rect.width - 48, page.rect.height - 48)
        page.insert_textbox(rectangle, "\n".join(wrapped_lines[start:start + 40]), fontsize=10, lineheight=1.2)
    content = document.tobytes()
    document.close()
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="progress-report.pdf"'},
    )
