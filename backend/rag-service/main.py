"""
Enterprise GenAI Platform - RAG Service
Document ingestion, chunking, embedding, storage, and semantic retrieval.
"""

import os
import sys
import time
import uuid
import json
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

import httpx
import uvicorn
from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, Form
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared_utils.logger import get_logger
from shared_utils.auth import get_current_user
from shared_utils.database import get_pg_pool, close_pg_pool, get_redis_client, close_redis_client
from shared_utils.models import (
    IngestResponse,
    QueryRequest,
    QueryResponse,
    RetrievedChunk,
    HealthResponse,
)

logger = get_logger(__name__, "rag-service")

EMBEDDING_SERVICE_URL = os.getenv("EMBEDDING_SERVICE_URL", "http://embedding-service:8003")
CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "512"))
CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "50"))
TOP_K = int(os.getenv("RAG_TOP_K", "5"))


# ============================================================
# Text Processing
# ============================================================

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Split text into overlapping chunks using character-based splitting."""
    if not text.strip():
        return []

    chunks = []
    # First split by paragraphs to preserve context
    paragraphs = text.split("\n\n")
    current_chunk = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current_chunk) + len(para) + 2 <= chunk_size:
            current_chunk += ("\n\n" + para) if current_chunk else para
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            # If a single paragraph is bigger than chunk_size, split it by sentences
            if len(para) > chunk_size:
                sentences = para.replace(". ", ".\n").split("\n")
                current_chunk = ""
                for sentence in sentences:
                    if len(current_chunk) + len(sentence) + 1 <= chunk_size:
                        current_chunk += (" " + sentence) if current_chunk else sentence
                    else:
                        if current_chunk:
                            chunks.append(current_chunk.strip())
                        current_chunk = sentence
            else:
                current_chunk = para

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    # Apply overlap: prepend tail of previous chunk to next chunk
    if overlap > 0 and len(chunks) > 1:
        overlapped = [chunks[0]]
        for i in range(1, len(chunks)):
            prev_tail = chunks[i - 1][-overlap:]
            overlapped.append(prev_tail + " " + chunks[i])
        chunks = overlapped

    return chunks


async def get_embeddings(texts: List[str]) -> List[List[float]]:
    """Call the embedding service to generate vectors."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{EMBEDDING_SERVICE_URL}/generate-embeddings",
            json={"texts": texts},
        )
        if response.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"Embedding service error: {response.text}",
            )
        data = response.json()
        return data["embeddings"]


