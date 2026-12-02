"""Static code analysis engine for the AI Code Reviewer.

Runs entirely offline — no API key needed. It combines:

* Python AST analysis (syntax errors, unused imports/variables,
  long functions, complexity estimate)
* Regex / line-based checks that work for Python, JavaScript and Java
  (TODOs, eval/exec, hardcoded secrets, dangerous calls, long lines)

Findings are severity-tagged (Critical / Warning / Suggestion) and
rolled up into an overall score out of 100.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

SEVERITY_POINTS = {"Critical": 15, "Warning": 7, "Suggestion": 3}
LONG_FUNCTION_LINES = 50
LONG_LINE_CHARS = 120
COMPLEXITY_WARNING = 10

SECRET_PATTERNS = [
    (re.compile(r"(?i)(password|passwd|pwd)\s*[:=]\s*['\"][^'\"]{3,}['\"]"),
     "Hardcoded password"),
    (re.compile(r"(?i)(api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
     "Hardcoded API key / secret"),
    (re.compile(r"(?i)aws[_-]?secret[_-]?access[_-]?key\s*[:=]\s*['\"][^'\"]+['\"]"),
     "Hardcoded AWS secret key"),
]

DANGEROUS_PATTERNS = [
    (re.compile(r"\beval\s*\("), "Use of eval()",
     "eval() executes arbitrary code. Replace it with a safe parser "
     "(e.g. ast.literal_eval, json.loads, or an explicit dispatch dict)."),
    (re.compile(r"\bexec\s*\("), "Use of exec()",
     "exec() executes arbitrary code. Replace it with explicit function "
     "calls or a dispatch dict."),
    (re.compile(r"os\.system\s*\("), "Use of os.system()",
     "os.system() runs shell commands and is injection-prone. Use "
     "subprocess.run([...]) with a list of arguments instead."),
    (re.compile(r"subprocess\.(run|Popen|call)\s*\([^)]*shell\s*=\s*True"),
     "subprocess with shell=True",
     "shell=True lets shell metacharacters through. Pass the command as "
     "a list and keep shell=False."),
    (re.compile(r"pickle\.loads?\s*\("), "Use of pickle.load(s)",
     "Unpickling untrusted data can execute arbitrary code. Use json or "
     "another safe serialisation format."),
    (re.compile(r"yaml\.load\s*\([^)]*Loader\s*=\s*yaml\.Loader"),
     "Unsafe yaml.load()",
     "yaml.load() without SafeLoader can construct arbitrary objects. "
     "Use yaml.safe_load() instead."),
    (re.compile(r"\binnerHTML\s*="), "Assigning to innerHTML",
     "innerHTML with untrusted data enables XSS. Use textContent or a "
     "sanitiser instead."),
    (re.compile(r"document\.write\s*\("), "Use of document.write()",
     "document.write() can inject markup and is slow. Build DOM nodes "
     "explicitly instead."),
]


@dataclass
class Finding:
    severity: str          # Critical | Warning | Suggestion
    category: str          # Security | Bug Risk | Style | Maintainability
    line: int
    message: str
    suggestion: str = ""

    def as_dict(self) -> dict:
        return {
            "severity": self.severity,
            "category": self.category,
            "line": self.line,
            "message": self.message,
            "suggestion": self.suggestion,
        }


@dataclass
class ReviewResult:
    language: str
    findings: list = field(default_factory=list)
    score: int = 100
    lines_of_code: int = 0

    @property
    def counts(self) -> dict:
        counts = {"Critical": 0, "Warning": 0, "Suggestion": 0}
        for finding in self.findings:
            counts[finding.severity] += 1
        return counts

    @property
    def grade(self) -> str:
        if self.score >= 90:
            return "A — Excellent"
        if self.score >= 75:
            return "B — Good"
        if self.score >= 60:
            return "C — Needs work"
        if self.score >= 40:
            return "D — Poor"
        return "F — Needs major rework"

    def as_dict(self) -> dict:
        return {
            "language": self.language,
            "score": self.score,
            "grade": self.grade,
            "lines_of_code": self.lines_of_code,
            "counts": self.counts,
            "findings": [f.as_dict() for f in self.findings],
        }


def detect_language(filename: str = "", code: str = "") -> str:
    """Detect the language from the filename, falling back to heuristics."""
    name = (filename or "").lower()
    if name.endswith(".py"):
        return "Python"
    if name.endswith((".js", ".jsx", ".mjs", ".ts", ".tsx")):
        return "JavaScript"
    if name.endswith(".java"):
        return "Java"
    if re.search(r"^\s*(import|from)\s+\w+|def\s+\w+\s*\(|print\s*\(", code, re.M):
        return "Python"
    if re.search(r"function\s+\w+\s*\(|const\s+\w+\s*=|console\.log", code):
        return "JavaScript"
    if re.search(r"public\s+(static\s+)?(class|void|int|String)\b", code):
        return "Java"
    return "Unknown"


def _branching_complexity(source: str) -> int:
    """Rough cyclomatic-complexity estimate: count of branching keywords."""
    keywords = re.findall(
        r"\b(if|elif|else if|for|while|case|catch|except|and|or)\b|\?.*:",
        source,
    )
    return 1 + len(keywords)


def _analyse_python(code: str, findings: list) -> None:
    """AST-based checks that only apply to Python."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        findings.append(Finding(
            "Critical", "Bug Risk", exc.lineno or 1,
            f"Syntax error: {exc.msg}",
            "Fix the syntax error before anything else — the file cannot run.",
        ))
        return

    lines = code.splitlines()

    # --- Unused imports -------------------------------------------------
    imported: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported[(alias.asname or alias.name).split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                imported[alias.asname or alias.name] = node.lineno
    used_names = {
        node.id for node in ast.walk(tree) if isinstance(node, ast.Name)
    } | {
        node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
    }
    # Attribute roots (e.g. `os` in `os.path.join`) appear as Name nodes too.
    for name, lineno in sorted(imported.items(), key=lambda item: item[1]):
        if name not in used_names and name != "*":
            findings.append(Finding(
                "Suggestion", "Style", lineno,
                f"Unused import: '{name}'",
                f"Remove the unused import on line {lineno}.",
            ))

    # --- Unused variables + long / complex functions --------------------
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            start = node.lineno
            end = getattr(node, "end_lineno", start) or start
            length = end - start + 1
            if length > LONG_FUNCTION_LINES:
                findings.append(Finding(
                    "Warning", "Maintainability", start,
                    f"Long function '{node.name}' ({length} lines)",
                    "Split it into smaller functions, each doing one thing.",
                ))
            body = "\n".join(lines[start - 1:end])
            complexity = _branching_complexity(body)
            if complexity > COMPLEXITY_WARNING:
                findings.append(Finding(
                    "Warning", "Maintainability", start,
                    f"High complexity in '{node.name}' "
                    f"(estimated cyclomatic complexity ~{complexity})",
                    "Extract nested branches into helper functions or use "
                    "early returns to flatten the logic.",
                ))
            # Unused local variables: assigned in this function, never read.
            assigned = {}
            for child in ast.walk(node):
                if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
                    assigned.setdefault(child.id, child.lineno)
            read = {
                child.id for child in ast.walk(node)
                if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load)
            }
            for name, lineno in assigned.items():
                if name not in read and not name.startswith("_"):
                    findings.append(Finding(
                        "Suggestion", "Style", lineno,
                        f"Unused variable '{name}' in '{node.name}'",
                        f"Remove '{name}' or use it — dead assignments "
                        "confuse readers.",
                    ))
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(Finding(
                "Warning", "Bug Risk", node.lineno,
                "Bare except: catches every exception, including "
                "KeyboardInterrupt",
                "Catch a specific exception (e.g. except ValueError) and "
                "log it.",
            ))


