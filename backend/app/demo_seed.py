from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Course,
    CourseEnrollment,
    CourseSyllabus,
    LearningGroup,
    StudentProfile,
    UploadedFile,
    User,
)

DEMO_STUDENT_EMAIL = "student@demo.com"
DEMO_ADMIN_EMAIL = "admin@demo.com"
DEMO_COURSE_CODE = "DEMO-CELL-101"
DEMO_COURSE_NAME = "DEMO - Cell Biology"
DEMO_GROUP_NAME = "DEMO - Biology Study Group"
DEMO_FILE_NAME = "DEMO - Cell Biology Notes.txt"

DEMO_NOTES = """DEMO EDUCATIONAL MATERIAL - Cell Biology

The cell membrane is a selectively permeable boundary around a cell. It is
made mainly of a phospholipid bilayer with proteins that help control movement
of substances into and out of the cell.

Diffusion is the net movement of particles from an area of higher concentration
to an area of lower concentration. It does not require cellular energy.
Osmosis is the diffusion of water across a selectively permeable membrane.

Active transport moves substances against a concentration gradient and
requires energy, often supplied by ATP. Transport proteins help carry specific
substances across the membrane.
"""

DEMO_SYLLABUS = """DEMO SYLLABUS - Cell Biology (DEMO-CELL-101)

This clearly labelled sample syllabus is provided for local demonstration.

Learning outcomes:
1. Describe the cell membrane and its selective permeability.
2. Compare diffusion, osmosis, and active transport.
3. Explain how transport proteins support movement across membranes.

Week 1: Cell structure and the phospholipid bilayer.
Week 2: Diffusion and concentration gradients.
Week 3: Osmosis and water balance.
Week 4: Active transport and membrane proteins.

Suggested study material: DEMO - Cell Biology Notes.txt
"""


def ensure_demo_accounts(db: Session) -> tuple[User, User]:
    accounts = (
        ("Demo Student", DEMO_STUDENT_EMAIL, "Student123!", "student"),
        ("Demo Admin", DEMO_ADMIN_EMAIL, "Admin123!", "admin"),
    )
    users: dict[str, User] = {}
    for name, email, password, role in accounts:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=role,
            )
            db.add(user)
            db.flush()
        if user.role == "student" and user.profile is None:
            user.profile = StudentProfile(course="Computer Science", year_level="Year 1")
        users[email] = user
    db.flush()
    return users[DEMO_STUDENT_EMAIL], users[DEMO_ADMIN_EMAIL]


def seed_demo_data(db: Session, uploads_root: Path | None = None) -> dict[str, str]:
    uploads_root = uploads_root or Path(__file__).resolve().parents[1] / "uploads"
    student, admin = ensure_demo_accounts(db)
    if student.role != "student" or admin.role != "admin":
        raise ValueError("Demo email addresses are already assigned to accounts with different roles")
    created_paths: list[Path] = []

    try:
        course = db.scalar(select(Course).where(Course.code == DEMO_COURSE_CODE))
        if course is None:
            course = Course(
                name=DEMO_COURSE_NAME,
                code=DEMO_COURSE_CODE,
                description="Clearly labelled sample course for demonstrating the LMS.",
            )
            db.add(course)
            db.flush()
        elif course.name != DEMO_COURSE_NAME:
            raise ValueError(
                f"Reserved demo course code {DEMO_COURSE_CODE} is already in use"
            )

        if course.syllabus is None:
            syllabus_path = uploads_root / "syllabi" / f"demo-cell-biology-{uuid4().hex}.txt"
            syllabus_path.parent.mkdir(parents=True, exist_ok=True)
            created_paths.append(syllabus_path)
            syllabus_path.write_text(DEMO_SYLLABUS, encoding="utf-8")
            db.add(CourseSyllabus(
                course_id=course.id,
                original_name="DEMO - Cell Biology Syllabus.txt",
                mime_type="text/plain",
                size_bytes=len(DEMO_SYLLABUS.encode("utf-8")),
                storage_path=str(syllabus_path),
                extracted_text=DEMO_SYLLABUS,
            ))

        enrollment = db.scalar(select(CourseEnrollment).where(
            CourseEnrollment.student_id == student.id,
            CourseEnrollment.course_id == course.id,
        ))
        if enrollment is None:
            db.add(CourseEnrollment(student_id=student.id, course_id=course.id))

        group = db.scalar(select(LearningGroup).where(
            LearningGroup.owner_id == student.id,
            LearningGroup.name == DEMO_GROUP_NAME,
        ))
        if group is None:
            group = LearningGroup(owner_id=student.id, name=DEMO_GROUP_NAME)
            db.add(group)
            db.flush()

        sample_file = db.scalar(select(UploadedFile).where(
            UploadedFile.owner_id == student.id,
            UploadedFile.original_name == DEMO_FILE_NAME,
        ))
        if sample_file is None:
            file_path = uploads_root / f"demo-cell-biology-{uuid4().hex}.txt"
            file_path.parent.mkdir(parents=True, exist_ok=True)
            created_paths.append(file_path)
            file_path.write_text(DEMO_NOTES, encoding="utf-8")
            db.add(UploadedFile(
                owner_id=student.id,
                group_id=group.id,
                title="DEMO - Cell Biology Notes",
                original_name=DEMO_FILE_NAME,
                mime_type="text/plain",
                size_bytes=len(DEMO_NOTES.encode("utf-8")),
                storage_path=str(file_path),
                extracted_text=DEMO_NOTES,
            ))

        db.commit()
    except (OSError, SQLAlchemyError):
        db.rollback()
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise

    return {
        "student_email": DEMO_STUDENT_EMAIL,
        "admin_email": DEMO_ADMIN_EMAIL,
        "course_code": DEMO_COURSE_CODE,
        "sample_file": DEMO_FILE_NAME,
    }


def main() -> None:
    from app.database import SessionLocal

    with SessionLocal() as db:
        seeded = seed_demo_data(db)
    print("Demo data is ready:")
    print(f"  Student: {seeded['student_email']}")
    print(f"  Admin: {seeded['admin_email']}")
    print(f"  Sample course: {seeded['course_code']}")
    print(f"  Sample notes: {seeded['sample_file']}")


if __name__ == "__main__":
    main()
