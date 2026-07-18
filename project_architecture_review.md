# Architecture Review: Agentic Story Refiner

## 1. System Overview
The Agentic Story Refiner is a production-ready, autonomous AI system designed to iteratively improve narrative text. Rather than relying on a single, monolithic LLM prompt ("make this story better"), the system employs a deterministic **ReAct + Reflexion** loop (Perceive → Reason → Act → Reflect). 

The primary engineering philosophy behind this project is **Constrained Autonomy**: ensuring the AI has the freedom to make creative editorial decisions while being mathematically bounded by strict data schemas, bounded memory, and an observable execution harness.

---

## 2. The Orchestration Loop & Context Management
### The "Context Explosion" Problem
In naive ReAct implementations, every LLM step (and its outputs) is appended to a massive `chat_history` array. Because we are processing stories, doing this would mean repeatedly appending the full story text to the prompt. By iteration 3, this mathematically guarantees a Tokens Per Minute (TPM) limit violation (e.g., Groq's 6000 TPM limit).

### The Engineering Solution: Stateless Prompts
We abandoned the growing `chat_history` anti-pattern. Instead, the `AgenticLoop` acts as a state machine:
1. **StoryState Object:** The full text and its multidimensional scores (pacing, tone, plot, grammar) are stored in a Pydantic `StoryState` object.
2. **Stateless Injection:** During the `Reason` and `Reflect` steps, we execute single-shot prompts that dynamically inject the *current* `StoryState` and the *current* `memory_context`.
**Why this matters:** This decision guarantees that token payload remains completely flat (O(1) growth per iteration) rather than O(N) linear growth, permanently solving rate limit crashes and making the system infinitely scalable.

---

## 3. Tool Design: Surgical Determinism
### The Problem with Generative Edits
When an LLM is asked to rewrite a story, it often hallucinates details, changes the user's voice, or adds unwanted conversational preamble (e.g., *"Here is the rewritten text:"*).

### The Engineering Solution: Exact-Match Tooling
The `tools.py` registry forces the LLM to use "surgical" tools (`edit_narrative`, `refine_dialogue`, `fix_grammar_and_style`). 
*   **Exact Matching:** The LLM must supply an exact character-for-character substring of the target text to replace. The backend uses Python's literal `.replace()` to ensure determinism.
*   **JSON Forcing:** To completely eliminate conversational preamble leakage into the story, the tools force the LLM to return `{"rewritten_snippet": "..."}` via `response_format={"type": "json_object"}`.

---

## 4. The Harness: Resilience & Observability
LLM APIs are inherently unstable (network timeouts, rate limits, malformed outputs). The `LLMHarness` (`backend/harness.py`) acts as a protective shield.

### Failure Recovery Paths:
1. **Transient Errors (Rate Limits):** Handled via **Exponential Backoff**. We chose this over a naive `sleep(1)` loop because instantly retrying a 429 error prolongs the rate limit. Backoff mathematically guarantees the highest probability of recovery without spamming the provider.
2. **Schema Violations (Malformed JSON):** If the LLM returns invalid JSON, the system does not crash. It intercepts the `JSONDecodeError` and dynamically spins up a **Repair Prompt**, feeding the broken JSON back to the LLM and forcing it to fix the syntax.
3. **Forgiving Reader Pattern:** If the LLM hallucinates an unprompted argument in a tool call (e.g., passing `character_name` to `check_character_consistency`), the Python tools utilize `**kwargs` to safely absorb and ignore the hallucination rather than throwing a Fatal TypeError.
4. **Loop Stuck Detection:** If the agent proposes the exact same tool and arguments 3 times, the harness triggers a circuit breaker, forcing the loop to halt or return to the user.

---

## 5. Memory Architecture: Multi-Tenant Episodic Tracking
### The Trade-off: JSON vs. Vector DB
We chose a local, session-partitioned JSON store over a Vector DB (like Pinecone).
*   **Why?** A Vector DB is designed for high-dimensional semantic search over massive datasets (like RAG on a 100,000-word book). For an AI tracking short, episodic journal notes (e.g., *"I tried to fix grammar but the exact match failed"*), a Vector DB adds hundreds of milliseconds of API latency and token-embedding costs for absolutely zero architectural benefit. 
*   **Session Isolation:** To prevent "Context Bleed" (where a critique of a Sci-Fi story bleeds into the editing of a Romance story), the JSON store partitions memories by a `session_id` UUID. 
*   **Production Safeguards:** The memory array implements duplicate rejection and is bounded to a strict FIFO limit of 50 memories per session, mathematically preventing disk bloat or Out-Of-Memory (OOM) crashes.

---

## 6. Conclusion
The Agentic Story Refiner demonstrates clear, honest engineering. It recognizes the fundamental weaknesses of Large Language Models (hallucinations, context bloat, transient API failures, and conversational leakage) and solves them not with "better prompting," but with rigorous software engineering guardrails, strict Pydantic schemas, and observable python architectures.
