import json
from langchain_core.output_parsers import StrOutputParser
import os
from pydantic import Field
from typing import Dict, List
from pydantic.main import BaseModel
from fastapi import FastAPI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from pydantic import Field
from typing import Dict
from pydantic.main import BaseModel
from dotenv import load_dotenv

load_dotenv()
import uuid

app = FastAPI(title="AI Interview")
gemini_key = os.getenv("GEMINI_KEY")
parser = StrOutputParser()
# LLM
llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", api_key=gemini_key)


# Prompts
GENERATE_QUESTION_PROMPT = ChatPromptTemplate.from_template(
    """
You are an expert technical interviewer. Based on the job role and experience level, generate exactly 2 relevant technical questions.

Job Role: {job_role}
Experience Level: {experience} years

Generate 2 questions that are:
1. Appropriate for the experience level
2. Technical and role-specific
3. Progressive in difficulty
4. Cover different aspects of the role

Return ONLY a JSON array of 2 questions, no explanations:
[
"Question 1",
"Question 2"
]
"""
)


def generate_questions(job_role: str, experience: int):
    chain = GENERATE_QUESTION_PROMPT | llm | parser
    raw = chain.invoke({"job_role": job_role, "experience": experience})
    questions = json.loads(raw)
    print("QUESTIONS =======================", questions)
    questions = [str(q) for q in questions]
    return questions


class CreateSessionRequest(BaseModel):
    job_role: str = Field(..., examples=["React Developer"])
    experience: int = Field(..., examples=[1])


class SessionState(BaseModel):
    job_role: str
    experience: int
    current_question_index: int
    data: List[dict]


class CreateSessionResponse(BaseModel):
    sessionId: str
    job_role: str
    experience: int
    current_question_index: int
    questions: List[str]


# In memeory store
sessions: Dict[str, SessionState] = {}


@app.get("/")
async def hello():
    return {"msg": "Hello World"}


@app.post("/sessions")
async def create_Session(payload: CreateSessionRequest):
    sid = uuid.uuid4().hex
    questions = generate_questions(
        job_role=payload.job_role, experience=payload.experience
    )
    state = SessionState(
        job_role=payload.job_role,
        experience=payload.experience,
        data=[{"question": q, "answer": "", "feedback": ""} for q in questions],
        current_question_index=0,
    )
    sessions[sid] = state
    return CreateSessionResponse(
        sessionId=sid,
        job_role=payload.job_role,
        experience=payload.experience,
        questions=[q["question"] for q in state.data],
        current_question_index=state.current_question_index,
    )
@app.get("/sessions/{session_id}")
async def get_session(session_id:str):
    state = sessions.get(session_id)
    return state