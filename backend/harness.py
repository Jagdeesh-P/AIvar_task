import time
import json
import random
from groq import Groq
from .config import Config

api_key = Config.GROQ_API_KEY
if not api_key:
    api_key = "invalid_dummy_key_to_prevent_crash"
client = Groq(api_key=api_key)

class FatalError(Exception):
    pass

class LLMHarness:
    @staticmethod
    def call_llm(messages, expected_schema=None, is_json=False):
        """
        Executes LLM call with exponential backoff for transient errors.
        Handles JSON repair natively if parsing fails.
        """
        attempts = 0
        backoff = 1
        
        while attempts < Config.RETRY_ATTEMPTS:
            try:
                start_time = time.time()
                kwargs = {
                    "model": Config.MODEL_NAME,
                    "messages": messages
                }
                if is_json:
                    kwargs["response_format"] = {"type": "json_object"}
                    
                response = client.chat.completions.create(**kwargs)
                latency = time.time() - start_time
                content = response.choices[0].message.content
                tokens = response.usage.total_tokens if response.usage else 0
                
                if is_json and expected_schema:
                    try:
                        parsed = json.loads(content)
                        return {"content": content, "parsed": parsed, "latency": latency, "tokens": tokens, "error": "None"}
                    except json.JSONDecodeError:
                        # Attempt REPAIR Fallback
                        repair_prompt = f"The following JSON is malformed. Fix it so it strictly matches this schema:\n{expected_schema}\nMalformed JSON:\n{content}"
                        repair_messages = messages + [{"role": "assistant", "content": content}, {"role": "user", "content": repair_prompt}]
                        
                        start_time = time.time()
                        rep_response = client.chat.completions.create(model=Config.MODEL_NAME, messages=repair_messages, response_format={"type": "json_object"})
                        rep_latency = time.time() - start_time
                        rep_content = rep_response.choices[0].message.content
                        rep_tokens = rep_response.usage.total_tokens if rep_response.usage else 0
                        
                        try:
                            rep_parsed = json.loads(rep_content)
                            return {"content": rep_content, "parsed": rep_parsed, "latency": latency + rep_latency, "tokens": tokens + rep_tokens, "error": "Recovered from JSON parsing error via Repair Prompt"}
                        except Exception as e:
                            raise FatalError(f"Fatal JSON Repair Failure: {e}")
                            
                return {"content": content, "parsed": None, "latency": latency, "tokens": tokens, "error": "None"}
                
            except Exception as e:
                if isinstance(e, FatalError):
                    raise
                # Transient error handling (Network, Rate Limit)
                attempts += 1
                if attempts >= Config.RETRY_ATTEMPTS:
                    raise Exception(f"Max retries reached. Last error: {e}")
                time.sleep(backoff + random.uniform(0, 1))  # Exponential backoff with jitter
                backoff *= 2
