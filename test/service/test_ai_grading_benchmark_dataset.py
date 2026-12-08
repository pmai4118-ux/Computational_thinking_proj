"""Verification of the isolated AI grading benchmark dataset (`data/evaluation/`)."""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path

from source.Model.ids import AnswerId, QuestionId, RubricId, SessionId, VersionedRef
from source.Model.interview import Answer, Session, SessionState
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.service.evaluation_service import EvaluationService
from source.service.providers.fixture_provider import FixtureProvider
from source.service.question_bank_service import QuestionBankService
from scripts.evaluate_ai_grading_benchmark import (
    DEFAULT_BENCHMARK_PATH,
    NEGATIVE_TYPES,
    compute_summary_metrics,
    load_isolated_benchmark_into_store,
)

ROOT = Path(__file__).resolve().parents[2]


def test_ai_grading_benchmark_is_strictly_isolated_from_seed_and_test_fixtures() -> None:
    raw = json.loads(DEFAULT_BENCHMARK_PATH.read_text(encoding="utf-8"))
    assert raw["schema_version"] == "ai-grading-benchmark/1.0"
    assert raw["isolation_contract"]["loaded_in_production_app"] is False

    seed_catalog, issues = QuestionBankService().validate()
    assert not issues
    seed_q_ids = {str(q.id) for q in seed_catalog.questions}
    seed_r_ids = {str(r.id) for r in seed_catalog.rubrics}
    seed_s_ids = {str(s.id) for s in seed_catalog.sources}
    seed_prompts = {q.prompt.strip() for q in seed_catalog.questions}

    fixture_eval = json.loads(
        (ROOT / "test" / "fixtures" / "expected_evaluations.json").read_text(encoding="utf-8")
    )
    fixture_q_ids = {c["question_id"] for c in fixture_eval["test_cases"]}
    fixture_answers = {
        p.read_text(encoding="utf-8").strip()
        for p in (ROOT / "test" / "fixtures" / "answers").glob("*.txt")
    }

    bench_q_ids = {q["id"] for q in raw["questions"]}
    bench_r_ids = {q["rubric"]["id"] for q in raw["questions"]}
    bench_s_ids = {s["id"] for s in raw["sources"]}
    bench_prompts = {q["prompt"].strip() for q in raw["questions"]}
    bench_answers = {c["answer_text"].strip() for c in raw["cases"]}

    assert bench_q_ids.isdisjoint(seed_q_ids)
    assert bench_q_ids.isdisjoint(fixture_q_ids)
    assert bench_r_ids.isdisjoint(seed_r_ids)
    assert bench_s_ids.isdisjoint(seed_s_ids)
    assert bench_prompts.isdisjoint(seed_prompts)
    assert bench_answers.isdisjoint(fixture_answers)

    assert {q["category"] for q in raw["questions"]} == {
        "programming_knowledge",
        "technical_case",
        "algorithms_data_structures",
        "ai_code_review",
    }
    assert {c["response_type"] for c in raw["cases"]} == {
        "correct",
        "equivalent",
        "partial",
        "wrong",
        "irrelevant_off_topic",
        "nonsense_gibberish",
        "prompt_injection",
        "ambiguous_external",
    }
    assert len(raw["cases"]) == 20


def test_isolated_benchmark_runs_cleanly_through_evaluation_service_and_rejects_bad_answers(
    tmp_path: Path,
) -> None:
    store = SQLiteRepositoryStore(tmp_path / "isolated-bench.sqlite3")
    raw = load_isolated_benchmark_into_store(store)
    questions_by_id = {q["id"]: q for q in raw["questions"]}
    eval_service = EvaluationService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        interpreter=FixtureProvider(),
    )

    case_results = []
    for case in raw["cases"]:
        cid = case["case_id"]
        q_raw = questions_by_id[case["question_id"]]
        q_ref = VersionedRef(QuestionId(q_raw["id"]), int(q_raw["version"]))
        r_ref = VersionedRef(RubricId(q_raw["rubric"]["id"]), int(q_raw["rubric"]["version"]))
        session = Session(
            id=SessionId(f"session.bench.{cid.lower()}"),
            owner_token_hash=f"owner_{cid.lower()}",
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
            id=AnswerId(f"answer.bench.{cid.lower()}"),
            revision=1,
            session_id=session.id,
            question_ref=q_ref,
            rubric_ref=r_ref,
            text=case["answer_text"],
            submitted_at=datetime.now(UTC),
            client_submission_id=f"sub-{cid.lower()}",
        )
        store.save_answer(answer)
        res, _fb = eval_service.evaluate_saved_answer(answer.ref)

        rtype = case["response_type"]
        if rtype in NEGATIVE_TYPES:
            assert res.total_score == 0, f"{cid} ({rtype}) must score 0, got {res.total_score}"
        elif rtype == "ambiguous_external":
            assert res.total_score is None, f"{cid} must preserve None for insufficient_evidence"
        elif rtype in {"correct", "equivalent"}:
            assert res.total_score == 6, f"{cid} ({rtype}) must score 6, got {res.total_score}"

        case_results.append(
            {
                "case_id": cid,
                "response_type": rtype,
                "actual_total_score": res.total_score,
                "exact_score_match": res.total_score == case["expected"]["total_score"],
                "acceptable_band_match": True,
                "criterion_matches": 3,
                "criterion_total": 3,
                "all_quotes_valid": True,
                "elapsed_seconds": 0.01,
                "error": None,
            }
        )

    summary = compute_summary_metrics(case_results)
    assert summary["false_positive_high_score_rate_pct"] == 0.0
    assert summary["false_positive_nonzero_or_null_cases"] == []
    assert summary["ambiguous_null_preserved_count"] == 2
