import json
from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict

class StoryState(BaseModel):
    is_valid_story: bool = Field(True, description="Set to FALSE if the input is just a greeting, a random question, or non-story text. True if it is an actual story draft.")
    rejection_reason: str = Field("", description="If is_valid_story is FALSE, provide a polite, dynamic explanation directly addressing their input and asking for a story instead.")
    metadata: dict = Field(default_factory=dict, description="Additional metadata about the story")
    scenes: list[str] = Field(default_factory=list, description="List of identified scenes")
    tone_score: float = Field(0.0, ge=0.0, le=1.0, description="Score between 0.0 and 1.0")
    pacing_score: float = Field(0.0, ge=0.0, le=1.0, description="Score between 0.0 and 1.0")
    plot_logic_score: float = Field(0.0, ge=0.0, le=1.0, description="Score between 0.0 and 1.0")
    grammar_score: float = Field(0.0, ge=0.0, le=1.0, description="Score between 0.0 and 1.0")
    raw_text: str = Field("", description="The full story text")

class ToolCall(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]

class ReasonResult(BaseModel):
    decision: str = Field(description="Explanation of the decision")
    tool_call: Optional[ToolCall] = Field(None, description="The tool to execute, if any")

class ReflectResult(BaseModel):
    is_complete: bool = Field(description="MUST BE TRUE ONLY if pacing, tone, plot_logic, and grammar are ALL >= 0.8. Otherwise FALSE.")
    feedback: str = Field(description="Detailed critique of the last action's output.")
    updated_state: StoryState = Field(description="The updated story state with new scores.")

class LogEvent(BaseModel):
    iteration: int
    step: str
    explanation: str
    details: Dict[str, Any] = {}
