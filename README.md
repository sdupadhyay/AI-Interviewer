# AI Interviewer 🤖💬

A stateful, portfolio-grade technical interviewing platform built with **FastAPI** and **LangGraph** (via LangChain). It dynamically generates tailored technical questions, conducts multi-step interactive interviews, and provides comprehensive performance reports with concurrent evaluation.

---

## 🚀 Key Features

*   🎯 **Dynamic Question Generation** – Generates custom technical questions tailored dynamically to a candidate's target job role and experience level.
*   ⚡ **Concurrent LLM Evaluation** – Leverages Python's `ThreadPoolExecutor` to evaluate all candidate answers in parallel, minimizing final report generation latency.
*   🔄 **Stateful Pause & Resume** – Bridges stateless HTTP APIs with stateful agent workflows using LangGraph interrupts and state checkpointing (`MemorySaver`).
*   📊 **Comprehensive Performance Reports** – Delivers a structured final assessment detailing overall competency scores, key strengths, areas for improvement, and a final recommendation.
*   💎 **Premium Glassmorphic Frontend** – Responsive, client-side UI styled with a modern bronze/warm stone palette, typography using Google Fonts (Inter & Outfit), and markdown-rendered evaluation reports.

---

## 🎨 User Interface (Screenshots & Demo)

> [!NOTE]
> *Working demo screenshots and videos will be showcased below.*

| Configure Role & Experience | Interactive Chat Session |
| --- | --- |
| *[Add Setup Screen Screenshot]* | *[Add Active Interview Screen Screenshot]* |

| Detailed Evaluation & Report | Demo Video |
| --- | --- |
| *[Add Report Screen Screenshot]* | *[Add Demo Video or GIF Link]* |

---

## 🏗️ Architecture & Execution Flow

Below is the execution flow showcasing how stateless FastAPI endpoints interact with the stateful, interrupt-driven LangGraph workflow.

```mermaid
sequenceDiagram
    actor Candidate as Candidate (Browser)
    participant API as FastAPI Server
    participant Graph as LangGraph Engine (MemorySaver)

    Note over Candidate, Graph: 1. Create Session (POST /sessions)
    Candidate->>API: POST /sessions {job_role, experience}
    API->>Graph: interview_graph.invoke(initial_state, config={thread_id})
    Note over Graph: Node 1: get_job_role_and_experience<br/>Node 2: generate_questions<br/>Node 3: ask_question
    Graph-->>API: Pause Execution (Interrupt After 'ask_question')
    API-->>Candidate: Return Session ID + Generated Questions

    Note over Candidate, Graph: Candidate takes time to think and type...

    Note over Candidate, Graph: 2. Submit Answer (POST /sessions/{id}/answers)
    Candidate->>API: POST /sessions/{id}/answers {answer}
    API->>Graph: Update state with answer: update_state(config, state_data)
    API->>Graph: Resume execution: invoke(None, config={thread_id})
    Note over Graph: Node 4: advance_question_node<br/>Conditional Router Check: should_continue_interview?
    alt Case A: Next Question Exists
        Note over Graph: Loop back to Node 3: ask_question
        Graph-->>API: Pause Execution (Interrupt After 'ask_question')
        API-->>Candidate: Return Feedback + Next Question
    else Case B: Interview Finished
        Note over Graph: Node 5: evaluate_all_answers (Parallel Executor)<br/>Node 6: generate_final_report<br/>Transition to END
        Graph-->>API: Execution Finished (Completed)
        API-->>Candidate: Return Final Feedback + Completion status
    end
```

### 🔄 LangGraph Workflow & State Transitions

The state machine is driven by a shared, thread-safe checkpointed state defined by `InterviewState`.

#### LangGraph State Schema (`InterviewState`)

```python
from typing import TypedDict, List

class InterviewState(TypedDict):
    job_role: str               # The target job role (e.g., "React Developer")
    experience: int             # The candidate's experience level in years
    data: List[dict]            # The list of: {"question": str, "answer": str, "feedback": str}
    current_question_idx: int   # Index pointer tracking the current active question
    interview_complete: bool    # Boolean flag indicating if the interview has finished
    final_report: str           # The markdown-compiled assessment & report generated at the end
```

Below is the workflow diagram showing how each LangGraph node reads or writes to this state schema:

