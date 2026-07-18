from typing import Optional
from fastapi import HTTPException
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
EVALUATE_ANSWER_PROMPT = ChatPromptTemplate.from_template(
    """
You are an expert technical interviewer evaluating a candidate's answer.

Job Role: {job_role}
Experience Level: {experience} years
Question: {question}
Candidate's Answer: {answer}

Provide a detailed evaluation including:
1. Technical accuracy (1-10)
2. Completeness of answer (1-10)
3. Clarity of explanation (1-10)
4. Specific feedback and suggestions
5. Overall score (1-10)

Format your response as:
Score: X/10
Technical Accuracy: X/10
Feedback: [Your detailed feedback here]
"""
)


# Functions
def generate_questions(job_role: str, experience: int):
    chain = GENERATE_QUESTION_PROMPT | llm | parser
    raw = chain.invoke({"job_role": job_role, "experience": experience})
    questions = json.loads(raw)
    print("QUESTIONS =======================", questions)
    questions = [str(q) for q in questions]
    return questions


def evaulate_answers(job_role: str, experience: int, question: str, answer: str):
    chain = EVALUATE_ANSWER_PROMPT | llm | parser
    raw = chain.invoke(
        {
            "job_role": job_role,
            "experience": experience,
            "question": question,
            "answer": answer,
        }
    )
    print("FEEDBACK =======================", raw)
    return raw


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


class SubmitAnswerRequest(BaseModel):
    answer: str


class SubmitAnswerModel(BaseModel):
    question_idx: int
    question: str
    feedback: str
    next_question_idx: Optional[int] = None
    next_question: Optional[str] = None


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
async def get_session(session_id: str):
    state = sessions.get(session_id)
    return state


@app.post("/sessions/{session_id}/answers")
async def submit_answer(session_id: str, payload: SubmitAnswerRequest):
    # In memory data base
    state = sessions.get(session_id)
    if not state:
        return {"msg": "Session not found"}
    idx = state.current_question_index
    if idx >= 2:
        raise HTTPException(status_code=400, detail="All questions already answered")
    question = state.data[idx]["question"]

    # Save the answer
    state.data[idx]["answer"] = payload.answer.strip()

    # Evaluate
    feedback = evaulate_answers(
        state.job_role, state.experience, question, payload.answer.strip()
    )
    state.data[idx]["feedback"] = feedback
    # Move to next question
    state.current_question_index += 1

    next_question_index = None
    next_question = None
    if state.current_question_index < 2:
        next_question_index = state.current_question_index
        next_question = state.data[next_question_index]["question"]
    # saving to in memory db
    sessions[session_id] = state
    return SubmitAnswerModel(
        question_idx=idx,
        question=question,
        feedback=feedback,
        next_question_idx=next_question_index,
        next_question=next_question,
    )
