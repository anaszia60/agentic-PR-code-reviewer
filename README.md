# 🛡️ Agentic Code Reviewer System

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-2D3748?style=for-the-badge&logo=chainlink)](https://github.com/langchain-ai/langgraph)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit)](https://streamlit.io/)
[![Google Gemini](https://img.shields.io/badge/Google_Gemini-8E75C2?style=for-the-badge&logo=google)](https://deepmind.google/technologies/gemini/)
[![Qdrant](https://img.shields.io/badge/Qdrant-DF3A25?style=for-the-badge&logo=qdrant)](https://qdrant.tech/)

A production-grade, state-of-the-art **AI-powered automated code review system**. The system monitors GitHub PR events, fetches file diffs, retrieves relevant codebase context via Qdrant Hybrid Search & Cohere Reranking, triggers concurrent specialist review sub-agents, structures Pydantic code fixes, self-evaluates fixes through a multi-dimensional critique, and presents results in a beautiful **Human-in-the-Loop approval dashboard**.

---

## 📽️ Demo Preview
![Agent Review System Workflow](https://via.placeholder.com/800x450.gif?text=Agentic+PR+Review+and+Diff+Viewer+Dashboard+Demo)

*Placeholder for live dashboard animation. The Streamlit interface displays active PR states, glowing severity badges, live side-by-side diff code panels, confidence ratings, and approve/reject actions.*

---

## 📐 System Architecture

The workflow is constructed as a resilient State Graph with persistent in-memory checkpointing:

```mermaid
graph TD
    %% Ingestion & Retrieval
    Webhook[FastAPI /webhook/github] -->|Async Event| IngestionNode[1. PR Ingestion Node]
    IngestionNode -->|Extract Changed Files| RetrievalNode[2. Context Retrieval Node]
    RetrievalNode -->|Qdrant Hybrid Search + Cohere Rerank| AnalysisNode[3. Parallel Analysis Node]

    %% Parallel Sub-agents
    subgraph Parallel Sub-Agents [3. Parallel Analysis per File]
        BugAgent[a. Bug Hunter Agent]
        SecAgent[b. Security Scanner Agent]
        PerfAgent[c. Performance Reviewer Agent]
    end
    AnalysisNode --> BugAgent
    AnalysisNode --> SecAgent
    AnalysisNode --> PerfAgent

    %% Fix Generation & Self-Evaluation
    BugAgent & SecAgent & PerfAgent -->|Aggregate Issues| FixGenNode[4. Fix Generation Node]
    FixGenNode -->|Pydantic Fixes| SelfEvalNode[5. Self-Evaluation Node]
    SelfEvalNode -->|Critiques & Scores 0-100| HumanNode[6. Human-in-the-Loop Node]

    %% Interrupt & Decision
    HumanNode -->|LangGraph interrupt| StreamlitApp[Streamlit Dashboard]
    StreamlitApp -->|Approve/Reject| ResumeAPI[FastAPI Approve/Reject Endpoint]
    ResumeAPI -->|Resume Graph| ApplyFixNode[7. Apply Fix Node]
    ResumeAPI -->|Log Rejections| LearningNode[8. Learning Node]

    %% Apply/Learn
    ApplyFixNode -->|Local Sandbox Patch Editor| EndState[End Session]
    LearningNode -->|Update Local Rejection DB| EndState
```

---

## 🛠️ Tech Stack & Features

*   **FastAPI Backend**: Fully asynchronous endpoints supporting cryptographic signature verification (HMAC-SHA256) on webhook entry points.
*   **LangGraph Pipeline**: Multi-node state graphs compiling with native checkpointers (`MemorySaver`), interrupts, state rewrites, and thread management.
*   **Qdrant Vector Retriever**: Dynamic codebase hybrid search (dense embeddings + sparse rank-BM25) with Reciprocal Rank Fusion (RRF).
*   **Cohere Rerank**: Semantic ordering of retrieved chunks per changed file to maximize LLM contextual accuracy.
*   **Multi-specialist Analysis**: Runs three independent specialist subagents parallelly:
    *   `Bug Hunter Agent`: Audits algorithmic correctness, math hazards, boundary criteria, and null safety.
    *   `Security Scanner Agent`: Identifies OWASP Top 10 flaws, hardcoded credentials, and dynamic injections.
    *   `Performance Reviewer Agent`: Spotlights resource/file leaks, nested loops, and query bottlenecks.
*   **AST Sandbox Validator**: Inspects compiled proposed code blocks statically in an abstract syntax tree sandbox, catching unsafe imports (`subprocess`, `os`) and dangerous calls (`eval`, `exec`).
*   **Streamlit Glassmorphic Dashboard**: A gorgeous multi-page front-end showing live reviews with progressive confidence gauges, detailed self-critique metrics, and interactive charts displaying cost projections and defect classification.
*   **LangSmith Observability**: Traces execution latency, logs exact token consumption, maps Gemini API pricing, and registers performance metrics.

---

## 🚀 Setup & Execution Guide

### 1. Prerequisites
Ensure you have Python 3.10+ installed.

### 2. Installation
Clone the workspace repository and set up the Python virtual environment:
```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install requirements
pip install -r requirements.txt
```

### 3. Environment Secrets
Create a `.env` file in the project root:
```env
GEMINI_API_KEY=your_gemini_api_key
COHERE_API_KEY=your_cohere_api_key
GITHUB_WEBHOOK_SECRET=your_signature_secret
LANGCHAIN_TRACING_V2=false
```
*Note: If no API keys are supplied, the system operates seamlessly in high-fidelity simulator mode using built-in codebase pattern scanners, making it immediately testable out of the box!*

### 4. Running the Backend (FastAPI)
Spin up the backend routing engine:
```bash
.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 5. Running the Frontend (Streamlit Dashboard)
Open a new terminal session, activate `.venv`, and launch the dashboard:
```bash
.venv/bin/streamlit run dashboard/app.py
```
Open [http://localhost:8501](http://localhost:8501) in your browser.

### 6. Simulating a Pull Request Review Event
Use the CLI helper script to trigger a mock code review payload to the running server:
```bash
.venv/bin/python mock_utils/trigger_mock_pr.py --pr demo-101 --title "Feature: Optimize login auth and utils loops"
```
The FastAPI console will log the ingestion process, retrieval vectors, and concurrent reviews. Navigate to the **Live Review** tab on Streamlit to approve or reject the proposed patches.

---

## 📊 LangSmith Tracing Traceability
![LangSmith Dashboard](https://via.placeholder.com/800x300.png?text=LangSmith+Trace+and+Cost+Logger+Telemetry)

Every agent interaction registers custom metadata:
*   `issues_found`: Number of flaws identified.
*   `fixes_proposed`: Total code corrections structured.
*   `fixes_accepted_rate`: developer approval metrics.
*   `total_cost_usd`: Gemini input/output cost tracker.

---

## 🔒 Security Policy
The sandbox layer guarantees high execution security:
1.  **Input Sanitization**: Webhook payloads are automatically clipped to prevent large buffers.
2.  **Prompt Injection Mitigation**: PR titles are parsed for instructions overrides and sterilized automatically.
3.  **AST Import Inspection**: The execution pipeline statically verifies that no proposed code is executing dynamic evaluations (`eval()`) or loading unauthorized system libraries.
