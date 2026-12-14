"""Multi-branch Decision Replay service with EvaluationQueue sync, S6 unlock, and blind spots."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime
import logging
import re
from threading import Lock
from uuid import uuid4

from source.Model.decision_replay import (
    BlindSpotKind,
    ReplayBlindSpotTag,
    ReplayCaseCatalogItem,
    ReplayRun,
    ReplayTreeNode,
)
from source.Model.evaluation import (
    AnswerRevisionRef,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
)
from source.Model.ids import QuestionId, SessionId, SkillId, VersionedRef
from source.Model.question import Question
from source.Model.repositories.interfaces import (
    ContentRepository,
    DecisionReplayRepository,
    EvaluationRepository,
    SessionRepository,
)
from source.service.interview_service import InterviewService
from source.service.java_track_adapter import adapt_question_for_track
from source.service.prompts.replay_prompt import (
    REPLAY_PROMPT_VERSION,
    UNSCORED_REPLAY_PROMPT_VERSION,
)
from source.service.providers.replay_provider import (
    FixtureReplaySimulator,
    ReplaySimulator,
)

logger = logging.getLogger(__name__)
MAX_CUSTOM_BRANCHES_PER_RUN = 2
MAX_CUSTOM_PROPOSAL_LENGTH = 1000
_FINISHED_SESSION_STATES = frozenset({"completed", "ended_early"})


class DecisionReplayError(ValueError):
    """Base error for Decision Replay workflows."""


class ReplayEvaluationInProgressError(DecisionReplayError):
    """Raised when an answer's rubric evaluation is still PENDING or PROCESSING."""


class ScenarioNotFoundError(DecisionReplayError):
    """Raised when a technical_case question or linked answer is unavailable for Replay."""


class ReplayRunNotFoundError(DecisionReplayError):
    """Raised when a replay run ID does not exist."""


class ReplayRunForbiddenError(DecisionReplayError):
    """Raised when a replay run belongs to another anonymous browser owner."""


class InvalidReplayChoiceError(DecisionReplayError):
    """Raised when a requested node transition, rewind, or custom proposal is invalid."""


@dataclass(frozen=True, slots=True)
class EligibleAnswerReplay:
    """One technical_case answer submitted in an owner's session, shown in /replays hub."""

    session_id: SessionId
    session_state: str
    answered_count: int
    total_questions: int
    session_completed: bool
    eligible: bool
    lock_reason: str | None
    answer_ref: AnswerRevisionRef
    question_id: QuestionId
    question_version: int
    question_title: str
    answer_excerpt: str
    evaluation_status: str
    total_score: int | None
    maximum_score: int | None
    existing_run_id: str | None
    explored_nodes_count: int
    custom_branches_used: int
    submitted_at: datetime


@dataclass(frozen=True, slots=True)
class AnswerReplayAvailability:
    """Describes whether an answer is eligible for Decision Replay and its cached run ID."""

    available: bool
    eligible_now: bool
    question_id: QuestionId | None
    question_title: str | None
    existing_run_id: str | None
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class ReplayRunContext:
    """Full cached Decision Replay tree paired with immutable saved-answer baseline."""

    run: ReplayRun
    question: Question | None = None
    linked_answer_text: str | None = None
    linked_total_score: int | None = None
    linked_maximum_score: int | None = None
    linked_evaluation_status: str | None = None
    active_path_ids: tuple[str, ...] = ()


def _clean_markdown_preview(text: str, *, limit: int = 160) -> str:
    """Strip raw Markdown formatting for human-readable preview snippets without mutating stored answers."""
    cleaned = re.sub(r"```[a-zA-Z0-9_+-]*", " ", text)
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s+", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*[-*+]\s+", "", cleaned)
    cleaned = cleaned.replace("**", "").replace("__", "").replace("~~", "").replace("`", "")
    cleaned = cleaned.replace("\u2192", " sang ").replace("\u2194", " và ")
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > limit:
        return f"{cleaned[: limit - 3].rstrip()}..."
    return cleaned


_CASE_TITLES_VI: dict[str, str] = {
    "case.c03.inventory_race": "Tranh chấp tồn kho khi chỉ còn 1 sản phẩm",
    "case.c03.transfer_deadlock": "Phòng tránh Deadlock khi chuyển ví hai chiều",
    "case.bt.idempotent_payment_webhook": "Xử lý Idempotent cho Webhook thanh toán trùng lặp",
    "case.bt.cache_aside_invalidation": "Redis Cache-Aside, xóa cache và chống Cache Stampede",
    "case.bt.rate_limiter_api_gateway": "Giới hạn tần suất (Rate Limiter) phân tán tại API Gateway",
    "case.bt.url_shortener_collision": "Chống đụng độ mã rút gọn (Short Code Collision)",
    "case.bt.n_plus_one_orm_query": "Tối ưu truy vấn ORM N+1 trên API danh sách phân trang",
    "case.bt.optimistic_vs_pessimistic_lock": "Đặt chỗ ngồi sự kiện: Optimistic vs Pessimistic Lock",
    "case.bt.outbox_pattern_consistency": "Transactional Outbox đồng bộ DB và Message Broker",
    "case.bt.db_connection_pool_exhaustion": "Chống cạn kiệt DB Connection Pool khi gọi API chậm",
    "case.bt.cursor_vs_offset_pagination": "Phân trang Cursor (Keyset) khi dữ liệu chèn đồng thời",
    "case.bt.async_job_queue_retry": "Hàng đợi tác vụ nền, giới hạn Retry và Dead-Letter Queue",
}

_CASE_TITLES_EN: dict[str, str] = {
    "case.c03.inventory_race": "Inventory race condition with 1 item remaining",
    "case.c03.transfer_deadlock": "Preventing deadlocks in two-way wallet transfers",
    "case.bt.idempotent_payment_webhook": "Idempotent handling for duplicate payment webhooks",
    "case.bt.cache_aside_invalidation": "Redis Cache-Aside invalidation and stampede protection",
    "case.bt.rate_limiter_api_gateway": "Distributed API Gateway rate limiting",
    "case.bt.url_shortener_collision": "Preventing short-code collisions in a URL shortener",
    "case.bt.n_plus_one_orm_query": "Eliminating ORM N+1 queries on paginated list APIs",
    "case.bt.optimistic_vs_pessimistic_lock": "Event seat booking: Optimistic vs Pessimistic locking",
    "case.bt.outbox_pattern_consistency": "Transactional Outbox between database and message broker",
    "case.bt.db_connection_pool_exhaustion": "Preventing DB connection pool exhaustion on slow APIs",
    "case.bt.cursor_vs_offset_pagination": "Cursor (keyset) pagination under concurrent inserts",
    "case.bt.async_job_queue_retry": "Background job queues, bounded retries, and Dead-Letter Queue",
}


def _short_question_title(question: Question) -> str:
    qid = str(question.id)
    is_en = question.language == "en"
    title_map = _CASE_TITLES_EN if is_en else _CASE_TITLES_VI
    for prefix, label in title_map.items():
        if qid.startswith(prefix):
            return label
    prompt = " ".join(question.prompt.strip().replace("\u2192", " to " if is_en else " sang ").split())
    prompt = re.sub(r"\bcase\.[a-zA-Z0-9._-]+\b", "", prompt).strip()
    if len(prompt) <= 84:
        return prompt
    cut = prompt[:81]
    if not prompt[81].isspace():
        ws = cut.rfind(" ")
        if ws >= 30:
            cut = cut[:ws]
    return f"{cut.rstrip(' ,;:-')}..."


def _topics_for_case_question(question_id: str) -> tuple[str, ...]:
    qid = question_id.lower()
    if any(k in qid for k in ("cache_aside", "rate_limiter")):
        return ("topic.caching.redis_rate_limiting", "topic.db.transactions_concurrency_locks")
    if any(k in qid for k in ("webhook", "outbox", "async_job_queue")):
        return ("topic.messaging.queues_webhooks_outbox", "topic.db.transactions_concurrency_locks")
    if any(k in qid for k in ("n_plus_one", "pool_exhaustion", "cursor_vs_offset")):
        return ("topic.db.orm_query_perf_pooling", "topic.api.rest_fastapi_pagination")
    return ("topic.db.transactions_concurrency_locks",)


