# Switch to Open Source LLM (Ollama)

This plan outlines replacing the OpenAI dependency with a fully local, open-source LLM instance running within your Docker environment.

## Goal
Remove the requirement for an `OPENAI_API_KEY` by deploying [Ollama](https://ollama.com/) locally to serve models like `llama3.2` or `mistral` via an OpenAI-compatible endpoint.

## Proposed Changes

### 1. Update Infrastructure (`docker-compose.yml`)
- **[MODIFY]** `docker-compose.yml`:
  - Add an `ollama` service using the `ollama/ollama` Docker image.
  - Expose port `11434`.
  - Add an `ollama-pull` sidecar service that automatically downloads the lightweight `llama3.2` model on startup so you don't have to do it manually.
  - Update the `llm-gateway` to wait for the Ollama service.

### 2. Update Configuration (`.env`)
- **[MODIFY]** `.env`:
  - Change `OPENAI_API_BASE` to `http://ollama:11434/v1` (Ollama provides native OpenAI compatibility).
  - Change `OPENAI_MODEL_NAME` to `llama3.2` (a fast, lightweight open-source model).
  - Set `OPENAI_API_KEY` to `ollama` (the value doesn't matter, but it shouldn't be empty).

### 3. Update Frontend Models (`settings-panel.component.ts`)
- **[MODIFY]** Frontend Dropdown:
  - Update the Angular settings panel dropdown to display open-source models: `llama3.2`, `mistral`, `gemma2`, etc.
  
### 4. Update Backend Defaults (`llm-gateway/main.py`)
- **[MODIFY]** `llm-gateway`:
  - Change the fallback model string from `gpt-4o-mini` to `llama3.2` so the system works correctly out-of-the-box.

## User Review Required

> [!IMPORTANT]  
> **Model Selection**: This plan proposes using `llama3.2` because it's lightweight (approx. 2GB) and performs very quickly on standard hardware. If you prefer a larger model like `mistral` or `llama3`, the download will take longer and it will require more RAM (8GB+). Let me know if you want a different default model!
> 
> **Hardware**: Running LLMs locally is resource-intensive. Your machine will handle the generation entirely on its own CPU/GPU.

## Verification Plan
1. Restart the containers with `docker-compose up -d --build`.
2. Wait for the `ollama-pull` container to finish downloading the model.
3. Open the UI and send a message. The `llm-gateway` will correctly route the OpenAI-compatible HTTP requests to the local Ollama container.
