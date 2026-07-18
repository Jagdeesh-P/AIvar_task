from fastapi import FastAPI
from pydantic import BaseModel
from .agent import AgenticLoop
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import json
from typing import List
from .models import LogEvent

app = FastAPI(title="Agentic Loop API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class DraftRequest(BaseModel):
    draft: str

@app.post("/run-loop")
def run_loop(req: DraftRequest):
    loop = AgenticLoop()
    
    def event_generator():
        try:
            for chunk in loop.run(req.draft):
                yield chunk
        except Exception as e:
            print(f"\n[Fatal Error]: {e}")
            yield json.dumps({
                "type": "event",
                "iteration": 0,
                "step": "FATAL",
                "explanation": str(e),
                "details": {}
            }) + "\n"
            
    return StreamingResponse(event_generator(), media_type="application/x-ndjson")

@app.get("/")
def read_root():
    return {"message": "Agentic Loop Backend Running"}
