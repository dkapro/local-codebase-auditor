import json
import re
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from agents.state import AgentState
from mcp_server.server import (
    get_code_symbols,
    read_symbol_source,
    replace_function_via_ast,
    run_pytest,
)

from dotenv import load_dotenv
from langfuse import Langfuse

load_dotenv()

LLM_MODEL = "qwen2.5-coder:7b"
MAX_ATTEMPTS = 3
llm = ChatOllama(model=LLM_MODEL, temperature=0.0)


def researcher_node(state: AgentState) -> dict:
    """Inspects AST symbols and extracts relevant code to diagnose the issue."""
    symbols = get_code_symbols(state.target_file)
    symbols_json = json.dumps(symbols, indent=2)

    pick_prompt = (
        f"Issue description: {state.issue_description}\n\n"
        f"File symbols (AST summary):\n{symbols_json}\n\n"
        "Return ONLY the exact name of the single most relevant function or class "
        "to inspect next. Do not include any extra text, markdown, or quotes."
    )
    target_symbol_msg = llm.invoke([
        SystemMessage(content="You are a senior software engineer locating a bug."),
        HumanMessage(content=pick_prompt),
    ])
    symbol_name = str(target_symbol_msg.content).strip().strip("`'\"")
    source_code = read_symbol_source(state.target_file, symbol_name)

    analysis_prompt = (
        f"Issue description: {state.issue_description}\n\n"
        f"Target symbol: {symbol_name}\n"
        f"Source code:\n```python\n{source_code}\n```\n\n"
        "Write a concise root-cause hypothesis explaining what is causing the issue "
        "and what needs to be changed."
    )
    hypothesis_msg = llm.invoke([
        SystemMessage(content="You are a senior code auditor diagnosing a Python bug."),
        HumanMessage(content=analysis_prompt),
    ])

    return {
        "code_symbols": symbols_json,
        "relevant_source": source_code,
        "hypothesis": str(hypothesis_msg.content).strip(),
    }


def engineer_node(state: AgentState) -> dict:
    """Generates a targeted fix and applies it via AST patching."""
    feedback = ""
    if state.test_output:
        feedback = (
            f"\nPrevious attempt failed tests with output:\n"
            f"```\n{state.test_output}\n```\n"
            "Analyze the failure carefully and fix the code so that all tests pass."
        )

    fix_prompt = (
        f"Issue description: {state.issue_description}\n\n"
        f"Target file: {state.target_file}\n"
        f"Relevant source code:\n```python\n{state.relevant_source}\n```\n\n"
        f"Root-cause hypothesis:\n{state.hypothesis}\n"
        f"{feedback}\n\n"
        "Return ONLY the corrected full Python function or class code inside a "
        "```python ... ``` block. Do not include explanations outside the block."
    )
    patch_msg = llm.invoke([
        SystemMessage(content="You are a senior Python engineer writing a clean bug fix."),
        HumanMessage(content=fix_prompt),
    ])
    raw_content = str(patch_msg.content).strip()

    match = re.search(r"```python\s*(.*?)```", raw_content, re.DOTALL)
    fixed_code = match.group(1).strip() if match else raw_content

    # Extract function name and safely replace only that function via AST
    func_match = re.search(r"(?:async\s+)?def\s+(\w+)\s*\(", fixed_code)
    stripped_code = fixed_code.lstrip()
    if stripped_code.startswith("class "):
        try:
            import ast
            ast.parse(fixed_code)
            with open(state.target_file, "w", encoding="utf-8") as f:
                f.write(fixed_code + "\n")
        except SyntaxError as exc:
            return {
                "proposed_patch": fixed_code,
                "test_output": f"AST syntax check failed: {exc}",
                "attempts": state.attempts + 1,
            }
    else:
        # Otherwise extract function name and safely replace only that function via AST
        func_match = re.search(r"(?:async\s+)?def\s+(\w+)\s*\(", fixed_code)
        if func_match:
            func_name = func_match.group(1)
            try:
                replace_function_via_ast(state.target_file, func_name, fixed_code)
            except (ValueError, SyntaxError) as exc:
                return {
                    "proposed_patch": fixed_code,
                    "test_output": f"AST patch failed: {exc}",
                    "attempts": state.attempts + 1,
                }

    return {
        "proposed_patch": fixed_code,
        "relevant_source": f"# {state.target_file}\n{fixed_code}",
        "attempts": state.attempts + 1,
    }


def tester_node(state: AgentState) -> dict:
    """Runs pytest in the Docker sandbox to verify the applied fix."""
    if not state.test_file:
        return {
            "test_passed": False,
            "test_status": "unverified",
            "test_output": "No test file provided — patch was not verified in sandbox.",
        }

    result = run_pytest(state.test_file)
    return {
        "test_passed": result["passed"],
        "test_status": "passed" if result["passed"] else "failed",
        "test_output": result["output"],
    }


def should_retry(state: AgentState) -> str:
    """Conditional edge: retry if tests failed and attempts remain."""
    if state.test_passed or state.test_status == "unverified":
        return "end"
    if state.attempts >= MAX_ATTEMPTS:
        return "end"
    return "retry"


def build_graph():
    """Compiles the LangGraph workflow with a self-healing loop."""
    builder = StateGraph(AgentState)

    builder.add_node("researcher", researcher_node)
    builder.add_node("engineer", engineer_node)
    builder.add_node("tester", tester_node)

    builder.add_edge(START, "researcher")
    builder.add_edge("researcher", "engineer")
    builder.add_edge("engineer", "tester")
    builder.add_conditional_edges(
        "tester",
        should_retry,
        {
            "retry": "engineer",
            "end": END,
        },
    )

    return builder.compile()


if __name__ == "__main__":
    app = build_graph()
    initial_state = AgentState(
        target_file="tests/sample_bug.py",
        test_file="tests/test_sample_bug.py",
        issue_description="Division by zero crashes calculate_average when an empty list is passed.",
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
            "test_status": result["test_status"],
            "hypothesis": result["hypothesis"],
            "proposed_patch": result["proposed_patch"],
        }
    )
    langfuse.flush()

    print(
        f"\n=== ATTEMPTS: {result['attempts']} | STATUS: {result['test_status'].upper()} ==="
    )
    print("\n=== TEST OUTPUT ===")
    print(result["test_output"])
    print("\n=== FINAL PATCH ===")
    print(result["proposed_patch"])