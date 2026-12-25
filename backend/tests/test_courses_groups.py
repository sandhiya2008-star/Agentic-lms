from uuid import uuid4

import pymupdf
from fastapi.testclient import TestClient
from app.core.security import create_access_token, hash_password
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import LearningGroup, User


Base.metadata.create_all(bind=engine)
client = TestClient(app)


def token_for(email: str, password: str) -> str:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_admin_course_syllabus_and_student_enrollment():
    admin_token = token_for("admin@demo.com", "Admin123!")
    student_token = token_for("student@demo.com", "Student123!")
    admin = {"Authorization": f"Bearer {admin_token}"}
    student = {"Authorization": f"Bearer {student_token}"}
    code = f"T{uuid4().hex[:8]}".upper()

    denied = client.post("/api/courses/", headers=student, json={"name": "Not allowed", "code": code})
    assert denied.status_code == 403

    created = client.post("/api/courses/", headers=admin, json={
        "name": "Biology foundations",
        "code": code,
        "description": "Introductory biology",
    })
    assert created.status_code == 201
    course_id = created.json()["id"]
    try:
        searched = client.get("/api/courses/", headers=admin, params={"q": code})
        assert [course["id"] for course in searched.json()] == [course_id]

        updated = client.put(f"/api/courses/{course_id}", headers=admin, json={
            "name": "Biology foundations updated",
            "code": code,
            "description": "Updated course details",
        })
        assert updated.status_code == 200
        assert client.put(f"/api/courses/{course_id}", headers=student, json={
            "name": "Unauthorized edit", "code": code, "description": "",
        }).status_code == 403

        assert client.put(
            f"/api/courses/{course_id}/syllabus",
            headers=student,
            files={"file": ("syllabus.txt", b"Unauthorized", "text/plain")},
        ).status_code == 403
        syllabus = client.put(
            f"/api/courses/{course_id}/syllabus",
            headers=admin,
            files={"file": ("syllabus.txt", b"Week 1: Cell structure", "text/plain")},
        )
        assert syllabus.status_code == 200
        assert "Week 1" in syllabus.json()["extracted_text"]
        readable = client.get(f"/api/courses/{course_id}/syllabus", headers=student)
        assert readable.status_code == 200

        pdf = pymupdf.open()
        page = pdf.new_page()
        page.insert_text((72, 72), "Week 2: Genetics")
        pdf_bytes = pdf.tobytes()
        pdf.close()
        replacement = client.put(
            f"/api/courses/{course_id}/syllabus",
            headers=admin,
            files={"file": ("replacement.pdf", pdf_bytes, "application/pdf")},
        )
        assert "[Page 1]" in replacement.json()["extracted_text"]
        assert "Week 2: Genetics" in replacement.json()["extracted_text"]

        listed = client.get("/api/courses/", headers=student)
        course = next(item for item in listed.json() if item["id"] == course_id)
        assert course["has_syllabus"] is True
        assert client.post(f"/api/courses/{course_id}/enroll", headers=student).status_code == 200
        assert client.post(f"/api/courses/{course_id}/enroll", headers=student).status_code == 409
        assert client.delete(f"/api/courses/{course_id}/enroll", headers=student).status_code == 200

        assert client.delete(f"/api/courses/{course_id}/syllabus", headers=student).status_code == 403
        assert client.delete(f"/api/courses/{course_id}/syllabus", headers=admin).status_code == 200
    finally:
        client.delete(f"/api/courses/{course_id}", headers=admin)


def test_private_groups_file_isolation_and_group_delete_preserves_files():
    student_token = token_for("student@demo.com", "Student123!")
    student_headers = {"Authorization": f"Bearer {student_token}"}
    admin_token = token_for("admin@demo.com", "Admin123!")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    other_email = f"{uuid4().hex}@example.com"
    db = SessionLocal()
    other_user = User(name="Private Group Test", email=other_email, password_hash=hash_password("OtherPass123!"), role="student")
    db.add(other_user)
    db.commit()
    db.refresh(other_user)
    other_user_id = other_user.id
    other_headers = {"Authorization": f"Bearer {create_access_token(str(other_user_id), 'student')}"}
    db.close()

    group_id: int | None = None
    file_id: int | None = None
    group = client.post("/api/groups/", headers=student_headers, json={"name": "Private revision"})
    assert group.status_code == 201
    group_id = group.json()["id"]
    assert client.get("/api/groups/", headers=admin_headers).status_code == 403
    assert client.get("/api/groups/", headers=other_headers).json() == []
    assert client.patch(f"/api/groups/{group_id}", headers=other_headers, json={"name": "Intrusion"}).status_code == 404
    renamed = client.patch(f"/api/groups/{group_id}", headers=student_headers, json={"name": "Renamed revision"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Renamed revision"

    uploaded = client.post(
        "/api/files/",
        headers=student_headers,
        files={"file": ("private-notes.txt", b"Private notes content", "text/plain")},
    )
    assert uploaded.status_code == 201
    file_id = uploaded.json()["id"]
    try:
        moved = client.patch(f"/api/files/{file_id}/group", headers=student_headers, json={"group_id": group_id})
        assert moved.status_code == 200
        assert client.get("/api/files/", headers=student_headers, params={"group_id": group_id}).json()[0]["id"] == file_id
        assert client.get("/api/files/", headers=other_headers).json() == []
        assert client.patch(f"/api/files/{file_id}/group", headers=other_headers, json={"group_id": group_id}).status_code == 404
        assert client.patch(f"/api/files/{file_id}/group", headers=student_headers, json={"group_id": 987654321}).status_code == 404

        deleted_group = client.delete(f"/api/groups/{group_id}", headers=student_headers)
        assert deleted_group.status_code == 200
        ungrouped = client.get("/api/files/", headers=student_headers, params={"ungrouped": "true"})
        assert any(item["id"] == file_id and item["group_id"] is None for item in ungrouped.json())
    finally:
        if file_id is not None:
            client.delete(f"/api/files/{file_id}", headers=student_headers)
        db = SessionLocal()
        if group_id is not None:
            db.query(LearningGroup).filter(LearningGroup.id == group_id).delete()
        db.query(User).filter(User.id == other_user_id).delete()
        db.commit()
        db.close()
