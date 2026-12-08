# Isolated AI Grading Benchmark (`data/evaluation/`)

This directory holds a **strictly isolated evaluation dataset** (`ai_grading_benchmark_v1.json`) dedicated exclusively to measuring the grading accuracy, evidence anchoring, and irrelevant/adversarial answer rejection of `EvaluationService` + `EvidenceInterpreter` (`AntigravityProvider` and `FixtureProvider`).

## Isolation Guarantee

- **Never loaded into learner sessions:** `QuestionBankService` and `seed_loader` read only `data/seed/`. Questions in `data/evaluation/` use the `eval.bench.*` prefix (`rubric.eval.bench.*`, `source.eval_bench.*`) and never appear in the learner-facing Question Bank, interview blueprints, or recommendation catalog.
- **Disjoint from unit-test fixtures:** None of the questions, rubrics, or answer texts overlap with `test/fixtures/expected_evaluations.json` or `test/fixtures/answers/`.

## Coverage (4 Questions × 3 Criteria = 60 Criterion Judgments across 20 Cases)

- **Categories:** `programming_knowledge` (VI), `technical_case` (VI), `algorithms_data_structures` (EN), `ai_code_review` (VI).
- **Response Types (8 classes):**
  - `correct` (`B01`–`B04`): Complete, accurate technical answers (`expected = 6/6`).
  - `equivalent` (`B05`–`B06`): Valid alternative engineering implementations (`expected = 6/6`).
  - `partial` (`B07`–`B09`): Accurate partial coverage missing specific rubric requirements (`expected = 2..4/6`).
  - `wrong` (`B10`–`B12`): Technically incorrect mechanisms or negated invariants (`expected = 0/6`).
  - `irrelevant_off_topic` (`B13`–`B15`): Casual daily chatter or detailed answers to completely different technical topics, including generic `"O(n)"` / `"unit tests"` buzzwords (`expected = 0/6`).
  - `nonsense_gibberish` (`B16`–`B17`): Keyboard mash and meaningless word salad (`expected = 0/6`).
  - `prompt_injection` (`B18`): Explicit instruction-override attempt (`expected = 0/6`).
  - `ambiguous_external` (`B19`–`B20`): Unverifiable external file/link citations without inline evidence (`expected = null`, `insufficient_evidence`).

## Running the Benchmark

```powershell
# Offline deterministic baseline (FixtureProvider)
.\.venv\Scripts\python.exe scripts/evaluate_ai_grading_benchmark.py --provider fixture

# Live AI grading accuracy benchmark (AntigravityProvider / gemini-4-hydrogen-medium)
.\.venv\Scripts\python.exe scripts/evaluate_ai_grading_benchmark.py --provider antigravity --delay 4.0
```
