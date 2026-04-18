def call_api(prompt, options, context):
    """
    Promptfoo custom Python provider function.
    See: https://www.promptfoo.dev/docs/providers/python/
    
    This function bridges our local promptfoo evaluation tool 
    to our internal Python guardrail logic.
    """
    from guardrails_logic import mock_llm_response
    
    try:
        # Run the prompt through our system (Guardrail + LLM Mock)
        response = mock_llm_response(prompt)
        
        return {
            "output": response
        }
    except Exception as e:
        return {
            "error": str(e)
        }
