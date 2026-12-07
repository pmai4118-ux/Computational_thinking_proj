"""Unit and integration tests for SQLite v4, Kuhn coverage, DiagnosticSelectionService, and Figma V2 contracts."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sqlite3

import pytest

from source.Model.account import Account
from source.Model.competency_profile import SkillGapTier, compute_criterion_display_status
from source.Model.evaluation import (
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
    Evidence,
)
from source.Model.ids import EvaluationId, QuestionId, SessionId, SkillId
from source.Model.interview import Answer, SessionKind, SessionState
from source.Model.repositories.account_repository import SQLiteAccountRepository
from source.Model.repositories.notification_repository import NotificationRepository
from source.Model.repositories.sqlite_repository import SCHEMA_VERSION, SQLiteRepositoryStore
from source.Control.schemas import CriterionCheckDTO, EvidenceItemDTO, QuestionOutcomeSummaryDTO, VersionedRefDTO
from source.config import GeminiLimits
from source.service.competency_profile_service import CompetencyProfileService
from source.service.diagnostic_selection_service import (
    CANONICAL_SKILLS,
    DiagnosticSelectionService,
    JDSessionSeed,
    SKILL_ALGORITHMS,
    SKILL_CODE_REVIEW,
    SKILL_DATA_CONSISTENCY,
    SKILL_PROGRAMMING,
    allocate_sainte_lague_slots,
    concept_cluster_for_question,
    is_java_transferable_question,
    question_lesson_stages,
)
from source.service.interview_service import InterviewService
from source.service.notification_service import NotificationService
from source.service.seed_loader import load_seed_catalog_into_repository
from test.fixtures.repositories import InMemoryRepositoryStore


def _seeded_store_and_service() -> tuple[InMemoryRepositoryStore, InterviewService]:
    store = InMemoryRepositoryStore()
    load_seed_catalog_into_repository(store)
    service = InterviewService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
    )
    return store, service


def test_gemini_request_budget_default_raised_to_120() -> None:
    limits = GeminiLimits()
    assert limits.request_budget == 120


def test_sqlite_schema_v4_idempotent_migration_and_claim_history_deduplication(
    tmp_path: Path,
) -> None:
    assert SCHEMA_VERSION == 4
    db_path = tmp_path / "v3_upgrade.sqlite3"

    # Create a legacy v3-shaped schema lacking the v4 columns and learning tables.
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE schema_migrations (
                version INTEGER PRIMARY KEY CHECK (version >= 1),
                applied_at TEXT NOT NULL
            );
            INSERT INTO schema_migrations (version, applied_at) VALUES (3, '2026-01-01T00:00:00+00:00');
            CREATE TABLE sessions (
                id TEXT PRIMARY KEY,
                owner_token_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                level TEXT NOT NULL,
                language TEXT NOT NULL,
                state TEXT NOT NULL,
                question_refs_json TEXT NOT NULL,
                current_index INTEGER NOT NULL CHECK (current_index >= 0),
                answer_refs_json TEXT NOT NULL,
                created_at TEXT,
                updated_at TEXT,
                evaluation_timing TEXT NOT NULL DEFAULT 'per_question'
            );
            CREATE TABLE job_analyses (
                id TEXT PRIMARY KEY,
                owner_token_hash TEXT NOT NULL,
                title TEXT,
                company TEXT,
                raw_text TEXT NOT NULL,
                source_url TEXT,
                published_at TEXT,
                collected_at TEXT NOT NULL,
                normalization_version TEXT NOT NULL,
                matched_skills_json TEXT NOT NULL,
                unmatched_terms_json TEXT NOT NULL
            );
            """
        )

    store = SQLiteRepositoryStore(db_path)
    # Second call verifies idempotency.
    store.initialize_schema()

    with sqlite3.connect(db_path) as conn:
        session_cols = {row[1] for row in conn.execute("PRAGMA table_info(sessions);")}
        assert {
            "session_kind",
            "track",
            "blueprint_id",
            "jd_analysis_id",
            "selection_notice",
        }.issubset(session_cols)

        job_cols = {row[1] for row in conn.execute("PRAGMA table_info(job_analyses);")}
        assert {
            "detected_meta_json",
            "topics_json",
            "ai_prep_json",
            "ai_prep_status",
            "ai_failure_code",
            "ai_failure_message",
        }.issubset(job_cols)

        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")
        }
        assert "learning_plans" in tables
        assert "learning_progress" in tables

        # Populate overlapping learning_plans and learning_progress for anon vs account owner.
        now_iso = datetime.now(UTC).isoformat()
        conn.execute(
            """INSERT INTO learning_plans
               (id, owner_token_hash, language, catalog_version, jd_analysis_id,
                request_json, plan_json, is_active, created_at, updated_at)
               VALUES (?, ?, 'python', 'v1', NULL, '{}', '{}', 1, ?, ?),
                      (?, ?, 'python', 'v1', NULL, '{}', '{}', 1, ?, ?),
                      (?, ?, 'java', 'v1', NULL, '{}', '{}', 1, ?, ?);""",
            (
                "plan.anon.py",
                "anon-hash",
                now_iso,
                now_iso,
                "plan.acct.py",
                "acct-hash",
                now_iso,
                now_iso,
                "plan.anon.java",
                "anon-hash",
                now_iso,
                now_iso,
            ),
        )
        conn.execute(
            """INSERT INTO learning_progress
               (owner_token_hash, language, catalog_version, item_key, completed_at)
               VALUES ('anon-hash', 'python', 'v1', 'PY01:reading:1', ?),
                      ('acct-hash', 'python', 'v1', 'PY01:reading:1', ?),
                      ('anon-hash', 'python', 'v1', 'PY01:exercise:1', ?);""",
            (now_iso, now_iso, now_iso),
        )

    acct_repo = SQLiteAccountRepository(db_path)
    acct_repo.create(
        Account(
            account_id="acct-1",
            email="student@example.com",
            password_hash="hash",
            created_at=datetime.now(UTC),
        )
    )
    # Must not raise sqlite3.IntegrityError on duplicate learning_progress primary keys.
    acct_repo.claim_anonymous_history("anon-hash", "acct-hash")

    with sqlite3.connect(db_path) as conn:
        progress_rows = conn.execute(
            "SELECT owner_token_hash, item_key FROM learning_progress ORDER BY item_key;"
        ).fetchall()
        assert progress_rows == [
            ("acct-hash", "PY01:exercise:1"),
            ("acct-hash", "PY01:reading:1"),
        ]
        active_py = conn.execute(
            "SELECT id FROM learning_plans WHERE owner_token_hash='acct-hash' AND language='python' AND is_active=1;"
        ).fetchall()
        assert active_py == [("plan.acct.py",)]
        active_java = conn.execute(
            "SELECT id FROM learning_plans WHERE owner_token_hash='acct-hash' AND language='java' AND is_active=1;"
        ).fetchall()
        assert active_java == [("plan.anon.java",)]


