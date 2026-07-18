import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key or not api_key.strip():
    print("WARNING: GROQ_API_KEY is not set or empty. Please set it in your .env file.")
    api_key = "invalid_dummy_key_to_prevent_httpx_crash"

client = Groq(api_key=api_key)

# Global Model Configuration Constants
AGENT_MODEL = "llama-3.1-8b-instant"
TOOL_MODEL = "llama-3.1-8b-instant"
