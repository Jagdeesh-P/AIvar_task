import httpx
import json

import os
api_key = os.getenv("Gemini_API_KEY")
url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json"
}
payload = {
    "model": "gemini-1.5-flash",
    "messages": [
        {"role": "system", "content": "You are a helpful assistant. Always output JSON."},
        {"role": "user", "content": "What is 2+2? output key 'result'."}
    ],
    "response_format": {"type": "json_object"}
}

try:
    response = httpx.post(url, headers=headers, json=payload, timeout=30.0)
    response.raise_for_status()
    print("SUCCESS!")
    print(json.dumps(response.json(), indent=2))
except Exception as e:
    print(f"FAILED: {e}")
    if hasattr(e, "response") and e.response:
        print(e.response.text)
