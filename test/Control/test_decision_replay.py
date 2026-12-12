"""Tests for Decision Replay v2: EvaluationQueue sync, S6 unlock, multi-depth anchoring, 22 cases, and blind spots."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app
from source.Model.decision_replay import (
    BlindSpotKind,
    ReplayInvariantCheck,
    ReplayOptionBranch,
    ReplayRun,
    ReplayTraceStep,
    ReplayTreeNode,
)
from source.Model.evaluation import (
    AnswerRevisionRef,
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
)
from source.Model.ids import AnswerId, CriterionId, EvaluationId, QuestionId, RubricId, SessionId, VersionedRef
from source.Model.interview import SessionState
from source.service.decision_replay_service import derive_replay_blind_spots
from source.service.providers.fixture_provider import FixtureProvider
from source.service.providers.replay_provider import (
    FixtureReplaySimulator,
    GeneratedInvariantDTO,
    GeneratedNodeDTO,
    GeneratedOptionDTO,
    GeneratedTraceStepDTO,
    GeneratedTreeResponseDTO,
    validate_and_anchor_tree,
)
from test.fixtures.session_flow import ensure_authenticated_client, wait_for_evaluation_queue


def _app(tmp_path: Path, name: str):
    return create_app(
        settings=load_settings({
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / name),
        }),
        interpreter=FixtureProvider(),
    )


def _submit_case_text(
    client: TestClient,
    case_text: str,
    prefix: str,
    *,
    stop_after: int | None = None,
    stop_after_first_case: bool = False,
) -> tuple[str, list[dict]]:
    ensure_authenticated_client(client)
    created = client.post("/api/sessions", json={})
    assert created.status_code == 201
    session = created.json()
    session_id = session["session_id"]
    answers: list[dict] = []
    total = session["progress"]["total_questions"]
    limit = stop_after if stop_after is not None else total
    for idx in range(limit):
        q = session["current_question"]
        is_case = q["category"] == "technical_case"
        text = case_text if is_case else f"Synthetic answer {idx}."
        saved = client.post(
            f"/api/sessions/{session_id}/answers",
            json={
                "question_id": q["id"],
                "question_version": q["version"],
                "client_submission_id": f"{prefix}-{idx}",
                "text": text,
            },
        )
        assert saved.status_code == 201
        ans_payload = dict(saved.json()["answer"])
        ans_payload["category"] = q["category"]
        ans_payload["question_id"] = q["id"]
        answers.append(ans_payload)
        nxt = client.post(
            f"/api/sessions/{session_id}/next",
            json={"from_question_index": idx},
        )
        assert nxt.status_code == 200
        session = nxt.json()
        if stop_after_first_case and is_case and idx + 1 < total:
            break
    return session_id, answers


def test_branching_replay_hub_non_destructive_rewind_custom_branch_and_score_immutability(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path, "replay-branching.sqlite3")
    with TestClient(app) as client, TestClient(app) as other:
        ensure_authenticated_client(other)
        case_text = "Em dùng khóa cục bộ trong Python rồi trừ tồn kho sau."
        session_id, answers = _submit_case_text(client, case_text, "replay-branch")
        wait_for_evaluation_queue(app)

        non_case_answer = next(a for a in answers if a["category"] != "technical_case")
        case_answers = [a for a in answers if a["category"] == "technical_case"]
        assert len(case_answers) >= 1
        case_answer = case_answers[0]

        # Non-technical_case question cleanly reports unavailable.
        no_replay = client.get(
            f"/api/sessions/{session_id}/answers/{non_case_answer['answer_id']}/replay?revision=1"
        )
        assert no_replay.status_code == 200
        assert no_replay.json()["available"] is False

        # /replays hub surfaces all completed technical_case answers (1 or 2 in 6-7Q sessions)!
        hub = client.get("/api/replays")
        assert hub.status_code == 200
        hub_data = hub.json()
        assert len(hub_data["eligible_answers"]) == len(case_answers)
        assert all(item["eligible"] is True for item in hub_data["eligible_answers"])
        assert all(item["session_id"] == session_id for item in hub_data["eligible_answers"])
        assert len(hub_data["cases"]) == sum(
            1
            for lang in ("vi", "en")
            for q in app.state.container.content_repo.list_approved_questions(
                role="backend_developer", level="intern_fresher", language=lang,
            )
            if q.category == "technical_case"
        )
        assert client.get("/replays").status_code == 200

        # Capture initial published evaluation before starting replay to verify score immutability.
        initial_eval = client.get(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/evaluations/1"
        ).json()["result"]

        # Starting replay returns cached multi-branch tree with exact quote anchor and blind spots.
        started = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert started.status_code == 201, started.text
        run = started.json()
        run_id = run["run_id"]
        assert run["linked_session_id"] == session_id
        assert run["linked_answer_text"] == case_text
        assert run["linked_total_score"] == initial_eval["total_score"]
        assert run["linked_evaluation_id"] == initial_eval["evaluation_id"]
        assert run["linked_evaluation_id"] is not None
        assert len(run["blind_spots"]) >= 1

        # Re-opening reuses cached tree without regenerating.
        reopened = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert reopened.status_code == 201
        assert reopened.json()["run_id"] == run_id

        nodes = {n["id"]: n for n in run["nodes"]}
        root = nodes[run["root_node_id"]]
        assert len(root["options"]) >= 2
        if root["answer_alignment"] in ("matched_from_answer", "partial_from_answer"):
            assert root["answer_quote"] in case_text
            assert (
                case_text[root["answer_quote_start"] : root["answer_quote_end"]]
                == root["answer_quote"]
            )

        # Explore Branch 1 -> Rewind back to root -> Explore Branch 2; Branch 1 MUST remain preserved!
        opt_a = root["options"][0]
        opt_b = root["options"][1]
        after_a = client.post(
            f"/api/replays/runs/{run_id}/choose",
            json={"node_id": root["id"], "option_id": opt_a["option_id"]},
        ).json()
        assert after_a["active_node_id"] == opt_a["target_node_id"]

        rewound = client.post(
            f"/api/replays/runs/{run_id}/rewind",
            json={"node_id": root["id"]},
        ).json()
        assert rewound["active_node_id"] == root["id"]
        assert opt_a["target_node_id"] in rewound["visited_node_ids"]

        after_b = client.post(
            f"/api/replays/runs/{run_id}/choose",
            json={"node_id": root["id"], "option_id": opt_b["option_id"]},
        ).json()
        assert after_b["active_node_id"] == opt_b["target_node_id"]
        assert opt_a["target_node_id"] in after_b["visited_node_ids"]
        assert opt_b["target_node_id"] in after_b["visited_node_ids"]

        jumped = client.post(
            f"/api/replays/runs/{run_id}/select",
            json={"node_id": opt_a["target_node_id"]},
        ).json()
        assert jumped["active_node_id"] == opt_a["target_node_id"]

        # Custom user branch from root works up to limit (2), then rejects 3rd attempt cleanly.
        custom1 = client.post(
            f"/api/replays/runs/{run_id}/custom-branch",
            json={
                "parent_node_id": root["id"],
                "proposal_text": "Dùng cột version (Optimistic Lock) kèm retry và chung 1 transaction.",
            },
        )
        assert custom1.status_code == 200, custom1.text
        c1_data = custom1.json()
        assert c1_data["custom_branches_used"] == 1
        c1_node = {n["id"]: n for n in c1_data["nodes"]}[c1_data["active_node_id"]]
        assert c1_node["origin"] == "custom_user_branch"
        assert c1_node["is_terminal"] is True
        assert len(c1_node["invariants"]) >= 2

        custom2 = client.post(
            f"/api/replays/runs/{run_id}/custom-branch",
            json={
                "parent_node_id": root["id"],
                "proposal_text": "Thử dùng khóa phân tán Redis với TTL 5 giây.",
            },
        )
        assert custom2.status_code == 200
        assert custom2.json()["custom_branches_used"] == 2

        custom3 = client.post(
            f"/api/replays/runs/{run_id}/custom-branch",
            json={"parent_node_id": root["id"], "proposal_text": "Thử phương án thứ 3."},
        )
        assert custom3.status_code == 409

        # Original answer and published evaluation score remain completely untouched!
        orig_eval = client.get(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/evaluations/1"
        ).json()["result"]
        assert orig_eval["answer_text"] == case_text
        assert orig_eval["total_score"] == initial_eval["total_score"]
        assert orig_eval["evaluation_id"] == initial_eval["evaluation_id"]

        # Owner isolation on read, select, rewind, and custom-branch.
        assert other.get(f"/api/replays/runs/{run_id}").status_code == 403
        assert (
            other.post(f"/api/replays/runs/{run_id}/select", json={"node_id": root["id"]}).status_code
            == 403
        )
        assert (
            other.post(f"/api/replays/runs/{run_id}/rewind", json={"node_id": root["id"]}).status_code
            == 403
        )
        assert (
            other.post(
                f"/api/replays/runs/{run_id}/custom-branch",
                json={"parent_node_id": root["id"], "proposal_text": "Khác chủ sở hữu"},
            ).status_code
            == 403
        )


def test_in_progress_blocks_replay_while_s6_ended_early_unlocks_answered_case_and_blocks_unanswered(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path, "replay-s6-unlock.sqlite3")
    with TestClient(app) as client:
        case_text = "Em dùng SELECT ... FOR UPDATE khóa dòng trong cùng một transaction."
        # Answer up through the first technical_case question while keeping session IN_PROGRESS.
        session_id, answers = _submit_case_text(
            client,
            case_text,
            "replay-s6",
            stop_after_first_case=True,
        )
        wait_for_evaluation_queue(app)
        case_answer = next(a for a in answers if a["category"] == "technical_case")

        # 1. While session is still IN_PROGRESS, Replay MUST stay locked (409 on POST) without leaking scores!
        hub_mid = client.get("/api/replays").json()
        assert len(hub_mid["eligible_answers"]) == 1
        assert hub_mid["eligible_answers"][0]["eligible"] is False
        assert hub_mid["eligible_answers"][0]["total_score"] is None
        assert "\u2192" not in (hub_mid["eligible_answers"][0]["lock_reason"] or "")

        avail_mid = client.get(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        ).json()
        assert avail_mid["available"] is True
        assert avail_mid["eligible_now"] is False

        blocked_in_progress = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert blocked_in_progress.status_code == 409

        # 2. Transition session to S6 ENDED_EARLY -> answered technical_case question UNLOCKS!
        ended_resp = client.post(f"/api/sessions/{session_id}/end")
        if ended_resp.status_code not in (200, 201):
            repo = app.state.container.session_repo
            stored = repo.get_session(SessionId(session_id))
            assert stored is not None
            repo.update_session(replace(stored, state=SessionState.ENDED_EARLY))
        wait_for_evaluation_queue(app)

        avail_ended = client.get(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        ).json()
        assert avail_ended["eligible_now"] is True

        unlocked_ended_early = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert unlocked_ended_early.status_code == 201, unlocked_ended_early.text
        assert unlocked_ended_early.json()["linked_answer_text"] == case_text

        # 3. Unanswered question in the ENDED_EARLY session MUST still block with 409!
        blocked_unanswered = client.post(
            f"/api/sessions/{session_id}/answers/answer.unanswered_case/replay?revision=1"
        )
        assert blocked_unanswered.status_code == 409


def test_evaluation_queue_sync_blocks_409_when_processing_allows_unscored_sandbox_and_refreshes_on_completion(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path, "replay-eval-sync.sqlite3")
    with TestClient(app) as client:
        case_text = "Em dùng UPDATE inventory SET stock = stock - 1 WHERE stock >= 1 nhưng tách 2 transaction riêng."
        session_id, answers = _submit_case_text(client, case_text, "eval-sync")
        wait_for_evaluation_queue(app)
        case_answer = next(a for a in answers if a["category"] == "technical_case")
        ans_ref = AnswerRevisionRef(AnswerId(case_answer["answer_id"]), 1)
        eval_repo = app.state.container.evaluation_repo
        content_repo = app.state.container.content_repo
        q = content_repo.get_question(VersionedRef(QuestionId(case_answer["question_id"]), 1))
        assert q is not None

        # 1. Simulate PROCESSING evaluation -> inspect reports eligible_now=False, start returns 409 EVALUATION_IN_PROGRESS.
        processing_eval = EvaluationResult(
            id=EvaluationId("eval.processing.sync"),
            version=2,
            status=EvaluationStatus.PROCESSING,
            answer_ref=ans_ref,
            question_ref=VersionedRef(q.id, q.version),
            rubric_ref=q.rubric_ref,
            criterion_checks=(),
            total_score=None,
            maximum_score=6,
            evaluated_at=datetime.now(UTC),
        )
        eval_repo.save_evaluation(processing_eval)

        avail_proc = client.get(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        ).json()
        assert avail_proc["available"] is True
        assert avail_proc["eligible_now"] is False

        blocked_proc = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert blocked_proc.status_code == 409
        assert blocked_proc.json()["error_code"] == "EVALUATION_IN_PROGRESS"

        # 2. Simulate FAILED evaluation -> allows Unscored Grounded Sandbox preserving original Answer!
        failed_eval = replace(
            processing_eval,
            id=EvaluationId("eval.failed.sync"),
            version=3,
            status=EvaluationStatus.FAILED,
            failure_code="PROVIDER_TIMEOUT",
            failure_message="Timed out",
        )
        eval_repo.save_evaluation(failed_eval)

        sandbox_Resp = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert sandbox_Resp.status_code == 201, sandbox_Resp.text
        sandbox_run = sandbox_Resp.json()
        assert sandbox_run["linked_evaluation_id"] is None
        assert sandbox_run["linked_answer_text"] == case_text

        # 3. Evaluation later completes -> start_run_for_answer refreshes the SAME cached ReplayRun with full CriterionCheck notes!
        rubric = content_repo.get_rubric(q.rubric_ref)
        crit_ids = (
            [c.id for c in rubric.criteria]
            if rubric is not None
            else [CriterionId("c1"), CriterionId("c2"), CriterionId("c3")]
        )
        completed_eval = EvaluationResult(
            id=EvaluationId("eval.completed.sync"),
            version=4,
            status=EvaluationStatus.COMPLETED,
            answer_ref=ans_ref,
            question_ref=VersionedRef(q.id, q.version),
            rubric_ref=q.rubric_ref,
            criterion_checks=(
                CriterionCheck(
                    criterion_id=crit_ids[0],
                    status=CriterionStatus.MET,
                    score=2,
                    evidence=(),
                    explanation="Đã nhận diện tranh chấp.",
                ),
                CriterionCheck(
                    criterion_id=crit_ids[1],
                    status=CriterionStatus.UNMET,
                    score=1,
                    evidence=(),
                    explanation="Tách 2 transaction làm mất rollback khi lỗi.",
                ),
                CriterionCheck(
                    criterion_id=crit_ids[2],
                    status=CriterionStatus.INSUFFICIENT_EVIDENCE,
                    score=None,
                    evidence=(),
                    explanation="Chưa trình bày phần kiểm thử.",
                    unresolved_reason="Thiếu mô tả kịch bản kiểm thử.",
                ),
            ),
            total_score=None,
            maximum_score=6,
            evaluated_at=datetime.now(UTC),
        )
        eval_repo.save_evaluation(completed_eval)

        refreshed = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert refreshed.status_code == 201
        refreshed_data = refreshed.json()
        assert refreshed_data["run_id"] == sandbox_run["run_id"]
        assert refreshed_data["linked_evaluation_id"] == "eval.completed.sync"
        assert refreshed_data["linked_total_score"] is None  # Unresolved criterion != 0 score!
        codes = {b["code"] for b in refreshed_data["blind_spots"]}
        assert "INSUFFICIENT_DECISION_EVIDENCE" in codes
        assert "SPLIT_TRANSACTION_BOUNDARY" in codes


def test_anti_guessing_validator_anchors_multi_depth_quotes_and_downgrades_fabricated_quotes() -> None:
    answer_text = (
        "Bước 1: Em nhận diện hai instance cùng đọc stock = 1.\n"
        "Bước 2: Em dùng UPDATE inventory SET stock = stock - 1 WHERE stock >= 1.\n"
        "Bước 3: Em kiểm thử tuần tự đơn giản."
    )
    raw = GeneratedTreeResponseDTO(
        title="Test multi-depth tree",
        summary="Test summary",
        root_node_id="root",
        nodes=[
            GeneratedNodeDTO(
                id="root",
                parent_id=None,
                branch_label="Xuất phát",
                depth=0,
                origin="answer_start",
                answer_alignment="matched_from_answer",
                answer_quote="hai instance cùng đọc stock = 1",
                decision_stage="diagnosis",
                criterion_id="c03.race",
                title="Root",
                situation="Tình huống gốc.",
                consequence_summary="Tóm tắt.",
                system_impact="Tác động.",
                tradeoff_note="Đánh đổi.",
                trace_steps=[GeneratedTraceStepDTO(actor="Req 1", event="Đọc stock")],
                is_terminal=False,
                options=[
                    GeneratedOptionDTO(
                        option_id="o1",
                        label="Thử hướng 1",
                        action_summary="Mô tả",
                        target_node_id="mid1",
                    )
                ],
            ),
            GeneratedNodeDTO(
                id="mid1",
                parent_id="root",
                branch_label="Hướng 1",
                depth=1,
                origin="prebuilt_branch",
                answer_alignment="partial_from_answer",
                answer_quote="UPDATE inventory SET stock = stock - 1 WHERE stock >= 1",
                decision_stage="mechanism",
                criterion_id="c03.atomicity",
                title="Mid 1",
                situation="Tình huống 1.",
                consequence_summary="Hệ quả 1.",
                system_impact="Tác động 1.",
                tradeoff_note="Đánh đổi 1.",
                trace_steps=[GeneratedTraceStepDTO(actor="DB", event="Update")],
                is_terminal=False,
                options=[
                    GeneratedOptionDTO(
                        option_id="o2",
                        label="Kiểm chứng",
                        action_summary="Mô tả 2",
                        target_node_id="leaf2",
                    )
                ],
            ),
            GeneratedNodeDTO(
                id="leaf2",
                parent_id="mid1",
                branch_label="Hướng 2",
                depth=2,
                origin="prebuilt_branch",
                answer_alignment="matched_from_answer",
                answer_quote="Đoạn trích bịa đặt không tồn tại trong bài làm",
                decision_stage="verification",
                criterion_id="c03.concurrent_tests",
                title="Kết cục 2",
                situation="Tình huống 2.",
                consequence_summary="Hệ quả 2.",
                system_impact="Tác động 2.",
                tradeoff_note="Đánh đổi 2.",
                trace_steps=[GeneratedTraceStepDTO(actor="DB", event="Commit")],
                is_terminal=True,
                invariants=[
                    GeneratedInvariantDTO(name="stock >= 0", status="preserved", detail="Giữ nguyên.")
                ],
                comparison_note="So sánh.",
            ),
        ],
    )
    root_id, nodes = validate_and_anchor_tree(raw, answer_text=answer_text)
    assert root_id == "root"
    by_id = {n.id: n for n in nodes}

    assert by_id["root"].answer_alignment == "matched_from_answer"
    assert by_id["root"].decision_stage == "diagnosis"
    assert by_id["root"].criterion_id == "c03.race"
    assert (
        answer_text[by_id["root"].answer_quote_start : by_id["root"].answer_quote_end]
        == "hai instance cùng đọc stock = 1"
    )

    assert by_id["mid1"].answer_alignment == "partial_from_answer"
    assert by_id["mid1"].decision_stage == "mechanism"
    assert (
        answer_text[by_id["mid1"].answer_quote_start : by_id["mid1"].answer_quote_end]
        == "UPDATE inventory SET stock = stock - 1 WHERE stock >= 1"
    )

    # Fabricated quote at depth 2 MUST downgrade to unspecified!
    assert by_id["leaf2"].answer_alignment == "unspecified"
    assert by_id["leaf2"].answer_quote is None
    assert by_id["leaf2"].answer_quote_start is None
    assert "chưa xác định" in by_id["leaf2"].situation.lower()


def test_all_cases_generate_multi_depth_trees_with_safety_and_operational_invariants_and_zero_arrows(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path, "replay-22-cases.sqlite3")
    content_repo = app.state.container.content_repo
    all_questions = (
        *content_repo.list_approved_questions(role="backend_developer", level="intern_fresher", language="vi"),
        *content_repo.list_approved_questions(role="backend_developer", level="intern_fresher", language="en"),
    )
    case_questions = [q for q in all_questions if q.category == "technical_case"]
    # Derived from the reviewed bank, not hard-coded: every case must generate a valid tree.
    assert len(case_questions) >= 24

    sim = FixtureReplaySimulator()
    for q in case_questions:
        res = sim.generate_initial_tree(
            question=q,
            answer_text="We use UNIQUE constraint and ORDER BY wallet_id FOR UPDATE inside the same transaction with Redis DEL and DLQ.",
        )
        assert len(res.nodes) >= 5, f"Expected multi-depth tree for {q.id}"
        assert max(n.depth for n in res.nodes) >= 2, f"Expected depth >= 2 for {q.id}"
        assert "\u2192" not in res.title and "->" not in res.title
        assert "\u2192" not in res.summary and "->" not in res.summary

        terminals = [n for n in res.nodes if n.is_terminal]
        assert len(terminals) >= 3
        for term in terminals:
            categories = {inv.category for inv in term.invariants}
            assert "safety" in categories and "operational" in categories, f"Missing 2-line invariants on {q.id}:{term.id}"
            assert any(inv.name.startswith(("Dữ liệu:", "Data:")) for inv in term.invariants if inv.category == "safety")
            assert any(inv.name.startswith(("Vận hành:", "Operations:")) for inv in term.invariants if inv.category == "operational")
            for text_field in (
                term.title,
                term.situation,
                term.consequence_summary,
                term.system_impact,
                term.tradeoff_note,
                term.state_delta,
                term.comparison_note or "",
            ):
                assert "\u2192" not in text_field and "\u2194" not in text_field


def test_deterministic_blind_spot_extraction_covers_all_canonical_tags(tmp_path: Path) -> None:
    app = _app(tmp_path, "replay-blindspots.sqlite3")
    content_repo = app.state.container.content_repo
    deadlock_q = content_repo.get_question(VersionedRef(QuestionId("case.c03.transfer_deadlock.v1"), 1))
    pool_q = content_repo.get_question(VersionedRef(QuestionId("case.auto.serializable_write_skew_anomaly.vi.v1"), 1))
    assert deadlock_q is not None and pool_q is not None

    sim = FixtureReplaySimulator()
    dl_tree = sim.generate_initial_tree(
        question=deadlock_q,
        answer_text="Em chỉ retry khi deadlock và dùng khóa cục bộ trong Python.",
    )
    dl_eval = EvaluationResult(
        id=EvaluationId("eval.dl"),
        version=1,
        status=EvaluationStatus.COMPLETED,
        answer_ref=AnswerRevisionRef(AnswerId("ans.dl"), 1),
        question_ref=VersionedRef(deadlock_q.id, 1),
        rubric_ref=deadlock_q.rubric_ref,
        criterion_checks=(
            CriterionCheck(CriterionId("c03.q2.deadlock_cycle"), CriterionStatus.UNMET, 0, (), "Thiếu vòng chờ."),
            CriterionCheck(CriterionId("c03.q2.lock_ordering"), CriterionStatus.UNMET, 0, (), "Chưa khóa tăng dần."),
            CriterionCheck(CriterionId("c03.q2.tests"), CriterionStatus.UNMET, 0, (), "Thiếu test song song."),
        ),
        total_score=0,
        maximum_score=6,
        evaluated_at=datetime.now(UTC),
    )
    dl_tags = derive_replay_blind_spots(
        question_id=deadlock_q.id,
        nodes=dl_tree.nodes,
        question=deadlock_q,
        answer_text="Em chỉ retry khi deadlock và dùng khóa cục bộ trong Python.",
        evaluation=dl_eval,
        linked_answer_present=True,
    )
    dl_codes = {t.code for t in dl_tags}
    assert BlindSpotKind.SINGLE_INSTANCE_ASSUMPTION in dl_codes
    assert BlindSpotKind.LOCK_ORDER_INVERSION in dl_codes
    assert BlindSpotKind.SEQUENTIAL_MOCK_TEST_BLINDSPOT in dl_codes

    pool_tree = sim.generate_initial_tree(
        question=pool_q,
        answer_text="Em gọi HTTP trong transaction rồi ghi DB.",
    )
    pool_tags = derive_replay_blind_spots(
        question_id=pool_q.id,
        nodes=pool_tree.nodes,
        question=pool_q,
        answer_text="Em gọi HTTP trong transaction rồi ghi DB.",
        evaluation=None,
        linked_answer_present=True,
    )
    assert BlindSpotKind.LOCK_HELD_ACROSS_SLOW_IO in {t.code for t in pool_tags}


def test_dual_write_phrase_does_not_override_met_transaction_rubric():
    answer_ref = AnswerRevisionRef(AnswerId("ans.transaction"), 1)
    evaluation = EvaluationResult(
        id=EvaluationId("eval.transaction"),
        version=1,
        status=EvaluationStatus.COMPLETED,
        answer_ref=answer_ref,
        question_ref=VersionedRef(QuestionId("case.inventory.transaction"), 1),
        rubric_ref=VersionedRef(RubricId("rubric.transaction"), 1),
        criterion_checks=(
            CriterionCheck(
                CriterionId("c.transaction.invariant"),
                CriterionStatus.MET,
                2,
                (),
                "Business and outbox writes share a transaction.",
            ),
            CriterionCheck(
                CriterionId("c.transaction.tests"),
                CriterionStatus.UNMET,
                1,
                (),
                "Rollback test is missing.",
            ),
        ),
        total_score=3,
        maximum_score=4,
        evaluated_at=datetime.now(UTC),
    )

    tags = derive_replay_blind_spots(
        question_id=QuestionId("case.inventory.transaction"),
        nodes=(),
        answer_text=(
            "Avoid dual-write: insert the business record and outbox entry "
            "in one database transaction."
        ),
        evaluation=evaluation,
        linked_answer_present=True,
    )

    assert BlindSpotKind.SPLIT_TRANSACTION_BOUNDARY not in {tag.code for tag in tags}


def test_standalone_replay_and_html_studio_page_render_cleanly(tmp_path: Path) -> None:
    app = _app(tmp_path, "replay-standalone.sqlite3")
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        hub = client.get("/api/replays").json()
        first_case = hub["cases"][0]

        started = client.post(f"/api/replays/cases/{first_case['question_id']}/runs")
        assert started.status_code == 201
        run = started.json()
        run_id = run["run_id"]
        assert run["blind_spots"] == []

        bad = client.post(
            f"/api/replays/runs/{run_id}/choose",
            json={"node_id": run["root_node_id"], "option_id": "invalid-opt"},
        )
        assert bad.status_code == 409

        page = client.get(f"/replays/runs/{run_id}")
        assert page.status_code == 200
        assert "Không tính vào điểm phỏng vấn" in page.text
        assert "Xem bài trả lời của bạn" not in page.text
        assert f'<code>{run["question_id"]}</code>' not in page.text
        assert 'id="replay-parent-btn"' not in page.text
        assert 'id="replay-terminal-parent-btn"' in page.text
        assert run["question_prompt"]


def test_linked_replay_page_renders_prompt_constraints_and_answer_modal_with_score_and_review_link(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path, "replay-linked-redesign.sqlite3")
    with TestClient(app) as client:
        case_text = "Em khóa theo thứ tự ID.\n\n```sql\nBEGIN;\nCOMMIT;\n```"
        session_id, answers = _submit_case_text(client, case_text, "replay-redesign")
        wait_for_evaluation_queue(app)
        case_answer = next(a for a in answers if a["category"] == "technical_case")

        started = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert started.status_code == 201, started.text
        run = started.json()
        assert run["question_prompt"]
        assert len(run["question_constraints"]) >= 1

        page = client.get(f"/replays/runs/{run['run_id']}")
        assert page.status_code == 200
        assert "Xem bài trả lời của bạn" in page.text
        assert "/replays" in page.text


def test_antigravity_replay_simulator_default_runner_and_structured_retry(
    tmp_path: Path, monkeypatch
) -> None:
    import json
    import subprocess
    from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
    from source.service.question_bank_service import QuestionBankService
    from source.service.providers.antigravity_provider import AntigravityProvider
    from source.service.providers.replay_provider import AntigravityReplaySimulator

    store = SQLiteRepositoryStore(tmp_path / "agy-replay.sqlite3")
    QuestionBankService().import_seed(store)
    case_q = next(
        q
        for q in store.list_approved_questions(
            role="backend_developer", level="intern_fresher", language="vi"
        )
        if q.category == "technical_case"
    )

    assert hasattr(AntigravityProvider, "_bounded_runner")

    valid_tree = {
        "title": "Live Replay Test",
        "summary": "Live summary",
        "root_node_id": "root",
        "nodes": [
            {
                "id": "root",
                "parent_id": None,
                "branch_label": "Xuất phát",
                "depth": 0,
                "origin": "answer_start",
                "answer_alignment": "matched_from_answer",
                "answer_quote": "khóa dòng trong transaction",
                "title": "Root node",
                "situation": "Tình huống gốc",
                "consequence_summary": "Tóm tắt",
                "system_impact": "Tác động",
                "tradeoff_note": "Đánh đổi",
                "assumptions_used": ["PostgreSQL Read Committed"],
                "state_delta": "stock = 1",
                "trace_steps": [
                    {"actor": "Req 1", "event": "Đọc stock = 1", "state_after": "stock = 1"}
                ],
                "is_terminal": False,
                "invariants": [],
                "comparison_note": None,
                "options": [
                    {
                        "option_id": "o1",
                        "label": "Thử UPDATE nguyên tử",
                        "action_summary": "Mô tả",
                        "target_node_id": "leaf1",
                    }
                ],
            },
            {
                "id": "leaf1",
                "parent_id": "root",
                "branch_label": "UPDATE nguyên tử",
                "depth": 1,
                "origin": "prebuilt_branch",
                "answer_alignment": "what_if_branch",
                "answer_quote": None,
                "title": "Kết cục an toàn",
                "situation": "Kết thúc nhánh",
                "consequence_summary": "Giữ bất biến",
                "system_impact": "Không âm kho",
                "tradeoff_note": "Cần kiểm tra rowcount",
                "assumptions_used": ["PostgreSQL Read Committed"],
                "state_delta": "stock từ 1 về 0",
                "trace_steps": [{"actor": "DB", "event": "Commit", "state_after": "stock = 0"}],
                "is_terminal": True,
                "invariants": [{"name": "stock >= 0", "status": "preserved", "detail": "An toàn"}],
                "comparison_note": "Bảo toàn bất biến.",
                "options": [],
            },
        ],
    }

    calls = {"count": 0}

    def fake_bounded_runner(
        self, command, *, input, timeout, cwd, env, creationflags, encoding, **options
    ):
        del self, command, input, timeout, cwd, env, creationflags, encoding, options
        calls["count"] += 1
        if calls["count"] == 1:
            bad = dict(valid_tree, root_node_id="missing_root")
            payload = {"event": "result", "result": {"status": "SUCCESS", "structured_output": bad}}
        else:
            payload = {
                "event": "result",
                "result": {"status": "SUCCESS", "structured_output": valid_tree},
            }
        return subprocess.CompletedProcess(
            ["agy"], 0, json.dumps(payload, ensure_ascii=False) + "\n", ""
        )

    monkeypatch.setattr(AntigravityProvider, "executable_path", lambda self: "C:/fake/agy.exe")
    monkeypatch.setattr(AntigravityProvider, "_bounded_runner", fake_bounded_runner)

    sim = AntigravityReplaySimulator()
    result = sim.generate_initial_tree(
        question=case_q,
        answer_text="Em dùng khóa dòng trong transaction để tránh âm kho.",
    )
    assert calls["count"] == 2
    assert result.root_node_id == "root"
    assert result.nodes[0].answer_alignment == "matched_from_answer"
    assert result.nodes[0].answer_quote == "khóa dòng trong transaction"
    assert result.nodes[0].answer_quote_start == 8


def test_repair_tree_links_heals_missing_parent_ids_on_cached_runs(tmp_path: Path) -> None:
    """Existing runs saved with null child parent_id auto-heal tree edges and rewind paths."""
    from source.Control.interview_controller import hash_owner_token

    app = _app(tmp_path, "heal-replay.sqlite3")
    with TestClient(app) as client:
        owner = ensure_authenticated_client(client)
        owner_hash = hash_owner_token(owner)
        now = datetime.now(UTC)

        broken_run = ReplayRun(
            id="replayrun.brokenlinks",
            question_id=QuestionId("case.c03.inventory_race.v1"),
            question_version=1,
            owner_token_hash=owner_hash,
            root_node_id="node_root",
            active_node_id="node_leaf",
            visited_node_ids=("node_root", "node_leaf"),
            nodes=(
                ReplayTreeNode(
                    id="node_root",
                    parent_id=None,
                    branch_label="Gốc",
                    depth=0,
                    origin="answer_start",
                    answer_alignment="unspecified",
                    title="Root",
                    situation="Start",
                    consequence_summary="Start",
                    system_impact="Start",
                    tradeoff_note="Start",
                    options=(ReplayOptionBranch("o1", "Bước 1", "Desc 1", "node_mid"),),
                ),
                ReplayTreeNode(
                    id="node_mid",
                    parent_id=None,
                    branch_label="Nhánh giữa",
                    depth=0,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Mid",
                    situation="Mid",
                    consequence_summary="Mid",
                    system_impact="Mid",
                    tradeoff_note="Mid",
                    options=(ReplayOptionBranch("o2", "Bước 2", "Desc 2", "node_leaf"),),
                ),
                ReplayTreeNode(
                    id="node_leaf",
                    parent_id=None,
                    branch_label="Kết cục",
                    depth=0,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Leaf",
                    situation="Leaf",
                    consequence_summary="Leaf",
                    system_impact="Leaf",
                    tradeoff_note="Leaf",
                    trace_steps=(ReplayTraceStep("Req 1", "Lock", "held", "t = 0ms"),),
                    is_terminal=True,
                    invariants=(
                        ReplayInvariantCheck("Safety 1", "preserved", "OK", category="safety"),
                        ReplayInvariantCheck(
                            "Operational", "warning", "Wait spike", category="operational"
                        ),
                    ),
                    comparison_note="Compare cleanly.",
                ),
            ),
            created_at=now,
            updated_at=now,
            title="Heal Test",
            summary="Heal Summary",
            linked_session_id=SessionId("session.heal"),
            linked_answer_ref=AnswerRevisionRef(AnswerId("answer.heal"), 1),
        )
        app.state.container.session_repo.save_replay_run(broken_run)
        fetched = client.get("/api/replays/runs/replayrun.brokenlinks")
        assert fetched.status_code == 200
        data = fetched.json()
        assert data["active_path_ids"] == ["node_root", "node_mid", "node_leaf"]
        by_id = {n["id"]: n for n in data["nodes"]}
        assert by_id["node_mid"]["parent_id"] == "node_root"
        assert by_id["node_mid"]["depth"] == 1
        assert by_id["node_leaf"]["parent_id"] == "node_mid"
        assert by_id["node_leaf"]["depth"] == 2
        assert by_id["node_leaf"]["invariants"][1]["category"] == "operational"
        assert by_id["node_leaf"]["trace_steps"][0]["time_label"] == "t = 0ms"

        rewound = client.post(
            "/api/replays/runs/replayrun.brokenlinks/rewind",
            json={"node_id": "node_mid"},
        )
        assert rewound.status_code == 200
        assert rewound.json()["active_node_id"] == "node_mid"


def test_replay_hub_strips_raw_markdown_from_answer_excerpt_while_preserving_original_answer(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path, "replay-markdown-preview.sqlite3")
    with TestClient(app) as client:
        markdown_answer = (
            "### Phân tích nguyên nhân\n"
            "- Dùng **khóa theo thứ tự ID** với `SELECT ... FOR UPDATE`.\n"
            "```sql\nBEGIN;\nSELECT * FROM wallets WHERE id IN (1, 2) ORDER BY id FOR UPDATE;\nCOMMIT;\n```"
        )
        session_id, answers = _submit_case_text(client, markdown_answer, "replay-md")
        wait_for_evaluation_queue(app)
        case_answers = [a for a in answers if a["category"] == "technical_case"]
        case_answer = case_answers[0]

        hub = client.get("/api/replays").json()
        assert len(hub["eligible_answers"]) == len(case_answers)
        excerpt = hub["eligible_answers"][0]["answer_excerpt"]
        assert "###" not in excerpt
        assert "**" not in excerpt
        assert "`" not in excerpt
        assert "Phân tích nguyên nhân" in excerpt
        assert "khóa theo thứ tự ID" in excerpt

        started = client.post(
            f"/api/sessions/{session_id}/answers/{case_answer['answer_id']}/replay?revision=1"
        )
        assert started.status_code == 201
        assert started.json()["linked_answer_text"] == markdown_answer


def test_async_replay_generation_enters_page_immediately_and_supports_retry_after_failure(
    tmp_path: Path,
) -> None:
    import threading
    import time

    gate = threading.Event()
    should_fail = {"flag": True}
    inner = FixtureReplaySimulator()

    class GatedReplaySimulator:
        def generate_initial_tree(self, *, question, answer_text, evaluation_notes=()):
            gate.wait(timeout=5.0)
            if should_fail["flag"]:
                raise RuntimeError("Mô phỏng AI bị gián đoạn tạm thời.")
            return inner.generate_initial_tree(
                question=question,
                answer_text=answer_text,
                evaluation_notes=evaluation_notes,
            )

        def simulate_custom_branch(self, **kwargs):
            return inner.simulate_custom_branch(**kwargs)

    app = create_app(
        settings=load_settings({
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "replay-async.sqlite3"),
        }),
        interpreter=FixtureProvider(),
        replay_simulator=GatedReplaySimulator(),
    )
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        hub = client.get("/api/replays").json()
        qid = hub["cases"][0]["question_id"]

        started = client.post(f"/replays/cases/{qid}/start", follow_redirects=False)
        assert started.status_code == 303
        run_url = started.headers["location"]
        run_id = run_url.rsplit("/", maxsplit=1)[-1]

        page = client.get(run_url)
        assert page.status_code == 200

        state_generating = client.get(f"/api/replays/runs/{run_id}").json()
        assert state_generating["generation_status"] == "generating"
        assert len(state_generating["nodes"]) == 1

        blocked = client.post(
            f"/api/replays/runs/{run_id}/select", json={"node_id": "root"}
        )
        assert blocked.status_code == 409

        gate.set()
        deadline = time.monotonic() + 5.0
        polled = {}
        while time.monotonic() < deadline:
            polled = client.get(f"/api/replays/runs/{run_id}").json()
            if polled["generation_status"] == "failed":
                break
            time.sleep(0.02)
        assert polled["generation_status"] == "failed"
        assert "gián đoạn" in (polled["generation_error"] or "")

        should_fail["flag"] = False
        retried = client.post(f"/api/replays/runs/{run_id}/retry-generation")
        assert retried.status_code == 200
        assert retried.json()["generation_status"] in {"generating", "ready"}

        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            polled = client.get(f"/api/replays/runs/{run_id}").json()
            if polled["generation_status"] == "ready":
                break
            time.sleep(0.02)
        assert polled["generation_status"] == "ready"
        assert len(polled["nodes"]) >= 5


def test_custom_branch_rejects_negated_or_irrelevant_proposals_as_violated_invariants(
    tmp_path: Path,
) -> None:
    app = _app(tmp_path, "replay-negation-guard.sqlite3")
    content_repo = app.state.container.content_repo
    vi_q = content_repo.get_question(VersionedRef(QuestionId("case.c03.inventory_race.v1"), 1))
    en_q = next(
        q
        for q in content_repo.list_approved_questions(
            role="backend_developer", level="intern_fresher", language="en"
        )
        if q.category == "technical_case"
    )
    assert vi_q is not None and en_q is not None

    sim = FixtureReplaySimulator()
    vi_tree = sim.generate_initial_tree(question=vi_q, answer_text="Em trừ kho trực tiếp.")
    vi_root = next(n for n in vi_tree.nodes if n.id == vi_tree.root_node_id)
    negated_vi = sim.simulate_custom_branch(
        question=vi_q,
        parent_node=vi_root,
        path_titles=(vi_root.title,),
        answer_text="Em trừ kho trực tiếp.",
        user_proposal="Em không cần dùng transaction hay khóa dòng mà chỉ trừ biến toàn cục.",
        new_node_id="custom_neg_vi",
        new_option_id="opt_neg_vi",
    )
    assert any(inv.status == "broken" for inv in negated_vi.node.invariants)
    assert all(inv.status != "preserved" for inv in negated_vi.node.invariants)

    negated_vi_unaccented = sim.simulate_custom_branch(
        question=vi_q,
        parent_node=vi_root,
        path_titles=(vi_root.title,),
        answer_text="Em trừ kho trực tiếp.",
        user_proposal="Khong can dung transaction hay khoa dong bo gi ca, cu cho ghi truc tiep.",
        new_node_id="custom_neg_vi_ascii",
        new_option_id="opt_neg_vi_ascii",
    )
    assert any(inv.status == "broken" for inv in negated_vi_unaccented.node.invariants)
    assert all(inv.status != "preserved" for inv in negated_vi_unaccented.node.invariants)

    en_tree = sim.generate_initial_tree(question=en_q, answer_text="Decrement stock in app memory.")
    en_root = next(n for n in en_tree.nodes if n.id == en_tree.root_node_id)
    off_topic_en = sim.simulate_custom_branch(
        question=en_q,
        parent_node=en_root,
        path_titles=(en_root.title,),
        answer_text="Decrement stock in app memory.",
        user_proposal="Where should I order lunch today? Maybe a minimum of two sandwiches.",
        new_node_id="custom_off_en",
        new_option_id="opt_off_en",
    )
    assert all(inv.status != "preserved" for inv in off_topic_en.node.invariants)
    assert any(inv.status == "uncertain" for inv in off_topic_en.node.invariants)
