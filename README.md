# AI Interviewer 🤖💬

A FastAPI-powered web application that conducts structured, multi-step technical interviews using **LangGraph** and **Gemini 2.5 Flash** (via LangChain).

---

## Folder Structure

Following clean software engineering principles, the codebase is modularized as follows:

```text
ai-interviewer/
├── main.py              # Application entrypoint
├── app/
│   ├── __init__.py
│   ├── config.py        # Environment variables, LLM clients, and prompts
│   ├── graph.py         # LangGraph workflow, nodes, and state machine
│   ├── models.py        # Pydantic schemas (FastAPI request/response validation)
│   ├── services.py      # Core LLM-calling business logic
│   └── routes/
│       ├── __init__.py
│       └── sessions.py  # FastAPI session endpoints (interfacing with LangGraph)
└── scratch/
    └── verify_flow.py   # Automated integration verification script
```

---

## How LangGraph Integrates with FastAPI (Behind the Scenes)

In a Jupyter notebook or simple script, a LangGraph workflow typically runs from start to end synchronously. However, web APIs (FastAPI) operate on a **stateless, asynchronous Request-Response lifecycle**. 

To handle this, we use **interrupts** and a **checkpointer** (`MemorySaver`) to pause and resume the graph across separate HTTP requests.

### Execution Flow Architecture

```mermaid
sequenceDiagram
    actor Candidate as Candidate (Browser)
    participant API as FastAPI Server
    participant Graph as LangGraph Engine (MemorySaver)

    Note over Candidate, Graph: 1. Create Session (POST /sessions)
    Candidate->>API: POST /sessions (job_role, experience)
    API->>Graph: interview_graph.invoke(initial_state, config={thread_id})
    Note over Graph: Node 1: get_job_role_and_experience<br/>Node 2: generate_questions<br/>Node 3: ask_question
    Graph-->>API: Pause Execution (Interrupt After 'ask_question')
    API-->>Candidate: Return Session ID + Generated Questions

    Note over Candidate, Graph: Candidate takes time to think and type...

    Note over Candidate, Graph: 2. Submit Answer (POST /sessions/{id}/answers)
    Candidate->>API: POST /sessions/{id}/answers (candidate answer)
    API->>Graph: Update state with answer: update_state(config, state_data)
    API->>Graph: Resume execution: invoke(None, config={thread_id})
    Note over Graph: Node 4: evaluate_answer (LLM Evaluation)<br/>Conditional Router Check: should_continue_interview?
    alt Case A: Next Question Exists
        Note over Graph: Loop back to Node 3: ask_question
        Graph-->>API: Pause Execution (Interrupt After 'ask_question')
        API-->>Candidate: Return Feedback + Next Question
    else Case B: Interview Finished
        Note over Graph: Node 5: generate_final_report<br/>Transition to END
        Graph-->>API: Execution Finished (Completed)
        API-->>Candidate: Return Final Feedback + Completion status
    end
```

### Trace Step-by-Step

1. **`POST /sessions`**:
   - We initialize the state dictionary and execute `interview_graph.invoke(initial_state, config=config)`.
   - LangGraph runs `get_job_role_and_experience` $\rightarrow$ `generate_questions` (calls Gemini to generate questions) $\rightarrow$ `ask_question`.
   - Because `ask_question` is configured in `interrupt_after=["ask_question"]`, the graph **pauses**, saves all generated state variables to memory (`MemorySaver` indexed by `thread_id`), and returns.
   - FastAPI parses the saved questions and returns them.

2. **`POST /sessions/{session_id}/answers`**:
   - The user submits their answer text.
   - We query the checkpointer state, update the `data` list with the candidate's answer, and run `interview_graph.update_state(config, {"data": updated_data})`.
   - We call `interview_graph.invoke(None, config=config)`. Passing `None` instructs LangGraph to **resume** exactly where it last paused.
   - LangGraph resumes and executes `evaluate_answer` (calling Gemini to evaluate the submitted answer and generate feedback).
   - The router runs: if there are questions remaining, it returns `"Continue"` $\rightarrow$ transitions back to `ask_question` $\rightarrow$ interrupts and pauses again. Otherwise, it returns `"Complete"` $\rightarrow$ runs `generate_final_report` $\rightarrow$ finishes (`END`).

---

## 💡 How to Integrate Any LangGraph Workflow in FastAPI

By following this pattern, you can expose any LangGraph state machine as a clean REST API:

### 1. Enable Stateful Checkpointing
To persist state between disconnected HTTP requests, compile your graph using a checkpointer:
```python
from langgraph.checkpoint.memory import MemorySaver

memory = MemorySaver()
compiled_graph = workflow.compile(checkpointer=memory)
```
*(For production, replace `MemorySaver` with a database checkpointer like `PostgresSaver` or `MongoSaver`).*

### 2. Isolate Sessions with Thread Configurations
Always pass a unique identifier (`thread_id`) via the `config` parameter on every graph method. This separates runtime instances for different users/sessions:
```python
config = {"configurable": {"thread_id": "session_or_user_uuid"}}
```

### 3. Use Interrupts to Await User Input
Configure your graph compilation to halt before or after nodes where human interaction is required (e.g. submitting a form, confirming an action, or typing an answer):
```python
compiled_graph = workflow.compile(
    checkpointer=memory, 
    interrupt_after=["wait_for_user_input_node"]
)
```

### 4. Hydrate User Inputs into State
When receiving a request from a user in a route, load the current state from the checkpointer, merge the user's input, and save it back using `update_state`:
```python
state = compiled_graph.get_state(config)
current_values = state.values

# Merge user input
current_values["user_response"] = payload.user_input

# Save updated values back to checkpoint
compiled_graph.update_state(config, current_values)
```

### 5. Resume Graph Execution
Call `invoke(None, config=config)` to resume the graph. Setting the input to `None` signals the graph engine to resume from its last checkpoint:
```python
compiled_graph.invoke(None, config=config)
```

### 6. Read and Respond
Once the graph finishes executing (or pauses at the next interrupt point), query the latest state values to send back the response:
```python
new_state = compiled_graph.get_state(config)
new_values = new_state.values

return {"result": new_values["some_output_key"]}
```
