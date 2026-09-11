import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.deps import get_current_user
from app.services.rag import answer_question

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _accessible_document_ids(db: Session, user: models.User, requested_ids):
    """Filters requested document ids down to ones the user may access
    (owned, or explicitly shared), enforcing document-level access control.
    If no ids are requested, defaults to all accessible READY documents."""
    query = db.query(models.Document).filter(
        (models.Document.owner_id == user.id) | (models.Document.is_shared == True)  # noqa: E712
    ).filter(models.Document.status == "ready")

    if requested_ids:
        query = query.filter(models.Document.id.in_(requested_ids))

    accessible = query.all()
    if requested_ids:
        accessible_ids = {d.id for d in accessible}
        forbidden = set(requested_ids) - accessible_ids
        if forbidden:
            raise HTTPException(status_code=403, detail=f"No access to document ids: {sorted(forbidden)}")

    return [d.id for d in accessible]


@router.post("/ask", response_model=schemas.AskResponse)
def ask(
    payload: schemas.AskRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc_ids = _accessible_document_ids(db, current_user, payload.document_ids)
    if not doc_ids:
        raise HTTPException(
            status_code=400,
            detail="No ready/accessible documents found. Upload a document and wait for processing to complete.",
        )

    # Get or create the conversation
    if payload.conversation_id:
        conversation = (
            db.query(models.Conversation)
            .filter(models.Conversation.id == payload.conversation_id, models.Conversation.user_id == current_user.id)
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = models.Conversation(
            user_id=current_user.id,
            title=payload.question[:80],
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    result = answer_question(db, doc_ids, payload.question, top_k=payload.top_k)

    # Persist both turns for conversation history
    db.add(models.Message(conversation_id=conversation.id, role="user", content=payload.question))
    db.add(models.Message(
        conversation_id=conversation.id,
        role="assistant",
        content=result["answer"],
        sources_json=json.dumps(result["sources"]),
    ))
    db.commit()

    return schemas.AskResponse(
        answer=result["answer"],
        sources=result["sources"],
        conversation_id=conversation.id,
        fallback_used=result["fallback_used"],
    )


@router.get("/conversations", response_model=list[schemas.ConversationOut])
def list_conversations(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    convos = (
        db.query(models.Conversation)
        .filter(models.Conversation.user_id == current_user.id)
        .order_by(models.Conversation.created_at.desc())
        .all()
    )
    return [_serialize_conversation(c) for c in convos]


@router.get("/conversations/{conversation_id}", response_model=schemas.ConversationOut)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    convo = (
        db.query(models.Conversation)
        .filter(models.Conversation.id == conversation_id, models.Conversation.user_id == current_user.id)
        .first()
    )
    if convo is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return _serialize_conversation(convo)


def _serialize_conversation(convo: models.Conversation) -> schemas.ConversationOut:
    messages = []
    for m in sorted(convo.messages, key=lambda x: x.id):
        sources = json.loads(m.sources_json) if m.sources_json else None
        messages.append(schemas.MessageOut(
            id=m.id, role=m.role, content=m.content, sources=sources, created_at=m.created_at,
        ))
    return schemas.ConversationOut(
        id=convo.id, title=convo.title, created_at=convo.created_at, messages=messages,
    )
