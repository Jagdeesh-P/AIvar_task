import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    MODEL_NAME = os.getenv("MODEL_NAME", "llama-3.1-8b-instant")
    MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", 5))
    TOKEN_BUDGET = int(os.getenv("TOKEN_BUDGET", 30000))  # Safe budget for Groq session
    RETRY_ATTEMPTS = int(os.getenv("RETRY_ATTEMPTS", 3))
    MEMORY_BACKEND = os.getenv("MEMORY_BACKEND", "local_json")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