```mermaid
graph TD
    classDef nodeStyle fill:#fdfbf7,stroke:#895834,stroke-width:1.5px,color:#301d11;
    classDef startEnd fill:#301d11,stroke:#301d11,color:#fff;
    classDef interruptNode fill:#fff8f0,stroke:#d05020,stroke-width:2px,stroke-dasharray: 5 5;

    START([START]):::startEnd
    
    subgraph Flow ["LangGraph Workflow Nodes"]
        direction TB
        N1["get_job_role_and_experience"]:::nodeStyle
        N2["generate_questions<br/>(Sets initial data list & current_question_idx = 0)"]:::nodeStyle
        N3["ask_question<br/>(Interrupt point - awaits HTTP answer)"]:::interruptNode
        N4["advance_question_node<br/>(Increments current_question_idx)"]:::nodeStyle
        N5{"should_continue?"}:::nodeStyle
        N6["evaluate_all_answers<br/>(Concurrently scores all responses in data)"]:::nodeStyle
        N7["generate_final_report<br/>(Compiles final_report)"]:::nodeStyle
    end

    END([END]):::startEnd

    %% Relations
    START --> N1
    N1 --> N2
    N2 --> N3
    N3 --> N4
    N4 --> N5
    N5 -->|Yes: Continue| N3
    N5 -->|No: Complete| N6
    N6 --> N7
    N7 --> END

    %% State representation
    subgraph State ["InterviewState Schema"]
        direction TB
        job_role["job_role: str"]
        experience["experience: int"]
        data["data: List[dict] <br/> [ { question, answer, feedback } ]"]
        current_question_idx["current_question_idx: int"]
        interview_complete["interview_complete: bool"]
        final_report["final_report: str"]
    end
    style State fill:#fbfcf8,stroke:#b28151,stroke-width:2px;

    %% Data flow mapping annotations
    N1 -.->|reads| job_role
    N1 -.->|reads| experience
    N2 -.->|writes questions| data
    N2 -.->|sets 0| current_question_idx
    N3 -.->|interrupted for candidate answer| data
    N4 -.->|increments| current_question_idx
    N5 -.->|reads index & length| current_question_idx
    N6 -.->|reads answers & writes feedback| data
    N7 -.->|writes final assessment| final_report
    N7 -.->|sets true| interview_complete
```

### Trace Step-by-Step


1.  **`POST /sessions`**:
    *   Initializes the state dictionary and runs `interview_graph.invoke(initial_state, config=config)`.
    *   LangGraph runs `get_job_role_and_experience` $\rightarrow$ `generate_questions` (generates the interview questions) $\rightarrow$ `ask_question`.
    *   Because `ask_question` is configured in `interrupt_after=["ask_question"]`, the graph **pauses**, persists all state variables to memory (`MemorySaver` indexed by `thread_id`), and returns.
    *   FastAPI fetches the questions from the state and sends them back to the frontend.
2.  **`POST /sessions/{session_id}/answers`**:
    *   The candidate submits their answer text.
    *   FastAPI retrieves the current session state, updates the data payload with the new answer, and updates the checkpoint: `interview_graph.update_state(config, {"data": updated_data})`.
    *   FastAPI executes `interview_graph.invoke(None, config=config)`. Passing `None` instructs LangGraph to **resume** execution from its last checkpoint.
    *   LangGraph executes `advance_question_node` and evaluates `should_continue_interview`.
        *   **Continue**: Loops back to `ask_question` and pauses again.
        *   **Complete**: Transitions to `evaluate_all_answers` where all candidate answers are scored in parallel using a thread pool. It then runs `generate_final_report` and transitions to `END`.

---

## ⚙️ How LangGraph Integrates with FastAPI

In standard scripts, LangGraph workflows run synchronously from start to finish. In web APIs, we bridge stateless endpoints and stateful agent graphs using the following pattern:

### 1. Enable Stateful Checkpointing
To persist session states between disconnected HTTP requests, compile the graph with a checkpointer:
```python
from langgraph.checkpoint.memory import MemorySaver

memory = MemorySaver()
compiled_graph = workflow.compile(checkpointer=memory)
```

### 2. Isolate Sessions with Thread Configurations
Generate a unique thread/session ID for each candidate. Pass it on every graph call to separate concurrent interviews:
```python
config = {"configurable": {"thread_id": "session_or_candidate_uuid"}}
```

### 3. Use Interrupts to Wait for User Input
Configure your graph compilation to halt before or after nodes where candidate input is required:
```python
compiled_graph = workflow.compile(
    checkpointer=memory, 
    interrupt_after=["ask_question"]
)
```

