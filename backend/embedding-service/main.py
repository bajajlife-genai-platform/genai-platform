"""
Enterprise GenAI Platform - Embedding Service
Microservice for generating text embeddings using SentenceTransformers or OpenAI.
"""

import os
import sys
import time
from contextlib import asynccontextmanager
from typing import List

import uvicorn
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware

# Add shared-utils to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared_utils.logger import get_logger
from shared_utils.auth import get_current_user
from shared_utils.models import EmbeddingRequest, EmbeddingResponse, HealthResponse

logger = get_logger(__name__, "embedding-service")

# ============================================================
# Embedding Engine
# ============================================================

class EmbeddingEngine:
    """Manages embedding model loading and inference."""

    def __init__(self):
        self.model = None
        self.model_name = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
        self.provider = os.getenv("EMBEDDING_PROVIDER", "sentence-transformers")
        self.dimension = int(os.getenv("EMBEDDING_DIMENSION", "384"))

    async def initialize(self):
        """Load the embedding model."""
        if self.provider == "sentence-transformers":
            try:
                from sentence_transformers import SentenceTransformer
                import torch

                device = "cuda" if torch.cuda.is_available() else "cpu"
                logger.info(f"Loading SentenceTransformer model '{self.model_name}' on {device}")
                self.model = SentenceTransformer(self.model_name, device=device)
                self.dimension = self.model.get_sentence_embedding_dimension()
                logger.info(f"Model loaded. Dimension: {self.dimension}, Device: {device}")
            except Exception as e:
                logger.error(f"Failed to load SentenceTransformer model: {e}")
                raise
        elif self.provider == "openai":
            logger.info("Using OpenAI embeddings — no local model loaded.")
        else:
            raise ValueError(f"Unsupported embedding provider: {self.provider}")

    async def generate(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a list of texts."""
        if self.provider == "sentence-transformers":
            if self.model is None:
                raise RuntimeError("Embedding model not initialized")
            embeddings = self.model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
            return embeddings.tolist()

        elif self.provider == "openai":
            import openai
            client = openai.OpenAI(
                api_key=os.getenv("OPENAI_API_KEY"),
                base_url=os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1"),
            )
            response = client.embeddings.create(
                input=texts,
                model=self.model_name,
            )
            return [item.embedding for item in response.data]

        raise ValueError(f"Unsupported provider: {self.provider}")


engine = EmbeddingEngine()


# ============================================================
# FastAPI Application
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: load model on startup."""
    await engine.initialize()
    yield
    logger.info("Embedding service shutting down")


app = FastAPI(
    title="GenAI Platform - Embedding Service",
    description="Microservice for generating text embeddings",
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
        service="embedding-service",
        timestamp=datetime.now(timezone.utc),
    )


@app.post("/generate-embeddings", response_model=EmbeddingResponse, tags=["Embeddings"])
async def generate_embeddings(
    request: EmbeddingRequest,
    user: dict = Depends(get_current_user),
):
    """Generate embeddings for a batch of text inputs."""
    start_time = time.time()

    if not request.texts:
        raise HTTPException(status_code=400, detail="No texts provided")

    if len(request.texts) > 256:
        raise HTTPException(status_code=400, detail="Maximum 256 texts per batch")

    try:
        embeddings = await engine.generate(request.texts)
        elapsed = (time.time() - start_time) * 1000

        logger.info(f"Generated {len(embeddings)} embeddings in {elapsed:.1f}ms")

        return EmbeddingResponse(
            embeddings=embeddings,
            model=engine.model_name,
            dimension=engine.dimension,
            count=len(embeddings),
        )
    except Exception as e:
        logger.error(f"Embedding generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Embedding generation failed: {str(e)}")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("EMBEDDING_SERVICE_PORT", "8003")),
        reload=os.getenv("APP_ENV") == "development",
    )
