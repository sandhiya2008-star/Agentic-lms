from collections import defaultdict
from datetime import datetime, time, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models import PersonalExam, QuizAttempt, QuizQuestion, RevisionReminder, TimetableEntry, User
from app.schemas import (
    PersonalAnalysisResponse,
    PersonalExamResponse,
    PersonalExamWriteRequest,
    PersonalRecommendation,
    RevisionReminderResponse,
    RoadmapItem,
    TimetableEntryResponse,
    TimetableEntryWriteRequest,
    TopicAnalysis,
)

router = APIRouter(prefix="/api/personal", tags=["student personal"])

VETTED_RESOURCES = {
    "algebra": ("Algebra", "https://www.khanacademy.org/math/algebra", "Khan Academy"),
    "calculus": ("Calculus", "https://www.khanacademy.org/math/calculus-1", "Khan Academy"),
    "biology": ("Biology", "https://www.khanacademy.org/science/biology", "Khan Academy"),
    "chemistry": ("Chemistry", "https://www.khanacademy.org/science/chemistry", "Khan Academy"),
    "physics": ("Physics", "https://www.khanacademy.org/science/physics", "Khan Academy"),
    "python": ("Python Tutorial", "https://docs.python.org/3/tutorial/", "Python Documentation"),
    "javascript": ("JavaScript Guide", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide", "MDN"),
    "web development": ("Learn web development", "https://developer.mozilla.org/en-US/docs/Learn", "MDN"),
    "computer science": ("CS50x", "https://cs50.harvard.edu/x/", "Harvard University"),
    "history": ("World History", "https://www.khanacademy.org/humanities/world-history", "Khan Academy"),
}


def require_student(user: User) -> None:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")


def submitted_question_rows(db: Session, owner_id: int):
    return db.execute(
        select(QuizAttempt, QuizQuestion)
        .join(QuizQuestion, QuizQuestion.attempt_id == QuizAttempt.id)
        .where(QuizAttempt.owner_id == owner_id, QuizAttempt.submitted_at.is_not(None))
        .order_by(QuizAttempt.id, QuizQuestion.id)
    ).all()


def analysis_data(db: Session, owner_id: int) -> tuple[dict, list[dict]]:
    topic_stats: dict[str, dict] = defaultdict(
        lambda: {"attempt_ids": set(), "question_count": 0, "correct_count": 0}
    )
    attempt_ids: set[int] = set()
    question_count = 0
    correct_count = 0
    for attempt, question in submitted_question_rows(db, owner_id):
        stats = topic_stats[attempt.topic]
        stats["attempt_ids"].add(attempt.id)
        stats["question_count"] += 1
        is_correct = question.selected_option_id == question.correct_option_id
        stats["correct_count"] += int(is_correct)
        question_count += 1
        correct_count += int(is_correct)

    topics = []
    for topic in sorted(topic_stats, key=str.casefold):
        stats = topic_stats[topic]
        accuracy = round(stats["correct_count"] * 100 / stats["question_count"], 2)
        classification = "strength" if accuracy >= 80 else "developing" if accuracy >= 50 else "weak"
        topics.append({
            "topic": topic,
            "attempts": len(stats["attempt_ids"]),
            "question_count": stats["question_count"],
            "correct_count": stats["correct_count"],
            "accuracy": accuracy,
            "classification": classification,
            "attempt_ids": sorted(stats["attempt_ids"]),
        })
        attempt_ids.update(stats["attempt_ids"])
    overall_accuracy = round(correct_count * 100 / question_count, 2) if question_count else None
    return {
        "total_attempts": len(attempt_ids),
        "overall_accuracy": overall_accuracy,
        "topics": topics,
    }, topics


@router.get("/analysis", response_model=PersonalAnalysisResponse)
def get_analysis(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    analysis, _ = analysis_data(db, user.id)
    return analysis


@router.get("/recommendations", response_model=list[PersonalRecommendation])
def get_recommendations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    _, topics = analysis_data(db, user.id)
    recommendations = []
    for item in topics:
        if item["classification"] != "weak":
            continue
        normalized = item["topic"].casefold()
        match = next(
            (resource for key, resource in VETTED_RESOURCES.items() if re.search(rf"\b{re.escape(key)}\b", normalized)),
            None,
        )
        if match:
            title, url, provider = match
            recommendations.append({"topic": item["topic"], "title": title, "url": url, "provider": provider})
    return recommendations


@router.get("/roadmap", response_model=list[RoadmapItem])
def get_roadmap(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    _, topics = analysis_data(db, user.id)
    return [
        {
            "id": f"topic-{re.sub(r'[^a-z0-9]+', '-', item['topic'].casefold()).strip('-')}",
            "topic": item["topic"],
            "priority": "high" if item["accuracy"] < 25 else "medium",
            "accuracy": item["accuracy"],
            "suggestion": f"Review missed questions on {item['topic']}, then retake a quiz.",
            "source_attempt_ids": item["attempt_ids"],
        }
        for item in topics
        if item["classification"] == "weak"
    ]


def timetable_response(entry: TimetableEntry) -> dict:
    return {
        "id": entry.id,
        "day_of_week": entry.day_of_week,
        "start_time": entry.start_time.strftime("%H:%M"),
        "duration_minutes": entry.duration_minutes,
        "topic": entry.topic,
    }


@router.get("/timetable", response_model=list[TimetableEntryResponse])
def list_timetable(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    entries = db.scalars(
        select(TimetableEntry)
        .where(TimetableEntry.owner_id == user.id)
        .order_by(TimetableEntry.day_of_week, TimetableEntry.start_time, TimetableEntry.id)
    ).all()
    return [timetable_response(entry) for entry in entries]


@router.post("/timetable", response_model=TimetableEntryResponse, status_code=status.HTTP_201_CREATED)
def create_timetable_entry(
    payload: TimetableEntryWriteRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    topic = payload.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic must not be blank")
    entry = TimetableEntry(
        owner_id=user.id,
        day_of_week=payload.day_of_week,
        start_time=time.fromisoformat(payload.start_time),
        duration_minutes=payload.duration_minutes,
        topic=topic,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return timetable_response(entry)


@router.patch("/timetable/{entry_id}", response_model=TimetableEntryResponse)
def update_timetable_entry(
    entry_id: int,
    payload: TimetableEntryWriteRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    entry = db.scalar(select(TimetableEntry).where(
        TimetableEntry.id == entry_id,
        TimetableEntry.owner_id == user.id,
    ))
    if entry is None:
        raise HTTPException(status_code=404, detail="Timetable entry not found")
    topic = payload.topic.strip()
    if not topic:
        raise HTTPException(status_code=422, detail="Topic must not be blank")
    entry.day_of_week = payload.day_of_week
    entry.start_time = time.fromisoformat(payload.start_time)
    entry.duration_minutes = payload.duration_minutes
    entry.topic = topic
    db.commit()
    db.refresh(entry)
    return timetable_response(entry)


@router.delete("/timetable/{entry_id}")
def delete_timetable_entry(entry_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    entry = db.scalar(select(TimetableEntry).where(
        TimetableEntry.id == entry_id,
        TimetableEntry.owner_id == user.id,
    ))
    if entry is None:
        raise HTTPException(status_code=404, detail="Timetable entry not found")
    db.delete(entry)
    db.commit()
    return {"message": "Timetable entry deleted"}


@router.get("/exams", response_model=list[PersonalExamResponse])
def list_exams(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    exams = db.scalars(
        select(PersonalExam)
        .where(PersonalExam.owner_id == user.id)
        .order_by(PersonalExam.exam_date, PersonalExam.id)
    ).all()
    return exams


@router.post("/exams", response_model=PersonalExamResponse, status_code=status.HTTP_201_CREATED)
def create_exam(
    payload: PersonalExamWriteRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Exam title must not be blank")
    exam = PersonalExam(owner_id=user.id, title=title, exam_date=payload.exam_date)
    db.add(exam)
    db.commit()
    db.refresh(exam)
    return exam


@router.delete("/exams/{exam_id}")
def delete_exam(exam_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    exam = db.scalar(select(PersonalExam).where(
        PersonalExam.id == exam_id,
        PersonalExam.owner_id == user.id,
    ))
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    db.delete(exam)
    db.commit()
    return {"message": "Exam deleted"}


def reminder_response(reminder: RevisionReminder) -> dict:
    due_at = reminder.due_at
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    completed_at = reminder.completed_at
    if completed_at is not None and completed_at.tzinfo is None:
        completed_at = completed_at.replace(tzinfo=timezone.utc)
    return {
        "id": reminder.id,
        "attempt_id": reminder.attempt_id,
        "topic": reminder.topic,
        "interval_days": reminder.interval_days,
        "due_at": due_at,
        "completed_at": completed_at,
        "is_due": completed_at is None and due_at <= datetime.now(timezone.utc),
    }


@router.get("/reminders", response_model=list[RevisionReminderResponse])
def list_reminders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_student(user)
    reminders = db.scalars(
        select(RevisionReminder)
        .where(RevisionReminder.owner_id == user.id)
        .order_by(RevisionReminder.due_at, RevisionReminder.id)
    ).all()
    return [reminder_response(reminder) for reminder in reminders]


@router.post("/reminders/{reminder_id}/complete", response_model=RevisionReminderResponse)
def complete_reminder(
    reminder_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_student(user)
    reminder = db.scalar(select(RevisionReminder).where(
        RevisionReminder.id == reminder_id,
        RevisionReminder.owner_id == user.id,
    ))
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    if reminder.completed_at is None:
        reminder.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(reminder)
    return reminder_response(reminder)
