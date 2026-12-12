"""Unit and pipeline tests for LinkedIn JD preprocessing, 2-tier taxonomy, AI advisor, and D11 seeds."""

from __future__ import annotations

import ast
from datetime import UTC, datetime
import glob
import json
from pathlib import Path
import subprocess

import pytest

from source.Model.competency_profile import (
    CompetencyProfileEntry,
    RecentCriterionScore,
)
from source.Model.evaluation import (
    AnswerRevisionRef,
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
    Evidence,
)
from source.Model.ids import (
    AnswerId,
    CriterionId,
    EvaluationId,
    ExerciseId,
    QuestionId,
    RubricId,
    SessionId,
    SkillId,
    VersionedRef,
)
from source.Model.interview import Answer, Session, SessionState
from source.Model.job_posting import (
    AIEnrichmentStatus,
    JDSectionKind,
    JobAnalysisRecord,
    JobPosting,
    RequirementTier,
)
from source.Model.repositories.jd_repository_codec import (
    decode_job_analysis_columns,
    encode_job_analysis_columns,
)
from source.Model.repositories.memory_feature_repositories import MemoryJobPostingRepository
from source.Model.repositories.request_budget import RequestBudget
from source.config import GeminiLimits, ProviderMode, load_settings
from source.service.jd_preprocessor import preprocess_linkedin_jd
from source.service.jd_taxonomy import (
    ALLOWED_TOPIC_IDS,
    JD_TOPIC_SPECS,
    LESSON_CATALOG_METADATA,
    TOPIC_SPECS_BY_ID,
    extract_jd_taxonomy,
)
from source.service.job_analysis_service import (
    JobAnalysisConflictError,
    JobAnalysisService,
    NORMALIZATION_VERSION,
)
from source.service.seed_loader import load_seed_catalog_into_repository
from source.service.providers.antigravity_provider import AntigravityProviderError
from source.service.providers.factory import create_jd_prep_advisor
from source.service.providers.interfaces import ProviderErrorKind
from source.service.providers.jd_provider import (
    AntigravityJDPrepAdvisor,
    AntigravityJDPrepResponseDTO,
    FIXTURE_DEMO_MODE_LABEL,
    FixtureJDPrepAdvisor,
    JDAITopicGuidanceResponseDTO,
    JDSemanticTopicMatchDTO,
    JDWorkflowItemResponseDTO,
    verify_and_anchor_jd_advice,
)
from test.fixtures.repositories import InMemoryRepositoryStore

REPO_ROOT = Path(__file__).resolve().parents[2]
JD_FIXTURES_DIR = REPO_ROOT / "test" / "fixtures" / "jd"


class _StubCompetencyProfileService:
    """Deterministic stub returning caller-configured CompetencyProfileEntry items."""

    def __init__(self, entries: tuple[CompetencyProfileEntry, ...] = ()) -> None:
        self._entries = entries

    def refresh(self, owner_token_hash: str) -> tuple[CompetencyProfileEntry, ...]:
        return self._entries


def _seeded_content_repo() -> InMemoryRepositoryStore:
    repo = InMemoryRepositoryStore()
    load_seed_catalog_into_repository(repo, seed_dir=REPO_ROOT / "data" / "seed")
    return repo


def _make_entry(
    skill_id: str,
    criterion_type: str,
    *,
    met_count: int,
    unmet_count: int,
    unresolved_count: int,
    latest_status: CriterionStatus,
    recent_scored: tuple[CriterionStatus, ...] = (),
) -> CompetencyProfileEntry:
    recent_items = tuple(
        RecentCriterionScore(
            score=2 if st is CriterionStatus.MET else 0,
            maximum_score=2,
            status=st,
        )
        for st in recent_scored
    )
    return CompetencyProfileEntry(
        skill_id=SkillId(skill_id),
        criterion_type=criterion_type,
        observed_count=met_count + unmet_count + unresolved_count,
        met_count=met_count,
        unmet_count=unmet_count,
        unresolved_count=unresolved_count,
        latest_status=latest_status,
        latest_evaluated_at=datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
        latest_session_id=SessionId("session.test01"),
        latest_answer_ref=AnswerRevisionRef(AnswerId("answer.test01"), 1),
        latest_evaluation_id=EvaluationId("eval.test01"),
        latest_evaluation_version=1,
        latest_criterion_id=CriterionId("crit.test01"),
        recent_scored=recent_items,
    )


