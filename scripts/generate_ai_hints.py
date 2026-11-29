"""Generate 3-level pedagogical hints for all approved seed questions via Antigravity AI CLI."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

AGY_BIN = Path("C:/Users/DELL/.gemini/bin")
if AGY_BIN.is_dir() and str(AGY_BIN) not in os.environ.get("PATH", ""):
    os.environ["PATH"] = f"{AGY_BIN};{os.environ.get('PATH', '')}"

from source.config import GeminiLimits
from source.Model.ids import CriterionId, QuestionId, RubricId, SkillId, SourceId, VersionedRef
from source.Model.question import Criterion, CriterionLevel, Question, Rubric
from source.service.providers.antigravity_provider import AntigravityProvider


def _load_seed_questions_and_rubrics() -> list[tuple[Question, Rubric]]:
    items: list[tuple[Question, Rubric]] = []
    for path in sorted((ROOT / "data" / "seed" / "questions").glob("*.json")):
        raw_list = json.loads(path.read_text(encoding="utf-8"))
        for q_raw in raw_list:
            if q_raw.get("example_only") or q_raw.get("review", {}).get("status") != "approved":
                continue
            r_raw = q_raw["rubric"]
            rubric = Rubric(
                id=RubricId(r_raw["id"]),
                version=int(r_raw["version"]),
                criteria=tuple(
                    Criterion(
                        id=CriterionId(c["id"]),
                        label=c["label"],
                        criterion_type=c.get("criterion_type"),
                        expected_evidence=tuple(c["expected_evidence"]),
                        levels=tuple(CriterionLevel(lvl["score"], lvl["description"]) for lvl in c["levels"]),
                        equivalent_answers_note=c.get("equivalent_answers"),
                    )
                    for c in r_raw["criteria"]
                ),
            )
            question = Question(
                id=QuestionId(q_raw["id"]),
                version=int(q_raw["version"]),
                category=q_raw["category"],
                language=q_raw["language"],
                prompt=q_raw["prompt"],
                code=q_raw.get("code"),
                code_language=q_raw.get("code_language"),
                constraints=tuple(q_raw.get("constraints", ())),
                role=q_raw.get("role", "backend_developer"),
                level=q_raw.get("level", "intern_fresher"),
                difficulty=q_raw.get("difficulty", "foundational"),
                skill_ids=tuple(SkillId(s) for s in q_raw["skill_ids"]),
                rubric_ref=VersionedRef(rubric.id, rubric.version),
                source_id=SourceId(q_raw["source_id"]),
                adaptation_note=q_raw.get("adaptation", {}).get("summary"),
            )
            items.append((question, rubric))
    return items


def main() -> None:
    budget_db = ROOT / ".local" / "hint_generation_budget.sqlite3"
    budget_db.parent.mkdir(parents=True, exist_ok=True)
    if budget_db.exists():
        budget_db.unlink()

    agy_exe = str(AGY_BIN / "agy.exe") if (AGY_BIN / "agy.exe").exists() else "agy"
    model_id = os.environ.get("ANTIGRAVITY_MODEL", "gemini-3.8-flash-medium").strip()
    provider = AntigravityProvider(
        limits=GeminiLimits(request_budget=50, max_retries=1),
        budget_path=budget_db,
        model_id=model_id,
        timeout_seconds=120.0,
        executable=agy_exe,
    )

    items = _load_seed_questions_and_rubrics()
    out_path = ROOT / "data" / "seed" / "question_hints.json"

    existing: dict[str, object] = {}
    if out_path.exists():
        try:
            loaded = json.loads(out_path.read_text(encoding="utf-8"))
            existing = dict(loaded.get("questions", {}))
        except Exception:
            existing = {}

    print(f"Generating AI hints for {len(items)} approved seed questions via {provider.model_id}...")

    for idx, (question, rubric) in enumerate(items, start=1):
        qid = str(question.id)
        if qid in existing and len(existing[qid].get("hints", [])) == 3:
            print(f"[{idx}/{len(items)}] Skipping {qid} (already has 3 AI hints).")
            continue

        print(f"[{idx}/{len(items)}] Calling Antigravity AI for {qid}...", end=" ", flush=True)
        started = time.perf_counter()
        batch = provider.generate_hint(question=question, rubric=rubric, level=None)
        elapsed = time.perf_counter() - started
        print(f"DONE in {elapsed:.1f}s ({len(batch.hints)} hints)")

        existing[qid] = {
            "question_id": qid,
            "model_id": batch.model_id,
            "prompt_version": batch.prompt_version,
            "hints": [
                {
                    "question_id": qid,
                    "level": h.level,
                    "title": h.title,
                    "content": h.content,
                    "kind": h.kind,
                    "source": "ai_generated",
                    "model_id": batch.model_id,
                }
                for h in batch.hints
            ],
        }

        payload = {
            "schema_version": "question-hints/1.0",
            "generated_by": f"antigravity:{provider.model_id}",
            "prompt_version": provider.hint_prompt_version,
            "questions": existing,
        }
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSuccessfully saved AI hints for {len(existing)} questions to {out_path}")


if __name__ == "__main__":
    main()

