# Local Codebase Auditor

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-1C3C3C?style=for-the-badge)
![MCP](https://img.shields.io/badge/MCP-Tooling-6E56CF?style=for-the-badge)
![Ollama](https://img.shields.io/badge/Ollama-qwen2.5--coder%3A7b-000000?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Sandbox-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-Verification-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Langfuse](https://img.shields.io/badge/Langfuse-Observability-000000?style=for-the-badge)
![CI](https://github.com/dkapro/local-codebase-auditor/actions/workflows/ci.yml/badge.svg)
Autonomous, local-first multi-agent codebase auditing and self-healing system built with **LangGraph**, **Model Context Protocol (MCP)**, **Ollama (`qwen2.5-coder:7b`)**, **FastAPI**, **Docker**, **pytest**, and **Langfuse**.

Instead of relying on cloud LLM APIs or brittle text replacement, this system uses AST-based code inspection and patching, isolated Docker sandbox test execution, and a conditional self-healing loop to diagnose bugs, apply targeted patches, and verify fixes fully locally.

## Agent Workflow

```mermaid
flowchart LR
    Start([START]) --> Researcher["🔍 Researcher<br/>(AST symbols & diagnosis)"]
    Researcher --> Engineer["🛠️ Engineer<br/>(AST patch generation)"]
    Engineer --> Tester["🧪 Tester<br/>(Docker pytest sandbox)"]
    Tester -->|Passed| End([END])
    Tester -->|"Failed & attempts < 3"| Engineer
    Tester -->|"Max attempts reached"| End
```

1. **Researcher Agent**: Connects to the local MCP server (`mcp_server/server.py`) to inspect Python file symbols via `ast`, extract the relevant function/class source code, and generate a root-cause hypothesis.
2. **Engineer Agent**: Generates a targeted Python fix from the diagnosis (and any previous test failure logs) and safely replaces only the target function using `replace_function_via_ast` with syntax validation (`ast.parse`) before writing.
3. **Tester Node**: Runs `pytest` inside an isolated, read-only Docker container (`--network none`, memory/CPU limits, timeout protection) and triggers a conditional retry loop (up to 3 attempts) if any test fails.
4. **API & CLI Layers**: Exposes both a command-line interface (`cli.py`) and a REST API (`api.py` with `POST /audit` and `GET /health`).
5. **Observability**: Traces every run—inputs, attempts, test status, root-cause hypotheses, and final patches—in a self-hosted **Langfuse** instance running via Docker Compose.

## Web UI Demo (Streamlit)

![Streamlit UI Demo](docs/ui_demo.png)
## Observability (Langfuse Trace)

![Langfuse Trace](docs/langfuse_trace.png)

## Evaluation Benchmark

Tested across 7 bug categories using `qwen2.5-coder:7b` locally in an isolated Docker `pytest` sandbox (`python -m evals.run_evals`):

| Case | Category | Status | Attempts | Time (s) |
| :--- | :--- | :---: | :---: | :---: |
| `zero_div` | Edge case | **PASSED** | 1 | 5.6 |
| `off_by_one` | Loop / index | **PASSED** | 1 | 2.7 |
| `mutable_default` | Python gotcha | **PASSED** | 1 | 3.6 |
| `class_method` | Class method (AST indent) | **PASSED** | 1 | 5.1 |
| `decorator_method` | Decorator preservation | **PASSED** | 1 | 4.6 |
| `key_error` | Dict access | **PASSED** | 1 | 5.2 |
| `palindrome_case` | String logic | **PASSED** | 1 | 4.3 |

**Pass rate:** 7/7 (100%)
## System Architecture

```mermaid
flowchart TB
    subgraph Entry["Entry Points"]
        CLI["cli.py (CLI)"]
        API["api.py (FastAPI /audit)"]
    end

    subgraph Core["Orchestration"]
        Graph["LangGraph Workflow<br/>(agents/graph.py)"]
        Ollama["Ollama LLM<br/>(qwen2.5-coder:7b)"]
    end

    subgraph Tools["MCP Tooling (mcp_server/server.py)"]
        AST["AST Inspector & Patcher<br/>(get_code_symbols / replace_function_via_ast)"]
        Sandbox["Docker Sandbox<br/>(--network none, :ro mount, 256m RAM)"]
    end

    Obs["Langfuse + PostgreSQL<br/>(docker-compose.yml)"]

    CLI --> Graph
    API --> Graph
    Graph <--> Ollama
    Graph <--> AST
    Graph <--> Sandbox
    CLI -.traces.-> Obs
    API -.traces.-> Obs
```

## Project Structure

```text
local-codebase-auditor/
├── agents/
│   ├── __init__.py
│   ├── graph.py            # LangGraph workflow, AST patching integration & retry loop
│   └── state.py            # Pydantic state schema shared across agents
├── mcp_server/
│   ├── __init__.py
│   └── server.py           # MCP server: AST inspection, AST patching & sandboxed pytest
├── tests/
│   ├── sample_bug.py       # Target file with a sample bug
│   └── test_sample_bug.py  # Automated pytest verification suite
├── api.py                  # FastAPI REST API wrapper (/audit, /health, /docs)
├── cli.py                  # CLI entry point with Langfuse tracing
├── docker-compose.yml      # Local Langfuse + PostgreSQL stack
├── Dockerfile.sandbox      # Isolated read-only pytest execution image
├── requirements.txt        # Pinned Python dependencies
└── .gitignore
```

## Quick Start

### 1. Prerequisites
- Python 3.12+
- [Ollama](https://ollama.com/) installed locally with `qwen2.5-coder:7b`:
  ```bash
  ollama pull qwen2.5-coder:7b
  ```
- Docker Desktop (for Langfuse tracing and the `pytest` sandbox)

### 2. Clone & Install
```bash
git clone [https://github.com/dkapro/local-codebase-auditor.git](https://github.com/dkapro/local-codebase-auditor.git)
cd local-codebase-auditor

python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # macOS / Linux

pip install -r requirements.txt
```

### 3. Build the Test Sandbox & Start Langfuse
```bash
docker build -f Dockerfile.sandbox -t auditor-sandbox .
docker compose up -d
```
1. Open `http://localhost:3000` in your browser and create a local account.
2. Create a project and go to **Settings -> API Keys -> Create new API keys**.
3. Create a `.env` file in the project root:
   ```env
   LANGFUSE_PUBLIC_KEY=pk-lf-...
   LANGFUSE_SECRET_KEY=sk-lf-...
   LANGFUSE_HOST=http://localhost:3000
   ```

### 4. Run via CLI
```bash
python cli.py \
  --file tests/sample_bug.py \
  --test tests/test_sample_bug.py \
  --issue "Division by zero when empty list is passed"
```

### 5. Run via REST API (FastAPI)
```bash
uvicorn api:app --reload
```
Open Swagger UI at `http://127.0.0.1:8000/docs` and send a request to `POST /audit`:
```json
{
  "target_file": "tests/sample_bug.py",
  "test_file": "tests/test_sample_bug.py",
  "issue_description": "Division by zero when empty list is passed"
}
```

### Example Output
```text
=== ATTEMPTS: 1 | PASSED: True ===

=== TEST OUTPUT ===
..                                                                       [100%]
2 passed in 0.01s

=== FINAL PATCH ===
def calculate_average(numbers: list[float]) -> float:
    """Return the arithmetic mean of a list of numbers."""
    if not numbers:
        return 0.0  # Return 0.0 for an empty list
    return sum(numbers) / len(numbers)
```

## Roadmap

- [x] FastAPI endpoint (`POST /audit`) for HTTP/CI integration
- [x] Isolated Docker sandbox execution for `pytest`
- [x] AST-based single-function patching with syntax validation
