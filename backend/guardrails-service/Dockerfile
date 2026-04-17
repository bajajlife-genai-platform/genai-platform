FROM python:3.11-slim

WORKDIR /app

COPY shared-utils/ /app/shared_utils/

COPY guardrails-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY guardrails-service/ .

ENV SERVICE_NAME=guardrails-service
ENV PYTHONUNBUFFERED=1

EXPOSE 8001

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
