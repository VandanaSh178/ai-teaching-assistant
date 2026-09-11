import os
import shutil
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.deps import get_current_user, get_owned_document
from app.services.rag import ingest_document
from app.services import vector_store
from app.config import get_settings

router = APIRouter(prefix="/api/documents", tags=["documents"])
settings = get_settings()
os.makedirs(settings.upload_dir, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf"}


@router.post("/upload", response_model=schemas.DocumentOut, status_code=201)
def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only PDF files are currently supported")

    safe_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = os.path.join(settings.upload_dir, safe_name)

    with open(stored_path, "wb") as out_file:
        shutil.copyfileobj(file.file, out_file)

    document = models.Document(
        owner_id=current_user.id,
        filename=file.filename,
        stored_path=stored_path,
        status="processing",
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    # Run the heavy ingestion pipeline (extraction/chunking/embedding) in the
    # background so the upload endpoint returns immediately.
    background_tasks.add_task(_ingest_in_background, document.id)

    return document


def _ingest_in_background(document_id: int):
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        document = db.query(models.Document).filter(models.Document.id == document_id).first()
        if document:
            ingest_document(db, document)
    finally:
        db.close()


@router.get("/", response_model=list[schemas.DocumentOut])
def list_documents(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Returns documents the user owns, plus any documents shared with all users."""
    docs = (
        db.query(models.Document)
        .filter(
            (models.Document.owner_id == current_user.id) | (models.Document.is_shared == True)  # noqa: E712
        )
        .order_by(models.Document.created_at.desc())
        .all()
    )
    return docs


@router.get("/{document_id}", response_model=schemas.DocumentOut)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    return get_owned_document(document_id, db, current_user)


@router.patch("/{document_id}/share", response_model=schemas.DocumentOut)
def toggle_share(
    document_id: int,
    is_shared: bool,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = db.query(models.Document).filter(models.Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the owner can change sharing settings")
    doc.is_shared = is_shared
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = db.query(models.Document).filter(models.Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the owner can delete this document")

    if os.path.exists(doc.stored_path):
        os.remove(doc.stored_path)
    vector_store.delete_index(doc.id)

    db.delete(doc)
    db.commit()
    return None
