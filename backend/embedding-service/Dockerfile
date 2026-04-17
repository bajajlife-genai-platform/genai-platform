FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy shared utilities
COPY shared-utils/ /app/shared_utils/

# Copy service files
COPY embedding-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY embedding-service/ .

# Pre-download the model during build
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')" || true

ENV SERVICE_NAME=embedding-service
ENV PYTHONUNBUFFERED=1

EXPOSE 8003

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
