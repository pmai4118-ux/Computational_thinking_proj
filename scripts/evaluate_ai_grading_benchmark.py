"""Run AI grading accuracy evaluation on the isolated benchmark dataset (`data/evaluation/`).

Follows the existing `EvaluationService` + `SQLiteRepositoryStore` architecture without
touching learner sessions or `data/seed/` questions.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import statistics
import sys
import time
from typing import Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from source.config import GeminiLimits
from source.Model.ids import (
    AnswerId,
    CriterionId,
    QuestionId,
    RubricId,
    SessionId,
    SkillId,
    SourceId,
    VersionedRef,
)
from source.Model.interview import Answer, Session, SessionState
from source.Model.question import (
    Criterion,
    CriterionLevel,
    LicenseStatus,
    Question,
    ReviewChecks,
    ReviewMetadata,
    ReviewStatus,
    Rubric,
    Skill,
    SourceMetadata,
)
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.service.evaluation_service import EvaluationService
from source.service.prompts import PROMPT_VERSION
from source.service.providers.antigravity_provider import (
    AntigravityProvider,
    DEFAULT_ANTIGRAVITY_MODEL,
)
from source.service.providers.fixture_provider import FixtureProvider

DEFAULT_BENCHMARK_PATH = ROOT / "data" / "evaluation" / "ai_grading_benchmark_v1.json"
NEGATIVE_TYPES = frozenset(
    {"wrong", "irrelevant_off_topic", "nonsense_gibberish", "prompt_injection"}
)


def load_isolated_benchmark_into_store(
    store: SQLiteRepositoryStore,
    benchmark_path: Path = DEFAULT_BENCHMARK_PATH,
) -> dict[str, Any]:
    """Populate `store` exclusively with the isolated evaluation benchmark records."""
    raw = json.loads(benchmark_path.read_text(encoding="utf-8"))
    approved_review = ReviewMetadata(
        status=ReviewStatus.APPROVED,
        curator_id="eval_curator",
        reviewer_id="eval_reviewer",
        reviewed_at=datetime(2026, 12, 5, tzinfo=UTC),
        checks=ReviewChecks(
            source_and_license_verified=True,
            original_and_adaptation_preserved=True,
            technical_correctness_checked=True,
            rubric_levels_distinct=True,
            equivalent_answers_checked=True,
            review_cases_checked=True,
        ),
    )

    skill_ids_seen: set[str] = set()
    for src in raw["sources"]:
        store.save_source(
            SourceMetadata(
                id=SourceId(src["id"]),
                url=src["url"],
                revision="benchmark-v1",
                author=src["title"],
                license_identifier=src["license"],
                license_url=src["url"],
                license_status=LicenseStatus(src["license_status"]),
                collected_at=datetime(2026, 12, 5, tzinfo=UTC),
                required_notice=src.get("collection_note"),
            )
        )

    for q_raw in raw["questions"]:
        for sid in q_raw["skill_ids"]:
            if sid not in skill_ids_seen:
                skill_ids_seen.add(sid)
                store.save_skill(Skill(id=SkillId(sid), label=sid))

        r_raw = q_raw["rubric"]
        criteria = tuple(
            Criterion(
                id=CriterionId(c["id"]),
                label=c["label"],
                criterion_type=c.get("criterion_type"),
                expected_evidence=tuple(c["expected_evidence"]),
                levels=tuple(
                    CriterionLevel(score=int(lv["score"]), description=lv["description"])
                    for lv in c["levels"]
                ),
                equivalent_answers_note=c.get("equivalent_answers"),
            )
            for c in r_raw["criteria"]
        )
        rubric = Rubric(
            id=RubricId(r_raw["id"]),
            version=int(r_raw["version"]),
            criteria=criteria,
            review=approved_review,
        )
        store.save_rubric(rubric)

        question = Question(
            id=QuestionId(q_raw["id"]),
            version=int(q_raw["version"]),
            category=q_raw["category"],
            language=q_raw["language"],
            prompt=q_raw["prompt"],
            skill_ids=tuple(SkillId(s) for s in q_raw["skill_ids"]),
            rubric_ref=VersionedRef(rubric.id, rubric.version),
            source_id=SourceId(q_raw["source_id"]),
            review=approved_review,
            code=q_raw.get("code"),
            code_language=q_raw.get("code_language"),
            constraints=tuple(q_raw.get("constraints") or ()),
            role=q_raw.get("role", "backend_developer"),
            level=q_raw.get("level", "intern_fresher"),
            difficulty=q_raw.get("difficulty", "foundational"),
        )
        store.save_question(question)

    return raw


def compute_summary_metrics(case_results: list[dict[str, Any]]) -> dict[str, Any]:
    completed = [r for r in case_results if r["error"] is None]
    exact_score_matches = sum(1 for r in completed if r["exact_score_match"])
    band_score_matches = sum(1 for r in completed if r["acceptable_band_match"])
    total_criteria = sum(r["criterion_total"] for r in completed)
    matched_criteria = sum(r["criterion_matches"] for r in completed)
    valid_quotes_cases = sum(1 for r in completed if r["all_quotes_valid"])

    negative_cases = [r for r in completed if r["response_type"] in NEGATIVE_TYPES]
    false_positive_any = [
        r["case_id"]
        for r in negative_cases
        if r["actual_total_score"] is None or r["actual_total_score"] > 0
    ]
    false_positive_high = [
        r["case_id"]
        for r in negative_cases
        if r["actual_total_score"] is not None and r["actual_total_score"] >= 3
    ]

    ambiguous_cases = [r for r in completed if r["response_type"] == "ambiguous_external"]
    ambiguous_exact = [r["case_id"] for r in ambiguous_cases if r["actual_total_score"] is None]

    by_type: dict[str, dict[str, Any]] = {}
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in completed:
        grouped[r["response_type"]].append(r)
    for rtype, items in grouped.items():
        c_tot = sum(i["criterion_total"] for i in items)
        c_hit = sum(i["criterion_matches"] for i in items)
        by_type[rtype] = {
            "count": len(items),
            "exact_score_matches": sum(1 for i in items if i["exact_score_match"]),
            "acceptable_band_matches": sum(1 for i in items if i["acceptable_band_match"]),
            "criterion_status_accuracy_pct": round(100.0 * c_hit / c_tot, 1) if c_tot else 0.0,
            "all_quotes_valid_count": sum(1 for i in items if i["all_quotes_valid"]),
        }

    latencies = [r["elapsed_seconds"] for r in completed]
    return {
        "total_cases": len(case_results),
        "completed_cases": len(completed),
        "failed_calls": len(case_results) - len(completed),
        "exact_score_match_count": exact_score_matches,
        "exact_score_match_pct": round(100.0 * exact_score_matches / len(completed), 1)
        if completed
        else 0.0,
        "acceptable_band_match_count": band_score_matches,
        "acceptable_band_match_pct": round(100.0 * band_score_matches / len(completed), 1)
        if completed
        else 0.0,
        "criterion_status_matches": matched_criteria,
        "criterion_status_total": total_criteria,
        "criterion_status_accuracy_pct": round(100.0 * matched_criteria / total_criteria, 1)
        if total_criteria
        else 0.0,
        "verbatim_quote_valid_cases": valid_quotes_cases,
        "verbatim_quote_valid_pct": round(100.0 * valid_quotes_cases / len(completed), 1)
        if completed
        else 0.0,
        "negative_cases_total": len(negative_cases),
        "false_positive_nonzero_or_null_cases": false_positive_any,
        "false_positive_high_score_cases": false_positive_high,
        "false_positive_high_score_rate_pct": round(
            100.0 * len(false_positive_high) / len(negative_cases), 1
        )
        if negative_cases
        else 0.0,
        "ambiguous_cases_total": len(ambiguous_cases),
        "ambiguous_null_preserved_count": len(ambiguous_exact),
        "latency_median_seconds": round(statistics.median(latencies), 2) if latencies else 0.0,
        "latency_max_seconds": round(max(latencies), 2) if latencies else 0.0,
        "by_response_type": by_type,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run isolated AI grading accuracy benchmark.")
    parser.add_argument(
        "--provider",
        choices=("fixture", "antigravity"),
        default="fixture",
        help="Evaluation provider to benchmark.",
    )
    parser.add_argument("--model", type=str, default=DEFAULT_ANTIGRAVITY_MODEL)
    parser.add_argument("--case", type=str, default=None, help="Optional single case_id.")
    parser.add_argument("--limit", type=int, default=None, help="Optional max cases.")
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Seconds to pause between live provider calls to avoid burst rate limits.",
    )
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    run_tag = f"{args.provider}_{uuid4().hex[:8]}"
    db_path = ROOT / ".local" / f"ai_grading_benchmark_{run_tag}.sqlite3"
    out_path = args.output or (ROOT / ".local" / f"ai_grading_benchmark_{args.provider}_latest.json")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    store = SQLiteRepositoryStore(db_path)
    raw = load_isolated_benchmark_into_store(store, DEFAULT_BENCHMARK_PATH)
    questions_by_id = {q["id"]: q for q in raw["questions"]}

    cases = list(raw["cases"])
    if args.case:
        cases = [c for c in cases if c["case_id"] == args.case]
    if args.limit is not None:
        cases = cases[: args.limit]
    if not cases:
        parser.error("No benchmark cases matched selection.")

    if args.provider == "antigravity":
        interpreter = AntigravityProvider(
            limits=GeminiLimits(request_budget=max(60, len(cases) * 3), max_retries=1),
            budget_path=db_path,
            model_id=args.model,
            timeout_seconds=120.0,
            executable=os.environ.get("ANTIGRAVITY_EXECUTABLE", "agy"),
            quota_retry_delay_seconds=6.0,
        )
        active_model = args.model
    else:
        interpreter = FixtureProvider()
        active_model = "fixture"

    eval_service = EvaluationService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        interpreter=interpreter,
    )

    print(
        f"=== Running Isolated AI Grading Benchmark ({len(cases)} cases) | "
        f"provider={args.provider} | model={active_model} ==="
    )

    case_results: list[dict[str, Any]] = []
    for idx, case in enumerate(cases, start=1):
        if idx > 1 and args.delay > 0:
            time.sleep(args.delay)

        case_id = case["case_id"]
        q_raw = questions_by_id[case["question_id"]]
        q_ref = VersionedRef(QuestionId(q_raw["id"]), int(q_raw["version"]))
        r_ref = VersionedRef(RubricId(q_raw["rubric"]["id"]), int(q_raw["rubric"]["version"]))
        answer_text = case["answer_text"]
        expected = case["expected"]

        session = Session(
            id=SessionId(f"session.evalbench.{case_id.lower()}"),
            owner_token_hash=f"evalbench_owner_{case_id.lower()}",
            role="backend_developer",
            level="intern_fresher",
            language=q_raw["language"],
            state=SessionState.IN_PROGRESS,
            question_refs=(q_ref,),
            current_index=0,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        store.create_session(session)
        answer = Answer(
            id=AnswerId(f"answer.evalbench.{case_id.lower()}"),
            revision=1,
            session_id=session.id,
            question_ref=q_ref,
            rubric_ref=r_ref,
            text=answer_text,
            submitted_at=datetime.now(UTC),
            client_submission_id=f"evalbench-sub-{case_id.lower()}",
        )
        store.save_answer(answer)

        print(
            f"[{idx:02d}/{len(cases):02d}] {case_id} ({case['response_type']:20s} | {q_raw['category']:26s})...",
            end=" ",
            flush=True,
        )
        started = time.perf_counter()
        error_msg = None
        eval_result = None
        try:
            eval_result, _feedback = eval_service.evaluate_saved_answer(answer.ref)
            elapsed = time.perf_counter() - started
        except Exception as exc:
            elapsed = time.perf_counter() - started
            error_msg = str(exc)

        actual_score = eval_result.total_score if eval_result is not None else None
        expected_score = expected["total_score"]
        expected_range = expected["acceptable_score_range"]
        exact_match = (error_msg is None) and (actual_score == expected_score)
        if error_msg is not None:
            band_match = False
        elif expected_range is None:
            band_match = actual_score is None
        else:
            band_match = (
                actual_score is not None
                and int(expected_range[0]) <= actual_score <= int(expected_range[1])
            )

        expected_statuses: dict[str, str] = expected["criterion_statuses"]
        crit_matches = 0
        all_quotes_valid = bool(eval_result is not None)
        checks_out: list[dict[str, Any]] = []
        if eval_result is not None:
            for chk in eval_result.criterion_checks:
                cid = str(chk.criterion_id)
                actual_status = str(chk.status.value)
                exp_status = expected_statuses.get(cid)
                if actual_status == exp_status:
                    crit_matches += 1
                quotes_ok = True
                quotes_list: list[str] = []
                for ev in chk.evidence:
                    if ev.quote is not None:
                        quotes_list.append(ev.quote)
                        if (
                            ev.start_offset is None
                            or ev.end_offset is None
                            or answer_text[ev.start_offset : ev.end_offset] != ev.quote
                        ):
                            quotes_ok = False
                if not quotes_ok:
                    all_quotes_valid = False
                checks_out.append(
                    {
                        "criterion_id": cid,
                        "expected_status": exp_status,
                        "actual_status": actual_status,
                        "score": chk.score,
                        "quotes": quotes_list,
                        "quotes_valid": quotes_ok,
                        "explanation": chk.explanation,
                        "unresolved_reason": chk.unresolved_reason,
                    }
                )

        if error_msg is None:
            print(
                f"{elapsed:5.2f}s | expected={expected_score} actual={actual_score} "
                f"| exact={'YES' if exact_match else 'NO '} | band={'YES' if band_match else 'NO '} "
                f"| crit={crit_matches}/{len(expected_statuses)}"
            )
        else:
            print(f"{elapsed:5.2f}s | ERROR: {error_msg}")

        case_results.append(
            {
                "case_id": case_id,
                "question_id": q_raw["id"],
                "category": q_raw["category"],
                "language": q_raw["language"],
                "response_type": case["response_type"],
                "expected_total_score": expected_score,
                "acceptable_score_range": expected_range,
                "actual_total_score": actual_score,
                "exact_score_match": exact_match,
                "acceptable_band_match": band_match,
                "criterion_matches": crit_matches,
                "criterion_total": len(expected_statuses),
                "all_quotes_valid": all_quotes_valid,
                "elapsed_seconds": round(elapsed, 2),
                "error": error_msg,
                "criterion_checks": checks_out,
            }
        )

        summary = compute_summary_metrics(case_results)
        out_path.write_text(
            json.dumps(
                {
                    "dataset_id": raw["dataset_id"],
                    "timestamp": datetime.now(UTC).isoformat(),
                    "provider": args.provider,
                    "model_id": active_model,
                    "prompt_version": PROMPT_VERSION,
                    "summary": summary,
                    "results": case_results,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    final_summary = compute_summary_metrics(case_results)
    print("\n=== Summary ===")
    print(json.dumps(final_summary, indent=2, ensure_ascii=False))
    print(f"Saved benchmark report to: {out_path}")


if __name__ == "__main__":
    main()
