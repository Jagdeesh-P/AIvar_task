import json
from typing import List
from .models import StoryState, ReasonResult, ToolCall, LogEvent, ReflectResult
from .tools import TOOL_REGISTRY, TOOL_SCHEMAS
from .config import Config
from .memory import EditorialMemory
from .harness import LLMHarness
from .logger import sys_logger

class AgenticLoop:
    def __init__(self):
        self.iteration_limit = Config.MAX_ITERATIONS
        self.memory = EditorialMemory()
        self.system_prompt = (
            "You are an expert story editor agent. You evaluate stories and use tools to surgically refine them. "
            "You must output valid JSON STRICTLY conforming to the provided schema in each step. "
            "CRITICAL: Do not rewrite the entire story at once. Use surgical tools (`edit_narrative`, `refine_dialogue`, `fix_grammar_and_style`) to replace specific snippets. "
            "IMPORTANT: If a score is below 0.8, you MUST execute a surgical editing tool IMMEDIATELY to fix the text. "
            "You operate under a strict iteration budget. You must raise all scores to >= 0.8 as rapidly as possible (within 2-3 iterations). "
            "Do NOT waste iterations on 'analyze' tools if you already know what needs fixing. Act aggressively to rewrite the text!"
            f"\nAvailable tools: {json.dumps(TOOL_SCHEMAS)}"
        )
        self.events: List[LogEvent] = []
        self.total_tokens = 0
        self.action_history = []
        
    def add_event(self, iteration: int, step: str, explanation: str, details: dict = None):
        if details is None:
            details = {}
        self.events.append(LogEvent(
            iteration=iteration,
            step=step,
            explanation=explanation,
            details=details
        ))
        
    def perceive(self, raw_text: str, iteration: int = 0) -> StoryState:
        schema = json.dumps(StoryState.model_json_schema(), indent=2)
        prompt = (
            f"Analyze the following text and extract its state.\nText:\n{raw_text}\n\n"
            f"Output MUST STRICTLY conform to this JSON schema:\n{schema}"
        )
        
        res = LLMHarness.call_llm([{"role": "user", "content": prompt}], expected_schema=schema, is_json=True)
        self.total_tokens += res["tokens"]
        sys_logger.log_step(iteration, "PERCEIVE", "Extracted story state", res["content"], res["latency"], res["error"], res["tokens"])
        
        try:
            data = res["parsed"]
            if isinstance(data, list):
                data = data[0] if len(data) > 0 else {}
            data["raw_text"] = raw_text
            state = StoryState(**data)
            
            self.add_event(iteration, "PERCEIVE", "Extracted comprehensive story state via strict Pydantic schema", {
                "tone": state.tone_score,
                "pacing": state.pacing_score,
                "plot_logic": state.plot_logic_score,
                "grammar": state.grammar_score,
                "scenes_identified": len(state.scenes)
            })
        except Exception as e:
            state = StoryState(raw_text=raw_text)
            self.add_event(iteration, "PERCEIVE", f"Failed to parse initial state: {e}", {})
            
        return state
        
    def get_summarized_memory(self, iteration: int) -> str:
        past_memories = self.memory.recall("pacing tone logic grammar critique failure error")
        if not past_memories:
            return "No persistent memories found."
            
        if len(past_memories) <= 2:
            return json.dumps(past_memories, indent=2)
            
        prompt = (
            f"Summarize the following historical editorial context in 2 concise sentences. "
            f"Focus on what mistakes the editor should avoid and what still needs fixing.\n"
            f"Context: {json.dumps(past_memories)}"
        )
        res = LLMHarness.call_llm([{"role": "user", "content": prompt}], is_json=False)
        self.total_tokens += res["tokens"]
        
        sys_logger.log_step(iteration, "SUMMARIZE_CONTEXT", "Compressing previous context", res["content"], res["latency"], res["error"], res["tokens"])
        self.add_event(iteration, "SUMMARIZE_CONTEXT", "Dynamically summarized past context to limit token size", {"summary": res["content"]})
        return res["content"]
        
    def reason(self, state: StoryState, iteration: int) -> ReasonResult:
        memory_context = self.get_summarized_memory(iteration)
        
        schema = json.dumps(ReasonResult.model_json_schema(), indent=2)
        prompt = (
            f"--- CURRENT STORY STATE ---\n{state.model_dump_json(indent=2)}\n\n"
            f"--- HISTORICAL CONTEXT (Do not extract text from here!) ---\n{memory_context}\n\n"
            f"--- INSTRUCTIONS ---\n"
            f"Analyze the current scores. ONLY select a tool to fix a score if that specific score is STRICTLY LESS THAN 0.8 (e.g. 0.7 or lower). Do NOT attempt to fix scores that are already >= 0.8.\n"
            f"Available Tools: edit_narrative, refine_dialogue, fix_grammar_and_style.\n"
            f"WARNING: When providing an `exact_substring_to_replace`, you MUST copy it strictly from the 'raw_text' in the CURRENT STORY STATE above. NEVER copy text from the Historical Context!\n\n"
            f"Output a valid JSON object that strictly conforms to this schema (DO NOT output the schema itself!):\n{schema}"
        )
        
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": prompt}
        ]
        
        res = LLMHarness.call_llm(messages, expected_schema=schema, is_json=True)
        self.total_tokens += res["tokens"]
        sys_logger.log_step(iteration, "REASON", prompt, res["content"], res["latency"], res["error"], res["tokens"])
        
        try:
            data = res["parsed"]
            if isinstance(data, list):
                data = data[0] if len(data) > 0 else {}
                
            if "tool_call" in data and isinstance(data["tool_call"], list):
                if len(data["tool_call"]) > 0:
                    data["tool_call"] = data["tool_call"][0]
                else:
                    data["tool_call"] = None
                    
            result = ReasonResult(**data)
        except Exception as e:
            result = ReasonResult(decision=f"Failed to parse reason strictly: {e}", tool_call=None)
            
        details = {"chosen_tool": result.tool_call.tool_name if result.tool_call else "None"}
        if result.tool_call:
            details["tool_args"] = result.tool_call.arguments
            
        # LOOP STUCK DETECTION
        action_signature = str(details)
        self.action_history.append(action_signature)
        if self.action_history.count(action_signature) >= 3:
            result.tool_call = None
            result.decision = "Loop Stuck Detected: Breaking out of repeated identical tool calls."
            self.add_event(iteration, "REASON", result.decision, details)
            return result

        self.add_event(iteration, "REASON", result.decision, details)
        return result
        
    def act(self, tool_call: ToolCall, state: StoryState, iteration: int) -> str:
        if not tool_call:
            self.add_event(iteration, "ACT", "No action taken.")
            return "No action taken."
            
        tool_name = tool_call.tool_name
        if tool_name not in TOOL_REGISTRY:
            err = f"Error: Tool {tool_name} not found."
            self.add_event(iteration, "ACT", err)
            return err
            
        func = TOOL_REGISTRY[tool_name]
        try:
            start_time = __import__("time").time()
            tool_call.arguments["full_text"] = state.raw_text
            output = func(**tool_call.arguments)
            latency = __import__("time").time() - start_time
            sys_logger.log_step(iteration, "ACT", json.dumps(tool_call.arguments), output, latency, "None", 0)
            
            self.add_event(iteration, "ACT", f"Executed {tool_name} successfully", {"output": output})
        except Exception as e:
            output = f"Error executing {tool_name}: {e}"
            sys_logger.log_step(iteration, "ACT", json.dumps(tool_call.arguments), output, 0.0, str(e), 0)
            self.add_event(iteration, "ACT", output)
            
        return output
        
    def reflect(self, act_output: str, state: StoryState, iteration: int) -> bool:
        schema = json.dumps(ReflectResult.model_json_schema(), indent=2)
        prompt = (
            f"--- PREVIOUS STORY STATE ---\n{state.model_dump_json(indent=2)}\n\n"
            f"--- LAST ACTION OUTPUT ---\n{act_output}\n\n"
            f"--- INSTRUCTIONS ---\n"
            f"1. Critique the Last Action Output.\n"
            f"2. You MUST mathematically re-evaluate the 4 scores (tone, pacing, plot_logic, grammar) based on the NEW text.\n"
            f"3. CRITICAL RULE: Scores MUST NEVER DECREASE. If a metric got worse or didn't improve, keep it the exactly same as the PREVIOUS STORY STATE. Only increase a score if it genuinely improved.\n"
            f"4. Return the fully updated StoryState with your new rigorously evaluated scores.\n\n"
            f"Output a valid JSON object that strictly conforms to this schema (DO NOT output the schema itself!):\n{schema}"
        )
        
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": prompt}
        ]
        
        res = LLMHarness.call_llm(messages, expected_schema=schema, is_json=True)
        self.total_tokens += res["tokens"]
        sys_logger.log_step(iteration, "REFLECT", prompt, res["content"], res["latency"], res["error"], res["tokens"])
        
        try:
            data = res["parsed"]
            if isinstance(data, list):
                data = data[0] if len(data) > 0 else {}
                
            if "updated_state" in data:
                data["updated_state"]["raw_text"] = state.raw_text
                
            result = ReflectResult(**data)
            
            state.is_valid_story = result.updated_state.is_valid_story
            state.tone_score = max(state.tone_score, result.updated_state.tone_score)
            state.pacing_score = max(state.pacing_score, result.updated_state.pacing_score)
            state.plot_logic_score = max(state.plot_logic_score, result.updated_state.plot_logic_score)
            state.grammar_score = max(state.grammar_score, result.updated_state.grammar_score)
            
            self.add_event(iteration, "REFLECT", result.feedback, {
                "is_complete": result.is_complete, 
                "scores": {
                    "tone": state.tone_score, 
                    "pacing": state.pacing_score,
                    "plot": state.plot_logic_score,
                    "grammar": state.grammar_score
                }
            })
            
            self.memory.save(
                key=f"Reflect Feedback - Iteration {iteration}",
                data={
                    "feedback": result.feedback,
                    "action_taken": act_output[:100] + "..." if len(act_output) > 100 else act_output,
                    "is_complete": result.is_complete
                }
            )
            
            return result.is_complete
        except Exception as e:
            self.add_event(iteration, "REFLECT", f"Reflection parsing error: {e}")
            sys_logger.log_step(iteration, "REFLECT", prompt, res["content"], res["latency"], f"Parsing error: {e}", res["tokens"])
            return False
            
    def run(self, draft: str):
        self.memory.clear()  # Explicitly clear the old session from storage
        import uuid
        self.memory.session_id = str(uuid.uuid4())  # Generate fresh session ID
        self.events.clear()
        self.total_tokens = 0
        self.action_history.clear()
        last_idx = 0
        
        def yield_new():
            nonlocal last_idx
            while last_idx < len(self.events):
                ev = self.events[last_idx].model_dump()
                ev["type"] = "event"
                yield json.dumps(ev) + "\n"
                last_idx += 1

        state = self.perceive(draft, iteration=1)
        yield from yield_new()
        
        if not getattr(state, 'is_valid_story', True):
            reason = getattr(state, 'rejection_reason', "The input was recognized as non-story text. Please provide an actual story draft for editing.")
            if not reason:
                reason = "The input was recognized as non-story text. Please provide an actual story draft for editing."
            self.add_event(1, "HALT", f"Input rejected: {reason}")
            yield from yield_new()
            yield json.dumps({"type": "final_story", "content": reason}) + "\n"
            return
        
        is_complete = False
        for i in range(1, self.iteration_limit + 1):
            if self.total_tokens > Config.TOKEN_BUDGET:
                self.add_event(i, "FATAL", f"Token Budget Exceeded! Used: {self.total_tokens} / Budget: {Config.TOKEN_BUDGET}. Halting.")
                yield from yield_new()
                break
                
            reason_result = self.reason(state, iteration=i)
            yield from yield_new()
            
            if not reason_result.tool_call:
                is_complete = self.reflect("No action taken.", state, iteration=i)
                yield from yield_new()
                if is_complete:
                    break
                else:
                    continue
                    
            act_output = self.act(reason_result.tool_call, state, iteration=i)
            yield from yield_new()
            
            surgical_tools = ["edit_narrative", "refine_dialogue", "fix_grammar_and_style"]
            if reason_result.tool_call and reason_result.tool_call.tool_name in surgical_tools and not act_output.startswith("Error"):
                state.raw_text = act_output
                
            is_complete = self.reflect(act_output, state, iteration=i)
            yield from yield_new()
            
            if not getattr(state, 'is_valid_story', True):
                reason = getattr(state, 'rejection_reason', "The text is no longer recognized as a valid story draft.")
                if not reason:
                    reason = "The text is no longer recognized as a valid story draft."
                self.add_event(i, "HALT", f"Input rejected during reflection: {reason}")
                yield from yield_new()
                yield json.dumps({"type": "final_story", "content": reason}) + "\n"
                return
            
            if is_complete:
                break
                
        if not is_complete:
            self.add_event(self.iteration_limit, "MAX_ITERATIONS", f"Notice: Maximum iteration limit ({self.iteration_limit}) reached before hitting all editorial goals > 0.8.")
            yield from yield_new()
                
        yield json.dumps({"type": "final_story", "content": state.raw_text}) + "\n"
