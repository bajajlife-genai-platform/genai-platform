# Guardrails Testing Suite

This repository demonstrates how to test an LLM guardrails implementation using both static unit tests (`pytest`) and LLM evaluation tests (`promptfoo`).

## Prerequisites

1. Install Python dependencies:
   ```bash
   pip install pytest
   ```

2. Install Promptfoo globally via npm (Node.js required):
   ```bash
   npm install -g promptfoo
   ```

## Running the Tests

### 1. Run Unit Tests (Pytest)
Pytest is used to verify the deterministic logic of the guardrails (e.g. testing regex matching, keyword parsing).
```bash
pytest test_guardrails.py -v
```

### 2. Run Integration / Evaluation Tests (Promptfoo)
Promptfoo simulates actual interactions with the LLM system and runs assertions on the output. It allows for testing prompt injections and adversarial inputs.
```bash
promptfoo eval
```

After running `promptfoo eval`, you can view a nice visual UI of your evaluation results by running:
```bash
promptfoo view
```