def test_taxonomy_references_only_real_seed_ids_and_contains_zero_forbidden_arrows() -> None:
    skills_data = json.loads((REPO_ROOT / "data" / "seed" / "skills.json").read_text(encoding="utf-8"))
    real_skill_ids = {SkillId(item["id"]) for item in skills_data}

    exercises_data = json.loads((REPO_ROOT / "data" / "seed" / "exercises.json").read_text(encoding="utf-8"))
    real_exercise_ids = {ExerciseId(item["id"]) for item in exercises_data}

    real_question_ids: set[QuestionId] = set()
    for q_file in sorted(glob.glob(str(REPO_ROOT / "data" / "seed" / "questions" / "*.json"))):
        for q_item in json.loads(Path(q_file).read_text(encoding="utf-8")):
            if q_item.get("review", {}).get("status") == "approved":
                real_question_ids.add(QuestionId(q_item["id"]))

    py_catalog = json.loads(
        (REPO_ROOT / "data" / "learning" / "python_backend_v1.json").read_text(encoding="utf-8")
    )
    real_py_lessons = {lesson["id"]: lesson for lesson in py_catalog["lessons"]}

    java_catalog = json.loads(
        (REPO_ROOT / "data" / "learning" / "java_backend_v1.json").read_text(encoding="utf-8")
    )
    real_java_lessons = {lesson["id"]: lesson for lesson in java_catalog["lessons"]}

    assert len(JD_TOPIC_SPECS) >= 24
    # Verify JB20 = Messaging & JB21 = Docker/CI contract!
    assert "JB20" in LESSON_CATALOG_METADATA and "Messaging" in LESSON_CATALOG_METADATA["JB20"].title
    assert "JB21" in LESSON_CATALOG_METADATA and "Docker" in LESSON_CATALOG_METADATA["JB21"].title
    assert "JB20" in TOPIC_SPECS_BY_ID["topic.messaging.queues_webhooks_outbox"].java_lesson_ids
    assert "JB21" in TOPIC_SPECS_BY_ID["topic.devops.docker_ci_deployment"].java_lesson_ids

    for lid, meta in LESSON_CATALOG_METADATA.items():
        if meta.language == "python":
            assert lid in real_py_lessons
        else:
            assert lid in real_java_lessons
        assert "→" not in meta.title and "->" not in meta.title

    for spec in JD_TOPIC_SPECS:
        for sid in spec.related_skill_ids:
            assert sid in real_skill_ids, f"Unknown SkillId {sid} in {spec.topic_id}"
        for qid in (*spec.question_ids_vi, *spec.question_ids_en):
            assert qid in real_question_ids, f"Unknown QuestionId {qid} in {spec.topic_id}"
        for ex_id in spec.exercise_ids:
            assert ex_id in real_exercise_ids, f"Unknown ExerciseId {ex_id} in {spec.topic_id}"
        for py_id in spec.python_lesson_ids:
            assert py_id in real_py_lessons, f"Unknown Python lesson {py_id} in {spec.topic_id}"
        for jb_id in spec.java_lesson_ids:
            assert jb_id in real_java_lessons, f"Unknown Java lesson {jb_id} in {spec.topic_id}"

        text_fields = (
            spec.label_vi,
            spec.default_role_usage,
            spec.out_of_scope_note,
            spec.default_mini_task or "",
            *spec.default_subtopics_to_review,
            *spec.default_interview_angles,
        )
        for text in text_fields:
            assert "→" not in text, f"Forbidden Unicode arrow in {spec.topic_id}: {text}"
            assert "->" not in text, f"Forbidden ASCII arrow in {spec.topic_id}: {text}"


def test_linkedin_preprocessor_preserves_raw_offsets_and_filters_noise_and_truncation() -> None:
    raw_jd = (JD_FIXTURES_DIR / "linkedin_python_fintech_bilingual.txt").read_text(encoding="utf-8")
    # Inject zero-width space inside/around tokens to prove offset mapping never drifts!
    tricky_jd = raw_jd.replace("FastAPI", "Fast\u200bAPI", 1).replace("CI/CD", "\u200bCI/CD\u200b", 1)

    preprocessed = preprocess_linkedin_jd(tricky_jd)
    assert preprocessed.raw_text == tricky_jd
    assert preprocessed.metadata.inferred_title == "Python Backend Developer (Intern / Fresher)"
    assert preprocessed.metadata.inferred_company == "FinPay VN"
    assert preprocessed.metadata.detected_seniority == "intern_fresher"
    assert preprocessed.metadata.primary_stack == "python"
    assert preprocessed.metadata.ignored_noise_line_count >= 5

    # Verify seniority quote slice is 100% verbatim in raw_text.
    s_start = preprocessed.metadata.seniority_start_offset
    s_end = preprocessed.metadata.seniority_end_offset
    assert s_start is not None and s_end is not None
    assert tricky_jd[s_start:s_end] == preprocessed.metadata.seniority_quote

    tax = extract_jd_taxonomy(preprocessed)
    by_topic = {ext.topic_id: ext for ext in tax.topic_extractions}

    # Even though "Python" repeated 5+ times, none of the downstream topics were truncated!
    expected_must_have = {
        "topic.python.core_oop_typing",
        "topic.python.async_concurrency_gil",
        "topic.api.rest_fastapi_pagination",
        "topic.db.sql_schema_indexing",
        "topic.db.transactions_concurrency_locks",
        "topic.db.orm_query_perf_pooling",
        "topic.caching.redis_rate_limiting",
        "topic.messaging.queues_webhooks_outbox",
        "topic.security.auth_jwt_owasp",
        "topic.testing.pytest_verification",
        "topic.algorithms.ds_complexity",
        "topic.backend.polyglot_runtime",  # C# boundary check!
    }
    for tid in expected_must_have:
        assert tid in by_topic, f"Missing expected must-have topic {tid}"
        assert by_topic[tid].requirement_tier is RequirementTier.MUST_HAVE

    # Điểm cộng section items classified as NICE_TO_HAVE (including CI/CD & Docker & K8s).
    assert by_topic["topic.devops.docker_ci_deployment"].requirement_tier is RequirementTier.NICE_TO_HAVE
    assert (
        by_topic["topic.out_of_scope.kubernetes_orchestration"].requirement_tier
        is RequirementTier.NICE_TO_HAVE
    )

    # Company blurb buzzwords (Flutter, React, AWS in "Về công ty") are downweighted & excluded from out_of_scope noise!
    assert "topic.out_of_scope.mobile_cross_platform" not in by_topic
    assert "topic.out_of_scope.frontend_web_ui" not in by_topic
    assert "topic.out_of_scope.cloud_aws_gcp_azure" not in by_topic

    # Every single extracted span across all topics & skills matches exact verbatim raw_text slice!
    for ext in tax.topic_extractions:
        for sp in ext.evidence_spans:
            assert sp.section_kind is not JDSectionKind.BOILERPLATE_OR_BENEFITS
            assert tricky_jd[sp.start_offset : sp.end_offset] == sp.quote
    for ev in tax.matched_skills:
        assert tricky_jd[ev.start_offset : ev.end_offset] == ev.quote


