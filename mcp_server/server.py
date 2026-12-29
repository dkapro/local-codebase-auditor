import ast
import os
import subprocess
import textwrap
from pathlib import Path
from typing import Any
from mcp.server.mcpserver import MCPServer

# Initialize the MCP server
mcp = MCPServer("local-codebase-auditor")


@mcp.tool()
def get_code_symbols(file_path: str) -> dict[str, Any]:
    """
    Parse a Python file using AST and return its imports, classes, and functions.
    Allows the agent to inspect file structure without reading the entire source code.
    """
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return {"error": f"File not found: {file_path}"}

    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as e:
        return {"error": f"Syntax error in {file_path}: {e}"}

    imports: list[str] = []
    classes: list[dict[str, Any]] = []
    functions: list[dict[str, Any]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names = ", ".join(alias.name for alias in node.names)
            imports.append(f"from {module} import {names}")

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [
                n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            classes.append({
                "name": node.name,
                "lines": f"{node.lineno}-{node.end_lineno}",
                "methods": methods,
            })
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [arg.arg for arg in node.args.args]
            functions.append({
                "name": node.name,
                "lines": f"{node.lineno}-{node.end_lineno}",
                "args": args,
            })

    return {
        "file": str(path),
        "imports": sorted(set(imports)),
        "classes": classes,
        "functions": functions,
    }


@mcp.tool()
def read_symbol_source(file_path: str, symbol_name: str) -> str:
    """
    Return the source code of a specific function or class from a Python file.
    """
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return f"Error: file not found: {file_path}"

    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as e:
        return f"Syntax error in {file_path}: {e}"

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == symbol_name:
                segment = ast.get_source_segment(source, node)
                if segment is not None:
                    return f"# {file_path}:{node.lineno}-{node.end_lineno}\n{segment}"

    return f"Symbol '{symbol_name}' not found in {file_path}"


@mcp.tool()
def run_pytest(test_path: str, timeout: int = 30) -> dict[str, Any]:
    """
    Run pytest on the specified test file or directory inside an isolated Docker sandbox.
    """
    workspace = os.path.abspath(os.getcwd())
    cmd = [
        "docker", "run", "--rm",
        "--network", "none",
        "--memory", "256m",
        "--cpus", "1.0",
        "-v", f"{workspace}:/workspace:ro",
        "auditor-sandbox",
        "python", "-m", "pytest", test_path, "-q", "--tb=short",
        "-o", "cache_dir=/tmp/pytest_cache",
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "passed": result.returncode == 0,
            "exit_code": result.returncode,
            "output": (result.stdout + "\n" + result.stderr).strip(),
        }
    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "exit_code": -1,
            "output": f"Sandbox timeout: pytest exceeded {timeout}s limit.",
        }


@mcp.tool()
def replace_function_via_ast(file_path: str, func_name: str, new_code: str) -> str:
    """Safely replace a single function or method definition using AST line ranges and preserved indentation."""
    with open(file_path, "r", encoding="utf-8") as f:
        source = f.read()

    tree = ast.parse(source)
    target_node = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            target_node = node
            break

    if target_node is None:
        raise ValueError(f"Function '{func_name}' not found in {file_path}")

    lines = source.splitlines(keepends=True)
    # Include decorators so they aren't duplicated on patch
    start = (
        target_node.decorator_list[0].lineno - 1
        if target_node.decorator_list
        else target_node.lineno - 1
    )
    end = target_node.end_lineno

    # Preserve original indentation (fixes IndentationError for class methods)
    indent = " " * target_node.col_offset
    normalized_patch = textwrap.dedent(new_code).strip()
    indented_patch = textwrap.indent(normalized_patch, indent) + "\n"

    patched_lines = lines[:start] + [indented_patch] + lines[end:]
    patched_source = "".join(patched_lines)

    # Sanity check: ensure the resulting file is still valid Python syntax
    ast.parse(patched_source)

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(patched_source)

    return patched_source


if __name__ == "__main__":
    # Run the server over standard stdio transport
    mcp.run()