"""
Enterprise GenAI Platform - Shared Pydantic Models
Common request/response schemas used across microservices.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ============================================================
# Health Check
# ============================================================
class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str
    version: str = "1.0.0"
    timestamp: datetime


# ============================================================
# Authentication
# ============================================================
class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


# ============================================================
# Embedding Service Models
# ============================================================
class EmbeddingRequest(BaseModel):
    texts: List[str] = Field(..., min_length=1, description="List of texts to embed")
    model: Optional[str] = Field(None, description="Override embedding model name")


class EmbeddingResponse(BaseModel):
    embeddings: List[List[float]]
    model: str
    dimension: int
    count: int


# ============================================================
# Guardrails Service Models
# ============================================================
class GuardrailRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Text to validate")
    session_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class ViolationDetail(BaseModel):
    rule: str
    description: str
    severity: str  # low, medium, high, critical
    matched_content: Optional[str] = None


class GuardrailResponse(BaseModel):
    is_safe: bool
    original_text: str
    sanitized_text: Optional[str] = None
    violations: List[ViolationDetail] = []
    processing_time_ms: float


# ============================================================
# RAG Service Models
# ============================================================
class IngestRequest(BaseModel):
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None


class IngestResponse(BaseModel):
    document_id: str
    filename: str
    chunk_count: int
    status: str
    message: str


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: Optional[int] = Field(5, ge=1, le=50)
    filters: Optional[Dict[str, Any]] = None


class RetrievedChunk(BaseModel):
    content: str
    score: float
    document_id: str
    chunk_index: int
    metadata: Dict[str, Any] = {}


class QueryResponse(BaseModel):
    query: str
    chunks: List[RetrievedChunk]
    total_results: int


# ============================================================
# LLM Gateway / Chat Models
# ============================================================
class ChatMessage(BaseModel):
    role: str  # user, assistant, system
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: Optional[str] = None
    model: Optional[str] = None
    enable_rag: bool = True
    enable_guardrails: bool = True
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(None, ge=1, le=8192)
    stream: bool = True


class ChatResponse(BaseModel):
    session_id: str
    message: ChatMessage
    model_used: str
    rag_context: Optional[List[RetrievedChunk]] = None
    guardrails_applied: bool
    latency_ms: float
    tokens_used: Optional[int] = None


class ChatStreamChunk(BaseModel):
    session_id: str
    delta: str
    done: bool = False
    rag_context: Optional[List[RetrievedChunk]] = None
    guardrails_applied: Optional[bool] = None
    latency_ms: Optional[float] = None
    model_used: Optional[str] = None
