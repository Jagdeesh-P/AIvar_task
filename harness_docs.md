# Milestone 3: Harness Engineering

## Engineering Decisions & Failure Recovery

### 1. The Harness
To isolate transient API errors like Groq rate-limits or network timeouts from core application logic, I implemented a custom LLM harness.
Trade-off: Exponential Backoff vs Simple Retry.
I chose exponential backoff over a simple sleep loop because AI APIs often hit 429 Too Many Requests errors. Spamming the API immediately with a simple loop prolongs the rate limit, whereas exponential backoff drastically increases the chance of recovery.

### 2. JSON Repair Fallback Strategy
If the LLM returns unparseable JSON or violates the strict Pydantic schema, the system no longer crashes or throws a 500 error. Instead, it intercepts the decode error inside the harness and executes a Repair Prompt. It feeds the malformed string back into the LLM with instructions to strictly correct the syntax against the schema. 

### 3. Loop Stuck Detection
I added a deterministic loop-breaking mechanism in the agent. The agent tracks every tool call signature in its action history. If it proposes the exact same tool with the exact same arguments 3 times, it triggers a Loop Stuck intercept, forcing the agent to break out of the infinite loop.

### 4. Configuration Separation
All magic numbers like max iterations, token budgets, and retry attempts have been stripped from the python code and placed into a centralized config loader utilizing environment variables. This means operations teams can throttle costs or increase limits in a .env file without touching the codebase.

## Observability Design
I implemented a logger which generates a strictly structured JSON log file. 
Instead of unstructured print statements, it captures:
timestamp, iteration index, step name, input, output, latency, error status, and token usage

Why this helps debugging:
If the production app crashes or hallucinates, an engineer doesn't have to read through thousands of lines of terminal output. They can ingest the agent log into Datadog, ELK, or a simple JSON parser to instantly query:
- Average latency per step
- Total token usage per session (We also implemented a hard token budget cutoff in the loop to prevent runaway costs).
- Rate of Repair Fallback triggers to monitor schema adherence.
