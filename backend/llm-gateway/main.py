"""
Enterprise GenAI Platform - LLM Gateway Service
Central orchestrator: routes requests through Guardrails → RAG → LLM → Guardrails.
Supports SSE streaming for token-by-token delivery.
"""

import os
import sys
import time
import uuid
import json
import asyncio
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared_utils.logger import get_logger
from shared_utils.auth import get_current_user, create_access_token
from shared_utils.database import get_pg_pool, close_pg_pool, get_redis_client, close_redis_client
from shared_utils.models import (
    ChatRequest,
    ChatResponse,
    ChatMessage,
    ChatStreamChunk,
    RetrievedChunk,
    TokenRequest,
    TokenResponse,
    HealthResponse,
)

logger = get_logger(__name__, "llm-gateway")

# Service URLs
GUARDRAILS_URL = os.getenv("GUARDRAILS_SERVICE_URL", "http://guardrails-service:8001")
RAG_URL = os.getenv("RAG_SERVICE_URL", "http://rag-service:8002")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "ollama")
OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "http://ollama:11434/v1")
DEFAULT_MODEL = os.getenv("OPENAI_MODEL_NAME", "llama3.2")
DEFAULT_MAX_TOKENS = int(os.getenv("OPENAI_MAX_TOKENS", "4096"))
DEFAULT_TEMPERATURE = float(os.getenv("OPENAI_TEMPERATURE", "0.7"))


# ============================================================
# Orchestration Logic
# ============================================================

async def call_guardrails(text: str, direction: str = "input") -> dict:
    """Call the guardrails service for input/output validation."""
    endpoint = "validate-input" if direction == "input" else "validate-output"
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.post(
                f"{GUARDRAILS_URL}/{endpoint}",
                json={"text": text},
            )
            if response.status_code == 200:
                return response.json()
            logger.warning(f"Guardrails {direction} returned {response.status_code}")
            return {"is_safe": True, "violations": []}
        except Exception as e:
            logger.error(f"Guardrails service error: {e}")
            # Fail-open: if guardrails service is down, allow through
            return {"is_safe": True, "violations": [], "error": str(e)}


async def call_rag(query: str, top_k: int = 5) -> List[dict]:
    """Call the RAG service for context retrieval."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                f"{RAG_URL}/query",
                json={"query": query, "top_k": top_k},
            )
            if response.status_code == 200:
                data = response.json()
                return data.get("chunks", [])
            logger.warning(f"RAG service returned {response.status_code}")
            return []
        except Exception as e:
            logger.error(f"RAG service error: {e}")
            return []


def build_prompt_with_context(user_message: str, rag_chunks: List[dict], history: List[dict] = None) -> List[dict]:
    """Build the messages array for the LLM call, injecting RAG context."""
    messages = []

    # System prompt
    system_content = (
        "You are an intelligent AI assistant for an enterprise platform. "
        "Answer questions accurately and helpfully based on the provided context. "
        "If context is provided, use it to inform your answer. If the context doesn't "
        "contain relevant information, say so and answer based on your general knowledge."
    )

    if rag_chunks:
        context_text = "\n\n---\n\n".join([c.get("content", "") for c in rag_chunks])
        system_content += f"\n\n## Retrieved Context:\n{context_text}"

    messages.append({"role": "system", "content": system_content})

    # Conversation history
    if history:
        for msg in history[-10:]:  # Last 10 messages for context window
            messages.append({"role": msg["role"], "content": msg["content"]})

    # Current user message
    messages.append({"role": "user", "content": user_message})

    return messages


async def stream_llm_response(
    messages: List[dict],
    model: str,
    temperature: float,
    max_tokens: int,
):
    """Stream tokens from the OpenAI-compatible API."""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{OPENAI_API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": True,
            },
            timeout=120.0,
        )

        if response.status_code != 200:
            error_text = response.text
            logger.error(f"LLM API error {response.status_code}: {error_text}")
            yield f"Error: LLM API returned {response.status_code}"
            return

        async for line in response.aiter_lines():
            if line.startswith("data: "):
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    return
                try:
                    data = json.loads(data_str)
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        yield content
                except json.JSONDecodeError:
                    continue


async def call_llm_non_streaming(
    messages: List[dict],
    model: str,
    temperature: float,
    max_tokens: int,
) -> str:
    """Non-streaming LLM call, returns the full response."""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{OPENAI_API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            },
        )

        if response.status_code != 200:
            raise HTTPException(status_code=502, detail=f"LLM API error: {response.text}")

        data = response.json()
        return data["choices"][0]["message"]["content"]


# ============================================================
# Session Management
# ============================================================

async def get_or_create_session(session_id: Optional[str], user_id: str) -> str:
    """Get existing session or create a new one."""
    try:
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            if session_id:
                row = await conn.fetchrow(
                    "SELECT id FROM chat_sessions WHERE id = $1",
                    uuid.UUID(session_id),
                )
                if row:
                    return session_id

            # Create new session
            new_id = str(uuid.uuid4())
            await conn.execute(
                "INSERT INTO chat_sessions (id, user_id) VALUES ($1, $2)",
                uuid.UUID(new_id),
                user_id,
            )
            return new_id
    except Exception as e:
        logger.warning(f"Session management error: {e}")
        return session_id or str(uuid.uuid4())


async def save_message(session_id: str, role: str, content: str, **kwargs):
    """Persist a chat message."""
    try:
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO chat_messages (session_id, role, content, model_used, latency_ms, rag_context, guardrails_applied)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                uuid.UUID(session_id),
                role,
                content,
                kwargs.get("model_used"),
                kwargs.get("latency_ms"),
                kwargs.get("rag_context"),
                kwargs.get("guardrails_applied", False),
            )
    except Exception as e:
        logger.warning(f"Failed to save message: {e}")


async def get_chat_history(session_id: str, limit: int = 20) -> List[dict]:
    """Retrieve recent chat history for a session."""
    try:
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT role, content FROM chat_messages
                WHERE session_id = $1
                ORDER BY created_at DESC
                LIMIT $2
                """,
                uuid.UUID(session_id),
                limit,
            )
            return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]
    except Exception:
        return []


