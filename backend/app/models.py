import re
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, field_validator
from app.config import settings
from app.sanitizer import sanitize_text, validate_prompt_length

SESSION_ID_PATTERN = re.compile(r"[^a-zA-Z0-9_\-\.]")


def _clean_session_id(v: Optional[str]) -> Optional[str]:
    if not v:
        return None
    clean = SESSION_ID_PATTERN.sub("", str(v).strip())
    return clean[:64] if clean else None


class ChatMessage(BaseModel):
    role: str = Field(..., description="Role: 'user' or 'assistant'")
    content: str = Field(..., description="Message text")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        clean = (v or "").strip().lower()
        return clean if clean in {"user", "assistant"} else "user"

    @field_validator("content")
    @classmethod
    def sanitize_message_content(cls, v: str) -> str:
        return sanitize_text(v, max_length=2000, strip_all_html=True)


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Student question or query")
    session_id: Optional[str] = Field(None, description="Optional session or conversation ID")
    history: Optional[List[ChatMessage]] = Field(default=[], max_length=10, description="Recent conversation turns (capped at 10)")

    @field_validator("query")
    @classmethod
    def validate_and_sanitize_query(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Query parameter cannot be empty.")

        max_len = settings.MAX_PROMPT_LENGTH
        validate_prompt_length(v.strip(), max_length=max_len)

        cleaned = sanitize_text(v, max_length=max_len, strip_all_html=True)
        if not cleaned:
            raise ValueError("Query cannot be empty after stripping unsafe HTML tags.")
        return cleaned

    @field_validator("session_id")
    @classmethod
    def sanitize_session_id(cls, v: Optional[str]) -> Optional[str]:
        return _clean_session_id(v)

    @field_validator("history")
    @classmethod
    def limit_history_turns(cls, v: Optional[List[ChatMessage]]) -> List[ChatMessage]:
        if not v:
            return []
        return v[-settings.MAX_HISTORY_TURNS :]


class SourceCitation(BaseModel):
    document: str
    chunk_id: str
    similarity: float
    snippet: str


class DepartmentInfo(BaseModel):
    id: str
    name: str
    location: str
    email: Optional[str] = None
    phone: Optional[str] = None
    hours: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    is_fallback: bool
    routed_department: Optional[DepartmentInfo] = None
    sources: List[SourceCitation] = []
    model_used: str


class UploadResponse(BaseModel):
    filename: str
    file_type: str
    chunks_added: int
    total_chunks: int
    message: str


class DocumentInfo(BaseModel):
    source_name: str
    chunk_count: int


class KnowledgeBaseStats(BaseModel):
    total_chunks: int
    unique_documents: int
    documents: List[DocumentInfo]
    collection_name: str
    embedding_provider: str
    llm_model: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    llm_configured: bool
    llm_model: str
    total_knowledge_chunks: int
    developed_by: str = "AIR Society, University of Kamalia (President: Abdullah Shami | VP: Asad Kamal)"


class FeedbackRequest(BaseModel):
    session_id: Optional[str] = None
    query: Optional[str] = None
    rating: int = Field(default=5, ge=1, le=5, description="1 to 5 star rating")
    is_resolved: bool = Field(..., description="Whether the student's problem was resolved")
    feedback_text: Optional[str] = Field(default=None, description="Optional student comment or issue reason")

    @field_validator("query")
    @classmethod
    def sanitize_feedback_query(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_length=1000, strip_all_html=True) if v else None

    @field_validator("feedback_text")
    @classmethod
    def sanitize_feedback_comment(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_length=2000, strip_all_html=True) if v else None

    @field_validator("session_id")
    @classmethod
    def sanitize_feedback_session_id(cls, v: Optional[str]) -> Optional[str]:
        return _clean_session_id(v)


class ActionResolveRequest(BaseModel):
    action_note: Optional[str] = Field(default="Knowledge updated / Action taken", description="Admin note on resolution")

    @field_validator("action_note")
    @classmethod
    def sanitize_action_note(cls, v: Optional[str]) -> str:
        if not v:
            return "Knowledge updated / Action taken"
        return sanitize_text(v, max_length=1000, strip_all_html=True)


class PersonaConfigRequest(BaseModel):
    bot_name: Optional[str] = Field(default=None, max_length=80)
    university_name: Optional[str] = Field(default=None, max_length=120)
    tone: Literal["empathetic", "academic", "concise", "custom"] = "empathetic"
    response_length: Literal["concise", "balanced", "detailed"] = "balanced"
    strictness: Literal["conversational", "guided", "strict"] = "conversational"
    greeting: Optional[str] = Field(default=None, max_length=500)
    fallback_message: Optional[str] = Field(default=None, max_length=500)
    custom_system_prompt: Optional[str] = Field(default="", max_length=2000)

    @field_validator("bot_name", "university_name", "greeting", "fallback_message", "custom_system_prompt")
    @classmethod
    def sanitize_persona_text(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_text(v, max_length=2000, strip_all_html=True) if v is not None else None


class DirectoryTestRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000, description="Query to test against department directory")

    @field_validator("query")
    @classmethod
    def sanitize_directory_query(cls, v: str) -> str:
        cleaned = sanitize_text(v, max_length=1000, strip_all_html=True)
        if not cleaned:
            raise ValueError("Query cannot be empty.")
        return cleaned
