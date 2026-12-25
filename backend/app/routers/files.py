from pathlib import Path
from uuid import uuid4

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.database import get_db
from app.models import LearningGroup, UploadedFile, User
from app.schemas import MessageResponse, MoveFileGroupRequest, RenameFileRequest, UploadedFileResponse

router = APIRouter(prefix="/api/files", tags=["files"])
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.get("/", response_model=list[UploadedFileResponse])
def list_files(
    group_id: int | None = Query(default=None),
    ungrouped: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = select(UploadedFile).where(UploadedFile.owner_id == user.id)
    if group_id is not None:
        query = query.where(UploadedFile.group_id == group_id)
    elif ungrouped:
        query = query.where(UploadedFile.group_id.is_(None))
    files = db.scalars(query.order_by(UploadedFile.created_at.desc())).all()
    return files


@router.post("/", response_model=UploadedFileResponse, status_code=201)
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    name = file.filename or ""
    suffix = Path(name).suffix.lower()
    if suffix not in {".pdf", ".txt"}:
        raise HTTPException(400, "Only PDF and TXT files are supported")
    if file.content_type not in {"application/pdf", "text/plain"}:
        raise HTTPException(400, "Unsupported or invalid MIME type")
    content = await file.read()
    if not content:
        raise HTTPException(400, "The uploaded file is empty")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, "File exceeds the 10 MB size limit")

    try:
        if suffix == ".pdf":
            document = pymupdf.open(stream=content, filetype="pdf")
            extracted = "\n".join(page.get_text() for page in document)
            document.close()
        else:
            extracted = content.decode("utf-8")
    except Exception as exc:
        raise HTTPException(400, "The file is corrupted or could not be read") from exc
    if not extracted.strip():
        raise HTTPException(400, "No readable text was found in the file")

    storage_name = f"{uuid4().hex}{suffix}"
    storage_path = UPLOAD_DIR / storage_name
    storage_path.write_bytes(content)
    record = UploadedFile(
        owner_id=user.id,
        title=Path(name).stem,
        original_name=name,
        mime_type=file.content_type,
        size_bytes=len(content),
        storage_path=str(storage_path),
        extracted_text=extracted,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.patch("/{file_id}/group", response_model=UploadedFileResponse)
def move_file_to_group(
    file_id: int,
    payload: MoveFileGroupRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.scalar(select(UploadedFile).where(
        UploadedFile.id == file_id,
        UploadedFile.owner_id == user.id,
    ))
    if not record:
        raise HTTPException(status_code=404, detail="File not found")
    if payload.group_id is not None:
        group = db.scalar(select(LearningGroup).where(
            LearningGroup.id == payload.group_id,
            LearningGroup.owner_id == user.id,
        ))
        if not group:
            raise HTTPException(status_code=404, detail="Learning group not found")
    record.group_id = payload.group_id
    db.commit()
    db.refresh(record)
    return record


@router.patch("/{file_id}", response_model=UploadedFileResponse)
def rename_file(file_id: int, payload: RenameFileRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.get(UploadedFile, file_id)
    if not record or record.owner_id != user.id:
        raise HTTPException(status_code=404, detail="File not found")
    record.title = payload.title.strip()
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{file_id}", response_model=MessageResponse)
def delete_file(file_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.get(UploadedFile, file_id)
    if not record or record.owner_id != user.id:
        raise HTTPException(status_code=404, detail="File not found")
    try:
        Path(record.storage_path).unlink(missing_ok=True)
    finally:
        db.delete(record)
        db.commit()
    return {"message": "File deleted"}