def _analyse_generic(code: str, findings: list) -> None:
    """Line/regex checks that apply to Python, JavaScript and Java."""
    lines = code.splitlines()
    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if re.search(r"\b(TODO|FIXME|XXX|HACK)\b", stripped):
            tag = re.search(r"\b(TODO|FIXME|XXX|HACK)\b", stripped).group(1)
            findings.append(Finding(
                "Suggestion", "Maintainability", lineno,
                f"{tag} left in code: {stripped[:80]}",
                "Resolve the TODO or track it as a ticket instead of "
                "leaving it in the code.",
            ))
        if len(line) > LONG_LINE_CHARS:
            findings.append(Finding(
                "Suggestion", "Style", lineno,
                f"Very long line ({len(line)} characters)",
                "Break the line up — long lines are hard to read and "
                "review.",
            ))
        for pattern, label, suggestion in DANGEROUS_PATTERNS:
            if pattern.search(line):
                findings.append(Finding(
                    "Critical", "Security", lineno, label, suggestion,
                ))
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append(Finding(
                    "Critical", "Security", lineno,
                    f"{label} — hardcoded credential in source code",
                    "Move the credential to an environment variable or a "
                    "secrets manager, and rotate it — it is now exposed "
                    "in version control.",
                ))

    # Long functions, heuristically, for JS/Java (brace-counted blocks).
    func_starts = [
        (m.start(), lineno)
        for lineno, line in enumerate(lines, start=1)
        for m in re.finditer(r"\bfunction\s+\w+\s*\(|\w+\s*\([^;{]*\)\s*\{", line)
    ]
    for _, start_line in func_starts:
        depth, end_line = 0, start_line
        for lineno in range(start_line - 1, len(lines)):
            depth += lines[lineno].count("{") - lines[lineno].count("}")
            end_line = lineno + 1
            if depth <= 0 and lineno > start_line - 1:
                break
        if end_line - start_line + 1 > LONG_FUNCTION_LINES:
            findings.append(Finding(
                "Warning", "Maintainability", start_line,
                f"Long function starting at line {start_line} "
                f"({end_line - start_line + 1} lines)",
                "Split it into smaller functions, each doing one thing.",
            ))


