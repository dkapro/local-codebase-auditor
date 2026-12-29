import argparse
from dotenv import load_dotenv
from langfuse import Langfuse

from agents.graph import build_graph
from agents.state import AgentState

load_dotenv()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Local multi-agent codebase auditor (LangGraph + MCP + Ollama)."
    )
    parser.add_argument("--file", required=True, help="Path to the target Python file.")
    parser.add_argument("--test", required=True, help="Path to the pytest test file.")
    parser.add_argument("--issue", required=True, help="Short description of the bug/issue.")
    args = parser.parse_args()

    app = build_graph()
    initial_state = AgentState(
        target_file=args.file,
        test_file=args.test,
        issue_description=args.issue,
    )

    langfuse = Langfuse()
    trace = langfuse.trace(
        name="local-codebase-auditor",
        input=initial_state.model_dump(),
    )

    result = app.invoke(initial_state)

    trace.update(
        output={
            "attempts": result["attempts"],
            "test_passed": result["test_passed"],
            "hypothesis": result["hypothesis"],
            "proposed_patch": result["proposed_patch"],
        }
    )
    langfuse.flush()

    print(f"\n=== ATTEMPTS: {result['attempts']} | PASSED: {result['test_passed']} ===")
    print("\n=== TEST OUTPUT ===")
    print(result["test_output"])
    print("\n=== FINAL PATCH ===")
    print(result["proposed_patch"])


if __name__ == "__main__":
    main()