import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="Local Codebase Auditor",
    page_icon="",
    layout="wide",
)

st.title(" Local Codebase Auditor")
st.caption(
    "Autonomous multi-agent debugging & self-healing system "
    "(LangGraph · MCP · Ollama · Docker Sandbox · Langfuse)"
)

with st.sidebar:
    st.header("Configuration")
    api_url = st.text_input("FastAPI URL", value=API_URL)
    target_file = st.text_input("Target file", value="tests/sample_bug.py")
    test_file = st.text_input("Test file", value="tests/test_sample_bug.py")
    issue_description = st.text_area(
        "Issue description",
        value="Division by zero when empty list is passed",
        height=100,
    )
    run_btn = st.button(" Run Audit", type="primary", use_container_width=True)

if run_btn:
    with st.spinner("Agents are inspecting AST, patching code & running pytest in Docker..."):
        try:
            response = requests.post(
                f"{api_url.rstrip('/')}/audit",
                json={
                    "target_file": target_file,
                    "test_file": test_file,
                    "issue_description": issue_description,
                },
                timeout=120,
            )
            response.raise_for_status()
            data = response.json()
        except requests.exceptions.ConnectionError:
            st.error("Cannot reach FastAPI server. Start it with: `uvicorn api:app --reload`")
            st.stop()
        except Exception as exc:
            st.error(f"Audit failed: {exc}")
            st.stop()

    col1, col2, col3 = st.columns(3)
    with col1:
        status = " PASSED" if data["test_passed"] else " FAILED"
        st.metric("Test Status", status)
    with col2:
        st.metric("Attempts", data["attempts"])
    with col3:
        st.metric("Target", target_file)

    st.divider()

    left, right = st.columns(2)
    with left:
        st.subheader(" Root-Cause Hypothesis")
        st.info(data["hypothesis"])

        st.subheader(" Docker pytest Output")
        st.code(data["test_output"], language="text")

    with right:
        st.subheader(" Proposed AST Patch")
        st.code(data["proposed_patch"], language="python")
else:
    st.markdown(
        """
        ### How it works
        1. **Researcher** inspects Python AST symbols via MCP and diagnoses the root cause.
        2. **Engineer** generates a targeted fix and patches only the target function using `ast`.
        3. **Tester** verifies the fix inside an isolated, read-only Docker `pytest` container.
        
        Click ** Run Audit** in the sidebar to start.
        """
    )