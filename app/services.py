import json
from typing import List
from app.config import (
    GENERATE_QUESTION_PROMPT,
    EVALUATE_ANSWER_PROMPT,
    FINAL_REPORT_PROMPT,
    llm,
    parser,
)


def generate_questions(job_role: str, experience: int) -> List[str]:
    chain = GENERATE_QUESTION_PROMPT | llm | parser
    raw = chain.invoke({"job_role": job_role, "experience": experience})
    questions = json.loads(raw)
    print("QUESTIONS =======================", questions)
    questions = [str(q) for q in questions]
    return questions


def evaluate_answers(job_role: str, experience: int, question: str, answer: str) -> str:
    chain = EVALUATE_ANSWER_PROMPT | llm | parser
    raw = chain.invoke(
        {
            "job_role": job_role,
            "experience": experience,
            "question": question,
            "answer": answer,
        }
    )
    print(f"FEEDBACK OF INDIVIDUAL QUESTION =======================", raw)
    return raw


def build_final_report(job_role: str, experience: int, data: List[dict]) -> str:
    # Format text to pass to the final report prompt
    interview_result = []
    for i, row in enumerate(data, start=1):
        interview_result.append(
            f"Question {i}: {row.get('question', '')} \n"
            f"Answer {i}: {row.get('answer', '')} \n"
            f"Feedback {i}: {row.get('feedback', '')} \n" + ("-" * 50) + "\n"
        )
    results_blob = "\n".join(interview_result)
    chain = FINAL_REPORT_PROMPT | llm | parser
    final_report = chain.invoke(
        {
            "job_role": job_role,
            "experience": experience,
            "interview_results": results_blob,
        }
    )
    return final_report
