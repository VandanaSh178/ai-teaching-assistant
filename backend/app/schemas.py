from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional
import datetime


# ---------- Auth ----------
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: Optional[str] = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Documents ----------
class DocumentOut(BaseModel):
    id: int
    filename: str
    num_pages: int
    num_chunks: int
    status: str
    error_message: Optional[str] = None
    is_shared: bool
    created_at: datetime.datetime

    class Config:
        from_attributes = True


# ---------- Chat / RAG ----------
class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    document_ids: Optional[List[int]] = None  # restrict search to specific docs; None = all accessible docs
    conversation_id: Optional[int] = Field(default=None, gt=0)
    top_k: int = Field(default=5, ge=1, le=20)


class SourceCitation(BaseModel):
    document_id: int
    filename: str
    page_number: Optional[int] = None
    chunk_index: int
    snippet: str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: List[SourceCitation]
    conversation_id: int
    fallback_used: bool = False


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    sources: Optional[List[SourceCitation]] = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True


class ConversationOut(BaseModel):
    id: int
    title: str
    created_at: datetime.datetime
    messages: List[MessageOut] = []

    class Config:
        from_attributes = True