# ============================================================
# FastAPI Application
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB pool on startup."""
    try:
        await get_pg_pool()
        logger.info("RAG service initialized with DB pool")
    except Exception as e:
        logger.warning(f"DB pool init failed (may not be ready yet): {e}")
    yield
    await close_pg_pool()
    try:
        await close_redis_client()
    except Exception:
        pass
    logger.info("RAG service shut down")


app = FastAPI(
    title="GenAI Platform - RAG Service",
    description="Document ingestion & semantic retrieval orchestration",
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
        service="rag-service",
        timestamp=datetime.now(timezone.utc),
    )


@app.post("/ingest-documents", response_model=IngestResponse, tags=["RAG"])
async def ingest_documents(
    file: UploadFile = File(...),
    chunk_size: Optional[int] = Form(None),
    chunk_overlap: Optional[int] = Form(None),
    user: dict = Depends(get_current_user),
):
    """
    Ingest a document: read, chunk, embed, and store in pgvector.
    Supports .txt, .md, .pdf (text extraction), and .json files.
    """
    start_time = time.time()
    doc_id = str(uuid.uuid4())
    effective_chunk_size = chunk_size or CHUNK_SIZE
    effective_overlap = chunk_overlap or CHUNK_OVERLAP

    try:
        # Read file content
        content = await file.read()
        text = ""

        if file.filename.endswith((".txt", ".md")):
            text = content.decode("utf-8", errors="ignore")
        elif file.filename.endswith(".json"):
            data = json.loads(content.decode("utf-8"))
            text = json.dumps(data, indent=2) if isinstance(data, dict) else str(data)
        elif file.filename.endswith(".pdf"):
            # Basic PDF text extraction
            try:
                import fitz  # PyMuPDF
                doc = fitz.open(stream=content, filetype="pdf")
                text = "\n\n".join([page.get_text() for page in doc])
                doc.close()
            except ImportError:
                text = content.decode("utf-8", errors="ignore")
        else:
            text = content.decode("utf-8", errors="ignore")

        if not text.strip():
            raise HTTPException(status_code=400, detail="Document is empty or unreadable")

        # Chunk the text
        chunks = chunk_text(text, effective_chunk_size, effective_overlap)
        if not chunks:
            raise HTTPException(status_code=400, detail="No chunks generated from document")

        logger.info(f"Document '{file.filename}' split into {len(chunks)} chunks")

        # Generate embeddings
        embeddings = await get_embeddings(chunks)

        # Store in PostgreSQL
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            # Insert document record
            await conn.execute(
                """
                INSERT INTO documents (id, filename, file_type, file_size_bytes, chunk_count, status, metadata)
                VALUES ($1, $2, $3, $4, $5, 'completed', $6)
                """,
                uuid.UUID(doc_id),
                file.filename,
                file.content_type or "text/plain",
                len(content),
                len(chunks),
                json.dumps({"chunk_size": effective_chunk_size, "overlap": effective_overlap}),
            )

            # Insert chunks with embeddings
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                embedding_str = "[" + ",".join(str(v) for v in embedding) + "]"
                await conn.execute(
                    """
                    INSERT INTO document_embeddings (document_id, chunk_index, content, embedding, metadata)
                    VALUES ($1, $2, $3, $4::vector, $5)
                    """,
                    uuid.UUID(doc_id),
                    i,
                    chunk,
                    embedding_str,
                    json.dumps({"filename": file.filename, "chunk_size": effective_chunk_size}),
                )

        elapsed = (time.time() - start_time) * 1000
        logger.info(f"Ingested '{file.filename}' ({len(chunks)} chunks) in {elapsed:.0f}ms")

        return IngestResponse(
            document_id=doc_id,
            filename=file.filename,
            chunk_count=len(chunks),
            status="completed",
            message=f"Successfully ingested {len(chunks)} chunks in {elapsed:.0f}ms",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ingestion failed for '{file.filename}': {e}")
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@app.post("/query", response_model=QueryResponse, tags=["RAG"])
async def query_documents(
    request: QueryRequest,
    user: dict = Depends(get_current_user),
):
    """
    Semantic search: embed the query, perform cosine similarity search in pgvector.
    """
    start_time = time.time()
    top_k = request.top_k or TOP_K

    try:
        # Check Redis cache first
        cache_key = None
        try:
            redis = await get_redis_client()
            cache_key = f"rag:query:{hash(request.query)}:k{top_k}"
            cached = await redis.get(cache_key)
            if cached:
                logger.info("Cache hit for query")
                data = json.loads(cached)
                return QueryResponse(**data)
        except Exception:
            pass  # Redis is non-critical

        # Generate query embedding
        query_embeddings = await get_embeddings([request.query])
        query_embedding = query_embeddings[0]

        # Semantic search in pgvector
        embedding_str = "[" + ",".join(str(v) for v in query_embedding) + "]"

        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                    de.content,
                    de.document_id,
                    de.chunk_index,
                    de.metadata,
                    1 - (de.embedding <=> $1::vector) AS score
                FROM document_embeddings de
                ORDER BY de.embedding <=> $1::vector
                LIMIT $2
                """,
                embedding_str,
                top_k,
            )

        chunks = [
            RetrievedChunk(
                content=row["content"],
                score=float(row["score"]),
                document_id=str(row["document_id"]),
                chunk_index=row["chunk_index"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else {},
            )
            for row in rows
        ]

        result = QueryResponse(
            query=request.query,
            chunks=chunks,
            total_results=len(chunks),
        )

        # Cache the result
        if cache_key:
            try:
                redis = await get_redis_client()
                await redis.setex(cache_key, 300, result.model_dump_json())
            except Exception:
                pass

        elapsed = (time.time() - start_time) * 1000
        logger.info(f"Query returned {len(chunks)} results in {elapsed:.0f}ms")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Query failed: {e}")
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@app.get("/documents", tags=["RAG"])
async def list_documents(user: dict = Depends(get_current_user)):
    """List all ingested documents."""
    try:
        pool = await get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, filename, file_type, file_size_bytes, chunk_count, status, created_at FROM documents ORDER BY created_at DESC"
            )
        return {
            "documents": [
                {
                    "id": str(row["id"]),
                    "filename": row["filename"],
                    "file_type": row["file_type"],
                    "file_size_bytes": row["file_size_bytes"],
                    "chunk_count": row["chunk_count"],
                    "status": row["status"],
                    "created_at": row["created_at"].isoformat(),
                }
                for row in rows
            ]
        }
    except Exception as e:
        logger.error(f"Failed to list documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("RAG_SERVICE_PORT", "8002")),
        reload=os.getenv("APP_ENV") == "development",
    )
