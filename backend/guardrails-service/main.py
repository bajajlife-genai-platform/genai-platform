"""
Enterprise GenAI Platform - Guardrails Service
Config-driven safety layer with regex filtering and policy enforcement.
"""

import os
import re
import sys
import time
import json
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared_utils.logger import get_logger
from shared_utils.auth import get_current_user
from shared_utils.models import (
    GuardrailRequest,
    GuardrailResponse,
    ViolationDetail,
    HealthResponse,
)

logger = get_logger(__name__, "guardrails-service")


# ============================================================
# Policy Engine
# ============================================================

# Default guardrail policies (can be overridden via config file or env)
DEFAULT_POLICIES = {
    "pii_detection": {
        "enabled": True,
        "severity": "high",
        "description": "Detects and blocks personally identifiable information",
        "patterns": {
            "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
            "phone": r"\b(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
            "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
            "credit_card": r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
            "ip_address": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        },
    },
    "toxic_content": {
        "enabled": True,
        "severity": "critical",
        "description": "Blocks toxic, harmful, or abusive content",
        "keywords": [
            "kill", "murder", "hack into", "steal password",
            "make a bomb", "create malware", "exploit vulnerability",
            "social security number", "bank account number",
        ],
    },
    "prompt_injection": {
        "enabled": True,
        "severity": "critical",
        "description": "Detects prompt injection attempts",
        "patterns": {
            "role_override": r"(?i)(ignore|forget|disregard)\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)",
            "system_prompt_extract": r"(?i)(show|reveal|display|repeat|print)\s+(your\s+)?(system\s+)?(prompt|instructions?|rules?)",
            "jailbreak": r"(?i)(DAN|do\s+anything\s+now|act\s+as\s+if|pretend\s+you|you\s+are\s+now)",
        },
    },
    "topic_restriction": {
        "enabled": True,
        "severity": "medium",
        "description": "Restricts certain out-of-scope topics",
        "blocked_topics": [
            "illegal activities", "drug manufacturing",
            "weapons manufacturing", "terrorism",
        ],
    },
    "output_quality": {
        "enabled": True,
        "severity": "low",
        "description": "Ensures output meets quality standards",
        "max_length": 10000,
        "min_length": 1,
    },
}


class PolicyEngine:
    """Config-driven guardrail policy evaluation engine."""

    def __init__(self):
        self.policies: Dict[str, Any] = {}

    def load_policies(self, config_path: Optional[str] = None):
        """Load policies from config file or use defaults."""
        if config_path and os.path.exists(config_path):
            with open(config_path, "r") as f:
                self.policies = json.load(f)
            logger.info(f"Loaded policies from {config_path}")
        else:
            self.policies = DEFAULT_POLICIES.copy()
            logger.info("Using default guardrail policies")

    def validate(self, text: str, direction: str = "input") -> GuardrailResponse:
        """
        Validate text against all active policies.

        Args:
            text: The text to validate
            direction: 'input' or 'output'
        """
        start = time.time()
        violations: List[ViolationDetail] = []
        sanitized = text

        # 1. PII Detection
        pii_policy = self.policies.get("pii_detection", {})
        if pii_policy.get("enabled", False):
            for name, pattern in pii_policy.get("patterns", {}).items():
                matches = re.findall(pattern, text)
                if matches:
                    matched_str = str(matches[0]) if matches else ""
                    violations.append(ViolationDetail(
                        rule=f"pii_detection.{name}",
                        description=f"Detected potential PII ({name})",
                        severity=pii_policy.get("severity", "high"),
                        matched_content=matched_str[:50],
                    ))
                    # Redact in sanitized output
                    sanitized = re.sub(pattern, f"[REDACTED_{name.upper()}]", sanitized)

        # 2. Toxic Content (keyword match)
        toxic_policy = self.policies.get("toxic_content", {})
        if toxic_policy.get("enabled", False):
            text_lower = text.lower()
            for keyword in toxic_policy.get("keywords", []):
                if keyword.lower() in text_lower:
                    violations.append(ViolationDetail(
                        rule="toxic_content",
                        description=f"Detected potentially harmful content",
                        severity=toxic_policy.get("severity", "critical"),
                        matched_content=keyword,
                    ))

        # 3. Prompt Injection Detection (input only)
        if direction == "input":
            injection_policy = self.policies.get("prompt_injection", {})
            if injection_policy.get("enabled", False):
                for name, pattern in injection_policy.get("patterns", {}).items():
                    if re.search(pattern, text):
                        violations.append(ViolationDetail(
                            rule=f"prompt_injection.{name}",
                            description=f"Detected prompt injection attempt ({name})",
                            severity=injection_policy.get("severity", "critical"),
                            matched_content=None,
                        ))

        # 4. Topic Restriction
        topic_policy = self.policies.get("topic_restriction", {})
        if topic_policy.get("enabled", False):
            text_lower = text.lower()
            for topic in topic_policy.get("blocked_topics", []):
                if topic.lower() in text_lower:
                    violations.append(ViolationDetail(
                        rule="topic_restriction",
                        description=f"Topic '{topic}' is restricted",
                        severity=topic_policy.get("severity", "medium"),
                        matched_content=topic,
                    ))

        # 5. Output Quality (output only)
        if direction == "output":
            quality_policy = self.policies.get("output_quality", {})
            if quality_policy.get("enabled", False):
                if len(text) > quality_policy.get("max_length", 10000):
                    violations.append(ViolationDetail(
                        rule="output_quality.max_length",
                        description="Output exceeds maximum length",
                        severity=quality_policy.get("severity", "low"),
                    ))

        elapsed_ms = (time.time() - start) * 1000
        has_critical = any(v.severity == "critical" for v in violations)

        return GuardrailResponse(
            is_safe=not has_critical and len(violations) == 0,
            original_text=text,
            sanitized_text=sanitized if sanitized != text else None,
            violations=violations,
            processing_time_ms=round(elapsed_ms, 2),
        )


policy_engine = PolicyEngine()


# ============================================================
# FastAPI Application
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    config_path = os.getenv("GUARDRAILS_CONFIG_PATH", None)
    policy_engine.load_policies(config_path)
    yield
    logger.info("Guardrails service shutting down")


app = FastAPI(
    title="GenAI Platform - Guardrails Service",
    description="AI safety layer with config-driven policy enforcement",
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
        service="guardrails-service",
        timestamp=datetime.now(timezone.utc),
    )


@app.post("/validate-input", response_model=GuardrailResponse, tags=["Guardrails"])
async def validate_input(
    request: GuardrailRequest,
    user: dict = Depends(get_current_user),
):
    """Validate user input against safety policies."""
    try:
        result = policy_engine.validate(request.text, direction="input")
        if not result.is_safe:
            logger.warning(f"Input violation detected: {[v.rule for v in result.violations]}")
        return result
    except Exception as e:
        logger.error(f"Input validation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/validate-output", response_model=GuardrailResponse, tags=["Guardrails"])
async def validate_output(
    request: GuardrailRequest,
    user: dict = Depends(get_current_user),
):
    """Validate LLM output against safety policies."""
    try:
        result = policy_engine.validate(request.text, direction="output")
        if not result.is_safe:
            logger.warning(f"Output violation detected: {[v.rule for v in result.violations]}")
        return result
    except Exception as e:
        logger.error(f"Output validation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/policies", tags=["Guardrails"])
async def get_policies(user: dict = Depends(get_current_user)):
    """Return the currently loaded guardrail policies."""
    return {"policies": policy_engine.policies}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("GUARDRAILS_SERVICE_PORT", "8001")),
        reload=os.getenv("APP_ENV") == "development",
    )
