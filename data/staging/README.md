# Question Bank Staging Queue (`data/staging/`)

This directory holds **unapproved Question Packs** generated automatically by the
weekly or manual ingestion pipeline (`python -m source.service.question_ingestion_service`).

- Files in `data/staging/*.json` are **never loaded** into the live application or SQLite DB.
- Each pack has already passed the 5-layer Automated Quality Gate (schema/blueprint,
  deduplication & VI/EN parity, code syntax & Java leak checks, live AI calibration
  grading on Strong/Partial/Nonsense answers, and atomic SQLite dry-run import).
- To inspect staged packs:

```bash
uv run --locked python -m source.service.question_ingestion_service list
```

- To approve and promote verified packs into `data/seed/` (requires a `reviewer_id`
  different from `curator_id`):

```bash
uv run --locked python -m source.service.question_ingestion_service approve --all-verified --reviewer <your-github-handle>
```