def derive_replay_blind_spots(
    *,
    question_id: QuestionId,
    nodes: tuple[ReplayTreeNode, ...],
    question: Question | None = None,
    rubric: object | None = None,
    answer_text: str | None = None,
    evaluation: EvaluationResult | None = None,
    linked_answer_present: bool = False,
) -> tuple[ReplayBlindSpotTag, ...]:
    """Deterministically extract ReplayBlindSpotTag items in Python from rubric checks + tree."""
    if not linked_answer_present and answer_text is None and evaluation is None:
        return ()

    qid_str = str(question_id)
    base_skills: tuple[SkillId, ...] = (
        question.skill_ids
        if question is not None and question.skill_ids
        else (SkillId("skill.backend.data_consistency"),)
    )
    case_topics = _topics_for_case_question(qid_str)

    # Map rubric criterion_id -> criterion_type and max_score when rubric is available.
    crit_type_by_id: dict[str, str] = {}
    crit_max_by_id: dict[str, int] = {}
    resolved_rubric = rubric or (getattr(question, "rubric", None) if question is not None else None)
    if resolved_rubric is not None:
        for crit in getattr(resolved_rubric, "criteria", ()):
            cid = str(crit.id)
            crit_type_by_id[cid] = str(crit.criterion_type)
            levels = getattr(crit, "levels", ())
            crit_max_by_id[cid] = max((int(lv.score) for lv in levels), default=2)

    tags: list[ReplayBlindSpotTag] = []
    seen_codes: set[BlindSpotKind] = set()

    def _emit(
        code: BlindSpotKind,
        label_vi: str,
        evidence_summary: str,
        *,
        criterion_id: str | None = None,
        skills: tuple[SkillId, ...] | None = None,
        topics: tuple[str, ...] | None = None,
    ) -> None:
        if code in seen_codes:
            return
        seen_codes.add(code)
        tags.append(
            ReplayBlindSpotTag(
                code=code,
                label_vi=label_vi,
                evidence_summary=evidence_summary.replace("\u2192", " sang "),
                question_id=question_id,
                criterion_id=criterion_id,
                target_skill_ids=skills if skills is not None else base_skills,
                suggested_topic_ids=topics if topics is not None else case_topics,
            )
        )

    lower_ans = (answer_text or "").lower()
    matched_nodes = [
        n for n in nodes if n.answer_alignment in ("matched_from_answer", "partial_from_answer")
    ]
    broken_invariants = [
        inv
        for n in matched_nodes
        for inv in n.invariants
        if inv.status in ("broken", "warning")
    ]

    completed_eval = (
        evaluation
        if evaluation is not None and evaluation.status is EvaluationStatus.COMPLETED
        else None
    )

    # If completed evaluation achieved full marks across all criteria with zero broken matched invariants, no blind spots.
    if (
        completed_eval is not None
        and completed_eval.total_score is not None
        and completed_eval.maximum_score is not None
        and completed_eval.total_score >= completed_eval.maximum_score
        and not any(c.status is CriterionStatus.INSUFFICIENT_EVIDENCE for c in completed_eval.criterion_checks)
        and not any(inv.status == "broken" for inv in broken_invariants)
    ):
        return ()

    # 1. INSUFFICIENT_DECISION_EVIDENCE — strictly distinct from wrong/zero-score errors!
    if completed_eval is not None:
        for check in completed_eval.criterion_checks:
            if check.status is CriterionStatus.INSUFFICIENT_EVIDENCE or check.score is None:
                _emit(
                    BlindSpotKind.INSUFFICIENT_DECISION_EVIDENCE,
                    "Chưa đủ bằng chứng tường minh cho quyết định kỹ thuật trong bài làm",
                    (
                        check.unresolved_reason
                        or check.explanation
                        or "Tiêu chí chưa đủ căn cứ trong bài trả lời gốc (không tính là điểm 0)."
                    ),
                    criterion_id=str(check.criterion_id),
                )
                break
    else:
        root_node = next((n for n in nodes if n.depth == 0), None)
        if root_node is not None and root_node.answer_alignment == "unspecified" and not matched_nodes:
            _emit(
                BlindSpotKind.INSUFFICIENT_DECISION_EVIDENCE,
                "Chưa đủ bằng chứng tường minh cho quyết định kỹ thuật trong bài làm",
                "Bài trả lời gốc chưa nêu rõ cơ chế bảo vệ nguyên tử hoặc đang chờ chấm điểm rubric.",
                criterion_id=root_node.criterion_id,
            )

    # Identify unmet / partial rubric checks (excluding INSUFFICIENT_EVIDENCE!).
    unmet_by_type: dict[str, tuple[str, int, str]] = {}
    if completed_eval is not None:
        for check in completed_eval.criterion_checks:
            if check.status is CriterionStatus.INSUFFICIENT_EVIDENCE or check.score is None:
                continue
            cid = str(check.criterion_id)
            ctype = crit_type_by_id.get(cid)
            if ctype is None:
                if "test" in cid:
                    ctype = "test_design"
                elif any(k in cid for k in ("race", "deadlock_cycle", ".c1")):
                    ctype = "failure_analysis"
                else:
                    ctype = "invariant_preservation"
            max_s = crit_max_by_id.get(cid, 2)
            if check.status is CriterionStatus.UNMET or check.score < max_s:
                unmet_by_type[ctype] = (cid, check.score, check.explanation)

    has_local_lock_cue = any(
        cue in lower_ans
        for cue in (
            "khóa cục bộ",
            "threading.lock",
            "asyncio.lock",
            "synchronized",
            "lock trong ram",
            "biến đếm trong ram",
            "local memory",
            "trong python rồi trừ",
        )
    )
    has_split_tx_cue = any(
        cue in lower_ans
        for cue in (
            "tách 2 transaction",
            "hai transaction riêng",
            "commit trước rồi",
            "dual-write",
        )
    )
    has_matched_split_tx_branch = any(
        "n_split" in node.id or "pitfall" in node.id for node in matched_nodes
    )
    has_slow_io_cue = (
        "pool_exhaustion" in qid_str
        or "async_job_queue" in qid_str
        or any(
            cue in lower_ans
            for cue in ("gọi http trong transaction", "giữ lock khi gọi", "gọi api ngoài trong transaction")
        )
        or any(inv.category == "operational" and inv.status == "broken" and "pool" in inv.detail.lower() for inv in broken_invariants)
    )

    # 2. SINGLE_INSTANCE_ASSUMPTION
    if has_local_lock_cue and (completed_eval is None or "failure_analysis" in unmet_by_type or "invariant_preservation" in unmet_by_type):
        cid = (unmet_by_type.get("invariant_preservation") or unmet_by_type.get("failure_analysis") or (None,))[0]
        _emit(
            BlindSpotKind.SINGLE_INSTANCE_ASSUMPTION,
            "Giả định khóa cục bộ một tiến trình cho hệ thống đa instance",
            "Khóa trong bộ nhớ RAM của từng tiến trình không chia sẻ giữa nhiều container/worker dùng chung CSDL.",
            criterion_id=cid,
        )

    # 3. LOCK_ORDER_INVERSION
    if "deadlock" in qid_str and ("failure_analysis" in unmet_by_type or "invariant_preservation" in unmet_by_type or any("deadlock" in inv.name.lower() and inv.status == "broken" for inv in broken_invariants)):
        if not any(k in lower_ans for k in ("order by", "tăng dần", "min(")) or "invariant_preservation" in unmet_by_type:
            cid = (unmet_by_type.get("invariant_preservation") or unmet_by_type.get("failure_analysis") or (None,))[0]
            _emit(
                BlindSpotKind.LOCK_ORDER_INVERSION,
                "Khóa nhiều bản ghi không theo thứ tự toàn cục gây vòng chờ Deadlock",
                "Hai giao dịch khóa chéo hai bản ghi theo chiều ngược nhau tạo vòng chờ khóa cấp dòng trên PostgreSQL.",
                criterion_id=cid,
                topics=("topic.db.transactions_concurrency_locks",),
            )

    # 4. LOCK_HELD_ACROSS_SLOW_IO
    if has_slow_io_cue and (completed_eval is None or "failure_analysis" in unmet_by_type or "invariant_preservation" in unmet_by_type or any(inv.category == "operational" and inv.status in ("broken", "warning") for inv in broken_invariants)):
        if completed_eval is None or bool(unmet_by_type):
            cid = (unmet_by_type.get("invariant_preservation") or unmet_by_type.get("failure_analysis") or (None,))[0]
            _emit(
                BlindSpotKind.LOCK_HELD_ACROSS_SLOW_IO,
                "Giữ kết nối hoặc khóa cơ sở dữ liệu xuyên qua tác vụ mạng chậm",
                "Ngâm kết nối hoặc khóa dòng trong lúc chờ HTTP/tác vụ bên ngoài làm cạn kiệt connection pool.",
                criterion_id=cid,
                topics=("topic.db.orm_query_perf_pooling", "topic.messaging.queues_webhooks_outbox"),
            )

    # 5. SPLIT_TRANSACTION_BOUNDARY
    inv_unmet = unmet_by_type.get("invariant_preservation")
    has_rubric_evidence_for_split = inv_unmet is not None and has_split_tx_cue
    has_case_invariant_failure = (
        inv_unmet is not None
        and any(k in qid_str for k in ("inventory", "webhook", "outbox", "transfer"))
        and (inv_unmet[1] == 1 or "rollback" not in lower_ans)
    )
    if (
        has_matched_split_tx_branch
        or has_rubric_evidence_for_split
        or has_case_invariant_failure
    ):
        cid = inv_unmet[0] if inv_unmet is not None else None
        _emit(
            BlindSpotKind.SPLIT_TRANSACTION_BOUNDARY,
            "Tách rời ranh giới giao dịch khiến lỗi giữa chừng không thể rollback toàn vẹn",
            "Các bước ghi có phụ thuộc nghiệp vụ không nằm chung một DB transaction nên gây lệch dữ liệu khi bước sau thất bại.",
            criterion_id=cid,
        )

    # 6. CHECK_THEN_ACT_RACE
    if (
        ("failure_analysis" in unmet_by_type or "invariant_preservation" in unmet_by_type)
        and "deadlock" not in qid_str
        and "pool_exhaustion" not in qid_str
        and "n_plus_one" not in qid_str
    ) or any("n_app_race" in n.id or "n_naive_leaf" in n.id for n in matched_nodes):
        cid = (unmet_by_type.get("failure_analysis") or unmet_by_type.get("invariant_preservation") or (None,))[0]
        _emit(
            BlindSpotKind.CHECK_THEN_ACT_RACE,
            "Kiểm tra điều kiện ở ứng dụng tách rời bước ghi dữ liệu (Check-Then-Act)",
            "Đọc kiểm tra trước rồi mới gửi lệnh cập nhật tách rời để lộ khoảng tranh chấp giữa các request đồng thời.",
            criterion_id=cid,
        )

    # 7. SEQUENTIAL_MOCK_TEST_BLINDSPOT
    if "test_design" in unmet_by_type:
        cid, _score, expl = unmet_by_type["test_design"]
        _emit(
            BlindSpotKind.SEQUENTIAL_MOCK_TEST_BLINDSPOT,
            "Thiếu kiểm thử tranh chấp đồng thời và kiểm thử chèn lỗi rollback",
            expl or "Cần bổ sung kịch bản bắn request song song và giả lập lỗi giữa chừng để kiểm chứng bất biến.",
            criterion_id=cid,
            skills=(SkillId("skill.engineering.code_review_and_verification"), *base_skills),
            topics=("topic.testing.pytest_verification", *case_topics),
        )

    return tuple(tags)


