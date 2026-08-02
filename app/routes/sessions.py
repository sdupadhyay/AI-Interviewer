import uuid
from fastapi import APIRouter, HTTPException
from app.models import (
    CreateSessionRequest,
    CreateSessionResponse,
    SessionState,
    SubmitAnswerRequest,
    SubmitAnswerModel,
)
from app.graph import interview_graph

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=CreateSessionResponse)
async def create_session(payload: CreateSessionRequest):
    session_id = uuid.uuid4().hex
    config = {"configurable": {"thread_id": session_id}}

    initial_state = {
        "job_role": payload.job_role,
        "experience": payload.experience,
        "data": [],
        "current_question_idx": 0,
        "interview_complete": False,
        "final_report": ""
    }

    # Start graph execution. Runs START -> get_job_role_and_experience -> generate_questions -> ask_question
    # and then pauses (interrupts) after ask_question node.
    interview_graph.invoke(initial_state, config=config)

    # Fetch the state values saved in checkpointer
    state = interview_graph.get_state(config)
    values = state.values

    # Retrieve generated questions
    questions = [q["question"] for q in values.get("data", [])]

    return CreateSessionResponse(
        sessionId=session_id,
        job_role=values["job_role"],
        experience=values["experience"],
        questions=questions,
        current_question_index=values.get("current_question_idx", 0)
    )


@router.get("/{session_id}", response_model=SessionState)
async def get_session(session_id: str):
    config = {"configurable": {"thread_id": session_id}}
    state = interview_graph.get_state(config)

    if not state.values:
        raise HTTPException(status_code=404, detail="Session not found")

    values = state.values
    return SessionState(
        job_role=values["job_role"],
        experience=values["experience"],
        current_question_index=values.get("current_question_idx", 0),
        data=values.get("data", []),
        final_report=values.get("final_report") or None
    )


@router.post("/{session_id}/answers", response_model=SubmitAnswerModel)
async def submit_answer(session_id: str, payload: SubmitAnswerRequest):
    config = {"configurable": {"thread_id": session_id}}
    state = interview_graph.get_state(config)

    if not state.values:
        raise HTTPException(status_code=404, detail="Session not found")

    values = state.values
    idx = values.get("current_question_idx", 0)
    data = values.get("data", [])

    if idx >= len(data):
        raise HTTPException(status_code=400, detail="All questions already answered")

    question = data[idx]["question"]

    # 1. Update the answer for the current question
    updated_data = list(data)
    updated_data[idx] = {
        "question": question,
        "answer": payload.answer.strip(),
        "feedback": ""
    }

    # 2. Update graph state checkpoint with the answer
    interview_graph.update_state(config, {"data": updated_data})

    # 3. Resume the graph execution (none input tells graph to continue from interrupt)
    interview_graph.invoke(None, config=config)

    # 4. Read the updated state values
    new_state = interview_graph.get_state(config)
    new_values = new_state.values

    feedback = new_values["data"][idx]["feedback"]
    next_question_idx = new_values.get("current_question_idx", 0)
    next_question = None

    if next_question_idx < len(new_values["data"]):
        next_question = new_values["data"][next_question_idx]["question"]
    else:
        next_question_idx = None

    return SubmitAnswerModel(
        question_idx=idx,
        question=question,
        feedback=feedback,
        next_question_idx=next_question_idx,
        next_question=next_question
    )


@router.get("/{session_id}/report")
async def get_final_report(session_id: str):
    config = {"configurable": {"thread_id": session_id}}
    state = interview_graph.get_state(config)

    if not state.values:
        raise HTTPException(status_code=404, detail="Session not found")

    values = state.values
    final_report = values.get("final_report")

    if not final_report:
        raise HTTPException(status_code=400, detail="Final report not generated yet")

    return {"final_report": final_report}
