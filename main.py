from pydantic import Field
from typing import Dict
from pydantic.main import BaseModel
from fastapi import FastAPI
import uuid

app = FastAPI(title="AI Interview")


class CreateSessionRequest(BaseModel):
    job_role: str = Field(..., examples="React Developer")
    experience: int = Field(..., examples=1)


class SessionState(BaseModel):
    job_role: str
    experience: int


class CreateSessionResponse(BaseModel):
    sessionId: str
    job_role: str
    experience: int


# In memeory store
sessions: Dict[str, SessionState] = {}


@app.get("/")
async def hello():
    return {"msg": "Hello World"}


@app.post("/sessions")
async def create_Session(payload: CreateSessionRequest):
    sid = uuid.uuid4().hex
    state = SessionState(job_role=payload.job_role, experience=payload.experience)
    sessions[sid] = state
    return CreateSessionResponse(
        sessionId=sid, job_role=payload.job_role, experience=payload.experience
    )