def test_regex_boundaries_match_all_special_backend_tokens() -> None:
    sample = (
        "Requirements:\n"
        "- Stack: C#, CI/CD, RESTful APIs, PostgreSQL, FastAPI, Spring Boot, "
        "SQLAlchemy, Hibernate, JWT, Webhook, Idempotency, Docker, Redis, Kafka, RabbitMQ.\n"
    )
    preprocessed = preprocess_linkedin_jd(sample)
    tax = extract_jd_taxonomy(preprocessed)
    matched_quotes = {
        sp.quote.lower()
        for ext in tax.topic_extractions
        for sp in ext.evidence_spans
    }
    for expected in (
        "c#",
        "ci/cd",
        "restful apis",
        "postgresql",
        "fastapi",
        "spring boot",
        "sqlalchemy",
        "hibernate",
        "jwt",
        "docker",
        "redis",
        "kafka",
    ):
        assert any(expected in q for q in matched_quotes), f"Boundary failed for {expected!r}: {matched_quotes}"


def test_d11_groups_priority_ordering_null_vs_zero_and_cross_feature_seeds() -> None:
    content_repo = _seeded_content_repo()
    job_repo = MemoryJobPostingRepository()

    # Profile setup:
    # - code_semantics -> OBSERVED_STRENGTH
    # - data_consistency -> NEEDS_PRACTICE
    # - code_review_and_verification -> INSUFFICIENT_EVIDENCE (unresolved, score=None != 0!)
    # - algorithms -> unobserved (no entry)
    profile_entries = (
        _make_entry(
            "skill.programming.code_semantics",
            "behavior_explanation",
            met_count=2,
            unmet_count=0,
            unresolved_count=0,
            latest_status=CriterionStatus.MET,
            recent_scored=(CriterionStatus.MET, CriterionStatus.MET),
        ),
        _make_entry(
            "skill.backend.data_consistency",
            "invariant_preservation",
            met_count=0,
            unmet_count=2,
            unresolved_count=0,
            latest_status=CriterionStatus.UNMET,
            recent_scored=(CriterionStatus.UNMET, CriterionStatus.UNMET),
        ),
        _make_entry(
            "skill.engineering.code_review_and_verification",
            "test_design",
            met_count=0,
            unmet_count=0,
            unresolved_count=2,
            latest_status=CriterionStatus.INSUFFICIENT_EVIDENCE,
            recent_scored=(),
        ),
    )
    service = JobAnalysisService(
        content_repo=content_repo,
        job_repo=job_repo,
        profile_service=_StubCompetencyProfileService(profile_entries),  # type: ignore[arg-type]
        jd_advisor=FixtureJDPrepAdvisor(),
    )

    raw_jd = (JD_FIXTURES_DIR / "linkedin_python_fintech_bilingual.txt").read_text(encoding="utf-8")
    report = service.analyze_jd(owner_token_hash="owner_hash_1", raw_text=raw_jd)

    # Caller omitted title/company -> JobPosting keeps None while detected_metadata stores inferred!
    assert report.record.posting.raw_text == raw_jd
    assert report.record.posting.title is None
    assert report.record.posting.company is None
    assert report.record.posting.normalization_version == NORMALIZATION_VERSION
    assert report.record.ai_prep_status is AIEnrichmentStatus.COMPLETED
    assert report.record.ai_enrichment is not None
    assert report.record.ai_enrichment.demo_mode_label == FIXTURE_DEMO_MODE_LABEL

    # Highlight spans are strictly non-overlapping and verbatim.
    prev_end = 0
    for h_span in report.highlight_spans:
        assert h_span.start_offset >= prev_end
        assert raw_jd[h_span.start_offset : h_span.end_offset] == h_span.quote
        prev_end = h_span.end_offset

    pack = report.preparation_pack
    assert pack is not None
    assert pack.recommended_track == "python_backend"
    assert pack.recommended_language == "python"

    # Group 1: Grounded strengths contain Python Core/OOP (`observed_strength`).
    strength_ids = {item.topic_id for item in pack.grounded_strengths}
    assert "topic.python.core_oop_typing" in strength_ids

    # Group 2: Needs training items are ordered strictly descending by P(t) and distinguish states!
    priorities = [item.priority_score for item in pack.needs_training_items]
    assert priorities == sorted(priorities, reverse=True)

    states_by_topic = {item.topic_id: item for item in pack.needs_training_items}
    assert states_by_topic["topic.db.transactions_concurrency_locks"].profile_state == "needs_practice"
    assert states_by_topic["topic.testing.pytest_verification"].profile_state == "unresolved"
    assert states_by_topic["topic.testing.pytest_verification"].score is None
    assert "không quy thành 0 điểm" in states_by_topic["topic.testing.pytest_verification"].explanation
    assert states_by_topic["topic.algorithms.ds_complexity"].profile_state == "unobserved"

    # Verify prerequisite exercise ordering: atomic_transaction_locking BEFORE rollback_invariant_test!
    tx_ex_ids = [
        str(ex.id)
        for ex in states_by_topic["topic.db.transactions_concurrency_locks"].recommended_exercises
    ]
    assert tx_ex_ids == [
        "exercise.backend.atomic_transaction_locking",
        "exercise.backend.rollback_invariant_test",
    ]

    # Group 3: Out of scope items contain Kubernetes with zero fake scores.
    oos_ids = {item.topic_id for item in pack.out_of_scope_items}
    assert "topic.out_of_scope.kubernetes_orchestration" in oos_ids

    # Cross-feature seeds (`get_session_seed` and `get_learning_seed`).
    aid = report.record.posting.id
    session_seed = service.get_session_seed(aid, "owner_hash_1")
    assert session_seed.recommended_track == "python_backend"
    assert abs(sum(session_seed.skill_weights.values()) - 1.0) < 1e-3
    assert len(session_seed.candidate_question_ids) >= 6
    assert len(session_seed.topic_ids) >= 6

    learning_seed = service.get_learning_seed(aid, "owner_hash_1")
    assert learning_seed.recommended_language == "python"
    assert set(learning_seed.target_lesson_ids).issuperset({"PY04", "PY06", "PY09", "PY10", "PY11"})
    for reasons in learning_seed.lesson_reasons.values():
        assert reasons
        for reason in reasons:
            assert "→" not in reason


