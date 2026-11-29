# Python roadmap integration — 29/11/2026

Branch: `feat/add-python-roadmap`.

Merged `origin/feat/python-assessment-roadmap-hints` (`45ced59`) into the current
UX branch (`b37469a`). The merge retains Decision Replay, profiles, JD analysis,
background evaluation, lesson percentages, completion controls and fireworks.
It adds the Python catalog, Question Bank and curated hint endpoints.

The roadmap now defaults to Python for a new browser. Both language buttons use
the current UI, show the matching logo and load real lessons. The temporary Python
preview was removed. Plans explicitly send their language, so a first-time Python
learner does not receive a Java plan when no lesson IDs have been selected.
Progress and saved plans remain separate per language/catalog version; existing
Java progress is preserved. Markdown exports follow the requested language.

## Integration boundaries

- Decomposition: Model accepts both catalog schemas; Service validates content and
  allocates time; Controller passes the language and enforces request validation;
  View displays the existing plan contract. No learner-code execution was added.
- Pattern recognition: both languages reuse the existing lesson reader, progress,
  prerequisite ordering and recovery flow. Workspace hints load separately from
  the answer-saving script, preserving draft/submission behavior.
- Abstraction: language, catalog version and stable lesson IDs identify plans and
  progress; self-reported completion remains separate from assessed competence.
- Algorithm design: the existing deterministic prerequisite/time-budget planner
  operates on the chosen catalog; explicit language wins over inferred IDs.

## Verification

- `uv run --locked python -m pytest -q`: **298 passed, 2 skipped**.
- `node --test (Get-ChildItem test/view/*.test.cjs).FullName`: **40 passed**.
- Edge browser QA: Python default, all 12 lessons/four phases, plan creation with
  empty target/completed lists, separate Java progress, restored Python plan,
  mobile/dark layouts, Question Bank details, single-question practice and hints.
- Live AI provider behavior was not exercised. Hints remain curated/static as in
  the source branch; no live hint generation is claimed.