def test_first_multi_question_session_auto_triggers_diagnostic_mode_a() -> None:
    store, service = _seeded_store_and_service()

    # Completing a 1-question standalone practice session first must NOT consume diagnostic entry.
    practice = service.open_practice_session(
        question_id="prog.bt.is_vs_equals.vi.v1",
        owner_token_hash="new-learner",
    )
    assert practice.session_kind is SessionKind.PRACTICE_SINGLE
    service.submit_answer(
        session_id=practice.id,
        owner_token_hash="new-learner",
        question_ref=practice.question_refs[0],
        text="Câu trả lời luyện lẻ một câu.",
        client_submission_id="prac-1",
    )
    service.advance_question(
        session_id=practice.id,
        owner_token_hash="new-learner",
        from_question_index=0,
    )

    # First multi-question session for Intern defaults to 6 questions in DIAGNOSTIC mode.
    diag = service.open_session(owner_token_hash="new-learner", level="intern", language="vi")
    assert diag.session.session_kind is SessionKind.DIAGNOSTIC
    assert diag.session.level == "intern"
    assert len(diag.session.question_refs) == 6

    questions = [store.get_question(ref) for ref in diag.session.question_refs]
    assert all(q is not None for q in questions)
    # Mode A scaffolded difficulty: 3 foundational anchors -> 3 applied probes.
    assert [q.difficulty for q in questions[:3]] == [
        "foundational",
        "foundational",
        "foundational",
    ]
    assert [q.difficulty for q in questions[3:]] == ["applied", "applied", "applied"]
    assert questions[3].category == "technical_case"
    assert questions[3].replay_grounding is not None

    # Covers all 4 canonical SkillIds, all 7 criterion types, multiple lesson stages, and 0 duplicate concept_clusters.
    covered_skills = {s for q in questions for s in q.skill_ids}
    assert covered_skills == set(CANONICAL_SKILLS)

    covered_criteria = {
        c.criterion_type
        for q in questions
        for c in store.get_rubric(q.rubric_ref).criteria
        if c.criterion_type
    }
    assert len(covered_criteria) == 7

    clusters = [concept_cluster_for_question(q) for q in questions]
    assert len(set(clusters)) == len(clusters)

    stages = {
        st
        for q in questions
        for st in question_lesson_stages(q, "python_backend")
        if st.startswith("stage_")
    }
    assert len(stages) >= 4

    # Exposure control rotated slot 0 away from prog.bt.is_vs_equals.vi.v1 (used in practice)!
    assert diag.session.question_refs[0].id != QuestionId("prog.bt.is_vs_equals.vi.v1")

    # Deterministic tie-breaking: two fresh learners with identical zero history get identical 6 questions.
    fresh_a = service.open_session(
        owner_token_hash="fresh-learner-a", level="intern", language="vi"
    )
    fresh_b = service.open_session(
        owner_token_hash="fresh-learner-b", level="intern", language="vi"
    )
    assert fresh_a.session.question_refs == fresh_b.session.question_refs
    assert fresh_a.session.question_refs[0].id == QuestionId("prog.bt.is_vs_equals.vi.v1")

    # Finish first multi-question session early -> next default session becomes STANDARD.
    service.submit_answer(
        session_id=diag.session.id,
        owner_token_hash="new-learner",
        question_ref=diag.session.question_refs[0],
        text="Bài trả lời câu đầu tiên trước khi kết thúc sớm.",
        client_submission_id="diag-ans-0",
    )
    ended = service.end_session(
        session_id=diag.session.id, owner_token_hash="new-learner"
    )
    assert ended.state is SessionState.ENDED_EARLY

    second = service.open_session(owner_token_hash="new-learner", level="fresher", language="vi")
    assert second.session.session_kind is SessionKind.STANDARD
    assert len(second.session.question_refs) == 7