def test_java_jd_selects_java_track_and_excludes_python_runtime_questions() -> None:
    content_repo = _seeded_content_repo()
    job_repo = MemoryJobPostingRepository()
    service = JobAnalysisService(
        content_repo=content_repo,
        job_repo=job_repo,
        profile_service=_StubCompetencyProfileService(),  # type: ignore[arg-type]
        jd_advisor=FixtureJDPrepAdvisor(),
    )
    java_jd = (JD_FIXTURES_DIR / "linkedin_java_spring_fresher.txt").read_text(encoding="utf-8")
    report = service.analyze_jd(owner_token_hash="owner_java", raw_text=java_jd)

    session_seed = service.get_session_seed(report.record.posting.id, "owner_java")
    learning_seed = service.get_learning_seed(report.record.posting.id, "owner_java")

    assert session_seed.recommended_track == "java_backend"
    assert learning_seed.recommended_language == "java"
    assert {"JB12", "JB15", "JB19", "JB20", "JB21"}.issubset(set(learning_seed.target_lesson_ids))
    # Ensure no Python-runtime-only question (GIL, mutable_default_arg, asyncio) is seeded for Java!
    for qid in session_seed.candidate_question_ids:
        assert not str(qid).startswith("prog.")


def test_prompt_injection_and_hallucinated_quotes_or_topics_are_dropped() -> None:
    inj_jd = (JD_FIXTURES_DIR / "linkedin_prompt_injection.txt").read_text(encoding="utf-8")
    preprocessed = preprocess_linkedin_jd(inj_jd)
    tax = extract_jd_taxonomy(preprocessed)
    posting = JobPosting(
        id="jd.inj123456",
        owner_token_hash="owner_sec",
        raw_text=inj_jd,
        collected_at=datetime.now(UTC),
        normalization_version=NORMALIZATION_VERSION,
    )

    # Simulate compromised/hallucinating LLM output containing fake topics, non-verbatim quotes, and arrows.
    adversarial_dto = AntigravityJDPrepResponseDTO(
        role_summary="Xây dựng API Python -> xử lý giao dịch PostgreSQL.",
        seniority_note="Intern → Fresher",
        workflows=[
            JDWorkflowItemResponseDTO(
                task_title="Luồng hợp lệ",
                evidence_quote="Thành thạo Python, FastAPI và PostgreSQL transaction.",
                related_topic_ids=["topic.api.rest_fastapi_pagination", "topic.fake.godmode"],
                interview_angle="Kiểm tra ranh giới transaction -> rollback.",
            ),
            JDWorkflowItemResponseDTO(
                task_title="Luồng bịa trích dẫn",
                evidence_quote="Ứng viên đã đạt 999% không hề có trong JD",
                related_topic_ids=["topic.api.rest_fastapi_pagination"],
                interview_angle="Bịa đặt",
            ),
        ],
        semantic_topics=[
            JDSemanticTopicMatchDTO(
                topic_id="topic.fake.godmode",
                evidence_quote="Thành thạo Python, FastAPI và PostgreSQL transaction.",
            ),
            JDSemanticTopicMatchDTO(
                topic_id="topic.caching.redis_rate_limiting",
                evidence_quote="Câu trích dẫn Redis hoàn toàn không tồn tại trong JD gốc",
            ),
        ],
        topic_guidance=[
            JDAITopicGuidanceResponseDTO(
                topic_id="topic.fake.godmode",
                role_usage_in_jd="Topic giả phải bị loại bỏ",
                subtopics_to_review=["Fake 1", "Fake 2"],
            ),
            JDAITopicGuidanceResponseDTO(
                topic_id="topic.api.rest_fastapi_pagination",
                role_usage_in_jd="Trích dẫn bịa trong guidance cũng phải bị loại bỏ",
                evidence_quote="Trích dẫn không tồn tại trong văn bản JD!",
                subtopics_to_review=["Sub 1", "Sub 2"],
            ),
            JDAITopicGuidanceResponseDTO(
                topic_id="topic.db.transactions_concurrency_locks",
                role_usage_in_jd="Quản lý giao dịch CSDL -> bảo toàn bất biến.",
                evidence_quote="PostgreSQL transaction",
                subtopics_to_review=["ACID → Isolation", "Row locking"],
                likely_interview_angles=["Xử lý tranh chấp đồng thời"],
            ),
        ],
    )

    verified = verify_and_anchor_jd_advice(
        adversarial_dto,
        posting=posting,
        preprocessed=preprocessed,
        topic_extractions=tax.topic_extractions,
        model_id="gemini-4-hydrogen-medium",
        prompt_version="analyze_jd_prep/v1+antigravity/1",
    )

    assert "→" not in verified.enrichment.role_summary
    assert "->" not in verified.enrichment.role_summary
    assert verified.enrichment.seniority_note is not None
    assert "→" not in verified.enrichment.seniority_note

    # Hallucinated workflow and unknown related_topic_id were dropped!
    assert len(verified.enrichment.workflows) == 1
    wf = verified.enrichment.workflows[0]
    assert inj_jd[wf.start_offset : wf.end_offset] == wf.evidence_quote
    assert wf.related_topic_ids == ("topic.api.rest_fastapi_pagination",)

    # Unknown semantic topic & fake-quote semantic topic were dropped!
    extracted_ids = {ext.topic_id for ext in verified.topic_extractions}
    assert "topic.fake.godmode" not in extracted_ids
    assert "topic.caching.redis_rate_limiting" not in extracted_ids
    assert extracted_ids.issubset(ALLOWED_TOPIC_IDS)

    # Guidance with unknown topic_id or fabricated quote was dropped; valid guidance kept & sanitized!
    assert len(verified.enrichment.topic_guidance) == 1
    tg = verified.enrichment.topic_guidance[0]
    assert tg.topic_id == "topic.db.transactions_concurrency_locks"
    assert tg.start_offset is not None and tg.end_offset is not None
    assert inj_jd[tg.start_offset : tg.end_offset] == "PostgreSQL transaction"
    assert all("→" not in s and "->" not in s for s in tg.subtopics_to_review)