# ============================================================
# FastAPI Application
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await get_pg_pool()
        logger.info("LLM Gateway initialized")
    except Exception as e:
        logger.warning(f"DB init failed: {e}")
    yield
    await close_pg_pool()
    try:
        await close_redis_client()
    except Exception:
        pass


app = FastAPI(
    title="GenAI Platform - LLM Gateway",
    description="Central orchestrator connecting Guardrails, RAG, and LLM services",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    from datetime import datetime, timezone
    return HealthResponse(
        status="healthy",
        service="llm-gateway",
        timestamp=datetime.now(timezone.utc),
    )


@app.post("/auth/token", response_model=TokenResponse, tags=["Auth"])
async def login(request: TokenRequest):
    """Generate a JWT token for authentication."""
    # In production, validate against the users table with bcrypt
    # For now, accept any credentials in development mode
    if os.getenv("APP_ENV") == "development":
        token = create_access_token({"sub": request.username, "role": "user"})
        return TokenResponse(access_token=token, expires_in=3600)

    try:
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, username, hashed_password, role FROM users WHERE username = $1 AND is_active = TRUE",
                request.username,
            )
            if not row:
                raise HTTPException(status_code=401, detail="Invalid credentials")

            # Verify password
            import bcrypt
            if not bcrypt.checkpw(request.password.encode(), row["hashed_password"].encode()):
                raise HTTPException(status_code=401, detail="Invalid credentials")

            token = create_access_token({"sub": row["username"], "role": row["role"]})
            return TokenResponse(access_token=token, expires_in=3600)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Auth error: {e}")
        raise HTTPException(status_code=500, detail="Authentication service error")


