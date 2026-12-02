#!/usr/bin/env python3
"""CLI for the AI Code Reviewer.

Usage:
    python review.py sample_code/buggy_example.py
    python review.py path/to/file.py --json
    python review.py path/to/file.py --llm        # needs OPENAI_API_KEY
    cat file.py | python review.py                # read from stdin
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from reviewer import analyse, llm_review, suggest_fixes

SEVERITY_ICON = {"Critical": "🔴", "Warning": "🟡", "Suggestion": "🔵"}


def _print_report(result, filename: str) -> None:
    counts = result.counts
    print(f"\n{'=' * 64}")
    print(f"Code review: {filename}")
    print(f"Language: {result.language}   |   Lines: {result.lines_of_code}")
    print(f"Score: {result.score}/100 — {result.grade}")
    print(f"Findings: {counts['Critical']} Critical, {counts['Warning']} "
          f"Warning, {counts['Suggestion']} Suggestion")
    print(f"{'=' * 64}")
    if not result.findings:
        print("No issues found. Nice work! 🎉")
        return
    for finding in result.findings:
        icon = SEVERITY_ICON[finding.severity]
        print(f"\n{icon} [{finding.severity}] line {finding.line} "
              f"— {finding.category}")
        print(f"   {finding.message}")
        if finding.suggestion:
            print(f"   → {finding.suggestion}")


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="AI Code Reviewer — static analysis (+ optional LLM "
                    "review) for Python, JavaScript and Java."
    )
    parser.add_argument("path", nargs="?",
                        help="File to review (.py, .js, .java). "
                             "Reads from stdin if omitted.")
    parser.add_argument("--json", action="store_true",
                        help="Print the result as JSON.")
    parser.add_argument("--llm", action="store_true",
                        help="Also run the LLM review (needs "
                             "OPENAI_API_KEY).")
    parser.add_argument("--fix", action="store_true",
                        help="Print auto-fixed code (removes unused "
                             "imports) after the report.")
    args = parser.parse_args(argv)

    if args.path:
        file_path = Path(args.path)
        if not file_path.exists():
            print(f"Error: file not found: {args.path}", file=sys.stderr)
            return 2
        code = file_path.read_text(encoding="utf-8")
        filename = file_path.name
    else:
        code = sys.stdin.read()
        filename = "<stdin>"
        if not code.strip():
            print("Error: no code provided (pass a file or pipe code in).",
                  file=sys.stderr)
            return 2

    result = analyse(code, filename)

    if args.json:
        payload = result.as_dict()
        payload["file"] = filename
        if args.llm:
            payload["llm_review"] = llm_review(code, result.language, result)
        print(json.dumps(payload, indent=2))
        return 0

    _print_report(result, filename)

    fixed_code, fixes = suggest_fixes(code, result)
    if args.fix:
        if fixes:
            print("\n--- Auto-fixed code (unused imports removed) ---")
            print(fixed_code)
        else:
            print("\nNo safe automatic fixes apply to this file.")

    if args.llm:
        print("\n--- LLM review ---")
        review = llm_review(code, result.language, result)
        if review:
            print(review)
        else:
            print("Skipped: OPENAI_API_KEY is not set. "
                  "Copy .env.example to .env and add your key to enable it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