### 4. Hydrate User Inputs into State & Resume
Upon receiving user replies, fetch the checkpoint, write the payload, and resume:
```python
# 1. Update state checkpoint
compiled_graph.update_state(config, {"data": updated_data})

# 2. Resume by invoking with None input
compiled_graph.invoke(None, config=config)
```

---

## 📂 Project Directory Structure

```text
ai-interviewer/
├── main.py              # Application entrypoint (FastAPI app & routers)
├── index.html           # Gorgeous glassmorphic frontend UI
├── pyproject.toml       # Poetry/Pip/UV configuration file
├── requirements.txt     # Python project dependencies
├── app/
│   ├── __init__.py
│   ├── config.py        # Environment variables, LLM clients, and prompts
│   ├── graph.py         # LangGraph workflow, nodes, and state machine
│   ├── models.py        # Pydantic schemas (Request/Response schemas)
│   ├── services.py      # Core LLM-calling business logic
│   └── routes/
│       ├── __init__.py
│       └── sessions.py  # REST API endpoints (Interfacing with LangGraph)
└── scratch/
    └── .gitkeep         # Temporary developer sandbox directory
```

---

## 🚀 Quick Start & Installation

### Prerequisites
*   Python `3.10` or higher
*   A Groq API key or Google Gemini API key

### 1. Clone the Repository
```bash
git clone https://github.com/your-username/ai-interviewer.git
cd ai-interviewer
```

### 2. Set Up a Virtual Environment & Dependencies
We recommend using `uv` or `venv` to manage your environment:

Using standard `venv`:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Using `uv` (faster):
```bash
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

### 3. Configure Environment Variables
Create a `.env` file in the root of the project:
```env
GROQ_API_KEY=your_groq_api_key_here
# Optional: GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Run the Application
Start the FastAPI server using Uvicorn:
```bash
uvicorn main:app --reload
```
Open your browser and navigate to **`http://localhost:8000`** to view the frontend interface.

---

## 🔌 API Reference

### 1. Create a New Session
*   **Endpoint**: `POST /sessions`
*   **Request Body**:
    ```json
    {
      "job_role": "React Developer",
      "experience": 3
    }
    ```
*   **Response**:
    ```json
    {
      "sessionId": "4be7f394c8b04a4387d60980ff36b0fa",
      "job_role": "React Developer",
      "experience": 3,
      "current_question_index": 0,
      "questions": [
        "Explain the virtual DOM and how React updates it.",
        "What is the difference between useMemo and useCallback?"
      ]
    }
    ```

### 2. Submit Candidate Answer
*   **Endpoint**: `POST /sessions/{session_id}/answers`
*   **Request Body**:
    ```json
    {
      "answer": "The virtual DOM is a lightweight copy of the real DOM..."
    }
    ```
*   **Response**:
    ```json
    {
      "question_idx": 0,
      "question": "Explain the virtual DOM and how React updates it.",
      "feedback": "Score: 9/10\nTechnical Accuracy: 9/10\nFeedback: Great description of diffing...",
      "next_question_idx": 1,
      "next_question": "What is the difference between useMemo and useCallback?"
    }
    ```

### 3. Get Session State
*   **Endpoint**: `GET /sessions/{session_id}`
*   **Response**: Returns the current state of the interview session including answers and feedback.

### 4. Get Final Assessment Report
*   **Endpoint**: `GET /sessions/{session_id}/report`
*   **Response**:
    ```json
    {
      "final_report": "# Interview Report\n\n### Overall Assessment...\n..."
    }
    ```

---

## 🛠️ Tech Stack & Dependencies

*   **Backend Framework**: [FastAPI](https://fastapi.tiangolo.com/) - High-performance asynchronous Python web framework.
*   **AI Agent Orchestration**: [LangGraph](https://langchain-ai.github.io/langgraph/) - Library for building stateful, multi-agent workflows.
*   **LLM Providers**: [Groq](https://groq.com/) (Llama 3.3 70B) & [Google Gemini](https://ai.google.dev/) via [LangChain](https://www.langchain.com/).
*   **Frontend**: HTML5, Vanilla JavaScript, [Tailwind CSS](https://tailwindcss.com/) (CDN), and [MarkedJS](https://marked.js.org/) for Markdown parsing.
*   **State Validation**: [Pydantic v2](https://docs.pydantic.dev/) for data schemas.
