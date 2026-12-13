# Task 06: Strict JSON Schema Validator & Local Ollama Adapter

## Objective
Implement strict JSON schema validation for LLM outputs and a read-only local Ollama HTTP adapter guarded by `EgressGuard` with zero tool/function calling, plus unit tests covering malformed/oversized/unreachable responses.

## Exact Files
1. `src/opnsense/scripts/OPNsense/Aimr/llm/schema_validator.py`
2. `src/opnsense/scripts/OPNsense/Aimr/llm/ollama_client.py`
3. `tests/test_llm.py`

## Contracts
- `llm/schema_validator.py`:
  - `class SchemaValidationError(ValueError): pass`
  - `MAX_LLM_RESPONSE_BYTES = 65536`
  - `validate_analysis_json(raw_text: str) -> dict`:
    - Rejects empty strings, non-JSON, oversized payloads (`> MAX_LLM_RESPONSE_BYTES`), markdown code fences that fail clean JSON extraction, or non-object top-level JSON.
    - Required schema keys:
      - `summary`: `str` (non-empty, max 2000 chars)
      - `severity`: one of `"info" | "low" | "medium" | "high" | "critical"`
      - `findings`: `list` (max 25 items), each a `dict` with `title: str`, `detail: str`, `confidence: float` in `[0.0, 1.0]`, `evidence_refs: list[str]`
      - `recommendations`: `list[str]` (max 15 items; human-readable only)
    - Rejects any unexpected extra top-level keys (strict schema).
    - Rejects any keys named `tools`, `tool_calls`, `function_call`, or `command`.
- `llm/ollama_client.py`:
  - `class OllamaError(RuntimeError): pass`
  - `class OllamaClient`:
    - `__init__(self, base_url: str, model: str, egress_guard: EgressGuard, timeout_seconds: int = 30, max_response_bytes: int = 65536)`
    - `analyze(self, system_prompt: str, user_prompt: str) -> dict`:
      - Constructs endpoint `{base_url.rstrip('/')}/api/chat` and calls `self.egress_guard.validate_url(endpoint)` BEFORE any socket activity.
      - Uses `urllib.request.Request` with `method="POST"`, `format="json"`, `stream=False`, and NO `tools` / `functions` fields ever sent.
      - Reads bounded response (`max_response_bytes + 1` check to reject oversized bodies).
      - Extracts `message.content` and validates through `validate_analysis_json(...)`.
      - Raises `OllamaError` on network/timeout/HTTP/size/schema failures (never crashes caller daemon).
    - `health_check(self) -> tuple[bool, str]` — checks `/api/tags` via `EgressGuard`, returns `(ok, reason)`.

## Rules & Edge Cases
- Pure Python stdlib only (`json`, `urllib.request`, `urllib.error`, `socket`).
- Zero tool/function calling in request payload or response acceptance.
- Tests must mock `urllib.request.urlopen` (no live network required).

## Out of Scope
- Prompt framing (Task 04).
- Scheduler or daemon (Tasks 09–10).

## Verification Command
`python -m unittest tests.test_llm -v`