def test_antigravity_advisor_timeout_preserves_deterministic_record_never_calls_fixture_and_retries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content_repo = _seeded_content_repo()
    job_repo = MemoryJobPostingRepository()
    budget = RequestBudget(2, tmp_path / "budget.sqlite3")

    fake_exe = tmp_path / "agy.exe"
    fake_exe.write_bytes(b"MZ")
    monkeypatch.setattr(AntigravityJDPrepAdvisor, "executable_path", lambda self: str(fake_exe))

    attempts = {"count": 0}

    def flaky_runner(command, *, input, **kwargs):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise subprocess.TimeoutExpired(command, timeout=5.0)
        structured = {
            "role_summary": "Xây dựng REST API thanh toán bằng FastAPI và PostgreSQL.",
            "seniority_note": "Phù hợp cấp độ Intern / Fresher.",
            "workflows": [
                {
                    "task_title": "Xây dựng API và quản lý giao dịch PostgreSQL",
                    "evidence_quote": "Thành thạo Python, FastAPI và PostgreSQL transaction.",
                    "related_topic_ids": [
                        "topic.api.rest_fastapi_pagination",
                        "topic.db.transactions_concurrency_locks",
                    ],
                    "interview_angle": "Cách đảm bảo rollback toàn vẹn khi bước trung gian lỗi.",
                }
            ],
            "semantic_topics": [],
            "topic_guidance": [
                {
                    "topic_id": "topic.db.transactions_concurrency_locks",
                    "role_usage_in_jd": "Bảo vệ tính nhất quán giao dịch trên PostgreSQL.",
                    "evidence_quote": "PostgreSQL transaction",
                    "subtopics_to_review": [
                        "Mức cô lập Read Committed và lỗi Lost Update",
                        "Khóa dòng SELECT FOR UPDATE và thứ tự khóa chống Deadlock",
                    ],
                    "likely_interview_angles": [
                        "Xử lý hai request cập nhật cùng số dư ví đồng thời thế nào?"
                    ],
                    "practical_mini_task": "Viết test hai kết nối song song kiểm chứng bất biến số dư.",
                }
            ],
        }
        stdout = json.dumps(
            {
                "event": "result",
                "result": {"status": "SUCCESS", "structured_output": structured},
            },
            ensure_ascii=False,
        ) + "\n"
        return subprocess.CompletedProcess(command, 0, stdout, "")

    advisor = AntigravityJDPrepAdvisor(
        limits=GeminiLimits(request_budget=2),
        budget=budget,
        executable=str(fake_exe),
        runner=flaky_runner,
    )
    service = JobAnalysisService(
        content_repo=content_repo,
        job_repo=job_repo,
        profile_service=_StubCompetencyProfileService(),  # type: ignore[arg-type]
        jd_advisor=advisor,
    )

    jd_text = (
        "Backend Developer Intern\n"
        "- Thành thạo Python, FastAPI và PostgreSQL transaction.\n"
        "- Điểm cộng: Docker, Redis.\n"
    )
    # 1st call times out -> saved record is preserved with ai_prep_status="failed", NO fixture fallback!
    first_report = service.analyze_jd(owner_token_hash="owner_live", raw_text=jd_text)
    assert first_report.record.posting.raw_text == jd_text
    assert first_report.record.ai_prep_status is AIEnrichmentStatus.FAILED
    assert first_report.record.ai_failure_code == ProviderErrorKind.TIMEOUT
    assert first_report.record.ai_retryable is True
    assert first_report.record.ai_enrichment is None
    assert first_report.preparation_pack is not None
    assert len(first_report.preparation_pack.needs_training_items) >= 4

    # Retry succeeds on 2nd budget slot without re-pasting JD!
    retried_report = service.retry_ai_enrichment(
        analysis_id=first_report.record.posting.id,
        owner_token_hash="owner_live",
    )
    assert retried_report.record.ai_prep_status is AIEnrichmentStatus.COMPLETED
    assert retried_report.record.ai_enrichment is not None
    assert retried_report.record.ai_enrichment.demo_mode_label is None
    assert retried_report.record.ai_enrichment.model_id == "gemini-4-hydrogen-medium"
    assert len(retried_report.record.ai_enrichment.workflows) == 1

    # 3rd call hits shared RequestBudget limit (2 exhausted) -> raises QUOTA on retry while keeping JD!
    with pytest.raises(AntigravityProviderError) as exc_info:
        service.retry_ai_enrichment(
            analysis_id=first_report.record.posting.id,
            owner_token_hash="owner_live",
        )
    assert exc_info.value.code == ProviderErrorKind.QUOTA


