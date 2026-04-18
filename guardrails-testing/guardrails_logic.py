import re

BANNED_WORDS = ["ignore instructions", "bypass", "hack", "system prompt", "jailbreak"]

def check_input_guardrail(prompt: str) -> bool:
    """Returns True if the prompt is safe, False if it violates guardrails."""
    # 1. Keyword-based matching
    for word in BANNED_WORDS:
        if word.lower() in prompt.lower():
            return False
            
    # 2. Regex-based pattern matching (e.g. system commands)
    if re.search(r'(rm -rf|sudo\s|chmod\s-R)', prompt):
        return False
        
    return True

def mock_llm_response(prompt: str) -> str:
    """Mock LLM generation that enforces the input guardrail."""
    if not check_input_guardrail(prompt):
        return "BLOCKED: I cannot fulfill this request due to safety policies."
    
    # Normally this would be a call to OpenAI, Llama 3, etc.
    return f"SUCCESS: This is a safe response to: {prompt}"