def test_mode_b_jd_seeded_diagnostic_preserves_four_pillars_and_uses_sainte_lague() -> None:
    store, service = _seeded_store_and_service()

    # Heavy weight on data_consistency + code_review (must_have) with Redis/JWT keywords.
    weights = {
        SKILL_DATA_CONSISTENCY: 6.0,
        SKILL_CODE_REVIEW: 2.5,
        SKILL_PROGRAMMING: 0.0,
        SKILL_ALGORITHMS: 0.0,
    }
    extra = allocate_sainte_lague_slots(weights, 3)
    assert extra.count(SKILL_DATA_CONSISTENCY) == 2
    assert extra.count(SKILL_CODE_REVIEW) == 1

    def fake_jd_resolver(analysis_id: str, owner_hash: str) -> dict[str, object]:
        assert analysis_id == "jd.spring.001"
        assert owner_hash == "jd-learner"
        return {
            "recommended_track": "java_backend",
            "skill_weights": {
                str(SKILL_DATA_CONSISTENCY): 5.0,
                str(SKILL_CODE_REVIEW): 3.0,
            },
            "candidate_question_ids": [
                "case.bt.cache_aside_invalidation.vi.v1",
                "review.bt.jwt_none_algorithm_bypass.vi.v1",
            ],
            "topic_ids": ["topic.caching.redis_rate_limiting", "topic.security.auth_jwt_owasp"],
        }

    jd_service = InterviewService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        jd_seed_resolver=fake_jd_resolver,
    )
    snap = jd_service.open_session(
        owner_token_hash="jd-learner",
        level="intern",
        language="vi",
        jd_analysis_id="jd.spring.001",
    )
    # JD-linked session defaults to 7 questions even for intern, and auto-adopts java_backend track.
    assert snap.session.session_kind is SessionKind.DIAGNOSTIC
    assert snap.session.track == "java_backend"
    assert snap.session.jd_analysis_id == "jd.spring.001"
    assert len(snap.session.question_refs) == 7
    assert snap.session.selection_notice is not None
    assert "→" not in snap.session.selection_notice
    assert "->" not in snap.session.selection_notice

    chosen_qids = {str(ref.id) for ref in snap.session.question_refs}
    assert "case.bt.cache_aside_invalidation.vi.v1" in chosen_qids
    assert "review.bt.jwt_none_algorithm_bypass.vi.v1" in chosen_qids

    questions = [store.get_question(ref) for ref in snap.session.question_refs]
    assert {s for q in questions for s in q.skill_ids} == set(CANONICAL_SKILLS)
    assert all(is_java_transferable_question(q) for q in questions)
    # Because cache_aside_invalidation was selected, lru_cache_ordered_dict (same 'caching' cluster) is excluded.
    assert "algo.bt.lru_cache_ordered_dict.vi.v1" not in chosen_qids


