import json
import re
from .harness import LLMHarness

def _surgical_replace(exact_substring_to_replace: str, instructions: str, full_text: str, prompt_template: str) -> str:
    # Use case-insensitive search to be forgiving of minor LLM capitalization errors
    pattern = re.compile(re.escape(exact_substring_to_replace.strip()), re.IGNORECASE)
    if not pattern.search(full_text):
        return f"Error: The snippet '{exact_substring_to_replace}' was not found in the text. Ensure you pass an exact match."
        
    prompt = prompt_template.format(instructions=instructions, exact_substring_to_replace=exact_substring_to_replace)
    
    try:
        res = LLMHarness.call_llm([{"role": "user", "content": prompt}], expected_schema={"rewritten_snippet": "string"}, is_json=True)
        new_snippet = res["parsed"].get("rewritten_snippet", "").strip()
        
        if not new_snippet:
            return "Error: Tool failed to generate a replacement snippet."
            
        return pattern.sub(new_snippet, full_text, count=1)
    except Exception as e:
        return f"Error during tool execution or JSON parsing: {e}"


def edit_narrative(exact_substring_to_replace: str, instructions: str, full_text: str, **kwargs) -> str:
    prompt_template = (
        "Rewrite the following specific snippet based on these instructions: {instructions}.\n"
        "Snippet to edit:\n{exact_substring_to_replace}\n"
        "You MUST return your answer as a valid JSON object with exactly one key: 'rewritten_snippet'. "
        "The value must be ONLY the rewritten text, with absolutely no conversational preamble or alternative options."
    )
    return _surgical_replace(exact_substring_to_replace, instructions, full_text, prompt_template)

def refine_dialogue(exact_substring_to_replace: str, instructions: str, full_text: str, **kwargs) -> str:
    prompt_template = (
        "Rewrite the following dialogue snippet to make character voices distinct, natural, and aligned with these instructions: {instructions}.\n"
        "Snippet to edit:\n{exact_substring_to_replace}\n"
        "You MUST return your answer as a valid JSON object with exactly one key: 'rewritten_snippet'. "
        "The value must be ONLY the rewritten text, with absolutely no conversational preamble or alternative options."
    )
    return _surgical_replace(exact_substring_to_replace, instructions, full_text, prompt_template)

def fix_grammar_and_style(exact_substring_to_replace: str, instructions: str, full_text: str, **kwargs) -> str:
    prompt_template = (
        "Fix grammar, eliminate passive voice, and improve the style of the following snippet based on these instructions: {instructions}.\n"
        "Snippet to edit:\n{exact_substring_to_replace}\n"
        "You MUST return your answer as a valid JSON object with exactly one key: 'rewritten_snippet'. "
        "The value must be ONLY the rewritten text, with absolutely no conversational preamble or alternative options."
    )
    return _surgical_replace(exact_substring_to_replace, instructions, full_text, prompt_template)

TOOL_REGISTRY = {
    "edit_narrative": edit_narrative,
    "refine_dialogue": refine_dialogue,
    "fix_grammar_and_style": fix_grammar_and_style
}

TOOL_SCHEMAS = [
    {
        "name": "edit_narrative",
        "description": "Performs targeted surgical rewriting on a specific snippet to change its pacing, tone, or consistency.",
        "parameters": {
            "type": "object",
            "properties": {
                "exact_substring_to_replace": {"type": "string", "description": "CRITICAL: The exact substring to replace. MUST be copy-pasted ONLY from the 'raw_text' of the story. NEVER quote from your memory or reflections."},
                "instructions": {"type": "string", "description": "Detailed instructions on how to rewrite this specific snippet."}
            },
            "required": ["exact_substring_to_replace", "instructions"]
        }
    },
    {
        "name": "refine_dialogue",
        "description": "Surgically rewrites a specific snippet of dialogue to make it sound more natural, distinct, and in-character.",
        "parameters": {
            "type": "object",
            "properties": {
                "exact_substring_to_replace": {"type": "string", "description": "CRITICAL: The exact dialogue substring to replace. MUST be copy-pasted ONLY from the 'raw_text' of the story. NEVER quote from your memory or reflections."},
                "instructions": {"type": "string", "description": "How the dialogue should be improved."}
            },
            "required": ["exact_substring_to_replace", "instructions"]
        }
    },
    {
        "name": "fix_grammar_and_style",
        "description": "Surgically fixes a snippet for grammar, spelling, passive voice, or poor style.",
        "parameters": {
            "type": "object",
            "properties": {
                "exact_substring_to_replace": {"type": "string", "description": "CRITICAL: The exact substring to replace. MUST be copy-pasted ONLY from the 'raw_text' of the story. NEVER quote from your memory or reflections."},
                "instructions": {"type": "string", "description": "What grammatical or stylistic errors to fix."}
            },
            "required": ["exact_substring_to_replace", "instructions"]
        }
    }
]
