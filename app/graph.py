from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict, List
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from app.services import generate_questions, evaluate_answers, build_final_report


class InterviewState(TypedDict):
    job_role: str
    experience: int
    data: List[dict]  # List of {"question": str, "answer": str, "feedback": str}
    current_question_idx: int
    interview_complete: bool
    final_report: str


def get_job_role_and_experience_node(state: InterviewState):
    # This node is a pass-through since job_role & experience are already in the initial state
    return {}


def generate_questions_node(state: InterviewState):
    # Call the service to generate questions
    questions = generate_questions(
        job_role=state["job_role"], experience=state["experience"]
    )
    # Populate the data structure with empty answers and feedbacks
    data = [{"question": q, "answer": "", "feedback": ""} for q in questions]
    return {"data": data, "current_question_idx": 0}


def ask_question_node(state: InterviewState):
    # Pass-through node representing the state where the system asks a question
    # and halts because the graph is configured to interrupt after this node.
    return {}


def advance_question_node(state: InterviewState):
    # Simply increment the index to transition to the next step
    return {"current_question_idx": state["current_question_idx"] + 1}


def evaluate_answer_node(state: InterviewState):
    idx = state["current_question_idx"]
    question = state["data"][idx]["question"]
    answer = state["data"][idx]["answer"]

    feedback = evaluate_answers(
        job_role=state["job_role"],
        experience=state["experience"],
        question=question,
        answer=answer,
    )

    # Update the data list with the feedback
    updated_data = list(state["data"])
    updated_data[idx] = {"question": question, "answer": answer, "feedback": feedback}

    return {"data": updated_data, "current_question_idx": idx + 1}


def evaluate_all_answers(state: InterviewState):
    data = state["data"]
    updated_data = []
    
    with ThreadPoolExecutor() as executor:
        futures = [
            executor.submit(
                evaluate_answers,
                job_role=state["job_role"],
                experience=state["experience"],
                question=que["question"],
                answer=que["answer"],
            )
            for que in data
        ]
        feedbacks = [future.result() for future in futures]

    #  Zip feedbacks back into the state data
    for que, feedback in zip(data, feedbacks):
        updated_data.append(
            {"question": que["question"], "answer": que["answer"], "feedback": feedback}
        )
    return {"data": updated_data}


def generate_final_report_node(state: InterviewState):
    report = build_final_report(
        job_role=state["job_role"], experience=state["experience"], data=state["data"]
    )
    return {"final_report": report, "interview_complete": True}


def should_continue_interview(state: InterviewState):
    idx = state.get("current_question_idx", 0)
    total = len(state.get("data", [])) or 2
    if idx < total:
        return "Continue"
    else:
        return "Complete"


# Build Graph
workflow = StateGraph(InterviewState)

# Add Nodes
workflow.add_node("get_job_role_and_experience", get_job_role_and_experience_node)
workflow.add_node("generate_questions", generate_questions_node)
workflow.add_node("ask_question", ask_question_node)
workflow.add_node("advance_question_node",advance_question_node)
# workflow.add_node("evaluate_answer", evaluate_answer_node)
workflow.add_node("generate_final_report", generate_final_report_node)
workflow.add_node("evaluate_all_answers", evaluate_all_answers)
# Add Edges
workflow.add_edge(START, "get_job_role_and_experience")
workflow.add_edge("get_job_role_and_experience", "generate_questions")
workflow.add_edge("generate_questions", "ask_question")
# workflow.add_edge("ask_question", "evaluate_answer")
workflow.add_edge("ask_question","advance_question_node")
# Add Conditional Edges
workflow.add_conditional_edges(
    "advance_question_node",
    should_continue_interview,
    {"Continue": "ask_question", "Complete": "evaluate_all_answers"},
)
workflow.add_edge("evaluate_all_answers", "generate_final_report")
workflow.add_edge("generate_final_report", END)

# In-memory checkpointer for state preservation across API requests
memory = MemorySaver()

# Compile Graph with interruption after asking a question
interview_graph = workflow.compile(
    checkpointer=memory, interrupt_after=["ask_question"]
)
