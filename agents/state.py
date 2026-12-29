from typing import Literal, Optional
from pydantic import BaseModel, Field


class AgentState(BaseModel):
    """Shared state passed between nodes in the LangGraph workflow."""

    target_file: str = Field(..., description="Path to the Python file to audit.")
    issue_description: str = Field(..., description="Description of the bug or audit task.")

    # Filled by the Researcher agent
    code_symbols: Optional[str] = Field(
        default=None, description="AST summary (imports, classes, functions) of the target file."
    )
    relevant_source: Optional[str] = Field(
        default=None, description="Extracted source code of the suspicious symbol(s)."
    )
    hypothesis: Optional[str] = Field(
        default=None, description="Root-cause analysis produced by the Researcher."
    )

    # Filled by the Engineer agent
    proposed_patch: Optional[str] = Field(
        default=None, description="Suggested fix formatted as a git diff or updated code block."
    )

    # Control fields for retry loops (Tester agent)
    attempts: int = Field(default=0, description="Number of fix attempts made so far.")
    test_output: Optional[str] = Field(
        default=None, description="Output from running tests in the sandbox."
    )
    test_passed: bool = Field(default=False, description="Whether the latest test run passed.")
    test_status: Literal["passed", "failed", "unverified"] = Field(
        default="unverified",
        description="Verification status from the sandbox test runner.",
    )
    test_file: Optional[str] = Field(default=None, description="Path to the pytest test file.")