from pathlib import Path
from uuid import uuid4

import pymupdf
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import (
    ChatConversation,
    ChatMessage,
    Course,
    CourseEnrollment,
    CourseSyllabus,
    ProgressActivity,
    UploadedFile,
    User,
)
from app.schemas import ChatMessageGenerationResponse, ChatSourceCitation
from app.services import gemini


Base.metadata.create_all(bind=engine)
client = TestClient(app)
UPLOAD_DIR = Path(__file__).resolve().parents[1] / "uploads"


def _user(role: str = "student") -> tuple[int, dict[str, str]]:
    db = SessionLocal()
    user = User(
        name="Chat test",
        email=f"{uuid4().hex}@example.com",
        password_hash="unused",
        role=role,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    token = create_access_token(str(user_id), role)
    return user_id, {"Authorization": f"Bearer {token}"}


def _pdf(path: Path, page_texts: list[str]) -> None:
    document = pymupdf.open()
    for text in page_texts:
        page = document.new_page()
        page.insert_text((72, 72), text)
    document.save(path)
    document.close()


def _stored_file(owner_id: int, name: str, content: str | list[str], *, syllabus: bool = False, course_name: str = ""):
    source_id = uuid4().hex
    suffix = ".pdf" if isinstance(content, list) else ".txt"
    path = UPLOAD_DIR / f"chat-test-{source_id}{suffix}"
    if isinstance(content, list):
        _pdf(path, content)
    else:
        path.write_text(content, encoding="utf-8")
    db = SessionLocal()
    if syllabus:
        course = Course(
            name=course_name,
            code=f"CT{source_id[:8]}",
            description="",
            is_active=True,
        )
        db.add(course)
        db.flush()
        record = CourseSyllabus(
            course_id=course.id,
            original_name=name,
            mime_type="application/pdf" if suffix == ".pdf" else "text/plain",
            size_bytes=path.stat().st_size,
            storage_path=str(path),
            extracted_text="cached extract is not citation evidence",
        )
        db.add(record)
        db.commit()
        result = (record.id, course.id, path)
    else:
        record = UploadedFile(
            owner_id=owner_id,
            title=Path(name).stem,
            original_name=name,
            mime_type="application/pdf" if suffix == ".pdf" else "text/plain",
            size_bytes=path.stat().st_size,
            storage_path=str(path),
            extracted_text="cached extract is not citation evidence",
        )
        db.add(record)
        db.commit()
        result = (record.id, None, path)
    db.close()
    return result


def _citation(source_type: str, source_id: int, title: str, page: int) -> ChatSourceCitation:
    return ChatSourceCitation(
        source_type=source_type,
        source_id=str(source_id),
        title=title,
        page_number=page,
    )


def _cleanup(user_ids: list[int], paths: list[Path], course_ids: list[int], conversation_ids: list[int]) -> None:
    db = SessionLocal()
    if conversation_ids:
        db.query(ChatMessage).filter(ChatMessage.conversation_id.in_(conversation_ids)).delete(synchronize_session=False)
        db.query(ChatConversation).filter(ChatConversation.id.in_(conversation_ids)).delete(synchronize_session=False)
    if course_ids:
        db.query(CourseEnrollment).filter(CourseEnrollment.course_id.in_(course_ids)).delete(synchronize_session=False)
        db.query(CourseSyllabus).filter(CourseSyllabus.course_id.in_(course_ids)).delete(synchronize_session=False)
        db.query(Course).filter(Course.id.in_(course_ids)).delete(synchronize_session=False)
    if user_ids:
        db.query(ProgressActivity).filter(ProgressActivity.owner_id.in_(user_ids)).delete(synchronize_session=False)
        db.query(UploadedFile).filter(UploadedFile.owner_id.in_(user_ids)).delete(synchronize_session=False)
        db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
    db.commit()
    db.close()
    for path in paths:
        path.unlink(missing_ok=True)


def test_conversation_crud_and_owner_admin_access():
    owner_id, owner_headers = _user()
    other_id, other_headers = _user()
    admin_id, admin_headers = _user("admin")
    conversation_ids: list[int] = []
    try:
        created = client.post("/api/chat/conversations", headers=owner_headers, json={})
        assert created.status_code == 201
        conversation = created.json()
        conversation_ids.append(conversation["id"])
        assert conversation["title"] == "New conversation"
        assert client.get("/api/chat/conversations", headers=owner_headers).json() == [conversation]
        assert client.get("/api/chat/conversations", headers=other_headers).json() == []
        assert client.get(f"/api/chat/conversations/{conversation['id']}/messages", headers=owner_headers).json() == []
        renamed = client.patch(
            f"/api/chat/conversations/{conversation['id']}",
            headers=owner_headers,
            json={"title": "  Biology review  "},
        )
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "Biology review"
        assert client.get(f"/api/chat/conversations/{conversation['id']}/messages", headers=other_headers).status_code == 404
        assert client.patch(
            f"/api/chat/conversations/{conversation['id']}",
            headers=other_headers,
            json={"title": "stolen"},
        ).status_code == 404
        assert client.delete(f"/api/chat/conversations/{conversation['id']}", headers=other_headers).status_code == 404
        assert client.post(
            f"/api/chat/conversations/{conversation['id']}/messages",
            headers=other_headers,
            json={"message": "hello"},
        ).status_code == 404
        assert client.get("/api/chat/conversations", headers=admin_headers).status_code == 403
        assert client.post("/api/chat/conversations", headers=admin_headers, json={}).status_code == 403
        assert client.get(
            f"/api/chat/conversations/{conversation['id']}/messages", headers=admin_headers,
        ).status_code == 403
        assert client.patch(
            f"/api/chat/conversations/{conversation['id']}",
            headers=admin_headers,
            json={"title": "admin"},
        ).status_code == 403
        assert client.delete(f"/api/chat/conversations/{conversation['id']}", headers=admin_headers).status_code == 403
        assert client.post(
            f"/api/chat/conversations/{conversation['id']}/messages",
            headers=admin_headers,
            json={"message": "hello"},
        ).status_code == 403
        deleted = client.delete(f"/api/chat/conversations/{conversation['id']}", headers=owner_headers)
        assert deleted.status_code == 200
        assert deleted.json() == {"message": "Conversation deleted"}
        assert client.get(f"/api/chat/conversations/{conversation['id']}/messages", headers=owner_headers).status_code == 404
    finally:
        _cleanup([owner_id, other_id, admin_id], [], [], conversation_ids)


def test_chat_uses_only_owned_files_enrolled_syllabi_and_recent_history(monkeypatch):
    owner_id, headers = _user()
    other_id, other_headers = _user()
    pdf_id, _, pdf_path = _stored_file(
        owner_id, "mitochondria.pdf", ["Unrelated first page.", "Mitochondria generate ATP energy."],
    )
    txt_id, _, txt_path = _stored_file(owner_id, "replication.txt", "DNA replication copies genetic material.")
    other_file_id, _, other_file_path = _stored_file(other_id, "private.txt", "Secret from another student's file.")
    syllabus_id, course_id, syllabus_path = _stored_file(
        owner_id,
        "biology-syllabus.pdf",
        ["Course introduction.", "Grading: weekly quizzes count for 20 percent."],
        syllabus=True,
        course_name="Biology 101",
    )
    denied_syllabus_id, denied_course_id, denied_syllabus_path = _stored_file(
        owner_id,
        "un-enrolled.pdf",
        ["PRIVATE UNENROLLED COURSE DETAILS."],
        syllabus=True,
        course_name="Unenrolled course",
    )
    db = SessionLocal()
    db.add(CourseEnrollment(student_id=owner_id, course_id=course_id))
    db.commit()
    db.close()
    created = client.post("/api/chat/conversations", headers=headers, json={"title": "Study"})
    conversation_id = created.json()["id"]
    prompts: list[str] = []
    response = ChatMessageGenerationResponse(
        response="Mitochondria make ATP; DNA is copied during replication; weekly quizzes count for 20 percent.",
        citations=[
            _citation("file", pdf_id, "mitochondria.pdf", 2),
            _citation("file", txt_id, "replication.txt", 1),
            _citation("syllabus", syllabus_id, "biology-syllabus.pdf — Biology 101", 2),
        ],
    )

    def generate(prompt, model):
        assert model is ChatMessageGenerationResponse
        prompts.append(prompt)
        assert "Mitochondria generate ATP energy." in prompt
        assert "DNA replication copies genetic material." in prompt
        assert "Grading: weekly quizzes count for 20 percent." in prompt
        assert "Unrelated first page." not in prompt
        assert "Secret from another student's file." not in prompt
        assert "PRIVATE UNENROLLED COURSE DETAILS." not in prompt
        return response

    monkeypatch.setattr(gemini, "generate_structured", generate)
    conversation_ids = [conversation_id]
    try:
        created_turn = client.post(
            f"/api/chat/conversations/{conversation_id}/messages",
            headers=headers,
            json={"message": "Explain mitochondria ATP, DNA replication, and weekly course grading."},
        )
        assert created_turn.status_code == 201, created_turn.text
        turn = created_turn.json()
        assert turn["assistant_message"]["sources"] == [
            {"source_type": "file", "source_id": str(pdf_id), "title": "mitochondria.pdf", "page_number": 2},
            {"source_type": "file", "source_id": str(txt_id), "title": "replication.txt", "page_number": 1},
            {
                "source_type": "syllabus",
                "source_id": str(syllabus_id),
                "title": "biology-syllabus.pdf — Biology 101",
                "page_number": 2,
            },
        ]
        assert turn["user_message"]["role"] == "user"
        assert turn["assistant_message"]["role"] == "assistant"
        messages = client.get(
            f"/api/chat/conversations/{conversation_id}/messages", headers=headers,
        ).json()
        assert len(messages) == 2
        assert messages[1]["content"] == response.response
        events = client.get("/api/progress/activity", headers=headers).json()
        assert [event["event_type"] for event in events] == ["chat_response"]

        db = SessionLocal()
        for index in range(12):
            db.add(ChatMessage(
                conversation_id=conversation_id,
                role="user" if index % 2 == 0 else "assistant",
                content=f"HISTORY-{index}",
                sources=[],
            ))
        db.commit()
        db.close()
        second = client.post(
            f"/api/chat/conversations/{conversation_id}/messages",
            headers=headers,
            json={"message": "Explain mitochondria ATP, DNA replication, and weekly course grading."},
        )
        assert second.status_code == 201
        history = prompts[-1].split("Recent conversation history", 1)[1].split("Current student question", 1)[0]
        assert "HISTORY-0" not in history
        assert "HISTORY-2" in history
        assert "HISTORY-11" in history
        assert "HISTORY-1\n" not in history
    finally:
        _cleanup(
            [owner_id, other_id],
            [pdf_path, txt_path, other_file_path, syllabus_path, denied_syllabus_path],
            [course_id, denied_course_id],
            conversation_ids,
        )


def test_missing_key_malformed_and_invalid_citations_do_not_save_turn(monkeypatch):
    user_id, headers = _user()
    file_id, _, path = _stored_file(user_id, "notes.txt", "Cell membranes regulate transport.")
    conversation_id = client.post("/api/chat/conversations", headers=headers, json={}).json()["id"]
    try:
        def missing_key(prompt, model):
            raise gemini.GeminiNotConfiguredError("Gemini is not configured. Set GEMINI_API_KEY.")

        monkeypatch.setattr(gemini, "generate_structured", missing_key)
        missing = client.post(
            f"/api/chat/conversations/{conversation_id}/messages",
            headers=headers,
            json={"message": "Explain cell membranes"},
        )
        assert missing.status_code == 503
        assert "GEMINI_API_KEY" in missing.json()["detail"]

        monkeypatch.setattr(
            gemini,
            "generate_structured",
            lambda prompt, model: (_ for _ in ()).throw(gemini.GeminiResponseError("invalid structured output")),
        )
        malformed = client.post(
            f"/api/chat/conversations/{conversation_id}/messages",
            headers=headers,
            json={"message": "Explain cell membranes"},
        )
        assert malformed.status_code == 502

        for bad_citation in [
            _citation("file", file_id + 10000, "notes.txt", 1),
            _citation("file", file_id, "notes.txt", 2),
        ]:
            monkeypatch.setattr(
                gemini,
                "generate_structured",
                lambda prompt, model, citation=bad_citation: ChatMessageGenerationResponse(
                    response="Unsupported answer.", citations=[citation],
                ),
            )
            invalid = client.post(
                f"/api/chat/conversations/{conversation_id}/messages",
                headers=headers,
                json={"message": "Explain cell membranes"},
            )
            assert invalid.status_code == 502
            assert "outside the available context" in invalid.json()["detail"]
        assert client.get(
            f"/api/chat/conversations/{conversation_id}/messages", headers=headers,
        ).json() == []
        assert client.get("/api/progress/activity", headers=headers).json() == []
    finally:
        _cleanup([user_id], [path], [], [conversation_id])


def test_chat_rejects_when_no_permitted_sources_exist():
    user_id, headers = _user()
    conversation_id = client.post("/api/chat/conversations", headers=headers, json={}).json()["id"]
    try:
        response = client.post(
            f"/api/chat/conversations/{conversation_id}/messages",
            headers=headers,
            json={"message": "What should I study?"},
        )
        assert response.status_code == 400
        assert "No permitted source materials" in response.json()["detail"]
        assert client.get(
            f"/api/chat/conversations/{conversation_id}/messages", headers=headers,
        ).json() == []
        assert client.get("/api/progress/activity", headers=headers).json() == []
    finally:
        _cleanup([user_id], [], [], [conversation_id])


def test_chat_reports_missing_stored_sources_explicitly():
    user_id, headers = _user()
    db = SessionLocal()
    source = UploadedFile(
        owner_id=user_id,
        title="Missing notes",
        original_name="missing-notes.txt",
        mime_type="text/plain",
        size_bytes=12,
        storage_path=str(UPLOAD_DIR / f"missing-{uuid4().hex}.txt"),
        extracted_text="Cached text must not be used.",
    )
    db.add(source)
    db.commit()
    db.close()
    conversation_id = client.post("/api/chat/conversations", headers=headers, json={}).json()["id"]
    try:
        response = client.post(
            f"/api/chat/conversations/{conversation_id}/messages",
            headers=headers,
            json={"message": "Explain this source."},
        )
        assert response.status_code == 400
        assert "missing-notes.txt" in response.json()["detail"]
        assert client.get(
            f"/api/chat/conversations/{conversation_id}/messages", headers=headers,
        ).json() == []
    finally:
        _cleanup([user_id], [], [], [conversation_id])
