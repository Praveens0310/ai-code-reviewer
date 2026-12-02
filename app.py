"""AI Code Reviewer — Streamlit UI.

Paste code or upload a file, get severity-tagged findings, an overall
score, and auto-fix suggestions. Static analysis runs offline with no
API key; an LLM review section appears when OPENAI_API_KEY is set.
"""

from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from reviewer import analyse, llm_review, suggest_fixes

load_dotenv()

SEVERITY_EMOJI = {"Critical": "🔴", "Warning": "🟡", "Suggestion": "🔵"}
SEVERITY_ORDER = {"Critical": 0, "Warning": 1, "Suggestion": 2}

st.set_page_config(page_title="AI Code Reviewer", page_icon="🔍", layout="wide")
st.title("🔍 AI Code Reviewer")
st.write(
    "Paste code or upload a file and get a review: bugs, security issues, "
    "performance notes and style suggestions — with an overall score. "
    "Static checks run offline with no API key; set `OPENAI_API_KEY` in "
    "`.env` to also get an LLM review."
)

col_input, col_options = st.columns([3, 1])
with col_options:
    language_hint = st.selectbox(
        "Language (auto-detected from the file if uploaded)",
        ["Auto-detect", "Python", "JavaScript", "Java"],
    )
    run_llm = st.checkbox(
        "Include LLM review",
        value=False,
        disabled=not os.getenv("OPENAI_API_KEY"),
        help="Needs OPENAI_API_KEY in .env — see .env.example.",
    )
    if not os.getenv("OPENAI_API_KEY"):
        st.caption("LLM review is off: no `OPENAI_API_KEY` found.")

with col_input:
    uploaded = st.file_uploader(
        "Upload a code file", type=["py", "js", "jsx", "ts", "tsx", "java"]
    )
    code = st.text_area(
        "Or paste your code here",
        height=320,
        placeholder="def greet(name):\n    return f'Hello, {name}!'",
    )

if uploaded is not None:
    code = uploaded.read().decode("utf-8", errors="replace")
    filename = uploaded.name
    st.caption(f"Reviewing uploaded file: **{filename}**")
else:
    ext = {"Python": ".py", "JavaScript": ".js", "Java": ".java"}.get(
        language_hint, ".py"
    )
    filename = f"pasted_code{ext}"

if st.button("Review code", type="primary", disabled=not code.strip()):
    result = analyse(code, filename)

    st.subheader(f"Score: {result.score}/100 — {result.grade}")
    st.progress(result.score / 100)
    counts = result.counts
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🔴 Critical", counts["Critical"])
    c2.metric("🟡 Warning", counts["Warning"])
    c3.metric("🔵 Suggestion", counts["Suggestion"])
    c4.metric("Lines of code", result.lines_of_code)

    st.subheader("Findings")
    if not result.findings:
        st.success("No issues found. Nice work! 🎉")
    else:
        for severity in ["Critical", "Warning", "Suggestion"]:
            group = [f for f in result.findings if f.severity == severity]
            if not group:
                continue
            with st.expander(
                f"{SEVERITY_EMOJI[severity]} {severity} ({len(group)})",
                expanded=(severity == "Critical"),
            ):
                for finding in group:
                    st.markdown(
                        f"**Line {finding.line}** · {finding.category} — "
                        f"{finding.message}"
                    )
                    if finding.suggestion:
                        st.caption(f"→ {finding.suggestion}")

    fixed_code, fixes = suggest_fixes(code, result)
    if fixes:
        st.subheader("Suggested fixes")
        for fix in fixes:
            st.write(f"✅ {fix}")
        st.code(fixed_code, language=result.language.lower())

    if run_llm:
        st.subheader("🤖 LLM review")
        with st.spinner("Asking the LLM to review your code…"):
            try:
                review = llm_review(code, result.language, result)
                st.markdown(review or "No LLM review returned.")
            except RuntimeError as exc:
                st.error(str(exc))

st.divider()
st.caption(
    "Static checks are heuristic — they catch common patterns, not every "
    "bug. The LLM review needs an OpenAI API key and is a second opinion, "
    "not a guarantee. Always test your code."
)