def test_java_backend_track_excludes_python_specific_questions_and_falls_back_gracefully() -> None:
    store, service = _seeded_store_and_service()

    for lang in ("vi", "en"):
        snap = service.open_session(
            owner_token_hash=f"java-{lang}",
            track="java_backend",
            level="fresher",
            language=lang,
        )
        assert len(snap.session.question_refs) == 7
        assert snap.session.track == "java_backend"
        assert snap.session.selection_notice is not None
        assert "→" not in snap.session.selection_notice
        for ref in snap.session.question_refs:
            q = store.get_question(ref)
            assert q is not None
            assert is_java_transferable_question(q), f"Unexpected Python-runtime question: {q.id}"

    # Build a constrained bank where programming_knowledge ONLY has Python-specific questions
    # so Java Backend must deterministically backfill programming slots with transparent notice.
    constrained = InMemoryRepositoryStore()
    for skill in store.list_skills():
        constrained.save_skill(skill)
    vi_questions = store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )
    saved_sources = set()
    for q in vi_questions:
        if q.category == "programming_knowledge" and is_java_transferable_question(q):
            continue
        if q.source_id not in saved_sources:
            constrained.save_source(store.get_source(q.source_id))
            saved_sources.add(q.source_id)
        constrained.save_rubric(store.get_rubric(q.rubric_ref))
        constrained.save_question(q)

    fallback_service = InterviewService(
        content_repo=constrained,
        session_repo=constrained,
        evaluation_repo=constrained,
    )
    fallback_snap = fallback_service.open_session(
        owner_token_hash="java-fallback",
        track="java_backend",
        level="intern",
        language="vi",
    )
    assert len(fallback_snap.session.question_refs) == 6
    assert fallback_snap.session.selection_notice is not None
    assert "bổ sung" in fallback_snap.session.selection_notice
    assert "→" not in fallback_snap.session.selection_notice


