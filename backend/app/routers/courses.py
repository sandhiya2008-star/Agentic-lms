from pathlib import Path
from uuid import uuid4

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user, require_admin
from app.database import get_db
from app.models import Course, CourseEnrollment, CourseSyllabus, User
from app.schemas import CourseResponse, CourseWriteRequest, MessageResponse, SyllabusResponse

router = APIRouter(prefix="/api/courses", tags=["courses"])
SYLLABUS_DIR = Path(__file__).resolve().parents[2] / "uploads" / "syllabi"
SYLLABUS_DIR.mkdir(parents=True, exist_ok=True)


def as_course(course: Course, enrolled: bool = False) -> CourseResponse:
    return CourseResponse(
        id=course.id,
        name=course.name,
        code=course.code,
        description=course.description,
        is_active=course.is_active,
        enrolled=enrolled,
        has_syllabus=course.syllabus is not None,
    )


@router.get("/", response_model=list[CourseResponse])
def list_courses(
    q: str | None = Query(default=None, max_length=160),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = select(Course).order_by(Course.name, Course.code)
    if user.role != "admin":
        query = query.where(Course.is_active.is_(True))
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.where((Course.name.ilike(term)) | (Course.code.ilike(term)) | (Course.description.ilike(term)))
    courses = db.scalars(query).all()
    enrolled_ids = set()
    if user.role == "student":
        enrolled_ids = set(db.scalars(
            select(CourseEnrollment.course_id).where(CourseEnrollment.student_id == user.id)
        ).all())
    return [as_course(course, course.id in enrolled_ids) for course in courses]


@router.post("/", response_model=CourseResponse, status_code=201)
def create_course(
    payload: CourseWriteRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    course = Course(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        description=payload.description.strip(),
        is_active=payload.is_active,
    )
    db.add(course)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A course with this code already exists") from exc
    db.refresh(course)
    return as_course(course)


@router.put("/{course_id}", response_model=CourseResponse)
def update_course(
    course_id: int,
    payload: CourseWriteRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    course.name = payload.name.strip()
    course.code = payload.code.strip().upper()
    course.description = payload.description.strip()
    course.is_active = payload.is_active
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A course with this code already exists") from exc
    db.refresh(course)
    return as_course(course)


@router.delete("/{course_id}", response_model=MessageResponse)
def delete_course(
    course_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    syllabus_path = course.syllabus.storage_path if course.syllabus else None
    db.delete(course)
    db.commit()
    if syllabus_path:
        Path(syllabus_path).unlink(missing_ok=True)
    return {"message": "Course deleted"}


@router.post("/{course_id}/enroll", response_model=MessageResponse)
def enroll_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")
    course = db.get(Course, course_id)
    if not course or not course.is_active:
        raise HTTPException(status_code=404, detail="Course not found")
    enrollment = db.scalar(select(CourseEnrollment).where(
        CourseEnrollment.student_id == user.id,
        CourseEnrollment.course_id == course_id,
    ))
    if enrollment:
        raise HTTPException(status_code=409, detail="Already enrolled in this course")
    db.add(CourseEnrollment(student_id=user.id, course_id=course_id))
    db.commit()
    return {"message": "Joined course"}


@router.delete("/{course_id}/enroll", response_model=MessageResponse)
def leave_course(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student access required")
    enrollment = db.scalar(select(CourseEnrollment).where(
        CourseEnrollment.student_id == user.id,
        CourseEnrollment.course_id == course_id,
    ))
    if not enrollment:
        raise HTTPException(status_code=404, detail="Course enrollment not found")
    db.delete(enrollment)
    db.commit()
    return {"message": "Left course"}


@router.put("/{course_id}/syllabus", response_model=SyllabusResponse)
async def upload_syllabus(
    course_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    name = file.filename or ""
    suffix = Path(name).suffix.lower()
    if suffix not in {".pdf", ".txt"}:
        raise HTTPException(status_code=400, detail="Only PDF and TXT syllabi are supported")
    expected_mime = "application/pdf" if suffix == ".pdf" else "text/plain"
    if file.content_type != expected_mime:
        raise HTTPException(status_code=400, detail="Unsupported or invalid MIME type")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded syllabus is empty")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File exceeds the 10 MB size limit")
    try:
        if suffix == ".pdf":
            document = pymupdf.open(stream=content, filetype="pdf")
            extracted = "\n\n".join(
                f"[Page {index + 1}]\n{page.get_text()}" for index, page in enumerate(document)
            )
            document.close()
        else:
            extracted = content.decode("utf-8")
    except (ValueError, UnicodeDecodeError, pymupdf.FileDataError) as exc:
        raise HTTPException(status_code=400, detail="The syllabus is corrupted or unreadable") from exc
    if not extracted.strip():
        raise HTTPException(status_code=400, detail="No readable text was found in the syllabus")

    storage_path = SYLLABUS_DIR / f"{uuid4().hex}{suffix}"
    storage_path.write_bytes(content)
    previous = course.syllabus
    previous_path = previous.storage_path if previous else None
    syllabus = previous or CourseSyllabus(course_id=course.id)
    syllabus.original_name = name
    syllabus.mime_type = expected_mime
    syllabus.size_bytes = len(content)
    syllabus.storage_path = str(storage_path)
    syllabus.extracted_text = extracted
    db.add(syllabus)
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        storage_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Could not save the syllabus") from exc
    db.refresh(syllabus)
    if previous_path and previous_path != str(storage_path):
        Path(previous_path).unlink(missing_ok=True)
    return syllabus


@router.get("/{course_id}/syllabus", response_model=SyllabusResponse)
def get_syllabus(
    course_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role not in {"student", "admin"}:
        raise HTTPException(status_code=403, detail="Access denied")
    course = db.get(Course, course_id)
    if not course or (user.role != "admin" and not course.is_active):
        raise HTTPException(status_code=404, detail="Course not found")
    if not course.syllabus:
        raise HTTPException(status_code=404, detail="No syllabus has been uploaded")
    return course.syllabus


@router.delete("/{course_id}/syllabus", response_model=MessageResponse)
def delete_syllabus(
    course_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    course = db.get(Course, course_id)
    if not course or not course.syllabus:
        raise HTTPException(status_code=404, detail="Syllabus not found")
    syllabus = course.syllabus
    storage_path = Path(syllabus.storage_path)
    db.delete(syllabus)
    db.commit()
    storage_path.unlink(missing_ok=True)
    return {"message": "Syllabus deleted"}
