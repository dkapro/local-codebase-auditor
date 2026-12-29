# Local Codebase Auditor

Autonomous, local-first multi-agent codebase auditing and self-healing system built with **LangGraph**, **Model Context Protocol (MCP)**, **Ollama (`qwen2.5-coder:7b`)**, **pytest**, and **Langfuse**.

Instead of relying on cloud LLM APIs or simple regex wrappers, this system uses AST-based code inspection, automated test execution, and a conditional self-healing loop to diagnose bugs, apply targeted patches, and verify fixes fully locally.

## Architecture

```text
START -> Researcher (AST via MCP) -> Engineer (Patch Generation) -> Tester (pytest)
                                          ^                             |
                                          +------ retry (max 3) --------+ (if failed)
                                                                        v (if passed)
                                                                       END
```

1. **Researcher Agent**: Connects to the local MCP server (`mcp_server/server.py`) to inspect Python file symbols via `ast`, extract the relevant function/class source code, and generate a root-cause hypothesis.
2. **Engineer Agent**: Generates a targeted Python patch from the diagnosis (and any previous test failure logs) and applies it directly to the target file.
3. **Tester Node**: Runs `pytest` via the MCP tool and triggers a conditional retry loop (up to 3 attempts) if any test fails.
4. **Observability**: Traces every run—inputs, attempts, test status, root-cause hypotheses, and final patches—in a self-hosted **Langfuse** instance running via Docker Compose.

## Project Structure

```text
local-codebase-auditor/
├── agents/
│   ├── __init__.py
│   ├── graph.py          # LangGraph workflow, nodes, and conditional edges
│   └── state.py          # Pydantic state schema shared across agents
├── mcp_server/
│   ├── __init__.py
│   └── server.py         # MCP server exposing AST inspection & pytest tools
├── tests/
│   ├── sample_bug.py     # Target file with a sample bug
│   └── test_sample_bug.py# Automated pytest verification suite
├── cli.py                # CLI entry point with Langfuse tracing
├── docker-compose.yml    # Local Langfuse + PostgreSQL stack
├── requirements.txt      # Pinned Python dependencies
└── .gitignore
```

## Tech Stack

- **Orchestration**: LangGraph
- **Tooling Protocol**: Model Context Protocol (MCP) + Python `ast`
- **Local LLM Inference**: Ollama (`qwen2.5-coder:7b`)
- **Verification**: `pytest`
- **Observability**: Langfuse (self-hosted via Docker Compose & PostgreSQL)
- **Language**: Python 3.12+

## Quick Start

### 1. Prerequisites
- Python 3.12+
- [Ollama](https://ollama.com/) installed locally with `qwen2.5-coder:7b`:
  ```bash
  ollama pull qwen2.5-coder:7b
  ```
- Docker Desktop (for Langfuse tracing)

### 2. Clone & Install
```bash
git clone [https://github.com/dkapro/local-codebase-auditor.git](https://github.com/dkapro/local-codebase-auditor.git)
cd local-codebase-auditor

python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # macOS / Linux

pip install -r requirements.txt
```

### 3. Start Langfuse (Observability)
```bash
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

### 4. Run the Auditor
```bash
python cli.py \
  --file tests/sample_bug.py \
  --test tests/test_sample_bug.py \
  --issue "Division by zero when empty list is passed"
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

- [ ] FastAPI endpoint (`POST /audit`) for HTTP/CI integration
- [ ] Isolated Docker sandbox execution for `pytest`
- [ ] AST/diff-based patching for safer multi-function edits