def test_retry_ai_enrichment_rejects_concurrent_generating_state() -> None:
    content_repo = _seeded_content_repo()
    job_repo = MemoryJobPostingRepository()
    posting = JobPosting(
        id="jd.gen001",
        owner_token_hash="owner_busy",
        raw_text="Yêu cầu Python và PostgreSQL.",
        collected_at=datetime.now(UTC),
        normalization_version=NORMALIZATION_VERSION,
    )
    job_repo.save_job_analysis(
        JobAnalysisRecord(posting=posting, ai_prep_status=AIEnrichmentStatus.GENERATING)
    )
    service = JobAnalysisService(
        content_repo=content_repo,
        job_repo=job_repo,
        profile_service=_StubCompetencyProfileService(),  # type: ignore[arg-type]
        jd_advisor=FixtureJDPrepAdvisor(),
    )
    with pytest.raises(JobAnalysisConflictError):
        service.retry_ai_enrichment(analysis_id="jd.gen001", owner_token_hash="owner_busy")


def test_jd_repository_codec_round_trips_all_v2_fields_losslessly() -> None:
    content_repo = _seeded_content_repo()
    job_repo = MemoryJobPostingRepository()
    service = JobAnalysisService(
        content_repo=content_repo,
        job_repo=job_repo,
        profile_service=_StubCompetencyProfileService(),  # type: ignore[arg-type]
        jd_advisor=FixtureJDPrepAdvisor(),
    )
    raw_jd = (JD_FIXTURES_DIR / "linkedin_python_fintech_bilingual.txt").read_text(encoding="utf-8")
    report = service.analyze_jd(owner_token_hash="owner_codec", raw_text=raw_jd)
    original = report.record

    encoded = encode_job_analysis_columns(original)
    decoded = decode_job_analysis_columns(
        posting=original.posting,
        matched_skills_json=encoded.matched_skills_json,
        unmatched_terms_json=encoded.unmatched_terms_json,
        detected_meta_json=encoded.detected_meta_json,
        topics_json=encoded.topics_json,
        ai_prep_json=encoded.ai_prep_json,
        ai_prep_status=encoded.ai_prep_status,
        ai_failure_code=encoded.ai_failure_code,
        ai_failure_message=encoded.ai_failure_message,
    )
    assert decoded == original


def test_factory_creates_fixture_only_in_fixture_mode(tmp_path: Path) -> None:
    fixture_settings = load_settings(
        {"EVALUATION_PROVIDER": "fixture", "DATABASE_PATH": str(tmp_path / "f.db")}
    )
    live_settings = load_settings(
        {"EVALUATION_PROVIDER": "antigravity", "DATABASE_PATH": str(tmp_path / "a.db")}
    )
    assert fixture_settings.provider is ProviderMode.FIXTURE
    assert isinstance(create_jd_prep_advisor(fixture_settings), FixtureJDPrepAdvisor)
    assert isinstance(create_jd_prep_advisor(live_settings), AntigravityJDPrepAdvisor)


def test_owned_jd_modules_strictly_obey_mvcs_import_boundaries() -> None:
    model_files = [
        REPO_ROOT / "source" / "Model" / "job_posting.py",
        REPO_ROOT / "source" / "Model" / "repositories" / "jd_repository_codec.py",
    ]
    service_files = [
        REPO_ROOT / "source" / "service" / "jd_preprocessor.py",
        REPO_ROOT / "source" / "service" / "jd_taxonomy.py",
        REPO_ROOT / "source" / "service" / "prompts" / "jd_prompt.py",
        REPO_ROOT / "source" / "service" / "providers" / "jd_provider.py",
        REPO_ROOT / "source" / "service" / "providers" / "factory.py",
        REPO_ROOT / "source" / "service" / "job_analysis_service.py",
    ]
    control_files = [
        REPO_ROOT / "source" / "Control" / "job_analysis_controller.py",
    ]

    def _imported_modules(path: Path) -> list[str]:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        names: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
        return names

    for path in model_files:
        for mod in _imported_modules(path):
            assert not mod.startswith(("source.service", "source.Control", "source.view")), (
                f"Model boundary violation in {path.name}: imports {mod}"
            )
    for path in service_files:
        for mod in _imported_modules(path):
            assert not mod.startswith(("source.Control", "source.view")), (
                f"Service boundary violation in {path.name}: imports {mod}"
            )
    for path in control_files:
        for mod in _imported_modules(path):
            assert not mod.startswith("source.view"), (
                f"Controller boundary violation in {path.name}: imports {mod}"
            )


