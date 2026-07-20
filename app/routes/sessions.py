import uuid
from fastapi import APIRouter, HTTPException
from app.models import (
    CreateSessionRequest,
    CreateSessionResponse,
    SessionState,
    SubmitAnswerRequest,
    SubmitAnswerModel,
)
from app.storage import sessions
from app.services import generate_questions, evaluate_answers, build_final_report

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=CreateSessionResponse)
async def create_session(payload: CreateSessionRequest):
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


@router.get("/{session_id}", response_model=SessionState)
async def get_session(session_id: str):
    state = sessions.get(session_id)
    if not state:
        raise HTTPException(status_code=404, detail="Session not found")
    return state


@router.post("/{session_id}/answers", response_model=SubmitAnswerModel)
async def submit_answer(session_id: str, payload: SubmitAnswerRequest):
    state = sessions.get(session_id)
    if not state:
        raise HTTPException(status_code=404, detail="Session not found")
    
    idx = state.current_question_index
    if idx >= 2:
        raise HTTPException(status_code=400, detail="All questions already answered")
    
    question = state.data[idx]["question"]

    # Save the answer
    state.data[idx]["answer"] = payload.answer.strip()

    # Evaluate
    feedback = evaluate_answers(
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
    else:
        state.final_report = build_final_report(
            state.job_role, state.experience, state.data
        )
    
    # saving to in memory db
    sessions[session_id] = state
    return SubmitAnswerModel(
        question_idx=idx,
        question=question,
        feedback=feedback,
        next_question_idx=next_question_index,
        next_question=next_question,
    )


@router.get("/{session_id}/report")
async def get_final_report(session_id: str):
    state = sessions.get(session_id)
    if not state:
        raise HTTPException(status_code=404, detail="Session not found")
    if state.final_report is None:
        raise HTTPException(status_code=400, detail="Final report not generated yet")
    return {"final_report": state.final_report}