def _dedupe(findings: list) -> list:
    seen, unique = set(), []
    for finding in findings:
        key = (finding.severity, finding.category, finding.line, finding.message)
        if key not in seen:
            seen.add(key)
            unique.append(finding)
    return sorted(unique, key=lambda f: (f.line, f.severity))


def analyse(code: str, filename: str = "") -> ReviewResult:
    """Run all static checks on `code` and return a scored result."""
    language = detect_language(filename, code)
    findings: list[Finding] = []
    if language == "Python":
        _analyse_python(code, findings)
    _analyse_generic(code, findings)
    findings = _dedupe(findings)

    score = 100
    for finding in findings:
        score -= SEVERITY_POINTS[finding.severity]
    score = max(0, score)

    return ReviewResult(
        language=language,
        findings=findings,
        score=score,
        lines_of_code=len(code.splitlines()),
    )


def suggest_fixes(code: str, result: ReviewResult) -> tuple[str, list[str]]:
    """Apply safe automatic fixes and return (fixed_code, descriptions).

    Only fixes that cannot change behaviour are applied automatically:
    removing unused-import lines. Everything else is reported as a
    suggestion on the finding itself.
    """
    lines = code.splitlines()
    removed, descriptions = set(), []
    for finding in result.findings:
        if finding.message.startswith("Unused import:"):
            name = finding.message.split("'", 2)[1]
            lineno = finding.line
            if 1 <= lineno <= len(lines):
                removed.add(lineno)
                descriptions.append(
                    f"Removed unused import '{name}' (line {lineno})."
                )
    if not removed:
        return code, []
    fixed = "\n".join(
        line for i, line in enumerate(lines, start=1) if i not in removed
    )
    return fixed + "\n", descriptions


def llm_review(code: str, language: str, static_result: ReviewResult) -> str:
    """Optional LLM review via LangChain + OpenAI.

    Returns "" when no OPENAI_API_KEY is set. Raises RuntimeError if the
    key is set but langchain-openai is not installed.
    """
    import os

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return ""
    try:
        from langchain_openai import ChatOpenAI
    except ImportError as exc:
        raise RuntimeError(
            "OPENAI_API_KEY is set but langchain-openai is not installed. "
            "Run: pip install -r requirements.txt"
        ) from exc

    summary = ", ".join(
        f"{count} {severity.lower()}"
        for severity, count in static_result.counts.items()
        if count
    ) or "no static findings"
    prompt = (
        "You are a senior code reviewer. Review the following "
        f"{language} code and return Markdown with these sections:\n"
        "## Bugs\n## Security\n## Performance\n## Style & readability\n"
        "## Suggested fixes (with short code snippets where useful)\n\n"
        f"Static analysis already found: {summary} "
        f"(overall score {static_result.score}/100). "
        "Do not repeat those findings — focus on what static analysis "
        "missed: logic errors, edge cases, wrong assumptions, and "
        "design issues. Be specific, cite line numbers where you can, "
        "and keep it concise.\n\n"
        f"```{language.lower()}\n{code}\n```"
    )
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    return llm.invoke(prompt).content
