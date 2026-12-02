# AI Code Reviewer

Paste code or upload a file and get a review: bugs, security issues,
performance notes and style suggestions — with an overall score.
Built with Python + Streamlit, with an optional LLM review via
LangChain + OpenAI.

Inspired by tutorial: https://youtu.be/wou7i3sLIRA

## What it does

- **Paste or upload** `.py`, `.js`, `.jsx`, `.ts`, `.tsx` or `.java` files
- **Static analysis that runs offline, with no API key:**
  - Python AST parsing — syntax errors, unused imports and variables,
    long functions, complexity estimate, bare `except:`
  - Pattern checks for any supported language — `eval()` / `exec()`,
    `os.system()`, `subprocess(..., shell=True)`, `pickle.loads`,
    unsafe `yaml.load`, `innerHTML` assignment, hardcoded passwords /
    API keys / AWS secrets, `TODO` / `FIXME` markers, very long lines
- **Severity-tagged findings** — 🔴 Critical / 🟡 Warning / 🔵 Suggestion —
  each with a suggested fix
- **Overall score (0–100) + grade** (A–F)
- **Auto-fix suggestions** — safely removes unused imports and shows
  the fixed code
- **Optional LLM review** (bugs, security, performance, style, suggested
  fixes) when `OPENAI_API_KEY` is set — it focuses on what static
  analysis misses instead of repeating it

## Tech stack

- Python 3.10+ (developed on 3.12)
- Streamlit — web UI (`app.py`)
- LangChain + OpenAI (`langchain-openai`) — optional LLM review
- `python-dotenv` — loads `.env` for the API key

## Setup

```bash
git clone https://github.com/Praveens0310/ai-code-reviewer.git
cd ai-code-reviewer
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

To enable the LLM review, copy `.env.example` to `.env` and add your key:

```bash
cp .env.example .env
# edit .env: OPENAI_API_KEY=sk-...
```

## How to run

**Web UI:**

```bash
streamlit run app.py
```

Then open http://localhost:8501, paste code or upload a file, and click
**Review code**.

**CLI:**

```bash
python review.py sample_code/buggy_example.py
python review.py path/to/your_file.py --json     # machine-readable output
python review.py path/to/your_file.py --fix      # also print auto-fixed code
python review.py path/to/your_file.py --llm      # also run the LLM review
cat file.py | python review.py                   # read code from stdin
```

## How scoring works

Every file starts at 100 and loses points per finding:

| Severity | Points deducted |
|----------|-----------------|
| 🔴 Critical | −15 |
| 🟡 Warning | −7 |
| 🔵 Suggestion | −3 |

Score is floored at 0. Grades: 90+ A, 75+ B, 60+ C, 40+ D, below 40 F.

Verified on the included samples:

| File | Findings | Score |
|------|----------|-------|
| `sample_code/buggy_example.py` | 9 (2 Critical, 3 Warning, 4 Suggestion) | 37/100 — F |
| `sample_code/clean_example.py` | 0 | 100/100 — A |

See `sample_code/EXPECTED_FINDINGS.md` for the full expected list.

## Project structure

```
app.py                  Streamlit UI
review.py               CLI entry point
reviewer.py             Static analysis engine + scoring + LLM review
requirements.txt        Pinned dependencies
.env.example            Template for OPENAI_API_KEY (copy to .env)
sample_code/
  buggy_example.py      Sample with 9 known issues (demo / testing)
  clean_example.py      Clean sample — scores 100/100
  EXPECTED_FINDINGS.md  Expected findings for both samples
```

## Honest limits

- **Static checks are heuristic.** They match common risky patterns and
  AST shapes — they catch the usual suspects, not every bug, and they
  can raise false positives (e.g. `eval` mentioned in a docstring).
  They are not a substitute for tests, type checking, or a human review.
- **The LLM review needs an OpenAI API key** and costs a small amount
  per review; without a key the app and CLI still work fully on static
  analysis alone. The LLM is a second opinion, not a guarantee — verify
  anything it suggests before applying it.
- JavaScript/Java analysis is pattern-based (no full AST), so it is
  shallower than the Python analysis.
- The sample `buggy_example.py` contains a **fake sample password**
  (`"admin123"`) purely to demonstrate the hardcoded-secret check. It
  is labelled as a sample in the file header, is not a real credential,
  and must never be used or copied into real code.