@app.post("/chat", tags=["Chat"])
async def chat(
    request: ChatRequest,
    user: dict = Depends(get_current_user),
):
    """
    Main chat endpoint. Orchestrates:
    1. Input guardrails validation
    2. RAG context retrieval
    3. LLM call (streaming or non-streaming)
    4. Output guardrails validation
    5. Response delivery
    """
    start_time = time.time()
    model = request.model or DEFAULT_MODEL
    temperature = request.temperature or DEFAULT_TEMPERATURE
    max_tokens = request.max_tokens or DEFAULT_MAX_TOKENS
    user_id = user.get("sub", "anonymous")

    # Get or create session
    session_id = await get_or_create_session(request.session_id, user_id)

    # Step 1: Input Guardrails
    input_guardrails_result = None
    if request.enable_guardrails:
        input_guardrails_result = await call_guardrails(request.message, "input")
        if not input_guardrails_result.get("is_safe", True):
            violations = input_guardrails_result.get("violations", [])
            # Save the blocked message
            await save_message(session_id, "user", request.message, guardrails_applied=True)
            blocked_msg = "I cannot process this request. " + "; ".join(
                [v.get("description", "Policy violation") for v in violations]
            )
            await save_message(session_id, "assistant", blocked_msg, model_used=model, guardrails_applied=True)

            if request.stream:
                async def blocked_stream():
                    chunk = ChatStreamChunk(
                        session_id=session_id,
                        delta=blocked_msg,
                        done=True,
                        guardrails_applied=True,
                        latency_ms=(time.time() - start_time) * 1000,
                        model_used=model,
                    )
                    yield f"data: {chunk.model_dump_json()}\n\n"
                    yield "data: [DONE]\n\n"

                return StreamingResponse(blocked_stream(), media_type="text/event-stream")

            return ChatResponse(
                session_id=session_id,
                message=ChatMessage(role="assistant", content=blocked_msg),
                model_used=model,
                guardrails_applied=True,
                latency_ms=(time.time() - start_time) * 1000,
            )

    # Step 2: RAG Context Retrieval
    rag_chunks = []
    if request.enable_rag:
        rag_chunks = await call_rag(request.message, top_k=5)

    # Get conversation history
    history = await get_chat_history(session_id)

    # Build prompt
    messages = build_prompt_with_context(request.message, rag_chunks, history)

    # Save user message
    await save_message(session_id, "user", request.message)

    # Step 3 & 4: LLM Call + Output Guardrails
    if request.stream:
        # SSE Streaming response
        async def event_stream():
            full_response = ""
            first_chunk = True

            try:
                async for token in stream_llm_response(messages, model, temperature, max_tokens):
                    full_response += token
                    chunk_data = ChatStreamChunk(
                        session_id=session_id,
                        delta=token,
                        done=False,
                    )
                    if first_chunk and rag_chunks:
                        chunk_data.rag_context = [
                            RetrievedChunk(**c) if isinstance(c, dict) else c
                            for c in rag_chunks
                        ]
                        first_chunk = False
                    yield f"data: {chunk_data.model_dump_json()}\n\n"

                # Output guardrails on full response
                guardrails_applied = False
                if request.enable_guardrails and full_response:
                    output_check = await call_guardrails(full_response, "output")
                    guardrails_applied = not output_check.get("is_safe", True)

                elapsed = (time.time() - start_time) * 1000

                # Final chunk
                final = ChatStreamChunk(
                    session_id=session_id,
                    delta="",
                    done=True,
                    guardrails_applied=guardrails_applied,
                    latency_ms=elapsed,
                    model_used=model,
                )
                yield f"data: {final.model_dump_json()}\n\n"
                yield "data: [DONE]\n\n"

                # Save assistant response
                await save_message(
                    session_id,
                    "assistant",
                    full_response,
                    model_used=model,
                    latency_ms=int(elapsed),
                    rag_context=json.dumps([c if isinstance(c, dict) else c.dict() for c in rag_chunks]) if rag_chunks else None,
                    guardrails_applied=guardrails_applied,
                )

            except Exception as e:
                logger.error(f"Streaming error: {e}")
                error_chunk = ChatStreamChunk(
                    session_id=session_id,
                    delta=f"\n\n[Error: {str(e)}]",
                    done=True,
                    latency_ms=(time.time() - start_time) * 1000,
                )
                yield f"data: {error_chunk.model_dump_json()}\n\n"
                yield "data: [DONE]\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    else:
        # Non-streaming response
        try:
            response_text = await call_llm_non_streaming(messages, model, temperature, max_tokens)

            # Output guardrails
            guardrails_applied = False
            if request.enable_guardrails and response_text:
                output_check = await call_guardrails(response_text, "output")
                guardrails_applied = not output_check.get("is_safe", True)

            elapsed = (time.time() - start_time) * 1000

            # Save response
            await save_message(
                session_id,
                "assistant",
                response_text,
                model_used=model,
                latency_ms=int(elapsed),
                guardrails_applied=guardrails_applied,
            )

            rag_context_models = [
                RetrievedChunk(**c) if isinstance(c, dict) else c
                for c in rag_chunks
            ] if rag_chunks else None

            return ChatResponse(
                session_id=session_id,
                message=ChatMessage(role="assistant", content=response_text),
                model_used=model,
                rag_context=rag_context_models,
                guardrails_applied=guardrails_applied,
                latency_ms=elapsed,
            )

        except Exception as e:
            logger.error(f"Chat error: {e}")
            raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")


@app.get("/chat/sessions", tags=["Chat"])
async def list_sessions(user: dict = Depends(get_current_user)):
    """List chat sessions for the current user."""
    try:
        user_id = user.get("sub", "anonymous")
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT cs.id, cs.title, cs.created_at, cs.updated_at,
                       (SELECT content FROM chat_messages WHERE session_id = cs.id ORDER BY created_at DESC LIMIT 1) as last_message
                FROM chat_sessions cs
                WHERE cs.user_id = $1
                ORDER BY cs.updated_at DESC
                LIMIT 50
                """,
                user_id,
            )
        return {
            "sessions": [
                {
                    "id": str(row["id"]),
                    "title": row["title"],
                    "last_message": (row["last_message"] or "")[:100],
                    "created_at": row["created_at"].isoformat(),
                    "updated_at": row["updated_at"].isoformat(),
                }
                for row in rows
            ]
        }
    except Exception as e:
        logger.error(f"List sessions error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/chat/sessions/{session_id}/messages", tags=["Chat"])
async def get_session_messages(session_id: str, user: dict = Depends(get_current_user)):
    """Get all messages for a session."""
    try:
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, role, content, model_used, latency_ms, rag_context, guardrails_applied, created_at
                FROM chat_messages
                WHERE session_id = $1
                ORDER BY created_at ASC
                """,
                uuid.UUID(session_id),
            )
        return {
            "session_id": session_id,
            "messages": [
                {
                    "id": str(row["id"]),
                    "role": row["role"],
                    "content": row["content"],
                    "model_used": row["model_used"],
                    "latency_ms": row["latency_ms"],
                    "rag_context": row["rag_context"],
                    "guardrails_applied": row["guardrails_applied"],
                    "created_at": row["created_at"].isoformat(),
                }
                for row in rows
            ],
        }
    except Exception as e:
        logger.error(f"Get messages error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("LLM_GATEWAY_PORT", "8000")),
        reload=os.getenv("APP_ENV") == "development",
    )