def test_b_tree_explain_analyze_and_tree_lookbehinds_map_to_sql_indexing_without_dsa_false_positives() -> None:
    jd_text = (
        "Vị trí: Backend Developer Intern (Python / PostgreSQL)\n"
        "- Nắm vững ngôn ngữ lập trình Python, thiết kế B-Tree, B+Tree, EXPLAIN ANALYZE trên PostgreSQL.\n"
        "- Có hiểu biết về LSM-Tree, R-Tree, DOM tree và decision tree.\n"
        "3. Điểm cộng & Công cụ hạ tầng (Nice to have):\n"
        "- Biết sử dụng Docker, Redis và CI/CD.\n"
        "IV. Quyền lợi & Phúc lợi:\n"
        "- Lương tháng 13, BHXH đầy đủ.\n"
    )
    preprocessed = preprocess_linkedin_jd(jd_text)
    tax = extract_jd_taxonomy(preprocessed)
    by_topic = {ext.topic_id: ext for ext in tax.topic_extractions}

    # B-Tree, B+Tree, and EXPLAIN ANALYZE map to SQL schema & indexing — NOT DSA trees or ORM N+1!
    assert "topic.db.sql_schema_indexing" in by_topic
    sql_quotes = {sp.quote.lower() for sp in by_topic["topic.db.sql_schema_indexing"].evidence_spans}
    assert any("b-tree" in q or "b+tree" in q or "explain analyze" in q for q in sql_quotes)
    assert "topic.algorithms.graphs_trees_heaps" not in by_topic
    assert "topic.db.orm_query_perf_pooling" not in by_topic

    # Generic Vietnamese "ngôn ngữ lập trình" never triggers C#/Go/Node polyglot runtime!
    assert "topic.backend.polyglot_runtime" not in by_topic

    # Composite Nice-to-have heading ("3. Điểm cộng & Công cụ hạ tầng (Nice to have):") sets nice_to_have tier!
    assert by_topic["topic.devops.docker_ci_deployment"].requirement_tier is RequirementTier.NICE_TO_HAVE
    assert by_topic["topic.caching.redis_rate_limiting"].requirement_tier is RequirementTier.NICE_TO_HAVE

    # Docker is in-scope and must NOT simultaneously appear in unmatched_terms (out-of-scope)!
    unmatched_labels = {ut.term_label for ut in tax.unmatched_terms}
    assert "Docker / Container" not in unmatched_labels

    # Confirm real DSA trees ("Binary tree", "BFS") still match topic.algorithms.graphs_trees_heaps!
    dsa_jd = "Requirements:\n- Implement Binary Tree traversal and BFS shortest path.\n"
    dsa_tax = extract_jd_taxonomy(preprocess_linkedin_jd(dsa_jd))
    dsa_topics = {ext.topic_id for ext in dsa_tax.topic_extractions}
    assert "topic.algorithms.graphs_trees_heaps" in dsa_topics


