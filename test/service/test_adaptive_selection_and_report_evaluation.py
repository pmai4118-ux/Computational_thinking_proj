"""Topic 6 Functional Evaluation Suite: Adaptive Question Selection (Strengths/Weaknesses) & Session Report Correctness."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app
from source.Model.competency_profile import CompetencyState, CompetencyTrend
from source.Model.evaluation import (
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
    Evidence,
)
from source.Model.ids import EvaluationId, QuestionId, SkillId
from source.Model.interview import EvaluationTiming, SessionKind, SessionState
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.service.competency_profile_service import CompetencyProfileService
from source.service.content_localization_service import VI_TEXT
from source.service.diagnostic_selection_service import (
    SKILL_ALGORITHMS,
    SKILL_CODE_REVIEW,
    SKILL_DATA_CONSISTENCY,
    SKILL_PROGRAMMING,
    is_java_transferable_question,
)
from source.service.interview_service import InterviewService
from source.service.providers.fixture_provider import FixtureProvider
from source.service.providers.interfaces import ProviderErrorKind, ProviderFailureError
from source.service.recommendation_service import RecommendationService
from source.service.seed_loader import load_seed_catalog_into_repository
from source.service.session_report_service import SessionReportService
from test.fixtures.session_flow import (
    complete_session,
    ensure_authenticated_client,
    wait_for_evaluation_queue,
)


def _init_services(tmp_path: Path, name: str):
    store = SQLiteRepositoryStore(tmp_path / name)
    load_seed_catalog_into_repository(store)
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
        job_repo=store,
        profile_service=profile_service,
    )
    rec_service = RecommendationService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        interview_service=interview_service,
    )
    report_service = SessionReportService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        interview_service=interview_service,
        recommendation_service=rec_service,
    )
    return store, profile_service, interview_service, rec_service, report_service


def _complete_session_with_skill_outcomes(
    store: SQLiteRepositoryStore,
    interview_service: InterviewService,
    *,
    owner: str,
    skill_outcomes: dict[SkillId, tuple[CriterionStatus, int | None]],
    evaluated_at: datetime,
    target_question_count: int = 6,
    track: str = "python_backend",
    language: str = "vi",
):
    """Run a full interview session and persist controlled rubric scores per skill."""
    snap = interview_service.open_session(
        owner_token_hash=owner,
        evaluation_timing=EvaluationTiming.AFTER_SESSION,
        target_question_count=target_question_count,
        track=track,
        language=language,
    )
    session = snap.session
    answers = []
    for idx, q_ref in enumerate(session.question_refs):
        question = store.get_question(q_ref)
        assert question is not None
        answer_text = f"Synthetic evaluated answer for {question.id} slot {idx}."
        ans = interview_service.submit_answer(
            session_id=session.id,
            owner_token_hash=owner,
            question_ref=q_ref,
            text=answer_text,
            client_submission_id=f"{session.id}-slot-{idx}",
        ).answer
        answers.append((ans, question))
        interview_service.advance_question(
            session_id=session.id,
            owner_token_hash=owner,
            from_question_index=idx,
        )

    for idx, (ans, question) in enumerate(answers):
        rubric = store.get_rubric(question.rubric_ref)
        assert rubric is not None
        primary_skill = question.skill_ids[0]
        status, fixed_score = skill_outcomes[primary_skill]
        checks = []
        for c in rubric.criteria:
            if status is CriterionStatus.INSUFFICIENT_EVIDENCE:
                checks.append(
                    CriterionCheck(
                        criterion_id=c.id,
                        status=CriterionStatus.INSUFFICIENT_EVIDENCE,
                        score=None,
                        evidence=(Evidence(answer_ref=ans.ref, observation="Missing external file."),),
                        explanation="Chưa đủ căn cứ để đánh giá.",
                        unresolved_reason="Viện dẫn tài liệu ngoài chưa đính kèm.",
                    )
                )
            else:
                score = c.max_score if status is CriterionStatus.MET else (fixed_score or 0)
                checks.append(
                    CriterionCheck(
                        criterion_id=c.id,
                        status=status,
                        score=score,
                        evidence=(
                            Evidence(
                                answer_ref=ans.ref,
                                quote=ans.text[:25],
                                start_offset=0,
                                end_offset=25,
                            ),
                        ),
                        explanation="Đạt tiêu chí." if status is CriterionStatus.MET else "Thiếu bằng chứng kỹ thuật.",
                    )
                )
        total = (
            None
            if any(chk.score is None for chk in checks)
            else sum(chk.score for chk in checks if chk.score is not None)
        )
        store.save_evaluation(
            EvaluationResult(
                id=EvaluationId(f"eval.t6.{session.id}.{idx}"),
                version=1,
                status=EvaluationStatus.COMPLETED,
                answer_ref=ans.ref,
                question_ref=question.ref,
                rubric_ref=question.rubric_ref,
                criterion_checks=tuple(checks),
                total_score=total,
                maximum_score=rubric.maximum_score,
                evaluated_at=evaluated_at + timedelta(seconds=idx),
            )
        )
    return session


def _skill_distribution(store: SQLiteRepositoryStore, question_refs) -> Counter[SkillId]:
    counts: Counter[SkillId] = Counter()
    for q_ref in question_refs:
        q = store.get_question(q_ref)
        assert q is not None
        counts[q.skill_ids[0]] += 1
    return counts


def test_p1_p2_adaptive_question_selection_targets_confirmed_weaknesses_over_strengths(
    tmp_path: Path,
) -> None:
    """P1 & P2: After Session 1 builds strengths/weaknesses, Session 2 allocates extra slots strictly to weak skills with 0 repeats."""
    store, profile_service, interview_service, _, _ = _init_services(tmp_path, "p1-p2.sqlite3")
    now = datetime.now(UTC)

    # Learner A (P1): Strong in Programming & Data Consistency, Weak in Algorithms & Code Review
    s1_a = _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="learner-p1",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.MET, 2),
            SKILL_DATA_CONSISTENCY: (CriterionStatus.MET, 2),
            SKILL_ALGORITHMS: (CriterionStatus.UNMET, 0),
            SKILL_CODE_REVIEW: (CriterionStatus.UNMET, 0),
        },
        evaluated_at=now,
    )
    entries_a = profile_service.refresh("learner-p1")
    weak_skills_a = {e.skill_id for e in entries_a if e.state is CompetencyState.NEEDS_PRACTICE}
    strong_skills_a = {e.skill_id for e in entries_a if e.state is CompetencyState.OBSERVED_STRENGTH}
    assert weak_skills_a == {SKILL_ALGORITHMS, SKILL_CODE_REVIEW}
    assert strong_skills_a == {SKILL_PROGRAMMING, SKILL_DATA_CONSISTENCY}

    s2_a = interview_service.open_session(owner_token_hash="learner-p1", target_question_count=6).session
    assert s2_a.session_kind is SessionKind.STANDARD
    dist_a = _skill_distribution(store, s2_a.question_refs)
    assert dist_a[SKILL_ALGORITHMS] == 2
    assert dist_a[SKILL_CODE_REVIEW] == 2
    assert dist_a[SKILL_PROGRAMMING] == 1
    assert dist_a[SKILL_DATA_CONSISTENCY] == 1
    assert {r.id for r in s1_a.question_refs}.isdisjoint({r.id for r in s2_a.question_refs})

    # Learner B (P2 — exact mirror): Strong in Algorithms & Code Review, Weak in Programming & Data Consistency
    s1_b = _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="learner-p2",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.UNMET, 0),
            SKILL_DATA_CONSISTENCY: (CriterionStatus.UNMET, 0),
            SKILL_ALGORITHMS: (CriterionStatus.MET, 2),
            SKILL_CODE_REVIEW: (CriterionStatus.MET, 2),
        },
        evaluated_at=now,
    )
    profile_service.refresh("learner-p2")
    s2_b = interview_service.open_session(owner_token_hash="learner-p2", target_question_count=6).session
    dist_b = _skill_distribution(store, s2_b.question_refs)
    assert dist_b[SKILL_PROGRAMMING] == 2
    assert dist_b[SKILL_DATA_CONSISTENCY] == 2
    assert dist_b[SKILL_ALGORITHMS] == 1
    assert dist_b[SKILL_CODE_REVIEW] == 1
    assert {r.id for r in s1_b.question_refs}.isdisjoint({r.id for r in s2_b.question_refs})


def test_p3_p4_p5_p6_severity_ranking_recovery_unresolved_safety_and_java_track(
    tmp_path: Path,
) -> None:
    """P3: 0/2 gaps beat 1/2 gaps; P4: recovery shifts next session; P5: insufficient_evidence != weakness; P6: Java track."""
    store, profile_service, interview_service, _, _ = _init_services(tmp_path, "p3-p6.sqlite3")
    now = datetime.now(UTC)

    # P3: Severe 0/2 gaps in Algorithms & Code Review vs mild 1/2 gap in Programming vs strength in Data Consistency
    _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="learner-p3",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.UNMET, 1),       # mild partial gap (priority 0.5/criterion)
            SKILL_DATA_CONSISTENCY: (CriterionStatus.MET, 2),    # strength (priority 0.0)
            SKILL_ALGORITHMS: (CriterionStatus.UNMET, 0),        # severe gap (priority 1.0/criterion)
            SKILL_CODE_REVIEW: (CriterionStatus.UNMET, 0),       # severe gap (priority 1.0/criterion)
        },
        evaluated_at=now,
    )
    profile_service.refresh("learner-p3")
    s2_p3 = interview_service.open_session(owner_token_hash="learner-p3", target_question_count=6).session
    dist_p3 = _skill_distribution(store, s2_p3.question_refs)
    assert dist_p3[SKILL_ALGORITHMS] == 2
    assert dist_p3[SKILL_CODE_REVIEW] == 2
    assert dist_p3[SKILL_PROGRAMMING] == 1
    assert dist_p3[SKILL_DATA_CONSISTENCY] == 1

    # P4: Multi-session recovery — weak in Algorithms in S1 -> masters Algorithms & fails Programming in S2 -> S3 shifts to Programming!
    s1_p4 = _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="learner-p4",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.MET, 2),
            SKILL_DATA_CONSISTENCY: (CriterionStatus.MET, 2),
            SKILL_ALGORITHMS: (CriterionStatus.UNMET, 0),
            SKILL_CODE_REVIEW: (CriterionStatus.UNMET, 0),
        },
        evaluated_at=now,
    )
    s2_p4 = _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="learner-p4",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.UNMET, 0),       # newly weak
            SKILL_DATA_CONSISTENCY: (CriterionStatus.UNMET, 0),  # newly weak
            SKILL_ALGORITHMS: (CriterionStatus.MET, 2),          # recovered!
            SKILL_CODE_REVIEW: (CriterionStatus.MET, 2),         # recovered!
        },
        evaluated_at=now + timedelta(hours=1),
    )
    entries_p4 = profile_service.refresh("learner-p4")
    algo_entries = [e for e in entries_p4 if e.skill_id == SKILL_ALGORITHMS]
    assert algo_entries and all(e.state is CompetencyState.OBSERVED_STRENGTH for e in algo_entries)
    assert any(
        len(e.recent_scored) >= 2 and e.recent_scored[0].ratio == 0.0 and e.recent_scored[-1].ratio == 1.0
        for e in algo_entries
    )
    progression_p4 = profile_service.build_progression("learner-p4")
    algo_prog = next(s for s in progression_p4.skills if s.skill_id == SKILL_ALGORITHMS)
    assert [obs.display_status for obs in algo_prog.session_history] == ["unmet", "met"]

    s3_p4 = interview_service.open_session(owner_token_hash="learner-p4", target_question_count=6).session
    dist_p4 = _skill_distribution(store, s3_p4.question_refs)
    assert dist_p4[SKILL_PROGRAMMING] == 2
    assert dist_p4[SKILL_DATA_CONSISTENCY] == 2
    assert dist_p4[SKILL_ALGORITHMS] == 1
    assert dist_p4[SKILL_CODE_REVIEW] == 1
    seen_ids = {r.id for r in s1_p4.question_refs} | {r.id for r in s2_p4.question_refs}
    assert seen_ids.isdisjoint({r.id for r in s3_p4.question_refs})

    # P5: insufficient_evidence (null) MUST NOT be treated as a confirmed weakness
    _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="learner-p5",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.MET, 2),
            SKILL_DATA_CONSISTENCY: (CriterionStatus.UNMET, 0),
            SKILL_ALGORITHMS: (CriterionStatus.INSUFFICIENT_EVIDENCE, None),
            SKILL_CODE_REVIEW: (CriterionStatus.UNMET, 0),
        },
        evaluated_at=now,
    )
    entries_p5 = profile_service.refresh("learner-p5")
    algo_p5 = [e for e in entries_p5 if e.skill_id == SKILL_ALGORITHMS]
    assert algo_p5 and all(e.state is CompetencyState.INSUFFICIENT_EVIDENCE and e.selection_priority == 0.0 for e in algo_p5)
    s2_p5 = interview_service.open_session(owner_token_hash="learner-p5", target_question_count=6).session
    dist_p5 = _skill_distribution(store, s2_p5.question_refs)
    assert dist_p5[SKILL_DATA_CONSISTENCY] == 2
    assert dist_p5[SKILL_CODE_REVIEW] == 2
    assert dist_p5[SKILL_ALGORITHMS] == 1  # NOT penalized as weakness!

    # P6: Java Backend track respects confirmed weaknesses AND avoids Python-runtime-only questions
    s2_java = interview_service.open_session(
        owner_token_hash="learner-p5",
        target_question_count=6,
        track="java_backend",
    ).session
    dist_java = _skill_distribution(store, s2_java.question_refs)
    assert dist_java[SKILL_DATA_CONSISTENCY] == 2
    assert dist_java[SKILL_CODE_REVIEW] == 2
    java_qs = [store.get_question(r) for r in s2_java.question_refs]
    assert all(q is not None and is_java_transferable_question(q) for q in java_qs)
    assert s2_java.selection_notice is not None

    # P7: Combined JD + Competency Profile (7-question JD-focused session still keeps 4 core pillars + 0 repeats)
    from source.service.diagnostic_selection_service import JDSessionSeed

    jd_seed = JDSessionSeed(
        analysis_id="jd.eval.p7",
        recommended_track="python_backend",
        skill_weights={SKILL_DATA_CONSISTENCY: 4.0, SKILL_ALGORITHMS: 2.0},
        must_have_skills=(SKILL_DATA_CONSISTENCY, SKILL_ALGORITHMS),
        topic_keywords=frozenset({"postgres", "transaction", "lock", "deadlock", "sql"}),
    )
    s2_jd = interview_service.open_session(
        owner_token_hash="learner-p5",
        jd_analysis_id="jd.eval.p7",
        jd_seed=jd_seed,
    ).session
    assert len(s2_jd.question_refs) == 7
    dist_jd = _skill_distribution(store, s2_jd.question_refs)
    assert all(dist_jd[s] >= 1 for s in (SKILL_PROGRAMMING, SKILL_DATA_CONSISTENCY, SKILL_ALGORITHMS, SKILL_CODE_REVIEW))
    assert dist_jd[SKILL_DATA_CONSISTENCY] >= 2


def test_r1_to_r6_session_report_correctness_and_edge_cases(tmp_path: Path) -> None:
    """R1-R6: Exact sums, null!=0 preservation, S6 early end, proposal dedup, timeout retry, and EN localization."""
    store, _, interview_service, rec_service, report_service = _init_services(tmp_path, "reports.sqlite3")
    now = datetime.now(UTC)

    # R1: All decidable session -> exact total, 4 axes, verbatim quote offsets, zero duplicate proposal exercise sets
    s_r1 = _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="rep-r1",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.MET, 2),       # 6/6
            SKILL_DATA_CONSISTENCY: (CriterionStatus.UNMET, 0),# 0/6
            SKILL_ALGORITHMS: (CriterionStatus.UNMET, 1),      # 3/6
            SKILL_CODE_REVIEW: (CriterionStatus.UNMET, 0),     # 0/6
        },
        evaluated_at=now,
    )
    summary_r1 = rec_service.summarize_session(session_id=s_r1.id, owner_token_hash="rep-r1")
    report_r1 = report_service.build(session_id=s_r1.id, owner_token_hash="rep-r1")
    expected_total = sum(o.total_score for o in summary_r1.outcomes if o.total_score is not None)
    expected_max = sum(o.maximum_score for o in summary_r1.outcomes if o.maximum_score is not None)
    assert summary_r1.scored_points_total == expected_total
    assert summary_r1.scored_points_maximum == expected_max == 36
    assert report_r1.status == "complete"
    assert len(report_r1.axes) == 4
    assert sum(a.observed_count for a in report_r1.axes) == sum(len(d.findings) for d in report_r1.details)
    # Every quote in details matches exact substring in answer_text
    for detail in report_r1.details:
        assert detail.answer_text is not None
        for finding in detail.findings:
            for ev in finding.evidence:
                if ev.quote is not None:
                    assert detail.answer_text[ev.start_offset : ev.end_offset] == ev.quote
    # Top-3 proposals rank 0/2 gaps before 1/2 gaps and avoid duplicate exercise tuples
    assert 1 <= len(report_r1.proposals) <= 3
    assert all(p.finding.score == 0 for p in report_r1.proposals[:2])
    non_empty_ex = [p.exercise_ids for p in report_r1.proposals if p.exercise_ids]
    assert len(non_empty_ex) == len(set(non_empty_ex))

    # R2: Session with 1 insufficient_evidence question -> scored_points_total MUST stay None (never 0!)
    s_r2 = _complete_session_with_skill_outcomes(
        store,
        interview_service,
        owner="rep-r2",
        skill_outcomes={
            SKILL_PROGRAMMING: (CriterionStatus.MET, 2),
            SKILL_DATA_CONSISTENCY: (CriterionStatus.MET, 2),
            SKILL_ALGORITHMS: (CriterionStatus.INSUFFICIENT_EVIDENCE, None),
            SKILL_CODE_REVIEW: (CriterionStatus.MET, 2),
        },
        evaluated_at=now,
    )
    summary_r2 = rec_service.summarize_session(session_id=s_r2.id, owner_token_hash="rep-r2")
    report_r2 = report_service.build(session_id=s_r2.id, owner_token_hash="rep-r2")
    assert summary_r2.scored_points_total is None
    assert summary_r2.scored_points_maximum is None
    assert "algorithm_explanation" in summary_r2.unresolved_categories
    assert summary_r2.observed_gaps == ()
    assert report_r2.proposals == ()

    # R3-R6 via live HTTP TestClient (S6 early end, timeout preservation/retry, EN feedback localization)
    delegate = FixtureProvider()
    fail_once = {"flag": True}

    def flaky_interpret(**kwargs):
        if fail_once["flag"]:
            fail_once["flag"] = False
            raise ProviderFailureError(ProviderErrorKind.TIMEOUT, "Synthetic timeout", retryable=True)
        return delegate.interpret(**kwargs)

    provider = Mock()
    provider.interpret.side_effect = flaky_interpret
    app = create_app(
        settings=load_settings({
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "reports-http.sqlite3"),
        }),
        interpreter=provider,
    )
    with TestClient(app) as client:
        orig_text = "Nguyên văn bài trả lời của thí sinh phải giữ nguyên khi timeout xảy ra."
        sid, answers = complete_session(client, first_answer_text=orig_text, submission_prefix="r5-retry")
        wait_for_evaluation_queue(app)

        partial = client.get(f"/api/sessions/{sid}/summary").json()
        assert partial["report"]["status"] == "partial_failure"
        assert partial["scored_points_total"] is None
        assert partial["report"]["details"][0]["answer_text"] == orig_text
        assert partial["report"]["details"][0]["retryable"] is True

        # Retry recovers cleanly to version 2 and keeps original text
        retry = client.post(
            f"/api/sessions/{sid}/answers/{answers[0]['answer_id']}/evaluate",
            json={"answer_revision": 1},
        )
        assert retry.status_code == 200
        wait_for_evaluation_queue(app)
        recovered = client.get(f"/api/sessions/{sid}/summary").json()
        assert recovered["report"]["status"] == "complete"
        assert recovered["report"]["details"][0]["answer_text"] == orig_text

        # R6: EN presentation of evaluation feedback has 0 untranslated Vietnamese diacritics or placeholders
        en_eval = client.get(
            f"/api/sessions/{sid}/answers/{answers[1]['answer_id']}/evaluations/1",
            headers={"X-Display-Locale": "en"},
        ).json()
        for item in en_eval["feedback_items"]:
            assert not VI_TEXT.search(item["message"])
            assert "A translation of this feedback is not available yet" not in item["message"]
