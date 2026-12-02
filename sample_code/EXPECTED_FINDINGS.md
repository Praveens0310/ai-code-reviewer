# Expected findings for the sample files

Run the checks with:

```bash
python review.py sample_code/buggy_example.py
python review.py sample_code/clean_example.py
```

## buggy_example.py — 9 findings, score 37/100 (grade F)

| # | Severity | Category | Line | Finding |
|---|----------|----------|------|---------|
| 1 | Suggestion | Style | 19 | Unused import: `json` |
| 2 | Suggestion | Style | 20 | Unused import: `os` |
| 3 | Critical | Security | 25 | Use of `eval()` |
| 4 | Suggestion | Maintainability | 30 | TODO left in code |
| 5 | Critical | Security | 31 | Hardcoded password (sample credential — see file header) |
| 6 | Warning | Maintainability | 37 | Long function `process_orders` (53 lines) |
| 7 | Warning | Maintainability | 37 | High complexity in `process_orders` (~11) |
| 8 | Suggestion | Style | 40 | Unused variable `discount` |
| 9 | Warning | Bug Risk | 87 | Bare `except:` |

Scoring: 100 − (2×15 Critical) − (3×7 Warning) − (4×3 Suggestion)
= 100 − 30 − 21 − 12 = **37/100**.

## clean_example.py — 0 findings, score 100/100 (grade A)

A tidy module: every import and variable is used, functions are short
and single-purpose, no dangerous calls, no hardcoded secrets, no TODOs.