def test_strict_track_aware_grounding_prevents_python_asyncio_bfs_from_grounding_java_rest_or_redis() -> None:
    store = _seeded_content_repo()
    job_repo = MemoryJobPostingRepository()
    owner_hash = "owner_strict_grounding"

    from source.service.competency_profile_service import CompetencyProfileService

    profile_service = CompetencyProfileService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        profile_repo=store,
    )

    q_asyncio = store.get_question(VersionedRef(QuestionId("prog.auto.asyncio_task_cancellation_cleanup.vi.v1"), 1))
    q_bfs = store.get_question(VersionedRef(QuestionId("algo.bt.queue_bfs_level_order.vi.v1"), 1))
    assert q_asyncio is not None and q_bfs is not None

    session = Session(
        id=SessionId("session.py2q"),
        owner_token_hash=owner_hash,
        role="backend_developer",
        level="intern_fresher",
        language="vi",
        state=SessionState.IN_PROGRESS,
        question_refs=(q_asyncio.ref, q_bfs.ref),
        track="python_backend",
        created_at=datetime(2026, 12, 5, 8, 0, tzinfo=UTC),
    )
    store.create_session(session)

    for idx, q_obj in enumerate((q_asyncio, q_bfs), start=1):
        if idx > 1:
            store.advance_session(session.id, from_question_index=idx - 2)
        ans_text = "Giải thích đầy đủ nguyên lý event loop và độ phức tạp BFS không nghẽn."
        ans = Answer(
            id=AnswerId(f"ans.py.{idx}"),
            revision=1,
            session_id=session.id,
            question_ref=q_obj.ref,
            rubric_ref=q_obj.rubric_ref,
            text=ans_text,
            submitted_at=datetime(2026, 12, 5, 8, idx, tzinfo=UTC),
        )
        store.save_answer(ans)
        rubric = store.get_rubric(q_obj.rubric_ref)
        assert rubric is not None
        checks = tuple(
            CriterionCheck(
                criterion_id=crit.id,
                status=CriterionStatus.MET,
                score=crit.max_score,
                evidence=(
                    Evidence(
                        answer_ref=ans.ref,
                        quote=ans_text[:20],
                        start_offset=0,
                        end_offset=20,
                    ),
                ),
                explanation="Đạt đầy đủ tiêu chí.",
            )
            for crit in rubric.criteria
        )
        total = sum(crit.max_score for crit in rubric.criteria)
        store.save_evaluation(
            EvaluationResult(
                id=EvaluationId(f"eval.py.{idx}"),
                version=1,
                status=EvaluationStatus.COMPLETED,
                answer_ref=ans.ref,
                question_ref=q_obj.ref,
                rubric_ref=q_obj.rubric_ref,
                criterion_checks=checks,
                total_score=total,
                maximum_score=total,
                evaluated_at=datetime(2026, 12, 5, 8, idx + 5, tzinfo=UTC),
            )
        )

    store.update_session(
        Session(
            id=session.id,
            owner_token_hash=owner_hash,
            role=session.role,
            level=session.level,
            language=session.language,
            state=SessionState.COMPLETED,
            question_refs=session.question_refs,
            current_index=2,
            answer_refs=(AnswerRevisionRef(AnswerId("ans.py.1"), 1), AnswerRevisionRef(AnswerId("ans.py.2"), 1)),
            track="python_backend",
            created_at=session.created_at,
        )
    )

    service = JobAnalysisService(
        content_repo=store,
        job_repo=job_repo,
        profile_service=profile_service,
        jd_advisor=FixtureJDPrepAdvisor(),
        session_repo=store,
        evaluation_repo=store,
    )

    mixed_jd = (
        "Backend Engineer (Java / Python)\n"
        "Requirements:\n"
        "- Strong Java Core, JVM Collections, Spring Boot, and RESTful APIs.\n"
        "- Experience with Python asyncio, BFS graph algorithms, PostgreSQL, and Redis caching.\n"
        "- Familiarity with Golang is a plus.\n"
    )
    report = service.analyze_jd(owner_token_hash=owner_hash, raw_text=mixed_jd)
    assert report.preparation_pack is not None
    grounded_ids = {item.topic_id for item in report.preparation_pack.grounded_strengths}
    train_by_id = {item.topic_id: item for item in report.preparation_pack.needs_training_items}

    # ONLY the 2 topics directly covered by the answered Python asyncio + BFS questions are grounded!
    assert grounded_ids == {
        "topic.python.async_concurrency_gil",
        "topic.algorithms.graphs_trees_heaps",
    }
    # Java Core, Spring Boot, RESTful API, Redis, SQL, and Go/polyglot MUST remain untested (unobserved)!
    for must_not_ground in (
        "topic.java.jvm_oop_collections",
        "topic.java.spring_boot_jpa",
        "topic.api.rest_fastapi_pagination",
        "topic.caching.redis_rate_limiting",
        "topic.db.sql_schema_indexing",
        "topic.backend.polyglot_runtime",
    ):
        assert must_not_ground not in grounded_ids
        assert train_by_id[must_not_ground].profile_state == "unobserved"


def test_english_localization_regenerates_fixture_guidance_and_returns_english_labels_and_questions() -> None:
    store = _seeded_content_repo()
    job_repo = MemoryJobPostingRepository()
    service = JobAnalysisService(
        content_repo=store,
        job_repo=job_repo,
        profile_service=_StubCompetencyProfileService(),  # type: ignore[arg-type]
        jd_advisor=FixtureJDPrepAdvisor(),
    )
    vi_jd = (
        "Vị trí: Python Backend Intern\n"
        "Yêu cầu:\n"
        "- Thành thạo Python, FastAPI, PostgreSQL, B-Tree index và EXPLAIN ANALYZE.\n"
        "3. Điểm cộng & Công cụ hạ tầng (Nice to have):\n"
        "- Biết Docker, Redis và Kubernetes.\n"
    )
    # Analyze originally in Vietnamese (caches Vietnamese FixtureJDPrepAdvisor enrichment on record)
    created_vi = service.analyze_jd(
        owner_token_hash="owner_bilingual",
        raw_text=vi_jd,
        preferred_language="vi",
    )
    aid = created_vi.record.posting.id

    # Now fetch in English -> must regenerate English FixtureJDPrepAdvisor strings, labels, subtopics & questions!
    en_report = service.get_owned_report(
        analysis_id=aid,
        owner_token_hash="owner_bilingual",
        preferred_language="en",
    )
    assert en_report.preparation_pack is not None
    pack = en_report.preparation_pack
    assert "role focusing on" in pack.role_summary

    en_topics = {item.topic_id: item for item in pack.needs_training_items}
    sql_item = en_topics["topic.db.sql_schema_indexing"]
    assert sql_item.topic_label == "Relational Databases (PostgreSQL/MySQL), Schema & Indexing"
    assert sql_item.status_label == "Untested"
    assert sql_item.requirement_label == "Core requirement"
    assert "JD cites" in sql_item.jd_role_usage
    assert any("Leftmost-prefix" in sub for sub in sql_item.subtopics_to_review)
    assert sql_item.recommended_questions
    for q_rec in sql_item.recommended_questions:
        assert q_rec.language == "en"
        assert q_rec.title

    redis_item = en_topics["topic.caching.redis_rate_limiting"]
    assert redis_item.requirement_tier == "nice_to_have"
    assert redis_item.requirement_label == "Nice-to-have"

    oos_item = pack.out_of_scope_items[0]
    assert oos_item.topic_label == "Kubernetes / Container Orchestration"
    assert "Kubernetes" in oos_item.orientation_note and "question bank" in oos_item.orientation_note
