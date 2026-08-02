from typing import List, Optional
from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    job_role: str = Field(..., examples=["React Developer"])
    experience: int = Field(..., examples=[1])


class SessionState(BaseModel):
    job_role: str
    experience: int
    current_question_index: int
    data: List[dict]
    final_report: Optional[str] = None


class CreateSessionResponse(BaseModel):
    sessionId: str
    job_role: str
    experience: int
    current_question_index: int
    questions: List[str]


class SubmitAnswerRequest(BaseModel):
    answer: str


class SubmitAnswerModel(BaseModel):
    question_idx: int
    question: str
    feedback: str
    next_question_idx: Optional[int] = None
    next_question: Optional[str] = None
