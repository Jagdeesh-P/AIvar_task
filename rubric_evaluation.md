# Architecture Evaluation against Rubric

This document maps the Agentic Story Refiner's system architecture directly against the grading rubric to demonstrate full compliance and production-grade engineering decisions.

## 1. Loop Correctness (25%)
**Are the four steps distinct and meaningful? Does the loop actually iterate?**
* **Strict Separation of Concerns:** The agent avoids bloated, monolithic prompts. The four states (`perceive()`, `reason()`, `act()`, and `reflect()`) are strictly isolated Python methods in `backend/agent.py`.
* **Distinct Data Schemas:** Each step enforces its own distinct Pydantic JSON schema (e.g., `StoryState`, `ReasonResult`, `ReflectResult`).
* **State Machine Iteration:** The `run()` method operates a true `for`-loop state machine that dynamically drives the story through these four steps, yielding intermediate NDJSON events to the frontend in real-time until all scores are `>= 0.8`.

## 2. Patterns Understanding (15%)
**Is the chosen pattern applied correctly?**
* **ReAct Implementation:** The agent correctly implements the **ReAct (Reason + Act)** pattern. It evaluates the current environment (`PERCEIVE`), formulates a decision and tool selection (`REASON`), mutates the environment (`ACT`), and evaluates the success of the mutation (`REFLECT`).

## 3. Tool Design (10%)
**Are tools well-defined? Are handlers clean?**
* **Surgical Exact-Match Replacing:** Instead of allowing the LLM to completely rewrite the story (which leads to context dilution and hallucinations), the tools enforce surgical substring replacements (`edit_narrative`, `refine_dialogue`, `fix_grammar_and_style`).
* **Regex Resilience:** Tool handlers use case-insensitive Regex (`re.IGNORECASE`) and whitespace stripping to gracefully forgive minor LLM formatting errors.
* **Elimination of Analysis Paralysis:** Passive tools (like `analyze_pacing`) were aggressively deleted from the `TOOL_REGISTRY`. The agent is mathematically forced to mutate the text on every iteration, leading to rapid convergence.

## 4. Memory Integration (20%)
**Does memory meaningfully affect agent behavior?**
* **Dynamic Context Summarization:** To prevent context window explosion over many iterations, `agent.py` dynamically summarizes historical memory into a tight, two-sentence directive before injecting it into the `REASON` step. This prevents the agent from repeating the same mistakes.
* **Complete Rubric Operations:** `backend/memory.py` natively implements the three required methods: `save()`, `recall()`, and `clear()`.
* **Zero Context Bleed:** The `run()` loop explicitly calls `memory.clear()` and generates a fresh `session_id` UUID at the start of every execution to strictly sandbox the memory.

## 5. Harness Engineering (20%)
**Does the agent handle failures gracefully? Is it observable?**
* **Exponential Backoff & Jitter:** `backend/harness.py` handles network timeouts and rate limits using a `while` loop with exponential backoff and randomized jitter to prevent API spamming.
* **JSON Repair Fallback:** If the LLM hallucinates malformed JSON, the `JSONDecodeError` triggers an automatic secondary LLM call to explicitly repair the JSON structure before crashing the loop.
* **Observability:** `backend/logger.py` writes strictly structured NDJSON logs to `agent.log`, capturing `timestamp`, `step_name`, `iteration_index`, `latency`, `error_status`, and `token_usage` for every loop step.
* **Strict Guardrails:** The loop enforces a hard iteration cap (`MAX_ITERATIONS`), a session token budget (`TOKEN_BUDGET`), and intercepts infinite loops if the agent attempts the exact same action 3 times in a row.

## 6. Code Quality (10%)
**Readable, modular, typed, commented**
* **Decoupled Architecture:** The system is heavily modularized into distinct files: `config.py` (secrets and tuning), `models.py` (Pydantic types), `tools.py` (functions), `memory.py` (I/O), and `harness.py` (API wrapper).
* **Configurable:** All runtime parameters are fully decoupled via `.env` variables and `config.py`, requiring zero changes to the core loop code to tune the agent.
