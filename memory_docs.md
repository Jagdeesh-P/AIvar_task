# Milestone 2: Persistent Editorial Memory

## Backend Choice
We implemented a local JSON-based Episodic Memory Store. For this application, which is an AI agent tracking its own editorial iterations and learning from mistakes, a local JSON file is the perfect fit. It is lightweight, instantly queryable without network latency, easily inspectable for debugging, and most importantly, it guarantees persistence across completely separate browser and script sessions without requiring complex vector database infrastructure.

## Memory Structure
Memory is stored as a sequential list of JSON objects. Each entry acts as a Journal Note containing:
- key: A string summarizing the episodic context (e.g., Reflect Feedback - Iteration 1). This is used for keyword overlap retrieval.
- data: A payload containing the LLM's raw critique feedback, a snippet of the action that was taken, and the state of completion.

## Memory Trace Example
How does this change behavior? By eliminating the hallucination of progress.

Initial Problem:
The agent is attempting to fix a scene, but hallucinated a snippet string to replace, resulting in an exact-match error. 

Iteration 1:
- Act: The agent calls the narrative editor with a fake string. It fails.
- Reflect: The agent realizes it failed and outputs that the tool failed because the snippet was not an exact match, and it must ensure it copy-pastes exactly from the text.
- Write: The agent saves this realization to the memory store.

Iteration 2:
- Read: Before deciding what to do next, the agent recalls from memory.
- Reason: The prompt injects this past memory directly into its context.
- Result: Instead of making the exact same mistake and wasting another iteration, the agent remembers its past failure. In Iteration 2, it actively scans the raw text and ensures its replacement argument is character-perfect, successfully editing the narrative!