class DecisionReplayService:
    """Multi-branch Decision Replay for technical_case questions after session completion or S6 early end."""

    def __init__(
        self,
        *,
        replay_repo: DecisionReplayRepository,
        content_repo: ContentRepository | None = None,
        interview_service: InterviewService | None = None,
        session_repo: SessionRepository | None = None,
        evaluation_repo: EvaluationRepository | None = None,
        simulator: ReplaySimulator | None = None,
        custom_branch_limit: int = MAX_CUSTOM_BRANCHES_PER_RUN,
        badge_refresh: Callable[[str], None] | None = None,
    ) -> None:
        self._badge_refresh = badge_refresh
        self._replay_repo = replay_repo
        self._content_repo = content_repo
        self._interview_service = interview_service
        self._session_repo = session_repo
        self._evaluation_repo = evaluation_repo
        self._simulator = simulator or FixtureReplaySimulator()
        self._custom_branch_limit = custom_branch_limit
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="replay-gen")
        self._gen_lock = Lock()
        self._scheduled_runs: set[str] = set()
        self._synced_eval_by_run: dict[str, str] = {}

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False)

    def _is_session_finished(self, session_state_value: str) -> bool:
        return session_state_value in _FINISHED_SESSION_STATES

    def _resolve_owned_session_state(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
    ) -> tuple[str, int, int]:
        """Validate session ownership/expiry and return (state_value, answered_count, total_questions)."""
        pre_state: str | None = None
        if self._session_repo is not None:
            raw_session = self._session_repo.get_session(session_id)
            if raw_session is not None:
                pre_state = str(raw_session.state.value)
        if self._interview_service is not None:
            snapshot = self._interview_service.get_owned_session(
                session_id=session_id, owner_token_hash=owner_token_hash
            )
            effective_state = (
                "ended_early"
                if pre_state == "ended_early"
                else str(snapshot.session.state.value)
            )
            return (
                effective_state,
                snapshot.answered_count,
                len(snapshot.session.question_refs),
            )
        if self._session_repo is not None:
            stored = self._session_repo.get_session(session_id)
            if stored is not None:
                answers = self._session_repo.list_answers_for_session(session_id)
                answered = len({a.question_ref.id for a in answers})
                return str(stored.state.value), answered, len(stored.question_refs)
        return "completed", 0, 0

    def _build_pending_run(
        self,
        *,
        question: Question,
        owner_token_hash: str,
        linked_session_id: SessionId | None,
        linked_answer_ref: AnswerRevisionRef | None,
        linked_evaluation_id: str | None = None,
    ) -> ReplayRun:
        now = datetime.now(UTC)
        is_en = question.language == "en"
        arrow_rep = " to " if is_en else " sang "
        assumptions = (
            tuple(a.replace("\u2192", arrow_rep) for a in question.replay_grounding.environment_assumptions)
            if question.replay_grounding is not None
            else ()
        )
        if is_en:
            root_label = "From your answer" if linked_answer_ref is not None else "Starting point"
            pending_situation = (
                "Analyzing the scenario and building initial decision branches…"
            )
        else:
            root_label = "Xuất phát từ bài làm" if linked_answer_ref is not None else "Điểm xuất phát"
            pending_situation = (
                "Đang phân tích tình huống và khởi tạo các nhánh quyết định ban đầu…"
            )
        placeholder_root = ReplayTreeNode(
            id="root",
            parent_id=None,
            branch_label=root_label,
            depth=0,
            origin="answer_start",
            answer_alignment="unspecified",
            title=root_label,
            situation=pending_situation,
            consequence_summary="",
            system_impact="",
            tradeoff_note="",
            decision_stage="diagnosis",
            assumptions_used=assumptions,
            state_delta="",
            trace_steps=(),
            is_terminal=False,
            invariants=(),
            comparison_note=None,
            options=(),
            created_at=now,
        )
        prompt_ver = (
            REPLAY_PROMPT_VERSION
            if (linked_evaluation_id is not None or linked_answer_ref is None)
            else UNSCORED_REPLAY_PROMPT_VERSION
        )
        return ReplayRun(
            id=f"replayrun.{uuid4().hex[:12]}",
            question_id=question.id,
            question_version=question.version,
            owner_token_hash=owner_token_hash,
            root_node_id="root",
            active_node_id="root",
            visited_node_ids=("root",),
            nodes=(placeholder_root,),
            title=f"Decision Replay: {_short_question_title(question)}",
            summary=question.prompt.replace("\u2192", arrow_rep),
            linked_session_id=linked_session_id,
            linked_answer_ref=linked_answer_ref,
            linked_evaluation_id=linked_evaluation_id,
            blind_spots=(),
            custom_branches_used=0,
            custom_branch_limit=self._custom_branch_limit,
            prompt_version=prompt_ver,
            model_id=None,
            demo_mode_label=None,
            generation_status="generating",
            generation_error=None,
            created_at=now,
            updated_at=now,
        )

    def _enqueue_generation(
        self,
        *,
        run_id: str,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...],
        evaluation: EvaluationResult | None = None,
    ) -> None:
        with self._gen_lock:
            if run_id in self._scheduled_runs:
                return
            self._scheduled_runs.add(run_id)
            try:
                self._executor.submit(
                    self._generate_run_worker,
                    run_id,
                    question,
                    answer_text,
                    evaluation_notes,
                    evaluation,
                )
            except RuntimeError:
                self._scheduled_runs.discard(run_id)
                raise

    def _generate_run_worker(
        self,
        run_id: str,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...],
        evaluation: EvaluationResult | None = None,
    ) -> None:
        try:
            generated = self._simulator.generate_initial_tree(
                question=question,
                answer_text=answer_text,
                evaluation_notes=evaluation_notes,
            )
            current = self._replay_repo.get_replay_run(run_id)
            if current is None:
                return
            completed_eval = (
                evaluation
                if evaluation is not None and evaluation.status is EvaluationStatus.COMPLETED
                else None
            )
            linked_eval_id = str(completed_eval.id) if completed_eval is not None else None
            prompt_ver = (
                generated.prompt_version
                if (completed_eval is not None or current.linked_answer_ref is None)
                else UNSCORED_REPLAY_PROMPT_VERSION
            )
            blind_spots = derive_replay_blind_spots(
                question_id=question.id,
                nodes=generated.nodes,
                question=question,
                rubric=self._resolve_rubric(question),
                answer_text=answer_text,
                evaluation=completed_eval,
                linked_answer_present=current.linked_answer_ref is not None,
            )
            updated = replace(
                current,
                root_node_id=generated.root_node_id,
                active_node_id=generated.root_node_id,
                visited_node_ids=(generated.root_node_id,),
                nodes=generated.nodes,
                title=generated.title,
                summary=generated.summary,
                linked_evaluation_id=linked_eval_id,
                blind_spots=blind_spots,
                prompt_version=prompt_ver,
                model_id=generated.model_id,
                demo_mode_label=generated.demo_mode_label,
                generation_status="ready",
                generation_error=None,
                updated_at=datetime.now(UTC),
            )
            self._replay_repo.save_replay_run(updated)
            if linked_eval_id is not None:
                self._synced_eval_by_run[run_id] = linked_eval_id
        except Exception as err:
            logger.warning("Background Decision Replay generation failed for %s: %s", run_id, err)
            current = self._replay_repo.get_replay_run(run_id)
            if current is not None:
                failed = replace(
                    current,
                    generation_status="failed",
                    generation_error=str(err) or "Chưa khởi tạo được cây quyết định.",
                    updated_at=datetime.now(UTC),
                )
                try:
                    self._replay_repo.save_replay_run(failed)
                except Exception:
                    logger.warning("Could not persist failed generation status for %s.", run_id)
        finally:
            with self._gen_lock:
                self._scheduled_runs.discard(run_id)

    def list_catalog_cases(
        self, *, language: str | None = None
    ) -> tuple[ReplayCaseCatalogItem, ...]:
        """List approved technical_case questions (all 24 when language is None, or 12 for vi/en)."""
        if self._content_repo is None:
            return ()
        if language is None:
            questions = (
                *self._content_repo.list_approved_questions(
                    role="backend_developer",
                    level="intern_fresher",
                    language="vi",
                ),
                *self._content_repo.list_approved_questions(
                    role="backend_developer",
                    level="intern_fresher",
                    language="en",
                ),
            )
        else:
            lang = "en" if language == "en" else "vi"
            questions = self._content_repo.list_approved_questions(
                role="backend_developer",
                level="intern_fresher",
                language=lang,
            )
            if not questions and lang != "vi":
                questions = self._content_repo.list_approved_questions(
                    role="backend_developer",
                    level="intern_fresher",
                    language="vi",
                )
        items: list[ReplayCaseCatalogItem] = []
        for q in questions:
            if q.category != "technical_case":
                continue
            grounding = q.replay_grounding
            rep = " to " if q.language == "en" else " sang "
            items.append(
                ReplayCaseCatalogItem(
                    question_id=q.id,
                    question_version=q.version,
                    title=_short_question_title(q),
                    summary=q.prompt.replace("\u2192", rep),
                    related_skill_ids=q.skill_ids,
                    assumptions=tuple(a.replace("\u2192", rep) for a in grounding.environment_assumptions) if grounding else (),
                    core_invariants=tuple(i.replace("\u2192", rep) for i in grounding.core_invariants) if grounding else (),
                    source_id=q.source_id,
                )
            )
        return tuple(items)

    def _find_case_question(self, question_id: str, version: int | None = None) -> Question:
        if self._content_repo is None:
            raise ScenarioNotFoundError("Chưa cấu hình ngân hàng câu hỏi cho Decision Replay.")
        if version is not None:
            found = self._content_repo.get_question(VersionedRef(QuestionId(question_id), version))
            if found is not None and found.category == "technical_case":
                return found
        for lang in ("vi", "en"):
            approved = self._content_repo.list_approved_questions(
                role="backend_developer",
                level="intern_fresher",
                language=lang,
            )
            for q in approved:
                if str(q.id) == question_id and q.category == "technical_case":
                    return q
        raise ScenarioNotFoundError(
            f"Không tìm thấy câu hỏi Tình huống kỹ thuật '{question_id}' hỗ trợ Decision Replay."
        )

    def list_eligible_answers_for_owner(
        self, *, owner_token_hash: str, language: str = "vi"
    ) -> tuple[EligibleAnswerReplay, ...]:
        """Collect all submitted technical_case answers across 4..7Q sessions for /replays hub."""
        if not owner_token_hash or self._session_repo is None or self._content_repo is None:
            return ()
        lang = "en" if language == "en" else "vi"
        localized_titles_by_source: dict[str, str] = {}
        if lang == "en":
            for localized_q in self._content_repo.list_approved_questions(
                role="backend_developer",
                level="intern_fresher",
                language="en",
            ):
                if localized_q.category == "technical_case":
                    localized_titles_by_source[str(localized_q.source_id)] = _short_question_title(localized_q)
        sessions = self._session_repo.list_sessions_by_owner(owner_token_hash)
        existing_runs = self._replay_repo.list_replay_runs_by_owner(owner_token_hash)
        runs_by_key: dict[tuple[SessionId, AnswerRevisionRef], ReplayRun] = {}
        for run in existing_runs:
            if run.linked_session_id and run.linked_answer_ref:
                key = (run.linked_session_id, run.linked_answer_ref)
                if key not in runs_by_key:
                    runs_by_key[key] = run

        entries: list[EligibleAnswerReplay] = []
        for session in sessions:
            total_q = len(session.question_refs)
            answers = self._session_repo.list_answers_for_session(session.id)
            answered_count = len({a.question_ref.id for a in answers})
            session_finished = self._is_session_finished(str(session.state.value))
            for answer in answers:
                if not answer.text or not answer.text.strip():
                    continue
                question = self._content_repo.get_question(answer.question_ref)
                if question is None or question.category != "technical_case":
                    continue
                # Never leak background scores while session is still IN_PROGRESS.
                evaluation = (
                    self._evaluation_repo.get_latest_evaluation_for_answer(answer.ref)
                    if session_finished and self._evaluation_repo is not None
                    else None
                )
                if not session_finished:
                    eval_status = "pending"
                    completed_eval = None
                    eligible = False
                    if lang == "en":
                        lock_reason = (
                            f"Session in progress ({answered_count}/{total_q} questions submitted). "
                            "Complete the session or choose End early to unlock Decision Replay."
                        )
                    else:
                        lock_reason = (
                            f"Phiên đang diễn ra ({answered_count}/{total_q} câu đã nộp). "
                            "Hãy hoàn tất phiên hoặc chọn Kết thúc sớm để mở Decision Replay."
                        )
                elif evaluation is not None and evaluation.status in (
                    EvaluationStatus.PENDING,
                    EvaluationStatus.PROCESSING,
                ):
                    eval_status = evaluation.status.value
                    completed_eval = None
                    eligible = False
                    if lang == "en":
                        lock_reason = (
                            "Rubric evaluation is still running; please wait for grading to finish before opening Decision Replay."
                        )
                    else:
                        lock_reason = (
                            "Hệ thống đang đối chiếu câu trả lời với rubric; vui lòng đợi chấm xong để mở Decision Replay."
                        )
                else:
                    eval_status = (
                        evaluation.status.value if evaluation is not None else "unscored"
                    )
                    completed_eval = (
                        evaluation
                        if evaluation is not None and evaluation.status is EvaluationStatus.COMPLETED
                        else None
                    )
                    eligible = True
                    lock_reason = None

                existing_run = runs_by_key.get((session.id, answer.ref))
                display_title = (
                    localized_titles_by_source.get(str(question.source_id))
                    if lang == "en" and question.language != "en"
                    else None
                ) or _short_question_title(question)
                excerpt = _clean_markdown_preview(answer.text, limit=160)
                entries.append(
                    EligibleAnswerReplay(
                        session_id=session.id,
                        session_state=session.state.value,
                        answered_count=answered_count,
                        total_questions=total_q,
                        session_completed=session_finished,
                        eligible=eligible,
                        lock_reason=lock_reason,
                        answer_ref=answer.ref,
                        question_id=question.id,
                        question_version=question.version,
                        question_title=display_title,
                        answer_excerpt=excerpt,
                        evaluation_status=eval_status,
                        total_score=completed_eval.total_score if completed_eval else None,
                        maximum_score=completed_eval.maximum_score if completed_eval else None,
                        existing_run_id=existing_run.id if existing_run else None,
                        explored_nodes_count=len(existing_run.visited_node_ids) if existing_run else 0,
                        custom_branches_used=existing_run.custom_branches_used if existing_run else 0,
                        submitted_at=answer.submitted_at,
                    )
                )
        entries.sort(key=lambda item: (item.submitted_at, str(item.session_id)), reverse=True)
        return tuple(entries)

    def inspect_answer_replay(
        self,
        *,
        session_id: SessionId,
        answer_ref: AnswerRevisionRef,
        owner_token_hash: str,
    ) -> AnswerReplayAvailability:
        session_state, answered_count, total_q = self._resolve_owned_session_state(
            session_id=session_id, owner_token_hash=owner_token_hash
        )
        if self._session_repo is None or self._content_repo is None:
            return AnswerReplayAvailability(
                available=False,
                eligible_now=False,
                question_id=None,
                question_title=None,
                existing_run_id=None,
                reason="Chưa cấu hình kho dữ liệu cho Decision Replay.",
            )
        answer = self._session_repo.get_answer(answer_ref)
        if answer is None or answer.session_id != session_id or not answer.text.strip():
            return AnswerReplayAvailability(
                available=False,
                eligible_now=False,
                question_id=None,
                question_title=None,
                existing_run_id=None,
                reason="Câu hỏi tình huống này chưa có câu trả lời đã lưu trong phiên.",
            )
        question = self._content_repo.get_question(answer.question_ref)
        if question is None or question.category != "technical_case":
            return AnswerReplayAvailability(
                available=False,
                eligible_now=False,
                question_id=answer.question_ref.id,
                question_title=None,
                existing_run_id=None,
                reason="Decision Replay chỉ áp dụng cho câu hỏi Tình huống kỹ thuật (Technical Case).",
            )

        existing = self._find_latest_run_for_answer(owner_token_hash, session_id, answer_ref)
        if not self._is_session_finished(session_state):
            return AnswerReplayAvailability(
                available=True,
                eligible_now=False,
                question_id=question.id,
                question_title=_short_question_title(question),
                existing_run_id=existing.id if existing is not None else None,
                reason=(
                    f"Phiên đang diễn ra ({answered_count}/{total_q} câu đã nộp). "
                    "Hãy hoàn tất phiên hoặc chọn Kết thúc sớm trước khi mở Decision Replay."
                ),
            )

        evaluation = (
            self._evaluation_repo.get_latest_evaluation_for_answer(answer_ref)
            if self._evaluation_repo is not None
            else None
        )
        if evaluation is not None and evaluation.status in (
            EvaluationStatus.PENDING,
            EvaluationStatus.PROCESSING,
        ):
            return AnswerReplayAvailability(
                available=True,
                eligible_now=False,
                question_id=question.id,
                question_title=_short_question_title(question),
                existing_run_id=existing.id if existing is not None else None,
                reason="Hệ thống đang đối chiếu câu trả lời với rubric; vui lòng đợi chấm xong để mở Decision Replay.",
            )

        return AnswerReplayAvailability(
            available=True,
            eligible_now=True,
            question_id=question.id,
            question_title=_short_question_title(question),
            existing_run_id=existing.id if existing is not None else None,
            reason=None,
        )

    def _needs_completed_eval_refresh(
        self,
        existing: ReplayRun,
        completed_eval: EvaluationResult | None,
    ) -> bool:
        if completed_eval is None:
            return False
        eval_id = str(completed_eval.id)
        if existing.linked_evaluation_id == eval_id:
            return False
        if self._synced_eval_by_run.get(existing.id) == eval_id:
            return False
        if existing.linked_evaluation_id is not None and existing.linked_evaluation_id != eval_id:
            return True
        return existing.prompt_version != REPLAY_PROMPT_VERSION

    def start_run_for_answer(
        self,
        *,
        session_id: SessionId,
        answer_ref: AnswerRevisionRef,
        owner_token_hash: str,
        reuse_existing: bool = True,
        async_generate: bool = False,
    ) -> ReplayRunContext:
        """Open (or reuse/refresh cached) multi-branch Replay tree for a COMPLETED or ENDED_EARLY session."""
        session_state, answered_count, total_q = self._resolve_owned_session_state(
            session_id=session_id, owner_token_hash=owner_token_hash
        )
        if not self._is_session_finished(session_state):
            raise DecisionReplayError(
                f"Phiên phỏng vấn đang diễn ra ({answered_count}/{total_q} câu đã nộp); "
                "hãy hoàn tất phiên hoặc chọn Kết thúc sớm trước khi mở Decision Replay."
            )
        if self._session_repo is None or self._content_repo is None:
            raise DecisionReplayError("Chưa cấu hình kho phiên/câu hỏi cho Decision Replay.")

        answer = self._session_repo.get_answer(answer_ref)
        if answer is None or answer.session_id != session_id or not answer.text.strip():
            raise DecisionReplayError(
                "Câu hỏi tình huống này chưa có câu trả lời đã lưu trong phiên để mở Decision Replay."
            )
        question = self._content_repo.get_question(answer.question_ref)
        if question is None or question.category != "technical_case":
            raise ScenarioNotFoundError(
                "Decision Replay chỉ áp dụng cho các câu hỏi Tình huống kỹ thuật (Technical Case)."
            )
        session_rec = self._session_repo.get_session(session_id)
        question = adapt_question_for_track(
            question, session_rec.track if session_rec is not None else None
        )

        evaluation = (
            self._evaluation_repo.get_latest_evaluation_for_answer(answer_ref)
            if self._evaluation_repo is not None
            else None
        )
        if evaluation is not None and evaluation.status in (
            EvaluationStatus.PENDING,
            EvaluationStatus.PROCESSING,
        ):
            raise ReplayEvaluationInProgressError(
                "Hệ thống đang đối chiếu câu trả lời với rubric; vui lòng đợi chấm xong rồi mở Decision Replay."
            )

        completed_eval = (
            evaluation
            if evaluation is not None and evaluation.status is EvaluationStatus.COMPLETED
            else None
        )
        eval_notes = self._collect_readonly_eval_notes(answer_ref, question=question)
        linked_eval_id = str(completed_eval.id) if completed_eval is not None else None

        if reuse_existing:
            existing = self._find_latest_run_for_answer(owner_token_hash, session_id, answer_ref)
            if existing is not None:
                if existing.generation_status == "failed":
                    return self.retry_generation(
                        run_id=existing.id,
                        owner_token_hash=owner_token_hash,
                    )
                if existing.generation_status == "generating":
                    self._enqueue_generation(
                        run_id=existing.id,
                        question=question,
                        answer_text=answer.text,
                        evaluation_notes=eval_notes,
                        evaluation=completed_eval,
                    )
                    return self.build_run_context(existing, question=question)

                if self._needs_completed_eval_refresh(existing, completed_eval):
                    generated = self._simulator.generate_initial_tree(
                        question=question,
                        answer_text=answer.text,
                        evaluation_notes=eval_notes,
                    )
                    blind_spots = derive_replay_blind_spots(
                        question_id=question.id,
                        nodes=generated.nodes,
                        question=question,
                        rubric=self._resolve_rubric(question),
                        answer_text=answer.text,
                        evaluation=completed_eval,
                        linked_answer_present=True,
                    )
                    refreshed = replace(
                        existing,
                        root_node_id=generated.root_node_id,
                        active_node_id=generated.root_node_id,
                        visited_node_ids=(generated.root_node_id,),
                        nodes=generated.nodes,
                        title=generated.title,
                        summary=generated.summary,
                        linked_evaluation_id=linked_eval_id,
                        blind_spots=blind_spots,
                        prompt_version=REPLAY_PROMPT_VERSION,
                        model_id=generated.model_id,
                        demo_mode_label=generated.demo_mode_label,
                        generation_status="ready",
                        generation_error=None,
                        updated_at=datetime.now(UTC),
                    )
                    saved_refresh = self._replay_repo.save_replay_run(refreshed)
                    if linked_eval_id is not None:
                        self._synced_eval_by_run[saved_refresh.id] = linked_eval_id
                    return self.build_run_context(saved_refresh, question=question)

                return self.build_run_context(existing, question=question)

        if async_generate:
            pending = self._build_pending_run(
                question=question,
                owner_token_hash=owner_token_hash,
                linked_session_id=session_id,
                linked_answer_ref=answer_ref,
                linked_evaluation_id=linked_eval_id,
            )
            saved = self._replay_repo.save_replay_run(pending)
            self._enqueue_generation(
                run_id=saved.id,
                question=question,
                answer_text=answer.text,
                evaluation_notes=eval_notes,
                evaluation=completed_eval,
            )
            return self.build_run_context(saved, question=question)

        generated = self._simulator.generate_initial_tree(
            question=question,
            answer_text=answer.text,
            evaluation_notes=eval_notes,
        )
        blind_spots = derive_replay_blind_spots(
            question_id=question.id,
            nodes=generated.nodes,
            question=question,
            rubric=self._resolve_rubric(question),
            answer_text=answer.text,
            evaluation=completed_eval,
            linked_answer_present=True,
        )
        prompt_ver = (
            generated.prompt_version
            if completed_eval is not None
            else UNSCORED_REPLAY_PROMPT_VERSION
        )
        now = datetime.now(UTC)
        run = ReplayRun(
            id=f"replayrun.{uuid4().hex[:12]}",
            question_id=question.id,
            question_version=question.version,
            owner_token_hash=owner_token_hash,
            root_node_id=generated.root_node_id,
            active_node_id=generated.root_node_id,
            visited_node_ids=(generated.root_node_id,),
            nodes=generated.nodes,
            title=generated.title,
            summary=generated.summary,
            linked_session_id=session_id,
            linked_answer_ref=answer_ref,
            linked_evaluation_id=linked_eval_id,
            blind_spots=blind_spots,
            custom_branches_used=0,
            custom_branch_limit=self._custom_branch_limit,
            prompt_version=prompt_ver,
            model_id=generated.model_id,
            demo_mode_label=generated.demo_mode_label,
            generation_status="ready",
            generation_error=None,
            created_at=now,
            updated_at=now,
        )
        saved = self._replay_repo.save_replay_run(run)
        if linked_eval_id is not None:
            self._synced_eval_by_run[saved.id] = linked_eval_id
        return self.build_run_context(saved, question=question)

    def start_standalone_run(
        self,
        *,
        question_id: str,
        owner_token_hash: str,
        async_generate: bool = False,
    ) -> ReplayRunContext:
        """Start an independent sample Replay run for any approved technical_case question."""
        if not owner_token_hash or not owner_token_hash.strip():
            raise DecisionReplayError("Thiếu định danh trình duyệt để bắt đầu Decision Replay.")
        question = self._find_case_question(question_id)
        if async_generate:
            pending = self._build_pending_run(
                question=question,
                owner_token_hash=owner_token_hash,
                linked_session_id=None,
                linked_answer_ref=None,
            )
            saved = self._replay_repo.save_replay_run(pending)
            self._enqueue_generation(
                run_id=saved.id,
                question=question,
                answer_text=None,
                evaluation_notes=(),
            )
            return self.build_run_context(saved, question=question)

        generated = self._simulator.generate_initial_tree(
            question=question,
            answer_text=None,
            evaluation_notes=(),
        )
        now = datetime.now(UTC)
        run = ReplayRun(
            id=f"replayrun.{uuid4().hex[:12]}",
            question_id=question.id,
            question_version=question.version,
            owner_token_hash=owner_token_hash,
            root_node_id=generated.root_node_id,
            active_node_id=generated.root_node_id,
            visited_node_ids=(generated.root_node_id,),
            nodes=generated.nodes,
            title=generated.title,
            summary=generated.summary,
            linked_session_id=None,
            linked_answer_ref=None,
            linked_evaluation_id=None,
            blind_spots=(),
            custom_branches_used=0,
            custom_branch_limit=self._custom_branch_limit,
            prompt_version=generated.prompt_version,
            model_id=generated.model_id,
            demo_mode_label=generated.demo_mode_label,
            generation_status="ready",
            generation_error=None,
            created_at=now,
            updated_at=now,
        )
        saved = self._replay_repo.save_replay_run(run)
        return self.build_run_context(saved, question=question)

    def retry_generation(
        self,
        *,
        run_id: str,
        owner_token_hash: str,
    ) -> ReplayRunContext:
        """Re-enqueue background generation for a failed or interrupted Replay run."""
        ctx = self.get_owned_run(run_id=run_id, owner_token_hash=owner_token_hash)
        run = ctx.run
        if run.generation_status == "ready":
            return ctx
        question = ctx.question or self._find_case_question(
            str(run.question_id), run.question_version
        )
        evaluation = (
            self._evaluation_repo.get_latest_evaluation_for_answer(run.linked_answer_ref)
            if self._evaluation_repo is not None and run.linked_answer_ref is not None
            else None
        )
        completed_eval = (
            evaluation
            if evaluation is not None and evaluation.status is EvaluationStatus.COMPLETED
            else None
        )
        eval_notes = (
            self._collect_readonly_eval_notes(run.linked_answer_ref, question=question)
            if run.linked_answer_ref is not None
            else ()
        )
        reset_run = replace(
            run,
            generation_status="generating",
            generation_error=None,
            updated_at=datetime.now(UTC),
        )
        saved = self._replay_repo.save_replay_run(reset_run)
        self._enqueue_generation(
            run_id=saved.id,
            question=question,
            answer_text=ctx.linked_answer_text,
            evaluation_notes=eval_notes,
            evaluation=completed_eval,
        )
        return self.build_run_context(saved, question=question)

    def get_owned_run(self, *, run_id: str, owner_token_hash: str) -> ReplayRunContext:
        run = self._replay_repo.get_replay_run(run_id)
        if run is None:
            raise ReplayRunNotFoundError(f"Không tìm thấy lượt Decision Replay '{run_id}'.")
        if run.owner_token_hash != owner_token_hash:
            raise ReplayRunForbiddenError("Lượt Decision Replay này thuộc trình duyệt khác.")
        ctx = self.build_run_context(run)
        if run.generation_status == "generating":
            with self._gen_lock:
                in_flight = run.id in self._scheduled_runs
            if not in_flight and ctx.question is not None:
                evaluation = (
                    self._evaluation_repo.get_latest_evaluation_for_answer(run.linked_answer_ref)
                    if self._evaluation_repo is not None and run.linked_answer_ref is not None
                    else None
                )
                completed_eval = (
                    evaluation
                    if evaluation is not None and evaluation.status is EvaluationStatus.COMPLETED
                    else None
                )
                eval_notes = (
                    self._collect_readonly_eval_notes(run.linked_answer_ref, question=ctx.question)
                    if run.linked_answer_ref is not None
                    else ()
                )
                self._enqueue_generation(
                    run_id=run.id,
                    question=ctx.question,
                    answer_text=ctx.linked_answer_text,
                    evaluation_notes=eval_notes,
                    evaluation=completed_eval,
                )
        return ctx

    def _save_exploration(self, previous: ReplayRun, updated: ReplayRun) -> ReplayRun:
        saved = self._replay_repo.save_replay_run(updated)
        if (
            self._badge_refresh
            and not set(previous.visited_node_ids) - {previous.root_node_id}
            and set(saved.visited_node_ids) - {saved.root_node_id}
        ):
            self._badge_refresh(saved.owner_token_hash)
        return saved

    def select_node(
        self,
        *,
        run_id: str,
        owner_token_hash: str,
        node_id: str,
    ) -> ReplayRunContext:
        """Jump to any node in the cached tree (0ms) without deleting explored branches."""
        ctx = self.get_owned_run(run_id=run_id, owner_token_hash=owner_token_hash)
        run = ctx.run
        if run.generation_status != "ready":
            raise InvalidReplayChoiceError(
                "Cây quyết định đang được khởi tạo; hãy đợi trong giây lát rồi chọn nhánh."
            )
        by_id = run.node_map()
        if node_id not in by_id:
            raise InvalidReplayChoiceError(f"Không tìm thấy nhánh '{node_id}' trong cây Decision Replay.")
        path = self._path_to_node(by_id, node_id)
        visited = list(run.visited_node_ids)
        for pid in path:
            if pid not in visited:
                visited.append(pid)
        updated = replace(
            run,
            active_node_id=node_id,
            visited_node_ids=tuple(visited),
            updated_at=datetime.now(UTC),
        )
        saved = self._save_exploration(run, updated)
        return self.build_run_context(saved, question=ctx.question)

    def choose_option(
        self,
        *,
        run_id: str,
        owner_token_hash: str,
        node_id: str,
        option_id: str,
    ) -> ReplayRunContext:
        """Advance from a node along one of its cached branch options without deleting siblings."""
        ctx = self.get_owned_run(run_id=run_id, owner_token_hash=owner_token_hash)
        run = ctx.run
        if run.generation_status != "ready":
            raise InvalidReplayChoiceError(
                "Cây quyết định đang được khởi tạo; hãy đợi trong giây lát rồi chọn nhánh."
            )
        by_id = run.node_map()
        node = by_id.get(node_id)
        if node is None:
            raise InvalidReplayChoiceError(f"Không tìm thấy điểm rẽ '{node_id}'.")
        option = next((opt for opt in node.options if opt.option_id == option_id), None)
        if option is None:
            raise InvalidReplayChoiceError(
                f"Lựa chọn '{option_id}' không hợp lệ tại điểm rẽ '{node_id}'."
            )
        return self.select_node(
            run_id=run_id,
            owner_token_hash=owner_token_hash,
            node_id=option.target_node_id,
        )

    def rewind_to_node(
        self,
        *,
        run_id: str,
        owner_token_hash: str,
        node_id: str,
    ) -> ReplayRunContext:
        """Non-destructive rewind to any previously visited node, preserving all explored branches."""
        ctx = self.get_owned_run(run_id=run_id, owner_token_hash=owner_token_hash)
        run = ctx.run
        if run.generation_status != "ready":
            raise InvalidReplayChoiceError(
                "Cây quyết định đang được khởi tạo; chưa thể tua lại nhánh."
            )
        if node_id not in run.visited_node_ids:
            raise InvalidReplayChoiceError(
                f"Chỉ có thể tua lại tới điểm rẽ đã đi qua ('{node_id}' chưa xuất hiện)."
            )
        updated = replace(
            run,
            active_node_id=node_id,
            updated_at=datetime.now(UTC),
        )
        saved = self._replay_repo.save_replay_run(updated)
        return self.build_run_context(saved, question=ctx.question)

    def add_custom_branch(
        self,
        *,
        run_id: str,
        owner_token_hash: str,
        parent_node_id: str,
        proposal_text: str,
    ) -> ReplayRunContext:
        """Simulate a learner's own technical hypothesis as one direct terminal branch on the tree."""
        ctx = self.get_owned_run(run_id=run_id, owner_token_hash=owner_token_hash)
        run = ctx.run
        if run.generation_status != "ready":
            raise InvalidReplayChoiceError(
                "Cây quyết định đang được khởi tạo; hãy đợi hoàn tất rồi đề xuất nhánh."
            )
        proposal = proposal_text.strip()
        if not proposal:
            raise InvalidReplayChoiceError("Vui lòng nhập phương án kỹ thuật muốn thử nghiệm.")
        if len(proposal) > MAX_CUSTOM_PROPOSAL_LENGTH:
            raise InvalidReplayChoiceError(
                f"Phương án tự đề xuất không được vượt quá {MAX_CUSTOM_PROPOSAL_LENGTH} ký tự."
            )
        if run.custom_branches_used >= run.custom_branch_limit:
            raise InvalidReplayChoiceError(
                f"Đã đạt giới hạn {run.custom_branch_limit}/{run.custom_branch_limit} nhánh tự viết cho lượt Replay này."
            )
        by_id = run.node_map()
        parent = by_id.get(parent_node_id)
        if parent is None:
            raise InvalidReplayChoiceError(f"Không tìm thấy điểm rẽ '{parent_node_id}'.")
        if parent.is_terminal:
            raise InvalidReplayChoiceError(
                "Đang ở kết cục cuối nhánh; hãy quay lại một điểm rẽ phía trên để thử phương án khác."
            )

        question = ctx.question or self._find_case_question(
            str(run.question_id), run.question_version
        )
        path_ids = self._path_to_node(by_id, parent_node_id)
        path_titles = tuple(by_id[pid].title for pid in path_ids)
        next_idx = run.custom_branches_used + 1
        new_node_id = f"custom_{next_idx}_{uuid4().hex[:6]}"
        new_opt_id = f"opt_custom_{next_idx}_{uuid4().hex[:6]}"

        result = self._simulator.simulate_custom_branch(
            question=question,
            parent_node=parent,
            path_titles=path_titles,
            answer_text=ctx.linked_answer_text,
            user_proposal=proposal,
            new_node_id=new_node_id,
            new_option_id=new_opt_id,
        )

        updated_nodes: list[ReplayTreeNode] = []
        for node in run.nodes:
            if node.id == parent.id:
                updated_nodes.append(replace(node, options=(*node.options, result.option)))
            else:
                updated_nodes.append(node)
        updated_nodes.append(result.node)

        visited = list(run.visited_node_ids)
        for pid in (*path_ids, result.node.id):
            if pid not in visited:
                visited.append(pid)

        updated = replace(
            run,
            active_node_id=result.node.id,
            visited_node_ids=tuple(visited),
            nodes=tuple(updated_nodes),
            custom_branches_used=run.custom_branches_used + 1,
            updated_at=datetime.now(UTC),
        )
        saved = self._save_exploration(run, updated)
        return self.build_run_context(saved, question=question)

    def list_owner_runs(self, *, owner_token_hash: str) -> tuple[ReplayRunContext, ...]:
        if not owner_token_hash:
            return ()
        runs = self._replay_repo.list_replay_runs_by_owner(owner_token_hash)
        return tuple(self.build_run_context(run) for run in runs)

    def list_owner_blind_spots(self, *, owner_token_hash: str) -> tuple[ReplayBlindSpotTag, ...]:
        """Return deduplicated blind spots across the owner's linked ReplayRuns for D10."""
        if not owner_token_hash:
            return ()
        collected: list[ReplayBlindSpotTag] = []
        seen: set[tuple[str, str]] = set()
        for ctx in self.list_owner_runs(owner_token_hash=owner_token_hash):
            for tag in ctx.run.blind_spots:
                key = (str(tag.question_id), str(tag.code.value))
                if key not in seen:
                    seen.add(key)
                    collected.append(tag)
        return tuple(collected)

    def build_run_context(
        self, run: ReplayRun, *, question: Question | None = None
    ) -> ReplayRunContext:
        repaired_run = self._repair_tree_links(run)
        resolved_question = question
        if resolved_question is None and self._content_repo is not None:
            resolved_question = self._content_repo.get_question(
                VersionedRef(repaired_run.question_id, repaired_run.question_version)
            )
        answer = (
            self._session_repo.get_answer(repaired_run.linked_answer_ref)
            if self._session_repo is not None and repaired_run.linked_answer_ref is not None
            else None
        )
        evaluation = (
            self._evaluation_repo.get_latest_evaluation_for_answer(repaired_run.linked_answer_ref)
            if self._evaluation_repo is not None and repaired_run.linked_answer_ref is not None
            else None
        )
        completed_eval = (
            evaluation
            if evaluation is not None and evaluation.status is EvaluationStatus.COMPLETED
            else None
        )
        # Re-hydrate linked_evaluation_id & blind_spots deterministically when loaded from v2 SQLite JSON.
        linked_eval_id = repaired_run.linked_evaluation_id
        if linked_eval_id is None and completed_eval is not None and repaired_run.prompt_version == REPLAY_PROMPT_VERSION:
            linked_eval_id = str(completed_eval.id)
        blind_spots = repaired_run.blind_spots
        if (
            not blind_spots
            and repaired_run.linked_answer_ref is not None
            and repaired_run.generation_status == "ready"
        ):
            blind_spots = derive_replay_blind_spots(
                question_id=repaired_run.question_id,
                nodes=repaired_run.nodes,
                question=resolved_question,
                rubric=self._resolve_rubric(resolved_question),
                answer_text=answer.text if answer is not None else None,
                evaluation=completed_eval,
                linked_answer_present=True,
            )
        clean_title = repaired_run.title
        if resolved_question is not None and re.search(r"\bcase\.[a-zA-Z0-9._-]+\b", clean_title):
            clean_title = f"Decision Replay: {_short_question_title(resolved_question)}"
        if (
            linked_eval_id != repaired_run.linked_evaluation_id
            or blind_spots != repaired_run.blind_spots
            or clean_title != repaired_run.title
        ):
            repaired_run = replace(
                repaired_run,
                title=clean_title,
                linked_evaluation_id=linked_eval_id,
                blind_spots=blind_spots,
            )

        path_ids = self._path_to_node(repaired_run.node_map(), repaired_run.active_node_id)
        return ReplayRunContext(
            run=repaired_run,
            question=resolved_question,
            linked_answer_text=answer.text if answer is not None else None,
            linked_total_score=completed_eval.total_score if completed_eval is not None else None,
            linked_maximum_score=completed_eval.maximum_score if completed_eval is not None else None,
            linked_evaluation_status=evaluation.status.value if evaluation is not None else None,
            active_path_ids=path_ids,
        )

    @staticmethod
    def _repair_tree_links(run: ReplayRun) -> ReplayRun:
        """Guarantee parent_id & depth are populated from options[].target_node_id even on older cached runs."""
        by_id = {n.id: n for n in run.nodes}
        if run.root_node_id not in by_id:
            return run
        parent_of: dict[str, str | None] = {run.root_node_id: None}
        depth_of: dict[str, int] = {run.root_node_id: 0}
        queue = [run.root_node_id]
        seen = {run.root_node_id}
        while queue:
            current_id = queue.pop(0)
            current = by_id[current_id]
            for opt in current.options:
                target = opt.target_node_id
                if target in by_id and target not in seen:
                    seen.add(target)
                    parent_of[target] = current_id
                    depth_of[target] = depth_of[current_id] + 1
                    queue.append(target)

        changed = False
        repaired_nodes: list[ReplayTreeNode] = []
        for node in run.nodes:
            expected_parent = parent_of.get(node.id, node.parent_id)
            expected_depth = depth_of.get(node.id, node.depth)
            if node.parent_id != expected_parent or node.depth != expected_depth:
                changed = True
                repaired_nodes.append(
                    replace(node, parent_id=expected_parent, depth=expected_depth)
                )
            else:
                repaired_nodes.append(node)

        if not changed:
            return run
        visited = list(run.visited_node_ids)
        repaired_map = {n.id: n for n in repaired_nodes}
        active_path = DecisionReplayService._path_to_node(repaired_map, run.active_node_id)
        for pid in active_path:
            if pid not in visited:
                visited.append(pid)
        return replace(
            run,
            nodes=tuple(repaired_nodes),
            visited_node_ids=tuple(visited),
        )

    def _resolve_rubric(self, question: Question | None) -> object | None:
        if question is None or self._content_repo is None:
            return None
        try:
            return self._content_repo.get_rubric(question.rubric_ref)
        except Exception:
            return None

    def _collect_readonly_eval_notes(
        self,
        answer_ref: AnswerRevisionRef,
        *,
        question: Question | None = None,
    ) -> tuple[str, ...]:
        if self._evaluation_repo is None:
            return ()
        evaluation = self._evaluation_repo.get_latest_evaluation_for_answer(answer_ref)
        if evaluation is None or evaluation.status is not EvaluationStatus.COMPLETED:
            return ()
        crit_meta: dict[str, tuple[str, int]] = {}
        rubric = self._resolve_rubric(question)
        if rubric is not None:
            for crit in getattr(rubric, "criteria", ()):
                max_s = max((int(lv.score) for lv in getattr(crit, "levels", ())), default=2)
                crit_meta[str(crit.id)] = (str(crit.criterion_type), max_s)
        notes: list[str] = []
        for check in evaluation.criterion_checks:
            cid = str(check.criterion_id)
            ctype, max_s = crit_meta.get(cid, ("criterion", 2))
            quotes = "; ".join(f'"{ev.quote}"' for ev in check.evidence[:2]) if check.evidence else "none"
            score_repr = (
                "unresolved (score=null, not zero)"
                if check.score is None
                else f"{check.score}/{max_s}"
            )
            extra = (
                f" unresolved_reason={check.unresolved_reason};"
                if check.unresolved_reason
                else ""
            )
            detail = (check.explanation or "").replace("\u2192", " sang ")
            notes.append(
                f"{cid} ({ctype}): status={check.status.value}; score={score_repr};{extra} "
                f"evidence={quotes}; note={detail}"
            )
        return tuple(notes)

    @staticmethod
    def _path_to_node(by_id: dict[str, ReplayTreeNode], target_id: str) -> tuple[str, ...]:
        path: list[str] = []
        seen: set[str] = set()
        cursor: str | None = target_id
        while cursor is not None and cursor in by_id and cursor not in seen:
            seen.add(cursor)
            path.append(cursor)
            cursor = by_id[cursor].parent_id
        path.reverse()
        return tuple(path)

    def _find_latest_run_for_answer(
        self,
        owner_token_hash: str,
        session_id: SessionId,
        answer_ref: AnswerRevisionRef,
    ) -> ReplayRun | None:
        for run in self._replay_repo.list_replay_runs_by_owner(owner_token_hash):
            if (
                run.linked_session_id == session_id
                and run.linked_answer_ref == answer_ref
            ):
                return run
        return None


__all__ = [
    "AnswerReplayAvailability",
    "DecisionReplayError",
    "DecisionReplayService",
    "EligibleAnswerReplay",
    "InvalidReplayChoiceError",
    "MAX_CUSTOM_BRANCHES_PER_RUN",
    "MAX_CUSTOM_PROPOSAL_LENGTH",
    "ReplayEvaluationInProgressError",
    "ReplayRunContext",
    "ReplayRunForbiddenError",
    "ReplayRunNotFoundError",
    "ScenarioNotFoundError",
    "derive_replay_blind_spots",
]
