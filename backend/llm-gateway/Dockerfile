FROM python:3.11-slim

WORKDIR /app

COPY shared-utils/ /app/shared_utils/

COPY llm-gateway/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY llm-gateway/ .

ENV SERVICE_NAME=llm-gateway
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