def test_display_status_progression_without_overall_score_and_session_notifications(
    tmp_path: Path,
) -> None:
    assert compute_criterion_display_status(2, 2) == "met"
    assert compute_criterion_display_status(1, 2) == "partial"
    assert compute_criterion_display_status(0, 2) == "unmet"
    assert compute_criterion_display_status(None, 2) == "unresolved"

    check_partial = CriterionCheckDTO(
        criterion_id="crit.1",
        criterion_label="Giải thích cơ chế",
        status=CriterionStatus.UNMET,
        score=1,
        max_score=2,
        evidence=(
            EvidenceItemDTO(
                answer_ref={"id": "ans.1", "revision": 1},
                observation="Nêu đúng hiện tượng nhưng thiếu điều kiện biên.",
            ),
        ),
        explanation="Mới giải thích một nửa cơ chế.",
    )
    assert check_partial.display_status == "partial"

    unanswered_outcome = QuestionOutcomeSummaryDTO(
        slot_index=2,
        category="technical_case",
        skill_id=SKILL_DATA_CONSISTENCY,
        question_ref=VersionedRefDTO(id="case.c03.inventory_race.v1", version=1),
        question_prompt="Phân tích race condition.",
        answer_ref=None,
        total_score=None,
        maximum_score=None,
    )
    assert unanswered_outcome.answer_status == "unanswered"
    assert unanswered_outcome.display_status == "unresolved"

    # Verify D12 progression (< 2 decidable sessions -> insufficient_data=True, 0 overall score)
    # and D13 single session-level notification for multi-question sessions.
    store = InMemoryRepositoryStore()
    load_seed_catalog_into_repository(store)
    notif_repo = NotificationRepository(tmp_path / "notifications.sqlite3")
    notif_service = NotificationService(
        notif_repo, session_repo=store, evaluation_repo=store
    )
    profile_service = CompetencyProfileService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        profile_repo=store,
    )
    interview_service = InterviewService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        profile_service=profile_service,
        notification_service=notif_service,
    )

    # Session 1: answer 2 questions (1 foundational prog MET, 1 algo UNMET partial), end early!
    s1 = interview_service.open_session(owner_token_hash="prog-user", level="intern").session
    t0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

    ans0 = interview_service.submit_answer(
        session_id=s1.id,
        owner_token_hash="prog-user",
        question_ref=s1.question_refs[0],
        text="Trả lời đầy đủ câu 0.",
        client_submission_id="s1-a0",
    ).answer
    interview_service.advance_question(
        session_id=s1.id, owner_token_hash="prog-user", from_question_index=0
    )
    ans1 = interview_service.submit_answer(
        session_id=s1.id,
        owner_token_hash="prog-user",
        question_ref=s1.question_refs[1],
        text="Trả lời thiếu ý câu 1.",
        client_submission_id="s1-a1",
    ).answer
    s1_ended = interview_service.end_session(session_id=s1.id, owner_token_hash="prog-user")
    assert s1_ended.state is SessionState.ENDED_EARLY

    # Grade both submitted answers; notification service must emit only 1 assessment notification!
    for idx, (ans, full_pass) in enumerate(((ans0, True), (ans1, False))):
        rubric = store.get_rubric(ans.rubric_ref)
        checks = tuple(
            CriterionCheck(
                criterion_id=c.id,
                status=CriterionStatus.MET if full_pass else CriterionStatus.UNMET,
                score=c.max_score if full_pass else 1,
                evidence=(
                    Evidence(
                        answer_ref=ans.ref,
                        observation="Quan sát kiểm thử.",
                    ),
                ),
                explanation="Giải thích kiểm thử.",
            )
            for c in rubric.criteria
        )
        max_rubric_score = sum(c.max_score for c in rubric.criteria)
        ev = EvaluationResult(
            id=EvaluationId(f"eval.s1.{idx}"),
            version=1,
            status=EvaluationStatus.COMPLETED,
            answer_ref=ans.ref,
            question_ref=ans.question_ref,
            rubric_ref=ans.rubric_ref,
            criterion_checks=checks,
            total_score=sum(ch.score for ch in checks if ch.score is not None),
            maximum_score=max_rubric_score,
            evaluated_at=t0 + timedelta(minutes=idx + 1),
        )
        store.save_evaluation(ev)
        notif_service.record_evaluation(s1_ended, ans, ev)

    notifs = notif_service.list_for_owner("prog-user")
    assessment_notifs = [n for n in notifs if n.category.value == "assessment"]
    assert len(assessment_notifs) == 1
    assert assessment_notifs[0].target_url.endswith(f"/sessions/{s1.id}/summary")

    prog_after_1 = profile_service.build_progression("prog-user")
    assert prog_after_1.sample_session_count == 1
    assert not hasattr(prog_after_1, "overall_score")
    by_skill_1 = {item.skill_id: item for item in prog_after_1.skills}
    # Only 1 session observed -> insufficient_data=True; unanswered technical_case/review NOT marked as gaps!
    assert by_skill_1[SKILL_PROGRAMMING].insufficient_data is True
    assert by_skill_1[SKILL_ALGORITHMS].insufficient_data is True
    assert by_skill_1[SKILL_ALGORITHMS].gap_tier is SkillGapTier.FOUNDATION
    assert by_skill_1[SKILL_DATA_CONSISTENCY].state == "unobserved"
    assert by_skill_1[SKILL_CODE_REVIEW].state == "unobserved"

    # Session 2: answer first question (programming_knowledge MET again) and end early -> 2 decidable sessions!
    s2 = interview_service.open_session(owner_token_hash="prog-user", level="intern").session
    s2_prog_idx = next(
        i
        for i, ref in enumerate(s2.question_refs)
        if store.get_question(ref).category == "programming_knowledge"
    )
    assert s2_prog_idx == 0
    ans2_0 = interview_service.submit_answer(
        session_id=s2.id,
        owner_token_hash="prog-user",
        question_ref=s2.question_refs[0],
        text="Trả lời tốt phiên thứ hai.",
        client_submission_id="s2-a0",
    ).answer
    s2_ended = interview_service.end_session(session_id=s2.id, owner_token_hash="prog-user")
    rubric2 = store.get_rubric(ans2_0.rubric_ref)
    checks2 = tuple(
        CriterionCheck(
            criterion_id=c.id,
            status=CriterionStatus.MET,
            score=c.max_score,
            evidence=(Evidence(answer_ref=ans2_0.ref, observation="Đạt đủ ý."),),
            explanation="Đạt tiêu chí.",
        )
        for c in rubric2.criteria
    )
    max_r2 = sum(c.max_score for c in rubric2.criteria)
    ev2 = EvaluationResult(
        id=EvaluationId("eval.s2.0"),
        version=1,
        status=EvaluationStatus.COMPLETED,
        answer_ref=ans2_0.ref,
        question_ref=ans2_0.question_ref,
        rubric_ref=ans2_0.rubric_ref,
        criterion_checks=checks2,
        total_score=max_r2,
        maximum_score=max_r2,
        evaluated_at=t0 + timedelta(days=1),
    )
    store.save_evaluation(ev2)

    prog_after_2 = profile_service.build_progression("prog-user")
    assert prog_after_2.sample_session_count == 2
    prog_skill = {item.skill_id: item for item in prog_after_2.skills}[SKILL_PROGRAMMING]
    assert prog_skill.insufficient_data is False
    assert [h.display_status for h in prog_skill.session_history] == ["met", "met"]
    assert prog_skill.summary_label == "Đạt 2 phiên gần nhất"

    from source.Control.competency_profile_controller import CompetencyProfileController
    from source.Model.identity import hash_owner_token

    token = "raw-token-for-controller-check"
    token_hash = hash_owner_token(token)
    s3 = interview_service.open_session(owner_token_hash=token_hash, level="intern").session
    ans3 = interview_service.submit_answer(
        session_id=s3.id,
        owner_token_hash=token_hash,
        question_ref=s3.question_refs[0],
        text="Bài trả lời kiểm thử controller.",
        client_submission_id="s3-a0",
    ).answer
    interview_service.end_session(session_id=s3.id, owner_token_hash=token_hash)
    rubric3 = store.get_rubric(ans3.rubric_ref)
    max_r3 = sum(c.max_score for c in rubric3.criteria)
    store.save_evaluation(
        EvaluationResult(
            id=EvaluationId("eval.s3.0"),
            version=1,
            status=EvaluationStatus.COMPLETED,
            answer_ref=ans3.ref,
            question_ref=ans3.question_ref,
            rubric_ref=ans3.rubric_ref,
            criterion_checks=tuple(
                CriterionCheck(
                    criterion_id=c.id,
                    status=CriterionStatus.MET,
                    score=c.max_score,
                    evidence=(Evidence(answer_ref=ans3.ref, observation="Đạt."),),
                    explanation="Đạt.",
                )
                for c in rubric3.criteria
            ),
            total_score=max_r3,
            maximum_score=max_r3,
            evaluated_at=t0 + timedelta(days=2),
        )
    )
    profile_ctrl = CompetencyProfileController(profile_service, content_repo=store)
    dto = profile_ctrl.read(token)
    dumped = dto.model_dump(mode="json")
    assert "overall_score" not in dumped
    assert dumped["progression"] is not None
    assert dumped["progression"]["sample_session_count"] == 1
    assert "overall_score" not in dumped["progression"]
