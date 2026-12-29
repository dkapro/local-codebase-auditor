from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from langfuse import Langfuse
from pydantic import BaseModel

from agents.graph import build_graph
from agents.state import AgentState

load_dotenv()

app = FastAPI(
    title="Local Codebase Auditor API",
    description="Autonomous multi-agent codebase auditing and self-healing API (LangGraph + MCP + Ollama).",
    version="0.1.0",
)

graph_app = build_graph()
langfuse = Langfuse()


class AuditRequest(BaseModel):
    target_file: str
    test_file: str
    issue_description: str


class AuditResponse(BaseModel):
    attempts: int
    test_passed: bool
    hypothesis: str
    test_output: str
    proposed_patch: str


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/audit", response_model=AuditResponse)
def run_audit(request: AuditRequest) -> AuditResponse:
    try:
        initial_state = AgentState(
            target_file=request.target_file,
            test_file=request.test_file,
            issue_description=request.issue_description,
        )

        trace = langfuse.trace(
            name="local-codebase-auditor-api",
            input=initial_state.model_dump(),
        )

        result = graph_app.invoke(initial_state)

        output_payload = {
            "attempts": result["attempts"],
            "test_passed": result["test_passed"],
            "hypothesis": result["hypothesis"],
            "test_output": result["test_output"],
            "proposed_patch": result["proposed_patch"],
        }
        trace.update(output=output_payload)
        langfuse.flush()

        return AuditResponse(**output_payload)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc