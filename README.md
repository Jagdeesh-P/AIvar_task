# Agentic Story Refiner

An intelligent, autonomous AI agent that leverages the ReAct (Reason + Act) and Reflexion paradigms to iteratively refine, critique, and surgically edit story drafts. 

## 🧠 Overview
Unlike standard chat wrappers, this system acts as a fully autonomous orchestration loop. Given an initial story draft, the agent will:
1. **Perceive** the story and evaluate it against four strict editorial criteria (Tone, Pacing, Plot Logic, Grammar).
2. **Reason** about the deficiencies and select a specific editing tool.
3. **Act** by executing surgical, regex-based string replacements on the draft.
4. **Reflect** on the outcome of its action, re-calculating the scores based on the new text. 

This loop runs deterministically in the background until all four editorial scores reach a threshold of `>= 0.8`.

---

## 🏗️ Core Architecture & Engineering Milestones

### 1. Deterministic State Machine (`backend/agent.py`)
The orchestration loop strictly enforces the `PERCEIVE -> REASON -> ACT -> REFLECT` cycle. The loop is fortified with several enterprise-grade guardrails:
- **Loop Stuck Detection:** Prevents infinite cycles by tracking the action history. If the agent proposes identical failing actions 3 times in a row, the loop automatically halts.
- **Contextual Short-circuit:** The agent dynamically identifies and rejects non-story inputs (like greetings or random questions) without wasting tokens on the editing pipeline, generating a dynamic rejection reason.
- **Strict JSON Enforcement:** The agent communicates exclusively via Pydantic-defined JSON schemas. Default values are strategically removed to force the LLM to actively compute scores on every iteration.

### 2. Surgical Tooling (`backend/tools.py`)
Instead of allowing the LLM to hallucinate complete rewrites (which destroys context and causes regressions), the agent is restricted to surgical substring replacements. 
- Tools like `edit_narrative`, `refine_dialogue`, and `fix_grammar_and_style` require exact string matches.
- Regex-based whitespace and case-insensitive matching provide resilience against minor LLM capitalization errors.

### 3. Persistent Editorial Memory (`backend/memory.py`)
The system features a local, persistent JSON-based Episodic Memory Store (`memory_store.json`).
- If an action fails (e.g., the LLM hallucinates a substring), the failure is recorded in memory.
- During the `Reason` phase, the agent recalls past mistakes and injects them into its context.
- This effectively solves the "hallucination of progress" problem, allowing the agent to self-correct in subsequent iterations and across completely distinct browser sessions.

### 4. API Harness & Observability (`backend/harness.py` & `logger.py`)
- **Resilience:** Integrates exponential backoff with randomized jitter to effortlessly handle API rate limits (HTTP 429) and network timeouts.
- **JSON Repair Fallback:** Automatically intercepts `JSONDecodeError`s and runs a fallback "Repair Prompt" to coerce malformed outputs back into schema adherence, preventing 500 errors.
- **Structured Logging:** Emits highly structured NDJSON logs (`agent.log`) capturing iteration timestamps, latency, token budgets, and step outputs for enterprise observability.
- **Centralized Configuration:** All magic numbers (`MAX_ITERATIONS`, `TOKEN_BUDGET`) are cleanly separated into `backend/config.py` for easy operations management.

---

## 🚀 Running the Project

### Prerequisites
- Python 3.10+
- Node.js (for the frontend dashboard)
- A valid Groq API Key

### Backend Setup
1. Navigate to the root directory.
2. Install Python dependencies: 
   ```bash
   pip install -r requirements.txt
   ```
3. Set your environment variables in `.env`:
   ```env
   GROQ_API_KEY=your_key_here
   MODEL_NAME=llama-3.1-8b-instant
   MAX_ITERATIONS=5
   TOKEN_BUDGET=30000
   ```
4. Start the FastAPI Uvicorn server: 
   ```bash
   uvicorn backend.main:app --reload
   ```

### Frontend Setup
1. Navigate to the `frontend/` directory.
2. Install Javascript dependencies: 
   ```bash
   npm install
   ```
3. Start the Vite development server: 
   ```bash
   npm run dev
   ```
