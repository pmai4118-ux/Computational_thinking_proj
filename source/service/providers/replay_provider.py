"""AI & Fixture Decision Replay simulators with multi-depth quote anchoring and 22-case grounding."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from source.Model.decision_replay import (
    ReplayAnswerAlignment,
    ReplayDecisionStage,
    ReplayInvariantCheck,
    ReplayOptionBranch,
    ReplayTraceStep,
    ReplayTreeNode,
)
from source.Model.question import Question
from source.Model.repositories.interfaces import RepositoryError, RequestBudgetRepository
from source.Model.repositories.request_budget import RequestBudget
from source.config import GeminiLimits
from source.service.prompts.replay_prompt import REPLAY_PROMPT_VERSION, ReplayPromptBuilder
from source.service.providers.antigravity_provider import (
    AntigravityProvider,
    AntigravityProviderError,
    DEFAULT_ANTIGRAVITY_EXECUTABLE,
    DEFAULT_ANTIGRAVITY_MODEL,
    DEFAULT_ANTIGRAVITY_TIMEOUT_SECONDS,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
)
from source.service.providers.interfaces import ProviderErrorKind, ProviderFailureError

MAX_PREBUILT_DEPTH = 3
MAX_PREBUILT_NODES = 16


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

_GROUNDING_TEXT_VI: dict[str, str] = {
    "Read-heavy 100:1 workload.": "Tải đọc cao tỷ lệ 100:1 so với ghi.",
    "Shared Redis and PostgreSQL.": "Nhiều instance dùng chung cụm Redis và PostgreSQL.",
    "TTL bounds maximum staleness.": "TTL giới hạn thời gian tồn tại tối đa của dữ liệu cũ.",
    "Write path updates DB before invalidating cache.": "Luồng ghi cập nhật DB xong mới xóa cache.",
    "Invalidate (DEL) rather than blindly overwriting cache under concurrency.": "Xóa cache (DEL) thay vì ghi đè mù dưới tải đồng thời.",
    "Multi-worker FastAPI behind Load Balancer.": "Nhiều worker FastAPI chạy phía sau Load Balancer.",
    "Shared Redis instance.": "Dùng chung một cụm Redis tập trung.",
    "Total accepted requests per key per window <= limit.": "Tổng số request được chấp nhận mỗi khóa trong cửa sổ thời gian không vượt hạn mức.",
    "Centralized atomic Redis operations (Lua / ZSET / INCR).": "Thao tác Redis tập trung nguyên tử (Lua / ZSET / INCR).",
    "100:1 read/write ratio.": "Tỷ lệ đọc/ghi là 100:1.",
    "PostgreSQL + Redis cache.": "Kết hợp PostgreSQL và Redis cache.",
    "Each short_code maps to at most one target URL.": "Mỗi short_code chỉ ánh xạ tới tối đa một URL đích.",
    "Base62 encoding or DB UNIQUE constraint + collision retry.": "Mã hóa Base62 hoặc ràng buộc UNIQUE tại DB kèm thử lại khi va chạm.",
    "SQLAlchemy ORM with relational DB.": "Sử dụng SQLAlchemy ORM trên cơ sở dữ liệu quan hệ.",
    "List endpoint returning parent + child fields.": "Endpoint danh sách trả về bản ghi cha kèm dữ liệu quan hệ con.",
    "Query count stays O(1) independent of page size N.": "Số câu truy vấn giữ hằng số O(1) không phụ thuộc kích thước trang N.",
    "selectinload / joinedload eager loading.": "Nạp trước dữ liệu quan hệ bằng Eager Loading (selectinload / joinedload).",
    "PostgreSQL shared across workers.": "Các worker dùng chung một cơ sở dữ liệu PostgreSQL.",
    "At most one booking succeeds per seat.": "Mỗi ghế chỉ có tối đa một lượt đặt chỗ thành công.",
    "Trade-off between FOR UPDATE contention and optimistic version retry.": "Đánh đổi giữa tranh chấp khóa FOR UPDATE và chi phí retry cột version.",
    "PostgreSQL + Kafka/RabbitMQ.": "Hệ thống gồm PostgreSQL và Kafka/RabbitMQ.",
    "No distributed 2PC.": "Không dùng giao dịch phân tán hai pha (2PC).",
    "Committed orders always produce an outbox event; rolled-back orders never do.": "Đơn đã commit luôn có sự kiện outbox; đơn rollback không bao giờ phát sự kiện.",
    "Transactional Outbox table + asynchronous relay.": "Bảng Transactional Outbox kết hợp tiến trình relay bất đồng bộ.",
    "SQLAlchemy connection pool.": "Sử dụng SQLAlchemy connection pool giới hạn kích thước.",
    "External HTTP dependency.": "Phụ thuộc lời gọi HTTP sang dịch vụ đối tác bên ngoài.",
    "DB connections are held only for DB work, never across external network I/O.": "Chỉ giữ kết nối DB cho thao tác SQL ngắn, không giữ qua I/O mạng bên ngoài.",
    "Shorten transaction scope.": "Thu hẹp phạm vi giữ kết nối và transaction DB.",
    "Millions of rows in PostgreSQL.": "Bảng PostgreSQL chứa hàng triệu dòng dữ liệu.",
    "Live inserts during scrolling.": "Có bản ghi mới liên tục chèn vào trong lúc người dùng cuộn trang.",
    "No duplicate items across consecutive cursor pages during concurrent inserts.": "Không xuất hiện bản ghi trùng lặp giữa hai trang liên tiếp khi chèn đồng thời.",
    "Composite keyset tuple comparison + index.": "So sánh con trỏ bộ đôi (composite keyset) kết hợp chỉ mục ghép.",
    "30s LB timeout.": "Load Balancer có giới hạn timeout HTTP 30 giây.",
    "45s heavy export job.": "Tác vụ xuất dữ liệu nặng tốn khoảng 45 giây xử lý.",
    "HTTP handler responds within ms; failed jobs bounded by max retries -> DLQ.": "HTTP phản hồi trong vài mili-giây; job lỗi bị giới hạn số lần retry trước khi sang DLQ.",
    "202 Accepted + status endpoint.": "Phản hồi HTTP 202 Accepted kèm endpoint tra cứu trạng thái.",
}


def _grounding_vi(text: str) -> str:
    mapped = _GROUNDING_TEXT_VI.get(text.strip())
    if mapped is not None:
        return mapped
    return _strip_arrows(text, is_en=False)


def _resolve_case_title(question: Question, *, is_en: bool = False) -> str:
    qid = str(question.id)
    title_map = _CASE_TITLES_EN if is_en else _CASE_TITLES_VI
    for prefix, label in title_map.items():
        if qid.startswith(prefix):
            return label
    clean_prompt = _strip_arrows(question.prompt, is_en=is_en)
    clean_prompt = re.sub(r"\bcase\.[a-zA-Z0-9._-]+\b", "", clean_prompt).strip()
    if len(clean_prompt) <= 72:
        return clean_prompt
    cut = clean_prompt[:69]
    ws = cut.rfind(" ")
    if ws >= 28:
        cut = cut[:ws]
    return f"{cut.rstrip(' ,;:-')}..."


def _strip_arrows(text: str, *, is_en: bool = False) -> str:
    """Replace arrow glyphs unsupported by Be Vietnam Pro with natural connectors."""
    if not text:
        return text
    if is_en:
        cleaned = text.replace("\u2194", " and vice versa ")
        cleaned = cleaned.replace("\u2192", " to ")
        cleaned = re.sub(r"\s*->\s*", " to ", cleaned)
    else:
        cleaned = text.replace("\u2194", " và chiều ngược lại ")
        cleaned = cleaned.replace("\u2192", " sang ")
        cleaned = re.sub(r"\s*->\s*", " sang ", cleaned)
    cleaned = re.sub(r" {2,}", " ", cleaned)
    return cleaned.strip()


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GeneratedTraceStepDTO(_StrictModel):
    actor: str = Field(min_length=1)
    event: str = Field(min_length=1)
    state_after: str | None = None
    time_label: str | None = None


class GeneratedInvariantDTO(_StrictModel):
    name: str = Field(min_length=1)
    status: Literal["preserved", "warning", "broken", "uncertain"]
    detail: str = Field(min_length=1)
    category: Literal["safety", "operational"] = "safety"


class GeneratedOptionDTO(_StrictModel):
    option_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    action_summary: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)


class GeneratedNodeDTO(_StrictModel):
    id: str = Field(min_length=1)
    parent_id: str | None = None
    branch_label: str = Field(min_length=1)
    depth: int = Field(ge=0, le=MAX_PREBUILT_DEPTH)
    origin: Literal["answer_start", "prebuilt_branch"]
    answer_alignment: ReplayAnswerAlignment
    title: str = Field(min_length=1)
    situation: str = Field(min_length=1)
    consequence_summary: str = Field(min_length=1)
    system_impact: str = Field(min_length=1)
    tradeoff_note: str = Field(min_length=1)
    answer_quote: str | None = None
    decision_stage: ReplayDecisionStage | None = None
    criterion_id: str | None = None
    assumptions_used: list[str] = Field(default_factory=list)
    state_delta: str = ""
    trace_steps: list[GeneratedTraceStepDTO] = Field(default_factory=list)
    is_terminal: bool = False
    invariants: list[GeneratedInvariantDTO] = Field(default_factory=list)
    comparison_note: str | None = None
    options: list[GeneratedOptionDTO] = Field(default_factory=list)


class GeneratedTreeResponseDTO(_StrictModel):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    root_node_id: str = Field(min_length=1)
    nodes: list[GeneratedNodeDTO] = Field(min_length=2, max_length=MAX_PREBUILT_NODES)


class GeneratedCustomBranchResponseDTO(_StrictModel):
    branch_label: str = Field(min_length=1)
    title: str = Field(min_length=1)
    situation: str = Field(min_length=1)
    consequence_summary: str = Field(min_length=1)
    system_impact: str = Field(min_length=1)
    tradeoff_note: str = Field(min_length=1)
    assumptions_used: list[str] = Field(default_factory=list)
    state_delta: str = ""
    trace_steps: list[GeneratedTraceStepDTO] = Field(min_length=1)
    invariants: list[GeneratedInvariantDTO] = Field(min_length=1)
    comparison_note: str = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class ReplayTreeGenerationResult:
    title: str
    summary: str
    root_node_id: str
    nodes: tuple[ReplayTreeNode, ...]
    prompt_version: str
    model_id: str | None = None
    demo_mode_label: str | None = None


@dataclass(frozen=True, slots=True)
class CustomBranchGenerationResult:
    node: ReplayTreeNode
    option: ReplayOptionBranch
    model_id: str | None = None


class ReplaySimulator(Protocol):
    """Service-layer contract for generating branching Decision Replay trees."""

    def generate_initial_tree(
        self,
        *,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...] = (),
    ) -> ReplayTreeGenerationResult: ...

    def simulate_custom_branch(
        self,
        *,
        question: Question,
        parent_node: ReplayTreeNode,
        path_titles: tuple[str, ...],
        answer_text: str | None,
        user_proposal: str,
        new_node_id: str,
        new_option_id: str,
    ) -> CustomBranchGenerationResult: ...


def validate_and_anchor_tree(
    raw: GeneratedTreeResponseDTO,
    *,
    answer_text: str | None,
    now: datetime | None = None,
    is_en: bool = False,
) -> tuple[str, tuple[ReplayTreeNode, ...]]:
    """Validate acyclic bounded tree topology and enforce multi-depth exact-quote anchoring."""
    timestamp = now or datetime.now(UTC)
    by_id: dict[str, GeneratedNodeDTO] = {}
    for item in raw.nodes:
        if item.id in by_id:
            raise ValueError(f"Duplicate replay node id '{item.id}'.")
        by_id[item.id] = item

    if raw.root_node_id not in by_id:
        raise ValueError(f"root_node_id '{raw.root_node_id}' does not exist in nodes.")
    root = by_id[raw.root_node_id]
    if root.parent_id is not None or root.depth != 0:
        raise ValueError("Root node must have parent_id=None and depth=0.")

    # Verify strict acyclic tree topology & derive canonical parent_id and depth from edges.
    state: dict[str, int] = {}
    computed_parent: dict[str, str | None] = {raw.root_node_id: None}
    computed_depth: dict[str, int] = {raw.root_node_id: 0}

    def dfs(node_id: str, expected_depth: int) -> None:
        state[node_id] = 1
        node = by_id[node_id]
        if expected_depth > MAX_PREBUILT_DEPTH:
            raise ValueError(f"Node '{node_id}' exceeds max prebuilt depth {MAX_PREBUILT_DEPTH}.")
        if node.is_terminal:
            if node.options:
                raise ValueError(f"Terminal node '{node_id}' must not expose further options.")
            if not node.invariants:
                raise ValueError(f"Terminal node '{node_id}' must include invariant outcomes.")
        else:
            if not node.options:
                raise ValueError(f"Non-terminal node '{node_id}' must provide at least one option.")
            seen_opts: set[str] = set()
            for opt in node.options:
                if opt.option_id in seen_opts:
                    raise ValueError(f"Duplicate option '{opt.option_id}' on node '{node_id}'.")
                seen_opts.add(opt.option_id)
                if opt.target_node_id not in by_id:
                    raise ValueError(
                        f"Option '{opt.option_id}' points to missing node '{opt.target_node_id}'."
                    )
                if opt.target_node_id == raw.root_node_id:
                    raise ValueError("Cycle detected: option targets root node.")
                if state.get(opt.target_node_id) == 1:
                    raise ValueError(f"Cycle detected in replay tree at '{opt.target_node_id}'.")
                if opt.target_node_id in computed_parent:
                    raise ValueError(
                        f"Node '{opt.target_node_id}' has multiple parents; strict tree required."
                    )
                computed_parent[opt.target_node_id] = node_id
                computed_depth[opt.target_node_id] = expected_depth + 1
                dfs(opt.target_node_id, expected_depth + 1)
        state[node_id] = 2

    dfs(raw.root_node_id, 0)

    anchored_nodes: list[ReplayTreeNode] = []
    for item in raw.nodes:
        if item.id not in state:
            continue
        alignment: str = item.answer_alignment
        quote = item.answer_quote
        quote_start: int | None = None
        quote_end: int | None = None
        situation = _strip_arrows(item.situation, is_en=is_en)

        # Multi-depth exact substring verification across depth 0..MAX_PREBUILT_DEPTH.
        if alignment in ("matched_from_answer", "partial_from_answer"):
            if answer_text and quote and quote.strip():
                idx = answer_text.find(quote)
                if idx == -1:
                    trimmed = quote.strip()
                    idx = answer_text.find(trimmed)
                    if idx != -1:
                        quote = trimmed
                if idx != -1 and quote is not None:
                    quote_start = idx
                    quote_end = idx + len(quote)
                else:
                    alignment = "unspecified"
                    quote = None
                    if is_en:
                        if "unspecified" not in situation.lower():
                            situation = (
                                "The original answer left this step unspecified; avoiding speculation. "
                                + situation
                            )
                    elif "chưa xác định" not in situation.lower():
                        situation = (
                            "Bài làm gốc chưa xác định rõ bước này, không suy đoán hệ quả chắc chắn. "
                            + situation
                        )
            else:
                alignment = "unspecified"
                quote = None
                if computed_depth[item.id] > 0:
                    if is_en and "unspecified" not in situation.lower():
                        situation = (
                            "The original answer left this step unspecified; avoiding speculation. "
                            + situation
                        )
                    elif not is_en and "chưa xác định" not in situation.lower():
                        situation = (
                            "Bài làm gốc chưa xác định rõ bước này, không suy đoán hệ quả chắc chắn. "
                            + situation
                        )
        else:
            quote = None

        anchored_nodes.append(
            ReplayTreeNode(
                id=item.id,
                parent_id=computed_parent[item.id],
                branch_label=_strip_arrows(item.branch_label, is_en=is_en),
                depth=computed_depth[item.id],
                origin=item.origin,
                answer_alignment=alignment,
                title=_strip_arrows(item.title, is_en=is_en),
                situation=situation,
                consequence_summary=_strip_arrows(item.consequence_summary, is_en=is_en),
                system_impact=_strip_arrows(item.system_impact, is_en=is_en),
                tradeoff_note=_strip_arrows(item.tradeoff_note, is_en=is_en),
                answer_quote=quote,
                answer_quote_start=quote_start,
                answer_quote_end=quote_end,
                decision_stage=item.decision_stage,
                criterion_id=item.criterion_id,
                assumptions_used=tuple(_strip_arrows(a, is_en=is_en) for a in item.assumptions_used),
                state_delta=_strip_arrows(item.state_delta, is_en=is_en),
                trace_steps=tuple(
                    ReplayTraceStep(
                        actor=_strip_arrows(s.actor, is_en=is_en),
                        event=_strip_arrows(s.event, is_en=is_en),
                        state_after=_strip_arrows(s.state_after, is_en=is_en) if s.state_after else None,
                        time_label=_strip_arrows(s.time_label, is_en=is_en) if s.time_label else None,
                    )
                    for s in item.trace_steps
                ),
                is_terminal=item.is_terminal,
                invariants=tuple(
                    ReplayInvariantCheck(
                        name=_strip_arrows(inv.name, is_en=is_en),
                        status=inv.status,
                        detail=_strip_arrows(inv.detail, is_en=is_en),
                        category=inv.category,
                    )
                    for inv in item.invariants
                ),
                comparison_note=_strip_arrows(item.comparison_note, is_en=is_en) if item.comparison_note else None,
                options=tuple(
                    ReplayOptionBranch(
                        option_id=o.option_id,
                        label=_strip_arrows(o.label, is_en=is_en),
                        action_summary=_strip_arrows(o.action_summary, is_en=is_en),
                        target_node_id=o.target_node_id,
                    )
                    for o in item.options
                ),
                created_at=timestamp,
            )
        )
    return raw.root_node_id, tuple(anchored_nodes)


def _find_exact_quote_match(answer_text: str | None, patterns: tuple[str, ...]) -> str | None:
    """Return an exact verbatim snippet from answer_text matching one of the cues, or None."""
    if not answer_text or not answer_text.strip():
        return None
    lower = answer_text.lower()
    if any(cue in lower for cue in ("tệp đính kèm", "file đính kèm", "link ngoài", "liên kết ngoài")):
        return None
    for pat in patterns:
        match = re.search(pat, answer_text, flags=re.IGNORECASE)
        if match:
            start = max(0, answer_text.rfind("\n", 0, match.start()) + 1)
            end = answer_text.find("\n", match.end())
            if end == -1:
                end = len(answer_text)
            snippet = answer_text[start:end].strip()
            if snippet and len(snippet) <= 240 and snippet in answer_text:
                return snippet
            exact = answer_text[match.start() : match.end()]
            if exact:
                return exact
    return None


def _criterion_ids_for_question(question: Question) -> tuple[str | None, str | None, str | None]:
    """Extract (diagnosis_cid, mechanism_cid, verification_cid) from rubric or canonical case ID."""
    rubric = getattr(question, "rubric", None)
    if rubric is not None:
        criteria = getattr(rubric, "criteria", ())
        diag_cid: str | None = None
        mech_cid: str | None = None
        ver_cid: str | None = None
        for crit in criteria:
            ctype = str(getattr(crit, "criterion_type", ""))
            cid = str(crit.id)
            if ctype == "failure_analysis" and diag_cid is None:
                diag_cid = cid
            elif ctype in ("invariant_preservation", "contract_preservation", "complexity_analysis") and mech_cid is None:
                mech_cid = cid
            elif ctype == "test_design" and ver_cid is None:
                ver_cid = cid
        if diag_cid is None and len(criteria) >= 1:
            diag_cid = str(criteria[0].id)
        if mech_cid is None and len(criteria) >= 2:
            mech_cid = str(criteria[1].id)
        if ver_cid is None and len(criteria) >= 3:
            ver_cid = str(criteria[2].id)
        return diag_cid, mech_cid, ver_cid

    qid = str(question.id)
    if qid.startswith("case.c03.inventory_race"):
        return "c03.race", "c03.atomicity", "c03.concurrent_tests"
    if qid.startswith("case.c03.transfer_deadlock"):
        return "c03.q2.deadlock_cycle", "c03.q2.lock_ordering", "c03.q2.tests"
    if qid.startswith("case.bt.") and qid.endswith(".v1"):
        stem = qid[: -len(".v1")]
        return f"{stem}.c1", f"{stem}.c2", f"{stem}.c3"
    return None, None, None


def _align_branch(
    quote: str | None,
    *,
    partial: bool = False,
) -> tuple[ReplayAnswerAlignment, str | None]:
    if quote:
        return ("partial_from_answer" if partial else "matched_from_answer"), quote
    return "what_if_branch", None


@dataclass(frozen=True, slots=True)
class _CaseScenarioBlueprint:
    """Structured multi-depth specification for grounding any of the 22 cases.json scenarios."""

    title: str
    summary: str
    root_matched_title: str
    root_matched_situation: str
    root_unspecified_title: str
    root_unspecified_situation: str
    root_consequence: str
    root_state: str
    root_cues: tuple[str, ...]
    naive_cues: tuple[str, ...]
    safe_mech_cues: tuple[str, ...]
    pitfall_cues: tuple[str, ...]
    safe_verify_cues: tuple[str, ...]
    opt_naive_label: str
    opt_naive_summary: str
    naive_branch_label: str
    naive_title: str
    naive_situation: str
    naive_consequence: str
    naive_impact: str
    naive_tradeoff: str
    naive_state: str
    naive_trace: tuple[tuple[str, str, str, str], ...]
    naive_safety_detail: str
    naive_op_name: str
    naive_op_detail: str
    opt_mech_label: str
    opt_mech_summary: str
    mech_branch_label: str
    mech_title: str
    mech_situation: str
    mech_consequence: str
    mech_impact: str
    mech_tradeoff: str
    mech_state: str
    mech_trace: tuple[tuple[str, str, str, str], ...]
    opt_pitfall_label: str
    opt_pitfall_summary: str
    pitfall_branch_label: str
    pitfall_title: str
    pitfall_situation: str
    pitfall_consequence: str
    pitfall_impact: str
    pitfall_tradeoff: str
    pitfall_state: str
    pitfall_trace: tuple[tuple[str, str, str, str], ...]
    pitfall_safety_status: Literal["preserved", "warning", "broken", "uncertain"]
    pitfall_safety_detail: str
    pitfall_op_name: str
    pitfall_op_status: Literal["preserved", "warning", "broken", "uncertain"]
    pitfall_op_detail: str
    opt_safe_label: str
    opt_safe_summary: str
    safe_branch_label: str
    safe_title: str
    safe_situation: str
    safe_consequence: str
    safe_impact: str
    safe_tradeoff: str
    safe_state: str
    safe_trace: tuple[tuple[str, str, str, str], ...]
    safe_safety_detail: str
    safe_op_name: str
    safe_op_detail: str


class FixtureReplaySimulator:
    """Deterministic offline simulator producing rich multi-depth Replay trees for all 22 cases."""

    DEMO_LABEL = "Mô phỏng mẫu (Fixture — không gọi AI)"
    DEMO_LABEL_EN = "Sample simulation (Fixture — no AI call)"

    def generate_initial_tree(
        self,
        *,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...] = (),
    ) -> ReplayTreeGenerationResult:
        qid = str(question.id)
        is_en = question.language == "en"
        if is_en:
            if qid.startswith("case.c03.inventory_race"):
                raw = self._build_inventory_race_tree_en(question, answer_text)
            elif qid.startswith("case.c03.transfer_deadlock"):
                raw = self._build_transfer_deadlock_tree_en(question, answer_text)
            else:
                raw = self._build_english_case_tree(question, answer_text)
        elif qid.startswith("case.c03.inventory_race"):
            raw = self._build_inventory_race_tree(question, answer_text, evaluation_notes)
        elif qid.startswith("case.c03.transfer_deadlock"):
            raw = self._build_transfer_deadlock_tree(question, answer_text, evaluation_notes)
        elif "idempotent_payment_webhook" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._webhook_blueprint())
        elif "cache_aside_invalidation" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._cache_aside_blueprint())
        elif "rate_limiter_api_gateway" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._rate_limiter_blueprint())
        elif "url_shortener_collision" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._url_shortener_blueprint())
        elif "n_plus_one_orm_query" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._n_plus_one_blueprint())
        elif "optimistic_vs_pessimistic_lock" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._seat_locking_blueprint())
        elif "outbox_pattern_consistency" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._outbox_blueprint())
        elif "db_connection_pool_exhaustion" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._pool_exhaustion_blueprint())
        elif "cursor_vs_offset_pagination" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._cursor_pagination_blueprint())
        elif "async_job_queue_retry" in qid:
            raw = self._build_from_blueprint(question, answer_text, self._async_queue_blueprint())
        else:
            raw = self._build_generic_grounded_tree(question, answer_text)

        root_id, nodes = validate_and_anchor_tree(raw, answer_text=answer_text, is_en=is_en)
        return ReplayTreeGenerationResult(
            title=_strip_arrows(raw.title, is_en=is_en),
            summary=_strip_arrows(raw.summary, is_en=is_en),
            root_node_id=root_id,
            nodes=nodes,
            prompt_version=REPLAY_PROMPT_VERSION,
            model_id="fixture-replay-v2",
            demo_mode_label=self.DEMO_LABEL_EN if is_en else self.DEMO_LABEL,
        )

    def simulate_custom_branch(
        self,
        *,
        question: Question,
        parent_node: ReplayTreeNode,
        path_titles: tuple[str, ...],
        answer_text: str | None,
        user_proposal: str,
        new_node_id: str,
        new_option_id: str,
    ) -> CustomBranchGenerationResult:
        del path_titles, answer_text
        proposal = user_proposal.strip()
        lower = proposal.lower()
        is_en = question.language == "en"
        if is_en:
            return self._simulate_custom_branch_en(
                question=question,
                parent_node=parent_node,
                proposal=proposal,
                lower=lower,
                new_node_id=new_node_id,
                new_option_id=new_option_id,
            )
        assumptions = tuple(
            _grounding_vi(a)
            for a in (
                question.replay_grounding.environment_assumptions
                if question.replay_grounding
                else ("Hệ thống nhiều instance dùng chung một cơ sở dữ liệu PostgreSQL.",)
            )
        )
        invariants_src = tuple(
            _grounding_vi(inv)
            for inv in (
                question.replay_grounding.core_invariants
                if question.replay_grounding
                else ("Bảo toàn tính đúng dữ liệu dưới tải đồng thời.", "Rollback toàn vẹn khi gặp lỗi.")
            )
        )

        _negated_vi = any(
            neg in lower
            for neg in (
                "không cần transaction",
                "không cần dùng transaction",
                "không dùng transaction",
                "khong can transaction",
                "khong can dung transaction",
                "khong dung transaction",
                "bỏ transaction",
                "bỏ qua transaction",
                "bo transaction",
                "bo qua transaction",
                "bỏ rollback",
                "bỏ qua rollback",
                "bo rollback",
                "bo qua rollback",
                "không cần khóa",
                "không cần dùng khóa",
                "khong can khoa",
                "khong can dung khoa",
                "không cần lock",
                "khong can lock",
                "em không biết",
                "tôi không biết",
                "em khong biet",
                "toi khong biet",
            )
        )
        if not _negated_vi and any(k in lower for k in ("redis", "redlock", "distributed lock", "etcd", "zookeeper", "lua")):
            title = "Thử nhánh tự đề xuất: Đồng bộ qua Redis / Khóa phân tán"
            state_delta = "Khóa hoặc bộ đếm tại Redis có TTL trước khi chạm DB; rủi ro hết TTL nếu tác vụ chậm"
            trace = (
                ReplayTraceStep("Request 1", "Thực thi nguyên tử hoặc xin khóa key=lock:resource với TTL = 5s thành công.", "lock_holder = Req 1", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Đến song song, thấy khóa đang bận nên chờ retry hoặc nhận mã giới hạn tải.", "Req 2 đợi hoặc trả 429", "t = 5ms (song song)"),
                ReplayTraceStep("GC / Mạng chậm", "Nếu Req 1 bị treo quá 5s, khóa TTL tự hết hạn trong khi giao dịch DB cũ chưa kịp commit.", "Hai luồng có thể cùng vào DB nếu thiếu chốt chặn tại DB", "t = 5100ms"),
                ReplayTraceStep("PostgreSQL", "Cần giữ điều kiện nguyên tử và chung 1 transaction ở DB để bảo đảm rollback khi bước sau lỗi.", "Phụ thuộc lớp bảo vệ tại DB", "t = 5150ms"),
            )
            impact = "Giảm xung đột sớm trước khi chạm DB, nhưng khóa TTL bên ngoài không tự bảo đảm tính nguyên tử khi ghi DB thất bại."
            tradeoff = "Thêm phụ thuộc Redis và rủi ro hết hạn lease sớm; vẫn nên giữ ràng buộc nguyên tử tại PostgreSQL làm chốt bảo vệ cuối."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=f"Dữ liệu: {inv}",
                        status="uncertain" if idx == 0 else ("broken" if "rollback" in inv.lower() and "transaction" not in lower else "uncertain"),
                        detail="Phụ thuộc thời hạn TTL trên Redis và việc vẫn giữ ranh giới transaction tại PostgreSQL.",
                        category="safety",
                    )
                    for idx, inv in enumerate(invariants_src)
                ),
                ReplayInvariantCheck(
                    name="Vận hành: Độ phức tạp hạ tầng và rủi ro hết hạn khóa TTL",
                    status="warning",
                    detail="Phụ thuộc kết nối Redis và đồng bộ thời gian; nếu Redis gián đoạn hoặc lease hết hạn sớm sẽ cần chốt chặn tại DB.",
                    category="operational",
                ),
            )
            comparison = "Nhánh tự đề xuất khắc phục được khóa RAM cục bộ giữa nhiều instance, nhưng phát sinh rủi ro hết TTL và vẫn cần ranh giới transaction tại DB."
        elif not _negated_vi and any(k in lower for k in ("version", "optimistic", "cas", "compare-and-swap")):
            title = "Thử nhánh tự đề xuất: Optimistic Locking (cột version kèm retry)"
            state_delta = "Req 1 nâng version từ 1 lên 2 (1 dòng); Req 2 kiểm tra version 1 nhận 0 dòng cập nhật"
            trace = (
                ReplayTraceStep("Request 1 & 2", "Cùng đọc dòng hiện tại với version = 1 (không giữ khóa dòng lúc đọc).", "version = 1", "t = 0ms (song song)"),
                ReplayTraceStep("Request 1", "Chạy UPDATE ... SET version = version + 1 WHERE id = ? AND version = 1 trong cùng transaction.", "affected_rows = 1, version = 2", "t = 8ms"),
                ReplayTraceStep("Request 2", "Chạy UPDATE cùng điều kiện version = 1 nhưng version đã lên 2 nên nhận affected_rows = 0.", "Xung đột được phát hiện, không ghi đè", "t = 12ms"),
                ReplayTraceStep("Ứng dụng", "Req 2 nhận xung đột và đọc lại trạng thái mới hoặc retry có giới hạn.", "Dữ liệu nhất quán", "t = 18ms"),
            )
            impact = "Không giữ khóa dòng từ lúc đọc như SELECT FOR UPDATE; vẫn ngăn ghi đè mất cập nhật."
            tradeoff = "Phải kiểm tra affected_rows == 1 và giới hạn số lần retry; khi tranh chấp quá nóng trên cùng 1 bản ghi sẽ tốn nhiều vòng thử lại."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=f"Dữ liệu: {inv}",
                        status="preserved" if ("rollback" not in inv.lower() or "transaction" in lower or "rollback" in lower) else "uncertain",
                        detail="Cột version ngăn ghi đè đồng thời; gom các bước ghi phụ thuộc trong cùng transaction để rollback trọn vẹn.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Vận hành: Tỷ lệ xung đột và chi phí retry trên bản ghi nóng",
                    status="warning",
                    detail="Giảm thời gian giữ khóa nhưng nhiều request song song sẽ nhận 0 dòng cập nhật và cần backoff có giới hạn.",
                    category="operational",
                ),
            )
            comparison = "Optimistic Locking là đánh đổi hợp lệ khi tỷ lệ xung đột thấp hoặc trung bình, miễn giữ chung 1 transaction cho các thao tác cần rollback."
        elif not _negated_vi and any(k in lower for k in ("order by", "for update", "where stock", "unique", "outbox", "transaction", "rollback", "min(", "lock_timeout", "nowait", "selectinload")):
            title = "Thử nhánh tự đề xuất: Bảo vệ nguyên tử ngay tại tầng dữ liệu dùng chung"
            state_delta = "PostgreSQL tuần tự hóa hoặc kiểm tra ràng buộc nguyên tử trong cùng 1 transaction ngắn gọn"
            trace = (
                ReplayTraceStep("Request 1", "Mở transaction ngắn, áp dụng khóa/ràng buộc nguyên tử ngay tại PostgreSQL.", "Bản ghi được bảo vệ an toàn", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Đến đồng thời, chờ khóa ngắn hoặc nhận kết quả kiểm tra ràng buộc mới nhất.", "Không ghi đè sai lệch", "t = 3ms (song song)"),
                ReplayTraceStep("PostgreSQL", "Nếu bước ghi phụ thuộc bị lỗi thì tự động rollback toàn bộ transaction; không gọi API mạng chậm trong lúc giữ khóa.", "Bất biến được giữ nguyên", "t = 12ms"),
            )
            impact = "Bảo vệ đúng bất biến ngay tại nguồn dữ liệu chung trên mọi số lượng instance."
            tradeoff = "Mọi tác vụ chậm đặt trước COMMIT đều kéo dài thời gian giữ khóa; nên giữ transaction thuần thao tác DB kèm SET LOCAL lock_timeout."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=f"Dữ liệu: {inv}",
                        status="preserved",
                        detail="Cơ chế nguyên tử và ranh giới transaction trong phương án tự đề xuất bảo toàn bất biến này.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Vận hành: Độ rộng cửa sổ khóa và bảo vệ connection pool",
                    status="preserved" if ("lock_timeout" in lower or "nowait" in lower or "ngắn" in lower) else "warning",
                    detail="An toàn vận hành khi giữ transaction gọn và đặt SET LOCAL lock_timeout hoặc NOWAIT khi tải cao.",
                    category="operational",
                ),
            )
            comparison = "Hướng tự đề xuất bám sát ràng buộc dữ liệu dùng chung; giữ transaction gọn và cấu hình lock_timeout bảo vệ cả Dữ liệu lẫn Vận hành."
        else:
            title = "Thử nhánh tự đề xuất của bạn"
            state_delta = "Đề xuất chưa nêu đủ cơ chế nguyên tử tại nguồn dữ liệu chung hoặc ranh giới rollback"
            clean_prop = _strip_arrows(proposal[:120])
            trace = (
                ReplayTraceStep("Request 1", f"Áp dụng hướng thử nghiệm: \"{clean_prop}\".", "Bắt đầu xử lý đồng thời", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Đến song song trên instance thứ hai ngay trong lúc Request 1 đang xử lý.", "Hai luồng chạm cùng tài nguyên chia sẻ", "t = 4ms (song song)"),
                ReplayTraceStep("PostgreSQL", "Chưa có xác nhận rõ về khóa hoặc ràng buộc nguyên tử và ranh giới rollback nên kết quả còn rủi ro khi chạy đa instance.", "Trạng thái cần kiểm chứng thêm", "t = 10ms"),
            )
            impact = "Phương án chưa chốt tường minh ranh giới đồng bộ giữa các instance và cách khôi phục khi bước ghi sau bị lỗi."
            tradeoff = "Cần chỉ rõ: (1) đồng bộ đặt tại DB/Redis chia sẻ ra sao, (2) các bước ghi phụ thuộc có chung transaction rollback không."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=f"Dữ liệu: {inv}",
                        status="broken" if _negated_vi else "uncertain",
                        detail=(
                            "Phương án loại bỏ khóa/transaction tại nguồn dữ liệu chung nên làm vỡ bất biến khi chạy đồng thời."
                            if _negated_vi
                            else "Mô tả phương án tự nhập chưa đủ chi tiết về cơ chế nguyên tử và ranh giới rollback để khẳng định bảo toàn bất biến."
                        ),
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Vận hành: Rủi ro nghẽn đồng thời và xử lý quá tải",
                    status="warning",
                    detail="Chưa rõ cơ chế timeout hoặc giới hạn hàng đợi (lock_timeout / NOWAIT / backoff) khi nhiều request tranh chấp cùng lúc.",
                    category="operational",
                ),
            )
            comparison = "Bạn có thể quay về điểm rẽ trước và bổ sung rõ cơ chế khóa tại DB hoặc ranh giới transaction để so sánh kết cục cụ thể hơn."

        clean_proposal = " ".join(_strip_arrows(proposal).split())
        if len(clean_proposal) <= 64:
            short_label = clean_proposal
        else:
            cut_prop = clean_proposal[:61]
            if not clean_proposal[61].isspace():
                ws_prop = cut_prop.rfind(" ")
                if ws_prop >= 24:
                    cut_prop = cut_prop[:ws_prop]
            short_label = f"{cut_prop.rstrip(' ,;:-')}..."
        node = ReplayTreeNode(
            id=new_node_id,
            parent_id=parent_node.id,
            branch_label=f"Tự thử: {short_label}",
            depth=parent_node.depth + 1,
            origin="custom_user_branch",
            answer_alignment="what_if_branch",
            title=title,
            situation=f"Mô phỏng phương án bạn tự đề xuất tại điểm rẽ \"{parent_node.title}\": {clean_proposal}",
            consequence_summary=impact,
            system_impact=impact,
            tradeoff_note=tradeoff,
            decision_stage="mechanism",
            assumptions_used=assumptions,
            state_delta=state_delta,
            trace_steps=trace,
            is_terminal=True,
            invariants=inv_checks,
            comparison_note=comparison,
            options=(),
            user_proposal=proposal,
            created_at=datetime.now(UTC),
        )
        option = ReplayOptionBranch(
            option_id=new_option_id,
            label=f"Phương án bạn đề xuất: {short_label}",
            action_summary=clean_proposal,
            target_node_id=new_node_id,
        )
        return CustomBranchGenerationResult(
            node=node,
            option=option,
            model_id="fixture-replay-v2",
        )

    def _simulate_custom_branch_en(
        self,
        *,
        question: Question,
        parent_node: ReplayTreeNode,
        proposal: str,
        lower: str,
        new_node_id: str,
        new_option_id: str,
    ) -> CustomBranchGenerationResult:
        assumptions = tuple(
            _strip_arrows(a, is_en=True)
            for a in (
                question.replay_grounding.environment_assumptions
                if question.replay_grounding
                else ("Multiple application instances share one PostgreSQL database.",)
            )
        )
        invariants_src = tuple(
            _strip_arrows(inv, is_en=True)
            for inv in (
                question.replay_grounding.core_invariants
                if question.replay_grounding
                else ("Preserve data consistency under concurrent load.", "Roll back cleanly on errors.")
            )
        )
        clean_proposal = _strip_arrows(proposal, is_en=True)
        _negated_en = any(
            neg in lower
            for neg in (
                "no transaction",
                "without transaction",
                "skip transaction",
                "skip rollback",
                "no lock",
                "without lock",
                "do not know",
                "don't know",
                "không cần transaction",
                "không cần dùng transaction",
                "khong can transaction",
                "khong can dung transaction",
                "không cần khóa",
                "khong can khoa",
                "khong can lock",
            )
        )
        if not _negated_en and any(k in lower for k in ("redis", "redlock", "distributed lock", "etcd", "zookeeper", "lua")):
            title = "Custom branch: Distributed Lock (Redis / Redlock)"
            state_delta = "Redis TTL lock before DB update; TTL expiry or DB lock contention risks remain"
            trace = (
                ReplayTraceStep("Request 1", "Acquires distributed lock key=lock:resource with TTL = 5s.", "lock_holder = Req 1", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Arrives concurrently; lock request is rejected or retried while Req 1 runs.", "Req 2 waits or returns 429", "t = 5ms (concurrent)"),
                ReplayTraceStep("GC / Slow network", "If Req 1 pauses longer than 5s, TTL expires before the DB transaction commits.", "2 requests can touch DB concurrently without DB-level guards", "t = 5100ms"),
                ReplayTraceStep("PostgreSQL", "Requires atomic DB condition and shared transaction boundary (plus SET LOCAL lock_timeout) to guarantee rollback safety.", "Safety still depends on DB guards", "t = 5150ms"),
            )
            impact = "Reduces contention before hitting PostgreSQL, but an external TTL lease cannot guarantee DB atomicity on its own."
            tradeoff = "Adds Redis operational dependency and lease-expiry edge cases; keep atomic DB constraints as the final safety net."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=f"Data: {inv}",
                        status="warning" if "rollback" not in inv.lower() else "uncertain",
                        detail="Distributed lock limits concurrent entry but still requires DB transaction and atomic checks to uphold invariants.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Operations: Extra dependency and lock TTL management",
                    status="warning",
                    detail="Adds Redis SPOF/latency and fencing-token requirements if application workers stall longer than TTL.",
                    category="operational",
                ),
            )
            comparison = "Solves single-instance memory lock limitations, but still needs DB-level transaction boundaries and atomic predicates."
        elif not _negated_en and any(k in lower for k in ("for update", "where id", "where stock", "where balance", "optimistic", "version", "lock_timeout", "min(", "order by", "lock order", "atomic", "outbox", "idempoten", "keyset", "cursor", "unique", "redis del", "delete cache", "dlq", "transaction")):
            title = "Custom branch: Database-level synchronization and cohesive boundary"
            state_delta = "Shared DB locking or keyset/atomic predicate preserves core invariants across instances"
            trace = (
                ReplayTraceStep("Request 1", f"Applies shared store mechanism: {clean_proposal[:110]}.", "Holds DB row lock or atomic predicate", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Arrives concurrently and is serialized or keyset-filtered safely against committed state.", "Zero conflicting write or duplicate row", "t = 4ms (concurrent)"),
                ReplayTraceStep("Commit / Rollback", "Commits once all steps succeed, or rolls back cleanly on error.", "Data remains consistent", "t = 12ms"),
            )
            impact = "Enforces invariants at the shared source of truth regardless of how many app instances run."
            tradeoff = "Keep transactions brief (no external HTTP calls inside locks) and configure lock_timeout to protect connection pools."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=f"Data: {inv}",
                        status="preserved",
                        detail="Upheld by atomic constraints, keyset predicates, and transaction boundaries on the shared database.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Operations: Lock hold window and connection pool safety",
                    status="preserved" if ("lock_timeout" in lower or "nowait" in lower or "short" in lower or "keyset" in lower or "cursor" in lower) else "warning",
                    detail="Safe under load when keeping transactions DB-only and bounding wait time with SET LOCAL lock_timeout or keyset indexes.",
                    category="operational",
                ),
            )
            comparison = "Aligns directly with shared-DB guarantees; concise transactions plus index/timeout hygiene protect both safety and liveness."
        else:
            title = "Custom branch: Your proposal"
            state_delta = "Proposal does not yet specify shared-DB locking or rollback boundaries"
            trace = (
                ReplayTraceStep("Request 1", f"Applies custom approach: \"{clean_proposal[:120]}\".", "Starts concurrent execution", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Arrives concurrently on a second instance while Request 1 is still active.", "Both workers reach shared state", "t = 4ms (concurrent)"),
                ReplayTraceStep("PostgreSQL", "Without explicit shared-DB locks and transaction boundaries, race risks remain under multi-instance concurrency.", "Requires stronger guarantees", "t = 10ms"),
            )
            impact = "Does not explicitly isolate concurrent writers or guarantee rollback across failures."
            tradeoff = "Clarify (1) how shared DB synchronization is enforced and (2) which writes share the same transaction."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=f"Data: {inv}",
                        status="broken" if _negated_en else "uncertain",
                        detail=(
                            "Explicitly omitting shared locks or transaction boundaries breaks this invariant under concurrency."
                            if _negated_en
                            else "Proposal lacks explicit shared locking and rollback boundaries to verify this invariant."
                        ),
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Operations: Concurrency contention and timeout handling",
                    status="warning",
                    detail="No explicit queueing or timeout guard (lock_timeout / NOWAIT) specified under concurrent bursts.",
                    category="operational",
                ),
            )
            comparison = "Rewind to the parent split point and specify explicit DB locks or atomic predicates to compare outcomes."

        short_label = clean_proposal if len(clean_proposal) <= 64 else f"{clean_proposal[:61]}..."
        node = ReplayTreeNode(
            id=new_node_id,
            parent_id=parent_node.id,
            branch_label=f"Custom: {short_label}",
            depth=parent_node.depth + 1,
            origin="custom_user_branch",
            answer_alignment="what_if_branch",
            title=title,
            situation=f"Simulating your proposed approach at \"{parent_node.title}\": {clean_proposal}",
            consequence_summary=impact,
            system_impact=impact,
            tradeoff_note=tradeoff,
            decision_stage="mechanism",
            assumptions_used=assumptions,
            state_delta=state_delta,
            trace_steps=trace,
            is_terminal=True,
            invariants=inv_checks,
            comparison_note=comparison,
            options=(),
            user_proposal=proposal,
            created_at=datetime.now(UTC),
        )
        option = ReplayOptionBranch(
            option_id=new_option_id,
            label=f"Your proposal: {short_label}",
            action_summary=clean_proposal,
            target_node_id=new_node_id,
        )
        return CustomBranchGenerationResult(
            node=node,
            option=option,
            model_id="fixture-replay-v2",
        )

    def _build_inventory_race_tree(
        self,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...] = (),
    ) -> GeneratedTreeResponseDTO:
        del evaluation_notes
        diag_cid, mech_cid, ver_cid = _criterion_ids_for_question(question)
        assumptions = [
            _strip_arrows(a)
            for a in (
                question.replay_grounding.environment_assumptions
                if question.replay_grounding
                else ["2 instance ứng dụng dùng chung 1 PostgreSQL (Read Committed), stock ban đầu = 1."]
            )
        ]
        local_quote = _find_exact_quote_match(
            answer_text, (r"khóa cục bộ", r"threading\.lock", r"synchronized", r"lock trong ram", r"trong python")
        )
        atomic_quote = _find_exact_quote_match(
            answer_text, (r"where\s+stock\s*>=\s*1", r"update\s+inventory", r"atomic", r"cập nhật có điều kiện")
        )
        pessimistic_quote = _find_exact_quote_match(
            answer_text, (r"for\s+update", r"khóa dòng", r"pessimistic")
        )
        split_tx_quote = _find_exact_quote_match(
            answer_text, (r"tách\s+2\s+transaction", r"hai\s+transaction\s+riêng", r"commit\s+trước\s+rồi")
        )
        same_tx_quote = _find_exact_quote_match(
            answer_text, (r"cùng\s+một\s+transaction", r"cùng\s+1\s+transaction", r"chung\s+1\s+transaction", r"rollback")
        )
        any_db_quote = atomic_quote or pessimistic_quote or same_tx_quote

        if local_quote:
            root_alignment: ReplayAnswerAlignment = "matched_from_answer"
            root_quote: str | None = local_quote
            root_title = "Điểm xuất phát từ bài làm: Đồng bộ cục bộ ở tầng ứng dụng"
            root_situation = (
                "Bài làm của bạn hướng tới khóa cục bộ hoặc đọc trước rồi ghi sau ở từng instance ứng dụng. "
                "Khi triển khai từ 2 instance trở lên, mỗi tiến trình có RAM riêng nên hai request vẫn đồng thời chạm DB."
            )
            root_state = "Ban đầu: stock = 1 trên PostgreSQL, 2 request đến 2 instance khác nhau"
            root_trace = [
                GeneratedTraceStepDTO(time_label="t = 0ms", actor="Instance A (Req 1)", event="Xin khóa cục bộ trên RAM A thành công và đọc stock từ DB.", state_after="Req 1 thấy stock = 1"),
                GeneratedTraceStepDTO(time_label="t = 3ms (song song)", actor="Instance B (Req 2)", event="Xin khóa cục bộ trên RAM B cũng thành công (không chia sẻ với A) và đọc stock.", state_after="Req 2 cũng thấy stock = 1"),
                GeneratedTraceStepDTO(time_label="t = 6ms", actor="Điểm rẽ quyết định", event="Cả hai instance đều tin còn hàng và chuẩn bị trừ tồn kho.", state_after="Nguy cơ tạo 2 đơn, stock tụt xuống -1"),
            ]
        elif any_db_quote:
            root_alignment = "matched_from_answer"
            root_quote = any_db_quote
            root_title = "Điểm xuất phát từ bài làm: Đưa đồng bộ về tầng cơ sở dữ liệu"
            root_situation = (
                "Bài làm của bạn đã nhắc tới cơ chế đồng bộ và transaction ở DB dùng chung. "
                "Hãy chọn từng hướng cài đặt bên dưới để quan sát diễn biến chi tiết và đánh đổi khi bước tạo đơn gặp lỗi."
            )
            root_state = "Ban đầu: stock = 1, 2 request chạy đồng thời vào PostgreSQL Read Committed"
            root_trace = [
                GeneratedTraceStepDTO(time_label="t = 0ms", actor="Hệ thống", event="Sản phẩm X còn đúng stock = 1 trong bảng inventory.", state_after="stock = 1, orders = 0"),
                GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="Instance A & B", event="Request 1 và Request 2 gửi lệnh mua gần như cùng lúc tới cùng PostgreSQL.", state_after="Cần khóa hoặc cập nhật nguyên tử kèm ranh giới rollback"),
            ]
        else:
            root_alignment = "unspecified"
            root_quote = None
            root_title = "Điểm xuất phát: Bài làm chưa xác định rõ cơ chế khóa đa instance"
            root_situation = (
                "Bài làm gốc chưa nói rõ cơ chế đồng bộ giữa nhiều instance hoặc thiếu chi tiết cụ thể (không tự suy đoán bạn chọn sai). "
                "Hãy chọn một trong 3 hướng kỹ thuật bên dưới để quan sát hệ thống chạy từng bước ra sao."
            )
            root_state = "Ban đầu: stock = 1, 2 request chạy đồng thời qua 2 instance ứng dụng"
            root_trace = [
                GeneratedTraceStepDTO(time_label="t = 0ms", actor="Hệ thống", event="Kho còn đúng stock = 1 cho sản phẩm X.", state_after="stock = 1, orders = 0"),
                GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="Instance A & B", event="Request 1 và Request 2 đến song song; chưa chốt cơ chế ngăn đọc-kiểm-tra-ghi chéo.", state_after="Chọn nhánh bên dưới để mô phỏng"),
            ]

        naive_align, naive_q = _align_branch(local_quote)
        atomic_align, atomic_q = _align_branch(atomic_quote)
        pess_align, pess_q = _align_branch(pessimistic_quote)
        split_align, split_q = _align_branch(split_tx_quote, partial=True)
        same_tx_align, same_tx_q = _align_branch(same_tx_quote)

        return GeneratedTreeResponseDTO(
            title="Decision Replay: Tranh chấp tồn kho khi chỉ còn 1 sản phẩm",
            summary="Mô phỏng từng bước diễn biến hai request mua hàng đồng thời trên nhiều instance dùng chung PostgreSQL.",
            root_node_id="root",
            nodes=[
                GeneratedNodeDTO(
                    id="root",
                    parent_id=None,
                    branch_label="Xuất phát từ bài làm",
                    depth=0,
                    origin="answer_start",
                    answer_alignment=root_alignment,
                    answer_quote=root_quote,
                    decision_stage="diagnosis",
                    criterion_id=diag_cid,
                    title=root_title,
                    situation=root_situation,
                    consequence_summary="Tại thời điểm stock = 1, lựa chọn nơi đặt khóa và ranh giới transaction quyết định liệu kho có bị âm hay mất hàng khi tạo đơn lỗi.",
                    system_impact="Chưa rẽ nhánh mô phỏng; hãy chọn hướng thiết kế bên dưới hoặc tự đề xuất nhánh khác.",
                    tradeoff_note="Mỗi chiến lược khóa đều có đánh đổi giữa độ dài giữ khóa, số lượt round-trip và mức độ an toàn rollback.",
                    assumptions_used=assumptions,
                    state_delta=root_state,
                    trace_steps=root_trace,
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_app_check",
                            label="Đọc SELECT stock rồi kiểm tra if stock >= 1 ở ứng dụng (hoặc khóa RAM từng instance)",
                            action_summary="Tách bước đọc tồn kho và bước trừ kho; không khóa dòng tại PostgreSQL.",
                            target_node_id="n_app_race",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_atomic_update",
                            label="Dùng UPDATE ... SET stock = stock - 1 WHERE stock >= 1 và kiểm tra affected rows",
                            action_summary="Đẩy điều kiện kiểm tra và trừ kho vào một câu SQL nguyên tử trên PostgreSQL.",
                            target_node_id="n_atomic_tx_choice",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_pessimistic_lock",
                            label="Mở transaction và dùng SELECT stock ... FOR UPDATE khóa dòng trước khi cập nhật",
                            action_summary="Khóa bi quan cấp dòng từ bước đọc rồi mới trừ kho và tạo đơn.",
                            target_node_id="n_pessimistic_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_app_race",
                    parent_id="root",
                    branch_label="Đọc trước ở app / khóa RAM cục bộ",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=naive_align,
                    answer_quote=naive_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Kết cục: Vỡ bất biến tồn kho do Check-Then-Act giữa 2 instance",
                    situation="Hai request chạy qua 2 instance ứng dụng độc lập, cùng thực hiện SELECT trước khi một bên kịp ghi xuống DB.",
                    consequence_summary="Cả hai request đều đọc thấy stock = 1, vượt qua lệnh if ở ứng dụng và cùng trừ kho xuống -1, tạo ra 2 đơn thành công cho 1 sản phẩm.",
                    system_impact="Bán vượt tồn kho (overselling), dữ liệu kho âm và phải xử lý hủy đơn thủ công sau đó.",
                    tradeoff_note="Nhanh và dễ viết trên máy cá nhân 1 luồng nhưng sụp đổ ngay khi chạy đa tiến trình hoặc nhiều container.",
                    assumptions_used=assumptions,
                    state_delta="stock giảm từ 1 xuống 0 rồi -1 · orders tăng từ 0 lên 2",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Instance A)", event="SELECT stock FROM inventory WHERE id=X (không khóa dòng), đọc được 1.", state_after="stock = 1, orders = 0, lock = không"),
                        GeneratedTraceStepDTO(time_label="t = 3ms (song song)", actor="Request 2 (Instance B)", event="Đến song song, chạy SELECT stock (Read Committed không chặn đọc), cũng đọc được 1.", state_after="stock = 1, orders = 0, lock = không"),
                        GeneratedTraceStepDTO(time_label="t = 8ms", actor="Request 1 (Instance A)", event="Vượt điều kiện if stock >= 1, chạy UPDATE stock = stock - 1 và INSERT order #1 rồi COMMIT & nhả khóa.", state_after="stock = 0, orders = 1, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 11ms (song song)", actor="Request 2 (Instance B)", event="Đã vượt if từ trước, tiếp tục UPDATE stock = stock - 1 và INSERT order #2 rồi COMMIT.", state_after="stock = -1, orders = 2, trạng thái = VỠ"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Tối đa chỉ 1 đơn hàng thành công", status="broken", detail="Cả 2 đơn đều được ghi nhận vì 2 instance cùng đọc snapshot stock = 1."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không âm kho (stock >= 0)", status="broken", detail="Tồn kho rơi xuống -1 sau khi Request 2 trừ tiếp."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Rollback toàn vẹn khi ghi đơn lỗi", status="broken", detail="Không có ranh giới transaction đồng bộ giữa kiểm tra, trừ kho và tạo đơn."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Tránh phát sinh đơn vượt kho phải hoàn tiền", status="broken", detail="Phát sinh đơn lỗi overselling phải bồi hoàn và hủy đơn thủ công sau sự cố."),
                    ],
                    comparison_note="Nhánh này minh họa trực tiếp lý do khóa trong RAM hoặc SELECT rồi UPDATE tách rời thất bại dưới tải đồng thời nhiều instance.",
                ),
                GeneratedNodeDTO(
                    id="n_atomic_tx_choice",
                    parent_id="root",
                    branch_label="UPDATE nguyên tử WHERE stock >= 1",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=atomic_align,
                    answer_quote=atomic_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Điểm rẽ tiếp theo: Ranh giới Transaction giữa trừ kho và tạo đơn",
                    situation="Lệnh UPDATE ... WHERE stock >= 1 đã chặn được hai request cùng trừ kho ngay trong 1 round-trip với khóa nhẹ FOR NO KEY UPDATE. Tuy nhiên bước INSERT vào bảng orders có thể lỗi ràng buộc hoặc rớt kết nối.",
                    consequence_summary="Tồn kho đã được khóa ở bước UPDATE; quyết định tiếp theo là đặt INSERT orders trong cùng transaction gọn hay tách ra 2 transaction riêng.",
                    system_impact="Nếu đặt sai ranh giới transaction (hoặc chèn tác vụ chậm vào trong transaction trước khi COMMIT), hệ thống sẽ mất hàng hoặc nghẽn lock tương ứng.",
                    tradeoff_note="So với SELECT FOR UPDATE cùng giữ transaction gọn: UPDATE WHERE giảm 1 round-trip mạng và lấy khóa FOR NO KEY UPDATE thay vì FOR UPDATE.",
                    assumptions_used=assumptions,
                    state_delta="Req 1 giữ khóa dòng nhẹ FOR NO KEY UPDATE tại UPDATE (stock từ 1 về 0, rowcount = 1)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1", event="Chạy UPDATE inventory SET stock = stock - 1 WHERE id=X AND stock >= 1.", state_after="Khóa FOR NO KEY UPDATE, stock tạm = 0, rowcount = 1"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (song song)", actor="Request 2 (Instance B)", event="Đến cùng lúc, chạy lệnh UPDATE tương tự và chờ mở khóa (nếu đặt SET LOCAL lock_timeout sẽ fail-fast khi chờ quá lâu).", state_after="Request 2 đang chờ khóa"),
                        GeneratedTraceStepDTO(time_label="t = 8ms", actor="Điểm rẽ", event="Bước tiếp theo là INSERT vào bảng orders (có thể phát sinh lỗi DB hoặc constraint).", state_after="Chọn ranh giới transaction bên dưới"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_split_tx",
                            label="COMMIT lệnh trừ kho trước, rồi mở transaction thứ 2 để INSERT orders",
                            action_summary="Tách cập nhật tồn kho và tạo đơn hàng thành hai transaction độc lập.",
                            target_node_id="n_split_tx_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_same_tx_verify",
                            label="Gom UPDATE tồn kho + INSERT orders trong cùng 1 transaction gọn, kiểm tra rowcount == 1",
                            action_summary="Giữ nguyên tử cả hai thao tác trên cùng kết nối DB; không gọi tác vụ chậm bên trong transaction.",
                            target_node_id="n_atomic_same_tx_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_split_tx_leaf",
                    parent_id="n_atomic_tx_choice",
                    branch_label="Tách 2 transaction riêng",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment=split_align,
                    answer_quote=split_q,
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Kết cục: Mất tồn kho (Lost Inventory) khi INSERT orders thất bại",
                    situation="Transaction 1 trừ stock từ 1 xuống 0 và COMMIT thành công. Ngay sau đó Transaction 2 chạy INSERT orders gặp lỗi ràng buộc và bị hủy.",
                    consequence_summary="Tồn kho vẫn về 0 không âm, nhưng sản phẩm đã mất dấu mà không tạo được đơn nào vì Transaction 1 không thể rollback lại nữa.",
                    system_impact="Sai lệch giữa số hàng thật trong kho và bảng orders, khách hàng khác cũng thấy hết hàng oan.",
                    tradeoff_note="Mỗi transaction ngắn hơn một chút nhưng đánh mất hoàn toàn tính nguyên tử của nghiệp vụ đặt hàng.",
                    assumptions_used=assumptions,
                    state_delta="stock từ 1 về 0 (đã commit) · orders = 0 (INSERT lỗi)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Tx 1)", event="Lấy khóa dòng và chạy UPDATE stock = 0 WHERE stock >= 1, sau đó COMMIT & nhả khóa sớm.", state_after="stock = 0, orders = 0, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (song song)", actor="Request 2", event="Đến song song, kiểm tra WHERE stock >= 1 thấy stock = 0 nên không có dòng nào được cập nhật; kết thúc transaction và trả về hết hàng.", state_after="stock = 0, orders = 0, rowcount = 0"),
                        GeneratedTraceStepDTO(time_label="t = 9ms", actor="Request 1 (Tx 2)", event="Mở Tx 2 để INSERT INTO orders nhưng gặp lỗi ràng buộc nên ROLLBACK chỉ áp dụng cho Tx 2.", state_after="stock = 0, orders = 0, trạng thái = MẤT HÀNG"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Tối đa chỉ 1 đơn hàng thành công", status="preserved", detail="Không tạo quá 1 đơn, nhưng thực tế tạo 0 đơn dù còn hàng."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không âm kho (stock >= 0)", status="preserved", detail="Lệnh WHERE stock >= 1 giữ tồn kho không âm."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Rollback toàn vẹn khi ghi đơn lỗi", status="broken", detail="Tx 1 đã COMMIT nên không thể tự hoàn tác stock về 1 khi INSERT orders thất bại."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Khả dụng tồn kho không thất thoát oan", status="broken", detail="Hàng biến mất trên hệ thống dù chưa tạo được đơn hàng."),
                    ],
                    comparison_note="Nhánh này cho thấy dù đã chặn được âm kho ở lệnh UPDATE, việc tách transaction vẫn phá vỡ yêu cầu rollback khi tạo đơn lỗi.",
                ),
                GeneratedNodeDTO(
                    id="n_atomic_same_tx_leaf",
                    parent_id="n_atomic_tx_choice",
                    branch_label="Chung 1 transaction gọn + kiểm tra rowcount",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment=same_tx_align,
                    answer_quote=same_tx_q,
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Kết cục: Bảo toàn trọn vẹn bất biến với cửa sổ giữ khóa hẹp nhất",
                    situation="UPDATE WHERE stock >= 1 và INSERT orders nằm chung 1 transaction ngắn (không chèn gọi mạng chậm bên trong), kèm SET LOCAL lock_timeout phòng nghẽn khi quá tải.",
                    consequence_summary="Chỉ tối đa 1 request trừ kho và tạo đơn thành công; request thứ 2 nhận rowcount = 0. Nếu INSERT lỗi, PostgreSQL tự rollback khôi phục stock = 1.",
                    system_impact="Đáp ứng đồng thời 3 bất biến dữ liệu và giữ cửa sổ lock hẹp (1 round-trip lấy khóa nhẹ FOR NO KEY UPDATE).",
                    tradeoff_note="Cần kiểm tra rowcount == 1 để trả hết hàng; tuyệt đối tránh đặt tác vụ chậm trước COMMIT và nên cấu hình SET LOCAL lock_timeout.",
                    assumptions_used=assumptions,
                    state_delta="Thành công: stock từ 1 về 0, orders từ 0 lên 1 · Lỗi INSERT: rollback về stock = 1 · Thời gian lock ~5ms",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Tx 1)", event="BEGIN; SET LOCAL lock_timeout = '500ms'; lấy khóa nhẹ FOR NO KEY UPDATE và chạy UPDATE stock = stock - 1 WHERE stock >= 1 (rowcount = 1).", state_after="stock = 0 (chưa commit), orders = 0, lock = Tx 1"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="Request 2 (Tx 2)", event="Đến song song trên Instance B, chạy lệnh UPDATE tương tự và tạm chờ khóa dòng X từ Tx 1.", state_after="stock = 1 (committed), orders = 0, lock = Tx 2 chờ (~3ms)"),
                        GeneratedTraceStepDTO(time_label="t = 5ms", actor="Request 1 (Tx 1)", event="INSERT INTO orders thành công rồi COMMIT & nhả khóa ngay (nếu INSERT lỗi sẽ ROLLBACK hoàn tác stock = 1).", state_after="stock = 0, orders = 1, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 6ms", actor="Request 2 (Tx 2)", event="Nhận khóa, PostgreSQL kiểm tra lại WHERE stock >= 1 trên bản ghi vừa commit (0): không có dòng nào được cập nhật; kết thúc transaction và trả về hết hàng.", state_after="stock = 0, orders = 1, rowcount = 0"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Tối đa chỉ 1 đơn hàng thành công", status="preserved", detail="Chỉ giao dịch nhận affected_rows = 1 mới tiến tới INSERT orders."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không âm kho (stock >= 0)", status="preserved", detail="Điều kiện WHERE stock >= 1 được PostgreSQL đánh giá lại sau khi Tx 1 commit."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Rollback toàn vẹn khi ghi đơn lỗi", status="preserved", detail="UPDATE và INSERT nằm chung 1 transaction nên lỗi INSERT tự hoàn tác stock = 1."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Cửa sổ giữ khóa hẹp và bảo vệ pool kết nối", status="preserved", detail="Giảm 1 round-trip so với SELECT FOR UPDATE, dùng khóa nhẹ FOR NO KEY UPDATE kèm lock_timeout."),
                    ],
                    comparison_note="Khi cả hai đều giữ transaction gọn, Atomic Conditional UPDATE tối ưu hơn SELECT ... FOR UPDATE nhờ bớt 1 round-trip và lấy khóa nhẹ FOR NO KEY UPDATE.",
                ),
                GeneratedNodeDTO(
                    id="n_pessimistic_leaf",
                    parent_id="root",
                    branch_label="SELECT ... FOR UPDATE trong 1 transaction",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=pess_align,
                    answer_quote=pess_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Kết cục: Pessimistic Lock (SELECT ... FOR UPDATE) — An toàn dữ liệu nhưng cửa sổ khóa rộng hơn",
                    situation="Giao dịch chạy SELECT stock ... FOR UPDATE rồi kiểm tra ở ứng dụng, sau đó mới gửi UPDATE và INSERT orders trong cùng 1 transaction.",
                    consequence_summary="Nếu transaction giữ ngắn gọn chỉ gồm các lệnh SQL thì an toàn dữ liệu; nhưng vì tách đọc và ghi làm 2 round-trip nên dễ vô tình nhét thêm xử lý chậm giữa SELECT và COMMIT.",
                    system_impact="Dữ liệu chính xác; nhưng khóa FOR UPDATE mạnh hơn (chặn cả FOR KEY SHARE khi bảng con kiểm tra khóa ngoại) và rộng hơn 1 round-trip so với Atomic UPDATE.",
                    tradeoff_note="Tác vụ chậm đặt trong transaction khiến mọi loại lock đều giữ khóa gây nghẽn; nên đặt SET LOCAL lock_timeout hoặc NOWAIT.",
                    assumptions_used=assumptions,
                    state_delta="2 round-trips (SELECT FOR UPDATE sang App sang UPDATE/INSERT rồi COMMIT) · Mức khóa: FOR UPDATE",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Tx 1)", event="BEGIN, lấy khóa mạnh SELECT stock ... FOR UPDATE (round-trip 1, chặn cả kiểm tra khóa ngoại FOR KEY SHARE).", state_after="stock = 1, orders = 0, lock = Tx 1 (FOR UPDATE)"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (song song)", actor="Request 2 (Instance B)", event="Đến song song, bị chặn chờ khóa ngay tại SELECT ... FOR UPDATE; thiếu lock_timeout sẽ giữ kết nối chờ.", state_after="stock = 1, orders = 0, lock = Tx 2 chờ"),
                        GeneratedTraceStepDTO(time_label="t = 12ms", actor="Request 1 (Tx 1)", event="Round-trip 2: gửi UPDATE stock = 0 và INSERT order #1 rồi COMMIT & nhả khóa.", state_after="stock = 0, orders = 1, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 14ms", actor="Request 2 (Instance B)", event="Nhận khóa, đọc thấy stock = 0 nên không cập nhật dữ liệu; kết thúc transaction và trả về hết hàng.", state_after="stock = 0, orders = 1, lock = đã nhả"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Tối đa chỉ 1 đơn hàng thành công", status="preserved", detail="SELECT FOR UPDATE tuần tự hóa các giao dịch tranh chấp trên cùng dòng."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không âm kho (stock >= 0)", status="preserved", detail="Giao dịch thứ hai đọc thấy stock = 0 sau khi giao dịch một commit."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Rollback toàn vẹn khi ghi đơn lỗi", status="preserved", detail="Mọi thao tác trừ kho và ghi đơn thuộc chung một DB transaction."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Độ rộng cửa sổ khóa (FOR UPDATE + 2 round-trips)", status="warning", detail="Tốn thêm 1 round-trip mạng, dùng khóa mạnh FOR UPDATE và dễ vướng bẫy chèn logic chậm trước COMMIT nếu thiếu lock_timeout."),
                    ],
                    comparison_note="SELECT ... FOR UPDATE bảo đảm đúng dữ liệu nhưng cần 2 round-trips và lấy khóa FOR UPDATE nặng hơn khóa FOR NO KEY UPDATE của Atomic UPDATE.",
                ),
            ],
        )

    def _build_transfer_deadlock_tree(
        self,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...] = (),
    ) -> GeneratedTreeResponseDTO:
        del evaluation_notes
        diag_cid, mech_cid, ver_cid = _criterion_ids_for_question(question)
        assumptions = [
            _strip_arrows(a)
            for a in (
                question.replay_grounding.environment_assumptions
                if question.replay_grounding
                else ["Ví 11111 = 200, Ví 22222 = 200; hai giao dịch chuyển chéo chạy song song trên PostgreSQL."]
            )
        ]
        order_quote = _find_exact_quote_match(
            answer_text, (r"order by\s+(?:wallet_id|id)", r"thứ tự khóa", r"min\(", r"lock ordering", r"tăng dần")
        )
        retry_only_quote = _find_exact_quote_match(
            answer_text, (r"chỉ\s+retry", r"thử lại khi deadlock", r"giữ nguyên thứ tự")
        )
        split_quote = _find_exact_quote_match(
            answer_text, (r"tách\s+2\s+transaction", r"hai\s+transaction\s+riêng")
        )
        full_verify_quote = _find_exact_quote_match(
            answer_text, (r"balance\s*>=", r"tổng số dư", r"song song", r"đồng thời")
        )
        deadlock_quote = _find_exact_quote_match(
            answer_text, (r"deadlock", r"11111", r"22222", r"vòng chờ", r"transaction")
        )

        if order_quote:
            root_alignment: ReplayAnswerAlignment = "matched_from_answer"
            root_quote: str | None = order_quote
            root_title = "Điểm xuất phát từ bài làm: Chuẩn hóa thứ tự khóa ví"
            root_situation = (
                "Bài làm của bạn đã hướng tới việc sắp xếp thứ tự khóa nhất quán giữa hai dòng ví. "
                "Hãy đối chiếu trực tiếp hướng này với phương án giữ nguyên thứ tự hoặc tách transaction."
            )
        elif deadlock_quote:
            root_alignment = "matched_from_answer"
            root_quote = deadlock_quote
            root_title = "Điểm xuất phát từ bài làm: Nhận diện xung đột chuyển chéo hai ví"
            root_situation = (
                "Bài làm của bạn đã nhắc tới cơ chế xung đột và transaction giữa hai giao dịch chuyển ví. "
                "Chọn các hướng thiết kế bên dưới để xem vòng chờ khóa hình thành hay bị triệt tiêu ra sao."
            )
        else:
            root_alignment = "unspecified"
            root_quote = None
            root_title = "Điểm xuất phát: Bài làm chưa xác định rõ cách sắp xếp thứ tự khóa"
            root_situation = (
                "Bài làm gốc chưa nói rõ trình tự khóa hai dòng ví hoặc cách tránh deadlock (hệ thống không suy đoán bạn chọn sai). "
                "Hãy thử các phương án kỹ thuật bên dưới để quan sát diễn biến khóa trên ví 11111 và 22222."
            )

        retry_align, retry_q = _align_branch(retry_only_quote, partial=True)
        split_align, split_q = _align_branch(split_quote, partial=True)
        order_align, order_q = _align_branch(order_quote)
        verify_align, verify_q = _align_branch(full_verify_quote if order_quote else None)

        return GeneratedTreeResponseDTO(
            title="Decision Replay: Phòng tránh Deadlock khi chuyển ví hai chiều",
            summary="Mô phỏng hai giao dịch chuyển chéo từ ví 11111 sang 22222 và từ 22222 sang 11111 chạy song song trên PostgreSQL.",
            root_node_id="root",
            nodes=[
                GeneratedNodeDTO(
                    id="root",
                    parent_id=None,
                    branch_label="Xuất phát từ bài làm",
                    depth=0,
                    origin="answer_start",
                    answer_alignment=root_alignment,
                    answer_quote=root_quote,
                    decision_stage="diagnosis",
                    criterion_id=diag_cid,
                    title=root_title,
                    situation=root_situation,
                    consequence_summary="Khi T1 cập nhật ví 11111 sang 22222 cùng lúc T2 cập nhật ví 22222 sang 11111, thứ tự xin khóa dòng quyết định hệ thống có bị vòng chờ khóa hay không.",
                    system_impact="Chọn nhánh bên dưới để xem vết khóa dòng trên PostgreSQL hoặc tự đề xuất hướng xử lý riêng.",
                    tradeoff_note="Phải cân bằng giữa tránh deadlock, giữ tính nguyên tử (tổng số dư = 400) và độ đơn giản khi retry.",
                    assumptions_used=assumptions,
                    state_delta="Ban đầu: wallet(11111) = 200, wallet(22222) = 200 · Tổng = 400",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Trạng thái ban đầu", event="Ví 11111 có 200 điểm, ví 22222 có 200 điểm.", state_after="Tổng số dư = 400"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="Request 1 (T1)", event="Chuyển 100 điểm từ ví 11111 sang ví 22222.", state_after="Bắt đầu giao dịch T1"),
                        GeneratedTraceStepDTO(time_label="t = 3ms (song song)", actor="Request 2 (T2)", event="Đồng thời chuyển 50 điểm từ ví 22222 sang ví 11111.", state_after="Bắt đầu giao dịch T2"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_keep_order_retry",
                            label="Giữ nguyên khóa ví nguồn trước rồi ví đích sau (chỉ thêm retry khi DB báo deadlock)",
                            action_summary="Không đổi thứ tự UPDATE trong SQL, để PostgreSQL tự phát hiện deadlock và abort một bên.",
                            target_node_id="n_deadlock_retry_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_split_wallet_tx",
                            label="Tách trừ ví nguồn thành Tx 1 rồi cộng ví đích ở Tx 2 để giảm thời gian giữ khóa",
                            action_summary="Mỗi câu UPDATE chạy ở một transaction riêng lẻ.",
                            target_node_id="n_split_wallet_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_lock_ordering",
                            label="Khóa trước cả hai ví theo thứ tự wallet_id tăng dần (ORDER BY wallet_id FOR UPDATE) trong 1 transaction",
                            action_summary="Mọi giao dịch luôn xin khóa min(a, b) trước rồi mới tới max(a, b).",
                            target_node_id="n_ordered_lock_choice",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_deadlock_retry_leaf",
                    parent_id="root",
                    branch_label="Giữ thứ tự nguồn sang đích + chỉ retry",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=retry_align,
                    answer_quote=retry_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Kết cục: Vẫn phát sinh Deadlock lặp lại dưới tải cao",
                    situation="T1 khóa 11111 trước, T2 khóa 22222 trước; sau đó T1 chờ 22222 còn T2 chờ 11111 tạo vòng chờ khép kín.",
                    consequence_summary="PostgreSQL phải chờ hết deadlock_timeout mới phát hiện và hủy 1 giao dịch; retry giúp cứu lỗi nhưng làm tăng độ trễ đuôi (tail latency) khi hai ví hay chuyển qua lại.",
                    system_impact="Tổng số dư vẫn bảo toàn nhờ rollback của DB, nhưng vòng chờ khóa vẫn xảy ra liên tục thay vì được ngăn từ gốc.",
                    tradeoff_note="Retry chỉ nên là lớp phòng thủ phụ cho lỗi tạm thời, không thay thế cho việc sắp xếp thứ tự khóa toàn cục.",
                    assumptions_used=assumptions,
                    state_delta="T1 giữ 11111 chờ 22222 cùng lúc T2 giữ 22222 chờ 11111 dẫn tới DB abort 1 bên",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 (11111 sang 22222)", event="UPDATE wallets ... WHERE wallet_id = 11111, giữ khóa dòng 11111.", state_after="Lock(11111) = T1"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="T2 (22222 sang 11111)", event="Đến cùng lúc, UPDATE wallets ... WHERE wallet_id = 22222, giữ khóa dòng 22222.", state_after="Lock(22222) = T2"),
                        GeneratedTraceStepDTO(time_label="t = 5ms (song song)", actor="T1 & T2", event="T1 xin khóa 22222 (bị chặn bởi T2), đồng thời T2 xin khóa 11111 (bị chặn bởi T1).", state_after="CIRCULAR WAIT (Deadlock)"),
                        GeneratedTraceStepDTO(time_label="t = 1005ms", actor="PostgreSQL", event="Hết deadlock_timeout nên hủy T2 (ERROR 40P01), T1 chạy tiếp; T2 phải thử lại từ đầu.", state_after="Phát sinh deadlock + tốn độ trễ chờ"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không phát sinh vòng chờ khóa (deadlock)", status="broken", detail="Thứ tự khóa ngược chiều giữa 11111 và 22222 vẫn liên tục gây deadlock."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Bảo toàn tổng số dư hai ví", status="preserved", detail="PostgreSQL rollback giao dịch bị hủy nên tổng vẫn là 400."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không ví nào có số dư âm", status="preserved", detail="Điều kiện balance >= amount vẫn ngăn âm số dư."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Độ trễ đuôi và áp lực retry deadlock", status="warning", detail="Chờ hết deadlock_timeout mới abort làm tăng tail latency và tái thử nhiều lần khi tải cao."),
                    ],
                    comparison_note="Retry giúp hệ thống không mất tiền nhưng chưa loại bỏ được nguyên nhân gốc rễ là vòng chờ khóa ngược chiều.",
                ),
                GeneratedNodeDTO(
                    id="n_split_wallet_leaf",
                    parent_id="root",
                    branch_label="Tách 2 transaction trừ và cộng riêng",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=split_align,
                    answer_quote=split_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Kết cục: Mất tiền giữa chừng vì vỡ tính nguyên tử Transaction",
                    situation="T1 trừ 100 điểm từ ví 11111 và COMMIT xong, nhưng gặp sự cố mạng hoặc crash trước khi chạy Tx 2 cộng 100 điểm cho ví 22222.",
                    consequence_summary="Deadlock biến mất vì mỗi lệnh chỉ khóa 1 dòng, nhưng tổng số dư hai ví tụt từ 400 xuống 300, vi phạm bất biến kế toán nghiêm trọng nhất.",
                    system_impact="Thất thoát số dư người dùng, phải đối soát thủ công để bù tiền.",
                    tradeoff_note="Không tách hai vế ghi nợ và ghi có ra 2 transaction độc lập nếu không có cơ chế bù trừ kế toán nghiêm ngặt.",
                    assumptions_used=assumptions,
                    state_delta="wallet(11111) từ 200 xuống 100 · wallet(22222) = 200 · Tổng từ 400 tụt xuống 300 (VỠ)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 (Tx 1)", event="Trừ 100 từ ví 11111 và COMMIT thành công.", state_after="11111 = 100, 22222 = 200"),
                        GeneratedTraceStepDTO(time_label="t = 6ms", actor="Ứng dụng", event="Instance crash hoặc rớt kết nối DB trước khi thực thi Tx 2 cộng 100 cho ví 22222.", state_after="Tx 2 không chạy"),
                        GeneratedTraceStepDTO(time_label="t = 10ms", actor="Hệ thống", event="Kiểm tra tổng số dư: 100 + 200 = 300, lệch so với 400 ban đầu.", state_after="MẤT 100 ĐIỂM (VỠ BẤT BIẾN)"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không phát sinh vòng chờ khóa (deadlock)", status="preserved", detail="Mỗi transaction chỉ giữ khóa 1 dòng."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Bảo toàn tổng số dư hai ví", status="broken", detail="Trừ ví nguồn đã commit nhưng cộng ví đích thất bại làm hụt 100 điểm."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không ví nào có số dư âm", status="preserved", detail="Số dư không âm nhưng tổng tiền bị thất thoát."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Chi phí đối soát và sửa dữ liệu lệch", status="broken", detail="Phải đối soát thủ công vì sổ cái mất cân bằng."),
                    ],
                    comparison_note="Nhánh này cho thấy cái giá của việc né deadlock bằng cách phá bỏ ranh giới transaction.",
                ),
                GeneratedNodeDTO(
                    id="n_ordered_lock_choice",
                    parent_id="root",
                    branch_label="Khóa theo thứ tự wallet_id tăng dần",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=order_align,
                    answer_quote=order_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Điểm rẽ tiếp theo: Kiểm tra số dư và kịch bản kiểm thử chuyển chéo",
                    situation="Cả T1 (11111 sang 22222) và T2 (22222 sang 11111) đều chạy SELECT ... WHERE wallet_id IN (11111, 22222) ORDER BY wallet_id FOR UPDATE nên luôn xin khóa 11111 trước, 22222 sau.",
                    consequence_summary="Vòng chờ khóa đã bị triệt tiêu hoàn toàn vì mọi giao dịch đi theo cùng một thứ tự khóa toàn cục.",
                    system_impact="T2 xếp hàng gọn sau T1 tại khóa dòng 11111; cần quyết định cách kiểm tra số dư và kiểm thử xác nhận.",
                    tradeoff_note="Cần chắc chắn kiểm tra số dư không âm sau khi đã khóa dòng, và chạy kiểm thử đồng thời hai chiều thay vì test tuần tự.",
                    assumptions_used=assumptions,
                    state_delta="T1 lấy khóa (11111 trước, 22222 sau); T2 đợi ở khóa 11111 (không còn vòng chờ)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 (11111 sang 22222)", event="SELECT ... WHERE wallet_id IN (11111, 22222) ORDER BY wallet_id FOR UPDATE, khóa 11111 rồi 22222.", state_after="T1 giữ cả 2 khóa theo thứ tự tăng dần"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="T2 (22222 sang 11111)", event="Cũng xin khóa theo thứ tự 11111 trước nên đứng chờ tại dòng 11111 (chưa giữ 22222).", state_after="Không có vòng chờ khóa"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_ordered_full_tx",
                            label="Kiểm tra balance >= amount sau khi khóa, cập nhật cả hai ví trong cùng 1 transaction và chạy test song song hai chiều",
                            action_summary="Hoàn tất trừ và cộng nguyên tử, rollback nếu thiếu số dư, kiểm chứng tổng số dư = 400 dưới tải song song.",
                            target_node_id="n_ordered_safe_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_ordered_skip_balance_check",
                            label="Chỉ khóa theo thứ tự nhưng kiểm tra balance trước khi mở transaction (không kiểm tra lại sau khi khóa)",
                            action_summary="Đọc balance ở ngoài transaction rồi mới khóa và trừ trực tiếp.",
                            target_node_id="n_stale_balance_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_ordered_safe_leaf",
                    parent_id="n_ordered_lock_choice",
                    branch_label="Kiểm tra số dư trong khóa + 1 transaction",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment=verify_align,
                    answer_quote=verify_q,
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Kết cục: Triệt tiêu Deadlock và bảo toàn nguyên vẹn tổng số dư",
                    situation="T1 hoàn tất chuyển 100 (11111 còn 100, 22222 lên 300) và COMMIT; T2 nhận khóa ngay sau đó, đọc số dư mới nhất và chuyển 50 (11111 lên 150, 22222 còn 250).",
                    consequence_summary="Cả hai giao dịch đều thành công sạch sẽ, không deadlock, không âm ví, tổng số dư giữ nguyên 400.",
                    system_impact="Hệ thống ổn định dưới tải chuyển chéo đồng thời giữa nhiều instance.",
                    tradeoff_note="Các cặp chuyển tiền liên quan cùng ví được tuần tự hóa trong vài mili-giây giữ khóa, đổi lại triệt tiêu hoàn toàn deadlock và sai lệch sổ cái.",
                    assumptions_used=assumptions,
                    state_delta="Sau T1: (100, 300) · Sau T2: (150, 250) · Tổng = 400 · Deadlocks = 0",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 (11111 sang 22222)", event="Lấy khóa tăng dần (11111 rồi 22222), đọc 11111 = 200 >= 100, trừ 11111 về 100, cộng 22222 lên 300 rồi COMMIT & nhả khóa.", state_after="wallet(11111) = 100, wallet(22222) = 300, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 3ms (song song)", actor="T2 (22222 sang 11111)", event="Đến song song, chờ ở khóa 11111 rồi nhận khóa, đọc 22222 = 300 >= 50, cập nhật về 150 và 250 rồi COMMIT & nhả khóa.", state_after="wallet(11111) = 150, wallet(22222) = 250, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 9ms", actor="Kết quả kỳ vọng (mô phỏng)", event="150 + 250 = 400, không ví nào âm, 0 vòng chờ deadlock phát sinh theo cơ chế khóa tăng dần.", state_after="tổng = 400, deadlocks = 0"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không phát sinh vòng chờ khóa (deadlock)", status="preserved", detail="Thứ tự khóa xác định từ ID nhỏ sang ID lớn loại bỏ hoàn toàn circular wait."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Bảo toàn tổng số dư hai ví", status="preserved", detail="Tổng trước và sau luôn bằng 400 (150 + 250)."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không ví nào có số dư âm", status="preserved", detail="Kiểm tra balance >= amount diễn ra sau khi đã giữ khóa dòng trong cùng transaction."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Tuần tự hóa gọn không nghẽn vòng chờ", status="preserved", detail="Giữ transaction gọn kèm SET LOCAL lock_timeout giúp phòng ngừa treo pool khi ví nóng."),
                    ],
                    comparison_note="Nhánh này bảo vệ đầy đủ cả 3 bất biến và cho thấy vì sao thứ tự khóa cùng kiểm tra số dư bên trong khóa phải đi liền nhau.",
                ),
                GeneratedNodeDTO(
                    id="n_stale_balance_leaf",
                    parent_id="n_ordered_lock_choice",
                    branch_label="Kiểm tra số dư ngoài transaction",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    answer_quote=None,
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Kết cục: Hết deadlock nhưng vẫn có thể bị âm số dư do đọc dữ liệu cũ",
                    situation="Hai giao dịch rút từ cùng ví 11111 (còn 200) cùng đọc balance = 200 trước khi mở khóa, rồi mới vào transaction trừ lần lượt 150 và 150.",
                    consequence_summary="Deadlock không xảy ra nhờ khóa theo thứ tự, nhưng vì kiểm tra số dư dựa trên snapshot cũ ngoài transaction nên ví bị trừ xuống -100.",
                    system_impact="Vi phạm bất biến không âm số dư dù đã xử lý đúng thứ tự khóa.",
                    tradeoff_note="Mọi kiểm tra điều kiện số dư (balance >= amount) bắt buộc phải thực hiện sau khi đã khóa dòng hoặc ngay trong điều kiện WHERE của lệnh UPDATE.",
                    assumptions_used=assumptions,
                    state_delta="wallet(11111) từ 200 xuống 50 rồi -100 (ÂM SỐ DƯ)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms (song song)", actor="T1 & T3", event="Cùng đọc balance(11111) = 200 bên ngoài transaction và thấy đủ 150.", state_after="Cả hai đều vượt if ở ứng dụng"),
                        GeneratedTraceStepDTO(time_label="t = 5ms", actor="T1", event="Khóa theo thứ tự và trừ 150 không kiểm tra lại rồi COMMIT.", state_after="wallet(11111) = 50"),
                        GeneratedTraceStepDTO(time_label="t = 7ms (song song)", actor="T3", event="Nhận khóa và trừ tiếp 150 mà không kiểm tra lại rồi COMMIT.", state_after="wallet(11111) = -100 (VỠ)"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không phát sinh vòng chờ khóa (deadlock)", status="preserved", detail="Thứ tự khóa tăng dần ngăn được deadlock."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Bảo toàn tổng số dư hai ví", status="preserved", detail="Tiền vẫn chuyển trọn vẹn trong transaction nhưng đã cho phép số dư âm trái phép."),
                        GeneratedInvariantDTO(category="safety", name="Dữ liệu: Không ví nào có số dư âm", status="broken", detail="Kiểm tra số dư ngoài khóa khiến ví bị trừ âm xuống -100."),
                        GeneratedInvariantDTO(category="operational", name="Vận hành: Toàn vẹn điều kiện nghiệp vụ trước khi ghi", status="warning", detail="Cần chuyển kiểm tra balance >= amount vào bên trong transaction đã khóa dòng."),
                    ],
                    comparison_note="Nhánh này giúp thấy rõ: ngăn deadlock mới là một nửa bài toán, kiểm tra điều kiện phải nằm bên trong vùng đã khóa.",
                ),
            ],
        )

    def _build_from_blueprint(
        self,
        question: Question,
        answer_text: str | None,
        bp: _CaseScenarioBlueprint,
    ) -> GeneratedTreeResponseDTO:
        diag_cid, mech_cid, ver_cid = _criterion_ids_for_question(question)
        grounding = question.replay_grounding
        assumptions = [
            _grounding_vi(a)
            for a in (
                grounding.environment_assumptions
                if grounding and grounding.environment_assumptions
                else ["Nhiều instance ứng dụng dùng chung hạ tầng dữ liệu dưới tải đồng thời."]
            )
        ]
        core_invariants = [
            _grounding_vi(inv)
            for inv in (
                grounding.core_invariants
                if grounding and grounding.core_invariants
                else ["Bảo toàn bất biến dữ liệu dưới tải đồng thời."]
            )
        ]

        naive_quote = _find_exact_quote_match(answer_text, bp.naive_cues)
        mech_quote = _find_exact_quote_match(answer_text, bp.safe_mech_cues)
        pitfall_quote = _find_exact_quote_match(answer_text, bp.pitfall_cues)
        verify_quote = _find_exact_quote_match(answer_text, bp.safe_verify_cues)
        root_quote = mech_quote or naive_quote or _find_exact_quote_match(answer_text, bp.root_cues)

        if root_quote:
            root_alignment: ReplayAnswerAlignment = "matched_from_answer"
            root_title = bp.root_matched_title
            root_situation = bp.root_matched_situation
        else:
            root_alignment = "unspecified"
            root_title = bp.root_unspecified_title
            root_situation = bp.root_unspecified_situation

        naive_align, naive_q = _align_branch(naive_quote)
        mech_align, mech_q = _align_branch(mech_quote)
        pitfall_align, pitfall_q = _align_branch(pitfall_quote, partial=True)
        safe_align, safe_q = _align_branch(verify_quote if mech_quote else None)
        return GeneratedTreeResponseDTO(
            title=bp.title,
            summary=bp.summary,
            root_node_id="root",
            nodes=[
                GeneratedNodeDTO(
                    id="root",
                    parent_id=None,
                    branch_label="Xuất phát từ bài làm",
                    depth=0,
                    origin="answer_start",
                    answer_alignment=root_alignment,
                    answer_quote=root_quote,
                    decision_stage="diagnosis",
                    criterion_id=diag_cid,
                    title=root_title,
                    situation=root_situation,
                    consequence_summary=bp.root_consequence,
                    system_impact="Chọn nhánh kỹ thuật bên dưới để đối chiếu diễn biến Dữ liệu và Vận hành.",
                    tradeoff_note="Mỗi hướng thiết kế đánh đổi khác nhau giữa tính nhất quán nguyên tử, độ trễ và hành vi khi lỗi.",
                    assumptions_used=assumptions,
                    state_delta=bp.root_state,
                    trace_steps=[
                        GeneratedTraceStepDTO(
                            time_label="t = 0ms",
                            actor="Bối cảnh hệ thống",
                            event=assumptions[0],
                            state_after=bp.root_state,
                        ),
                        GeneratedTraceStepDTO(
                            time_label="t = 3ms (song song)",
                            actor="Tải đồng thời",
                            event=bp.root_consequence,
                            state_after="Chọn bước quyết định bên dưới",
                        ),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_naive_path",
                            label=bp.opt_naive_label,
                            action_summary=bp.opt_naive_summary,
                            target_node_id="n_naive_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_grounded_mechanism",
                            label=bp.opt_mech_label,
                            action_summary=bp.opt_mech_summary,
                            target_node_id="n_mechanism_choice",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_naive_leaf",
                    parent_id="root",
                    branch_label=bp.naive_branch_label,
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=naive_align,
                    answer_quote=naive_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title=bp.naive_title,
                    situation=bp.naive_situation,
                    consequence_summary=bp.naive_consequence,
                    system_impact=bp.naive_impact,
                    tradeoff_note=bp.naive_tradeoff,
                    assumptions_used=assumptions,
                    state_delta=bp.naive_state,
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label=t, actor=a, event=e, state_after=s)
                        for t, a, e, s in bp.naive_trace
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(
                                category="safety",
                                name=f"Dữ liệu: {inv}",
                                status="broken",
                                detail=bp.naive_safety_detail,
                            )
                            for inv in core_invariants
                        ),
                        GeneratedInvariantDTO(
                            category="operational",
                            name=f"Vận hành: {bp.naive_op_name}",
                            status="broken",
                            detail=bp.naive_op_detail,
                        ),
                    ],
                    comparison_note="Nhánh này cho thấy vì sao xử lý rời rạc ở tầng ứng dụng bị phá vỡ dưới tải song song hoặc lỗi mạng.",
                ),
                GeneratedNodeDTO(
                    id="n_mechanism_choice",
                    parent_id="root",
                    branch_label=bp.mech_branch_label,
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=mech_align,
                    answer_quote=mech_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title=bp.mech_title,
                    situation=bp.mech_situation,
                    consequence_summary=bp.mech_consequence,
                    system_impact=bp.mech_impact,
                    tradeoff_note=bp.mech_tradeoff,
                    assumptions_used=assumptions,
                    state_delta=bp.mech_state,
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label=t, actor=a, event=e, state_after=s)
                        for t, a, e, s in bp.mech_trace
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_boundary_pitfall",
                            label=bp.opt_pitfall_label,
                            action_summary=bp.opt_pitfall_summary,
                            target_node_id="n_pitfall_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_verified_safe",
                            label=bp.opt_safe_label,
                            action_summary=bp.opt_safe_summary,
                            target_node_id="n_safe_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_pitfall_leaf",
                    parent_id="n_mechanism_choice",
                    branch_label=bp.pitfall_branch_label,
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment=pitfall_align,
                    answer_quote=pitfall_q,
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title=bp.pitfall_title,
                    situation=bp.pitfall_situation,
                    consequence_summary=bp.pitfall_consequence,
                    system_impact=bp.pitfall_impact,
                    tradeoff_note=bp.pitfall_tradeoff,
                    assumptions_used=assumptions,
                    state_delta=bp.pitfall_state,
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label=t, actor=a, event=e, state_after=s)
                        for t, a, e, s in bp.pitfall_trace
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(
                                category="safety",
                                name=f"Dữ liệu: {inv}",
                                status=bp.pitfall_safety_status if idx == len(core_invariants) - 1 else "preserved",
                                detail=bp.pitfall_safety_detail,
                            )
                            for idx, inv in enumerate(core_invariants)
                        ),
                        GeneratedInvariantDTO(
                            category="operational",
                            name=f"Vận hành: {bp.pitfall_op_name}",
                            status=bp.pitfall_op_status,
                            detail=bp.pitfall_op_detail,
                        ),
                    ],
                    comparison_note="Nhánh này minh họa bẫy ranh giới thường gặp khi đã chọn đúng hướng chính nhưng thiếu chốt chặn hoàn chỉnh.",
                ),
                GeneratedNodeDTO(
                    id="n_safe_leaf",
                    parent_id="n_mechanism_choice",
                    branch_label=bp.safe_branch_label,
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment=safe_align,
                    answer_quote=safe_q,
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title=bp.safe_title,
                    situation=bp.safe_situation,
                    consequence_summary=bp.safe_consequence,
                    system_impact=bp.safe_impact,
                    tradeoff_note=bp.safe_tradeoff,
                    assumptions_used=assumptions,
                    state_delta=bp.safe_state,
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label=t, actor=a, event=e, state_after=s)
                        for t, a, e, s in bp.safe_trace
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(
                                category="safety",
                                name=f"Dữ liệu: {inv}",
                                status="preserved",
                                detail=bp.safe_safety_detail,
                            )
                            for inv in core_invariants
                        ),
                        GeneratedInvariantDTO(
                            category="operational",
                            name=f"Vận hành: {bp.safe_op_name}",
                            status="preserved",
                            detail=bp.safe_op_detail,
                        ),
                    ],
                    comparison_note="Nhánh tham chiếu bảo toàn đầy đủ cả bất biến Dữ liệu lẫn an toàn Vận hành dưới tải đồng thời.",
                ),
            ],
        )

    @staticmethod
    def _webhook_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Xử lý Idempotent cho Webhook thanh toán trùng lặp",
            summary="Mô phỏng hai lượt gửi trùng cùng một event_id theo cơ chế at-least-once tới nhiều worker Python dùng chung PostgreSQL.",
            root_matched_title="Điểm xuất phát từ bài làm: Chống cộng tiền trùng khi nhận webhook lặp",
            root_matched_situation="Bài làm của bạn đã đề cập hướng xử lý webhook trùng lặp; hãy chọn từng nhánh để kiểm tra điều gì xảy ra khi 2 worker nhận cùng event_id một lúc.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa nêu rõ ràng buộc UNIQUE và ranh giới transaction",
            root_unspecified_situation="Bài làm gốc chưa xác định rõ cách lưu khóa idempotency cùng giao dịch cộng ví (không suy đoán bạn chọn sai). Hãy chọn một hướng thiết kế bên dưới.",
            root_consequence="Cùng một event_id đến đồng thời trên 2 worker; cần đảm bảo ví chỉ cộng đúng 1 lần và không bị kẹt trạng thái khi cộng ví lỗi.",
            root_state="Ban đầu: balance = 0, event_id = evt_99 gửi trùng 2 lần song song",
            root_cues=(r"idempoten", r"event_id", r"webhook", r"unique", r"processed_events"),
            naive_cues=(r"select\s+.*trước\s+khi\s+insert", r"kiểm tra\s+if.*rồi\s+cộng", r"check\s+in\s+memory"),
            safe_mech_cues=(r"unique", r"primary\s+key", r"on\s+conflict", r"processed_events"),
            pitfall_cues=(r"tách\s+transaction", r"ghi\s+event\s+trước\s+commit", r"trả\s+500"),
            safe_verify_cues=(r"cùng\s+.*transaction", r"same\s+transaction", r"200", r"rollback"),
            opt_naive_label="Chạy SELECT kiểm tra event_id chưa tồn tại ở ứng dụng rồi mới UPDATE cộng ví",
            opt_naive_summary="Kiểm tra tồn tại không nguyên tử trước khi ghi trên 2 worker song song.",
            naive_branch_label="SELECT kiểm tra trước ở ứng dụng",
            naive_title="Kết cục: Cộng tiền ví 2 lần do tranh chấp đọc trước khi chèn",
            naive_situation="Hai worker cùng chạy SELECT processed_events thấy chưa có evt_99 và đều đi tiếp vào bước cộng tiền.",
            naive_consequence="Khách hàng bị cộng tiền gấp đôi cho cùng một giao dịch thanh toán.",
            naive_impact="Thất thoát tài chính trực tiếp và sai lệch đối soát với cổng thanh toán.",
            naive_tradeoff="Chỉ đúng khi webhook gửi tuần tự cách xa nhau; thất bại ngay khi mạng retry song song.",
            naive_state="balance tăng từ 0 lên 200 (sai lệch gấp đôi) · 2 bản ghi xử lý",
            naive_trace=(
                ("t = 0ms", "Worker A", "SELECT event_id = evt_99 không thấy bản ghi.", "Worker A vượt kiểm tra"),
                ("t = 2ms (song song)", "Worker B", "SELECT event_id = evt_99 cũng không thấy bản ghi trước khi A commit.", "Worker B cũng vượt kiểm tra"),
                ("t = 9ms", "PostgreSQL", "Cả hai worker cùng UPDATE balance = balance + 100 và COMMIT.", "balance = 200 (CỘNG TRÙNG)"),
            ),
            naive_safety_detail="Kiểm tra SELECT ở ứng dụng không khóa sự kiện nên cả hai worker cùng cộng ví.",
            naive_op_name="Chi phí đối soát và thu hồi giao dịch cộng trùng",
            naive_op_detail="Phát sinh bút toán trùng phải tra soát và điều chỉnh thủ công.",
            opt_mech_label="Tạo bảng processed_events có ràng buộc UNIQUE(event_id) tại PostgreSQL",
            opt_mech_summary="Dùng ràng buộc khóa duy nhất ở DB để chặn tuyệt đối lần chèn thứ hai.",
            mech_branch_label="Ràng buộc UNIQUE(event_id) tại DB",
            mech_title="Điểm rẽ tiếp theo: Ranh giới Transaction với bước cộng ví và mã HTTP trả về",
            mech_situation="PostgreSQL chỉ cho phép đúng 1 lệnh INSERT evt_99 thành công nhờ UNIQUE constraint. Cần quyết định ranh giới transaction với lệnh UPDATE ví và mã phản hồi cho bản sao.",
            mech_consequence="Nếu tách rời INSERT evt_99 và UPDATE ví (hoặc trả mã 5xx khi gặp trùng), hệ thống sẽ mất tiền của khách hoặc bị bão retry.",
            mech_impact="Worker thứ hai bị chặn tại UNIQUE index ngay ở tầng cơ sở dữ liệu.",
            mech_tradeoff="Cần gom chung 1 transaction để rollback nếu cộng ví lỗi, đồng thời trả HTTP 200 OK khi phát hiện trùng.",
            mech_state="Worker A giữ khóa UNIQUE cho evt_99; Worker B chờ kết quả commit của A",
            mech_trace=(
                ("t = 0ms", "Worker A", "INSERT INTO processed_events(event_id) VALUES ('evt_99').", "Giữ khóa chỉ mục UNIQUE evt_99"),
                ("t = 3ms (song song)", "Worker B", "Chạy cùng lệnh INSERT evt_99 và tạm chờ khóa chỉ mục từ Worker A.", "Worker B đợi kết quả Tx của A"),
            ),
            opt_pitfall_label="COMMIT bản ghi processed_events trước rồi mới mở transaction riêng để cộng ví (hoặc trả 409/500 khi trùng)",
            opt_pitfall_summary="Tách rời dấu vết sự kiện khỏi thao tác cập nhật số dư ví.",
            pitfall_branch_label="Tách transaction dấu vết và cộng ví",
            pitfall_title="Kết cục: Mất lượt cộng tiền khi bước UPDATE ví lỗi hoặc bão retry từ cổng thanh toán",
            pitfall_situation="Bảng processed_events đã commit evt_99 nhưng lệnh cộng ví sau đó thất bại; các lần retry tiếp theo bị chặn vì evt_99 đã đánh dấu xong.",
            pitfall_consequence="Khách đã trừ tiền thẻ nhưng ví không được cộng và sự kiện bị nuốt mất.",
            pitfall_impact="Vi phạm tính nguyên tử giữa sổ sự kiện và số dư ví.",
            pitfall_tradeoff="Tách transaction làm đứt gãy khả năng tự khôi phục qua cơ chế at-least-once của nhà cung cấp.",
            pitfall_state="processed_events có evt_99 · balance vẫn = 0 (MẤT CẬP NHẬT)",
            pitfall_trace=(
                ("t = 0ms", "Worker A (Tx 1)", "INSERT evt_99 và COMMIT sớm trước khi cộng ví.", "evt_99 đã đánh dấu xong"),
                ("t = 6ms", "Worker A (Tx 2)", "UPDATE wallets gặp lỗi tạm thời nên thất bại.", "balance vẫn = 0"),
                ("t = 500ms", "Webhook Retry", "Gửi lại evt_99 nhưng thấy đã tồn tại nên bỏ qua vĩnh viễn.", "Khách bị thiếu số dư"),
            ),
            pitfall_safety_status="broken",
            pitfall_safety_detail="Dấu vết processed_events và số dư ví không nằm chung một ranh giới rollback.",
            pitfall_op_name="Rủi ro bão retry hoặc nuốt sự kiện thanh toán",
            pitfall_op_status="broken",
            pitfall_op_detail="Trả mã lỗi khi trùng gây retry vô ích, còn commit sớm làm mất khả năng tự phục hồi.",
            opt_safe_label="Gom INSERT evt_99 và UPDATE ví trong cùng 1 transaction; nếu trùng UNIQUE thì trả HTTP 200 OK",
            opt_safe_summary="Bảo toàn nguyên tử cả hai bảng và dừng retry an toàn khi sự kiện đã xử lý.",
            safe_branch_label="Chung 1 transaction + trả 200 OK khi trùng",
            safe_title="Kết cục: Cộng ví đúng 1 lần, tự rollback khi lỗi và dừng retry êm ái",
            safe_situation="INSERT processed_events và UPDATE wallets nằm chung 1 DB transaction; bản gửi trùng nhận lỗi UNIQUE (hoặc ON CONFLICT DO NOTHING) và trả HTTP 200 OK.",
            safe_consequence="Dù gửi trùng song song hay tuần tự, số dư chỉ tăng đúng 1 lần; nếu bước cộng ví lỗi, cả evt_99 cũng rollback để lần retry sau xử lý lại sạch sẽ.",
            safe_impact="Đạt chuẩn idempotency thực chiến cho cổng thanh toán.",
            safe_tradeoff="Cần dọn bảng processed_events định kỳ theo cửa sổ lưu giữ (ví dụ 30 ngày) để giữ chỉ mục gọn.",
            safe_state="balance tăng từ 0 lên 100 đúng 1 lần · Worker B trả 200 OK an toàn",
            safe_trace=(
                ("t = 0ms", "Worker A (Tx 1)", "BEGIN; INSERT evt_99; UPDATE wallets SET balance = balance + 100; COMMIT.", "balance = 100, evt_99 đã lưu"),
                ("t = 4ms (song song)", "Worker B (Tx 2)", "Nhận khóa chỉ mục sau khi A commit, thấy trùng UNIQUE nên bỏ qua cộng ví và trả HTTP 200 OK.", "balance giữ nguyên 100, ngừng retry"),
            ),
            safe_safety_detail="Ràng buộc UNIQUE kết hợp chung 1 transaction bảo đảm cộng ví tối đa 1 lần và rollback đồng bộ.",
            safe_op_name="Phản hồi nhanh HTTP 200 OK không gây bão retry",
            safe_op_detail="Nhà cung cấp webhook nhận mã 200 nên dừng gửi lặp, giữ tải hệ thống ổn định.",
        )

    @staticmethod
    def _cache_aside_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Redis Cache-Aside, xóa cache và chống Cache Stampede",
            summary="Mô phỏng luồng đọc 100:1 kết hợp cập nhật DB trên nhiều instance FastAPI dùng chung Redis và PostgreSQL.",
            root_matched_title="Điểm xuất phát từ bài làm: Tổ chức đồng bộ giữa Redis Cache và PostgreSQL",
            root_matched_situation="Bài làm của bạn đã nêu luồng Cache-Aside; hãy chọn các nhánh bên dưới để kiểm tra nguy cơ kẹt dữ liệu cũ và sập DB khi hot key hết hạn đồng loạt.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt thứ tự xóa cache và chống Cache Stampede",
            root_unspecified_situation="Bài làm gốc chưa nói rõ thứ tự cập nhật DB so với xóa Redis hoặc cách chặn hàng nghìn request cùng đập vào DB khi hot key hết TTL.",
            root_consequence="Khi vừa có luồng đọc tải cao vừa có luồng cập nhật giá/thông tin, thứ tự ghi cache có thể gây lệch dữ liệu kéo dài hoặc nghẽn DB.",
            root_state="Tải đọc/ghi = 100:1 · Hot key đang phục vụ hàng nghìn request/giây",
            root_cues=(r"cache", r"redis", r"ttl", r"stampede", r"del\b", r"invalidate"),
            naive_cues=(r"cập nhật cache trước", r"ghi redis trước", r"không cần ttl", r"overwrite cache"),
            safe_mech_cues=(r"del\b", r"xóa cache", r"invalidate", r"cache-aside", r"ttl"),
            pitfall_cues=(r"cùng một ttl cố định", r"không cần khóa", r"mọi request cùng query"),
            safe_verify_cues=(r"jitter", r"singleflight", r"mutex", r"lock", r"stampede"),
            opt_naive_label="Ghi đè giá trị mới trực tiếp lên Redis cùng lúc cập nhật DB (không xóa key hoặc thiếu TTL)",
            opt_naive_summary="Hai luồng ghi đồng thời tự ghi đè cache theo thứ tự mạng ngẫu nhiên.",
            naive_branch_label="Ghi đè cache trực tiếp không xóa key",
            naive_title="Kết cục: Kẹt dữ liệu cũ kéo dài do thứ tự ghi Redis ngược với PostgreSQL",
            naive_situation="Writer 1 ghi DB trước (giá = 100), Writer 2 ghi DB sau (giá = 200), nhưng gói mạng tới Redis của Writer 1 đến trễ hơn và ghi đè giá cũ 100 lên cache.",
            naive_consequence="PostgreSQL đang lưu 200 nhưng Redis phục vụ mãi giá cũ 100 cho tới khi hết hạn (hoặc vĩnh viễn nếu quên đặt TTL).",
            naive_impact="Người dùng nhìn thấy giá/trạng thái sai lệch kéo dài trên diện rộng.",
            naive_tradeoff="Ghi đè cache dưới tải đồng thời rất dễ đảo thứ tự giữa hai hệ thống lưu trữ độc lập.",
            naive_state="DB = 200 · Redis bị ghi đè ngược về 100 (STALE DATA)",
            naive_trace=(
                ("t = 0ms", "Writer 1 & 2", "Writer 1 commit DB = 100, ngay sau đó Writer 2 commit DB = 200.", "DB chuẩn = 200"),
                ("t = 5ms (song song)", "Writer 2", "Gửi SET cache = 200 tới Redis trước.", "Redis tạm = 200"),
                ("t = 9ms (trễ mạng)", "Writer 1", "Gói SET cache = 100 đến sau và ghi đè lên Redis.", "Redis kẹt giá cũ = 100"),
            ),
            naive_safety_detail="Ghi đè cache song song hoặc thiếu TTL khiến dữ liệu cũ tồn tại vượt ngưỡng cho phép.",
            naive_op_name="Độ tin cậy dữ liệu đọc trên đường nóng",
            naive_op_detail="Phải xóa cache thủ công toàn cụm khi phát hiện sai lệch giữa Redis và DB.",
            opt_mech_label="Cập nhật PostgreSQL commit xong rồi xóa key trên Redis (DEL) kèm đặt TTL giới hạn",
            opt_mech_summary="Áp dụng chuẩn Delete-on-Write để lần đọc kế tiếp nạp bản mới từ nguồn chân lý DB.",
            mech_branch_label="Commit DB trước rồi DEL Redis + TTL",
            mech_title="Điểm rẽ tiếp theo: Xử lý khi Hot Key vừa bị xóa hoặc hết hạn TTL đồng loạt",
            mech_situation="Cập nhật DB trước rồi DEL key giúp tránh ghi đè ngược. Tuy nhiên đúng lúc hot key vừa mất, 500 request đọc đồng thời cùng gặp cache miss.",
            mech_consequence="Nếu cả 500 request cùng lao thẳng xuống PostgreSQL chạy truy vấn nặng, connection pool DB sẽ nghẽn tức thì (Cache Stampede).",
            mech_impact="An toàn tính nhất quán cuối, nhưng cần giải pháp bảo vệ vận hành cho hot key.",
            mech_tradeoff="Cần thêm TTL jitter (tránh hết hạn hàng loạt) và khóa tái tạo cache (singleflight / mutex ngắn) cho hot key.",
            mech_state="DB vừa commit bản mới · Hot key vừa hết hạn trước 500 luồng đọc song song",
            mech_trace=(
                ("t = 0ms", "Writer", "COMMIT cập nhật PostgreSQL thành công rồi gọi DEL product:hot trên Redis.", "Cache trống cho hot key"),
                ("t = 2ms (song song)", "500 Readers", "Cùng kiểm tra GET product:hot và đồng loạt nhận cache miss.", "Nguy cơ 500 câu SQL đập vào DB"),
            ),
            opt_pitfall_label="Để toàn bộ request gặp cache miss tự truy vấn PostgreSQL và nạp lại Redis với TTL cố định",
            opt_pitfall_summary="Không dùng TTL jitter và không giới hạn số luồng nạp lại cache.",
            pitfall_branch_label="Mọi cache miss cùng query DB + TTL cố định",
            pitfall_title="Kết cục: Bão truy vấn (Cache Stampede) làm nghẽn PostgreSQL mỗi chu kỳ hết TTL",
            pitfall_situation="Hàng trăm request đồng thời chạy cùng một câu SQL nặng xuống PostgreSQL và đặt lại cùng mốc TTL cố định 300s.",
            pitfall_consequence="Độ trễ p99 tăng vọt và lặp lại theo chu kỳ 300s mỗi khi lô key hết hạn cùng lúc.",
            pitfall_impact="Cạn kiệt connection pool PostgreSQL dù tỷ lệ cache hit trung bình vẫn cao.",
            pitfall_tradeoff="Dữ liệu vẫn đúng nhưng hệ thống dễ gãy dưới tải đột biến trên các mục phổ biến.",
            pitfall_state="500 truy vấn trùng lặp dồn xuống DB cùng lúc · Pool DB quá tải",
            pitfall_trace=(
                ("t = 0ms (song song)", "500 Readers", "Cùng nhận cache miss và mở 500 truy vấn xuống PostgreSQL.", "Pool DB chạm trần"),
                ("t = 450ms", "PostgreSQL", "CPU tăng vọt, hàng đợi kết nối bị nghẽn làm timeout dây chuyền.", "Độ trễ p99 tăng đột biến"),
            ),
            pitfall_safety_status="preserved",
            pitfall_safety_detail="Dữ liệu không bị kẹt bản cũ nhờ TTL và cập nhật DB trước.",
            pitfall_op_name="Chống bão truy vấn Cache Stampede trên hot key",
            pitfall_op_status="broken",
            pitfall_op_detail="Thiếu singleflight lock và TTL jitter khiến DB chịu tải dồn dập khi key nóng hết hạn.",
            opt_safe_label="Kết hợp TTL có cộng nhiễu ngẫu nhiên (jitter) và khóa singleflight để chỉ 1 luồng nạp lại DB",
            opt_safe_summary="Chỉ 1 worker truy vấn DB nạp Redis khi miss, các luồng khác đợi ngắn hoặc dùng bản tạm.",
            safe_branch_label="Delete-on-Write + TTL Jitter + Singleflight",
            safe_title="Kết cục: Dữ liệu nhất quán trong giới hạn TTL và bảo vệ an toàn PostgreSQL",
            safe_situation="Khi hot key miss, 1 worker giữ khóa tái tạo ngắn để đọc PostgreSQL và SET Redis kèm TTL ngẫu nhiên (ví dụ 300s cộng trừ 30s).",
            safe_consequence="PostgreSQL chỉ nhận đúng 1 truy vấn tái tạo thay vì 500 truy vấn trùng, và các key không còn hết hạn đồng loạt.",
            safe_impact="Giữ vững cả tính đúng dữ liệu lẫn độ ổn định vận hành ở tải đọc 100:1.",
            safe_tradeoff="Cần đặt thời gian chờ khóa tái tạo rất ngắn để không chặn dây chuyền nếu worker giữ khóa gặp sự cố.",
            safe_state="Chỉ 1 câu SQL xuống DB khi miss · 499 luồng đọc lại từ Redis sau vài ms",
            safe_trace=(
                ("t = 0ms", "Reader 1", "Nhận cache miss, lấy khóa ngắn rebuild:product:hot và đọc PostgreSQL.", "1 truy vấn duy nhất xuống DB"),
                ("t = 2ms (song song)", "Readers 2..500", "Thấy đang có luồng nạp cache nên đợi vài ms rồi đọc lại từ Redis.", "DB không bị dồn tải"),
                ("t = 8ms", "Reader 1", "Ghi Redis kèm TTL có jitter (317s) và nhả khóa.", "Cache ấm trở lại an toàn"),
            ),
            safe_safety_detail="Cập nhật DB trước khi xóa cache và giới hạn độ trễ đồng bộ bằng TTL hợp lệ.",
            safe_op_name="Bảo vệ PostgreSQL trước Cache Stampede",
            safe_op_detail="Singleflight và TTL jitter giữ số truy vấn xuống DB ổn định ngay cả khi key nóng hết hạn.",
        )

    @staticmethod
    def _rate_limiter_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Giới hạn tần suất (Rate Limiter) phân tán tại API Gateway",
            summary="Mô phỏng nhiều gateway instance cùng kiểm tra hạn mức request/cửa sổ thời gian trên Redis dùng chung.",
            root_matched_title="Điểm xuất phát từ bài làm: Kiểm soát hạn mức gọi API xuyên nhiều instance",
            root_matched_situation="Bài làm của bạn đã đề cập bộ đếm giới hạn tần suất; hãy kiểm tra sự khác biệt giữa đếm tách bước và thực thi nguyên tử trên Redis.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt thao tác nguyên tử trên Redis cho bộ đếm",
            root_unspecified_situation="Bài làm gốc chưa nêu rõ cách ngăn tranh chấp giữa bước đọc số đếm và bước tăng số đếm khi nhiều gateway chạy song song.",
            root_consequence="Khi 150 request cùng một API key dồn tới 4 gateway instance cùng lúc, bộ đếm không nguyên tử sẽ cho lọt vượt ngưỡng 100 request.",
            root_state="Ngưỡng cho phép = 100 req/phút · 150 request bắn song song qua 4 instance",
            root_cues=(r"rate\s*limit", r"redis", r"sliding\s*window", r"token\s*bucket", r"lua", r"429"),
            naive_cues=(r"biến đếm trong ram", r"local memory", r"get.*rồi.*incr", r"đọc trước rồi tăng"),
            safe_mech_cues=(r"lua", r"zremrangebyscore", r"sorted\s*set", r"atomic", r"pipeline"),
            pitfall_cues=(r"không đặt expire", r"treo vô hạn", r"block khi redis chậm"),
            safe_verify_cues=(r"expire", r"ttl", r"timeout", r"429", r"retry-after"),
            opt_naive_label="Đếm trong RAM từng gateway hoặc gọi GET kiểm tra < 100 rồi mới gọi INCR tách rời",
            opt_naive_summary="Tách bước kiểm tra hạn mức và bước tăng bộ đếm thành 2 lệnh mạng riêng.",
            naive_branch_label="Đếm RAM cục bộ / GET rồi INCR rời",
            naive_title="Kết cục: Vượt ngưỡng giới hạn dưới loạt request bắn song song",
            naive_situation="Khi bộ đếm đang ở 99, 10 request trên các gateway khác nhau cùng đọc GET thấy 99 < 100 và đều được cho qua.",
            naive_consequence="Tổng request lọt qua vượt xa ngưỡng 100/phút, làm backend phía sau bị quá tải.",
            naive_impact="Mất tác dụng bảo vệ dịch vụ đích trước lưu lượng đột biến.",
            naive_tradeoff="Rẻ và đơn giản nhưng sai lệch nghiêm trọng ngay ở ranh giới chạm ngưỡng.",
            naive_state="Cho qua 109/100 request trong cùng cửa sổ (VỠ HẠN MỨC)",
            naive_trace=(
                ("t = 0ms (song song)", "Gateway 1..4", "10 request cùng gọi GET counter thấy giá trị = 99.", "Cả 10 đều vượt điều kiện < 100"),
                ("t = 4ms", "Redis", "Lần lượt nhận 10 lệnh INCR sau khi các request đã được chuyển tiếp.", "counter vọt lên 109 (> 100)"),
            ),
            naive_safety_detail="Tách đọc và tăng bộ đếm (hoặc đếm trên RAM riêng từng node) làm tổng request vượt ngưỡng.",
            naive_op_name="Bảo vệ dịch vụ đích dưới tải burst",
            naive_op_detail="Lưu lượng vượt hạn mức tràn thẳng xuống tầng xử lý nghiệp vụ.",
            opt_mech_label="Thực thi nguyên tử kiểm tra và cập nhật cửa sổ trượt ngay trong 1 Redis Lua script",
            opt_mech_summary="Gom dọn mốc cũ, đếm số lượng hiện tại và ghi nhận lượt mới thành 1 thao tác nguyên tử trên Redis.",
            mech_branch_label="Redis Lua script cửa sổ trượt nguyên tử",
            mech_title="Điểm rẽ tiếp theo: Quản lý bộ nhớ TTL của khóa đếm và hành vi khi Redis chậm",
            mech_situation="Redis thực thi Lua script tuần tự đơn luồng nên không bao giờ cho lọt quá 100 request. Tiếp theo cần chốt TTL dọn khóa và timeout kết nối Redis.",
            mech_consequence="Quên EXPIRE sẽ làm rò rỉ RAM Redis, còn thiếu socket timeout ngắn sẽ biến Redis thành điểm nghẽn toàn bộ API.",
            mech_impact="Đúng tuyệt đối về số lượng, cần hoàn thiện cấu hình vận hành.",
            mech_tradeoff="Script Lua trên Redis phải rất ngắn gọn (O(1) hoặc O(log N) nhỏ) và luôn gắn EXPIRE.",
            mech_state="Redis tuần tự hóa 150 lượt kiểm tra: đúng 100 lượt nhận 200, 50 lượt nhận 429",
            mech_trace=(
                ("t = 0ms", "Redis Lua", "Xóa timestamp quá hạn, kiểm tra ZCARD < 100 rồi ZADD lượt mới trong cùng 1 script.", "100 lượt đầu pass chính xác"),
                ("t = 5ms (song song)", "Lượt 101..150", "Script thấy ZCARD == 100 nên từ chối ngay không ghi thêm.", "Trả HTTP 429 Too Many Requests"),
            ),
            opt_pitfall_label="Không đặt EXPIRE cho key bộ đếm và để timeout kết nối Redis mặc định kéo dài hàng chục giây",
            opt_pitfall_summary="Giữ key vô thời hạn trên Redis và chờ vô hạn khi mạng Redis chập chờn.",
            pitfall_branch_label="Thiếu EXPIRE key và thiếu timeout ngắn",
            pitfall_title="Kết cục: Đúng hạn mức nhưng tràn bộ nhớ Redis hoặc treo toàn bộ API Gateway khi Redis nghẽn",
            pitfall_situation="Các key của hàng triệu người dùng không tự hết hạn làm đầy RAM Redis; khi Redis lag, toàn bộ worker của Gateway đứng chờ theo.",
            pitfall_consequence="Hệ thống bảo vệ lại trở thành nguyên nhân gây gián đoạn toàn cục.",
            pitfall_impact="Rủi ro cạn bộ nhớ Redis và nghẽn dây chuyền trên đường nóng mọi request.",
            pitfall_tradeoff="Mọi thành phần đứng ở cửa ngõ API Gateway bắt buộc có timeout cực ngắn và cơ chế dọn bộ nhớ.",
            pitfall_state="Số đếm đúng <= 100 · RAM Redis phình dần và nguy cơ treo luồng Gateway",
            pitfall_trace=(
                ("t = 0ms", "Redis", "Các key rate_limit:user:* tích tụ không có TTL sau khi người dùng rời đi.", "Bộ nhớ Redis tăng liên tục"),
                ("t = 2000ms", "API Gateway", "Khi mạng Redis chập chờn, các luồng HTTP bị giữ chặt chờ phản hồi.", "Tăng vọt lỗi 504 toàn cổng"),
            ),
            pitfall_safety_status="preserved",
            pitfall_safety_detail="Lua script vẫn giữ tổng số request được duyệt không vượt hạn mức.",
            pitfall_op_name="Giới hạn bộ nhớ key Redis và timeout bảo vệ Gateway",
            pitfall_op_status="broken",
            pitfall_op_detail="Thiếu EXPIRE và socket timeout ngắn gây rò rỉ RAM và nghẽn luồng xử lý chính.",
            opt_safe_label="Đặt EXPIRE theo độ dài cửa sổ ngay trong Lua script, trả header Retry-After và đặt timeout ngắn",
            opt_safe_summary="Tự dọn sạch key hết cửa sổ, hướng dẫn client backoff chuẩn và bảo vệ độ trễ Gateway.",
            safe_branch_label="Lua nguyên tử + EXPIRE + Retry-After",
            safe_title="Kết cục: Chặn chính xác ở ngưỡng giới hạn và vận hành bền vững ở tải cao",
            safe_situation="Mỗi lần chạy Lua script đều gia hạn EXPIRE bằng kích thước cửa sổ, trả HTTP 429 kèm Retry-After và giới hạn timeout gọi Redis vài chục ms.",
            safe_consequence="Không request nào lọt quá ngưỡng, bộ nhớ Redis tự giải phóng và client biết thời điểm thử lại hợp lệ.",
            safe_impact="Đáp ứng trọn vẹn cả tính chính xác của bộ đếm lẫn độ bền vận hành.",
            safe_tradeoff="Cần theo dõi độ trễ Redis định kỳ và chọn chính sách dự phòng rõ ràng theo mức nhạy cảm của từng API.",
            safe_state="Đúng <= 100 req/cửa sổ · Key tự hết hạn sạch · Phản hồi < 2ms",
            safe_trace=(
                ("t = 0ms", "Redis Lua", "Thực thi nguyên tử ZREMRANGEBYSCORE, ZCARD, ZADD và EXPIRE 60s.", "Bộ đếm chính xác và tự dọn RAM"),
                ("t = 3ms (song song)", "API Gateway", "Trả 429 kèm Retry-After cho các lượt vượt ngưỡng; timeout Redis khóa chặt ở 50ms.", "Hệ thống ổn định"),
            ),
            safe_safety_detail="Thực thi nguyên tử trong 1 bước tại Redis giữ số request được chấp nhận luôn nằm trong ngưỡng.",
            safe_op_name="Quản lý TTL bộ nhớ và độ trễ cổng API",
            safe_op_detail="Key tự thu hồi sau mỗi cửa sổ thời gian và không gây treo luồng Gateway.",
        )

    @staticmethod
    def _url_shortener_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Chống đụng độ mã rút gọn (Short Code Collision)",
            summary="Mô phỏng hai request tạo link rút gọn trùng mã băm ngắn cùng lúc trên nhiều instance ứng dụng.",
            root_matched_title="Điểm xuất phát từ bài làm: Bảo đảm ánh xạ duy nhất cho mỗi short_code",
            root_matched_situation="Bài làm của bạn đã nêu cách sinh và lưu short_code; hãy kiểm tra điều gì xảy ra khi hai URL khác nhau tình cờ sinh trùng mã ngắn cùng lúc.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt ràng buộc UNIQUE và cơ chế thử lại khi trùng mã",
            root_unspecified_situation="Bài làm gốc chưa nói rõ ràng buộc khóa duy nhất ở DB khi hai instance cùng chèn một short_code trùng nhau.",
            root_consequence="Nếu không khóa tính duy nhất ở tầng DB, hai URL đích khác nhau có thể ghi đè hoặc cùng gắn vào một short_code.",
            root_state="2 URL khác nhau cùng sinh ra mã ứng viên code = 'aB9xK2' trên 2 worker",
            root_cues=(r"short_code", r"unique", r"base62", r"collision", r"va chạm", r"trùng mã"),
            naive_cues=(r"select.*trước.*insert", r"kiểm tra tồn tại ở code", r"ghi đè"),
            safe_mech_cues=(r"unique", r"primary\s+key", r"sequence", r"snowflake", r"on\s+conflict"),
            pitfall_cues=(r"vòng lặp vô hạn", r"while\s+true\s+không giới hạn", r"trả\s+500\s+ngay"),
            safe_verify_cues=(r"retry", r"thử lại", r"giới hạn", r"salt", r"counter"),
            opt_naive_label="Chạy SELECT kiểm tra short_code chưa có rồi mới INSERT (không đặt UNIQUE constraint trên cột short_code)",
            opt_naive_summary="Kiểm tra trùng mã ở tầng ứng dụng trước khi chèn bản ghi.",
            naive_branch_label="SELECT kiểm tra trước không có UNIQUE",
            naive_title="Kết cục: Hai URL khác nhau cùng mang một short_code gây chuyển hướng sai lệch",
            naive_situation="Hai worker cùng chạy SELECT cho 'aB9xK2' thấy trống và cùng INSERT thành công vào bảng links.",
            naive_consequence="Người dùng bấm link rút gọn bị dẫn sang URL của người khác hoặc lỗi truy vấn trả nhiều dòng.",
            naive_impact="Vi phạm tính đúng đắn cốt lõi và lộ lọt đường dẫn giữa người dùng.",
            naive_tradeoff="Không bao giờ dựa vào SELECT ở ứng dụng để bảo đảm tính duy nhất dữ liệu.",
            naive_state="2 bản ghi trùng short_code = 'aB9xK2' trỏ tới 2 URL khác nhau (VỠ)",
            naive_trace=(
                ("t = 0ms (song song)", "Worker A & B", "Cùng chạy SELECT WHERE short_code = 'aB9xK2' và nhận kết quả rỗng.", "Cả hai đều tin mã chưa dùng"),
                ("t = 5ms", "PostgreSQL", "Chấp nhận cả 2 lệnh INSERT vì cột short_code thiếu UNIQUE index.", "Trùng mã rút gọn"),
            ),
            naive_safety_detail="Thiếu ràng buộc UNIQUE tại cơ sở dữ liệu khiến hai URL cùng chiếm một short_code.",
            naive_op_name="Độ tin cậy chuyển hướng và an toàn dữ liệu link",
            naive_op_detail="Phát sinh bản ghi trùng làm gãy truy vấn đọc đơn dòng và sai lệch đích đến.",
            opt_mech_label="Đặt UNIQUE index trên short_code (hoặc sinh từ ID phân tán/sequence Base62) tại PostgreSQL",
            opt_mech_summary="Bắt buộc cơ sở dữ liệu từ chối mọi bản ghi thứ hai trùng short_code.",
            mech_branch_label="Ràng buộc UNIQUE(short_code) tại DB",
            mech_title="Điểm rẽ tiếp theo: Xử lý xung đột UNIQUE khi sinh mã ngẫu nhiên/hash",
            mech_situation="PostgreSQL chặn chắc chắn lần INSERT thứ hai bằng lỗi UniqueViolation. Cần quyết định cách ứng dụng phản ứng khi gặp va chạm mã.",
            mech_consequence="Nếu ném thẳng lỗi 500 hoặc lặp lại cùng hàm băm không đổi đầu vào, request hợp lệ sẽ thất bại.",
            mech_impact="Dữ liệu đã an toàn, cần hoàn thiện luồng sinh lại mã có giới hạn.",
            mech_tradeoff="Kết hợp thêm hậu tố ngẫu nhiên/salt và giới hạn tối đa số lần thử lại để tránh treo vòng lặp.",
            mech_state="Worker A lưu 'aB9xK2' thành công · Worker B nhận UniqueViolation",
            mech_trace=(
                ("t = 0ms", "Worker A", "INSERT short_code = 'aB9xK2' thành công nhờ giữ khóa UNIQUE.", "URL 1 gắn với 'aB9xK2'"),
                ("t = 3ms (song song)", "Worker B", "INSERT cùng 'aB9xK2' bị PostgreSQL từ chối bởi ràng buộc UNIQUE.", "Cần chiến lược sinh mã mới"),
            ),
            opt_pitfall_label="Thử băm lại cùng chuỗi URL gốc không thêm nhiễu hoặc lặp retry không giới hạn",
            opt_pitfall_summary="Hash tất định lặp lại ra đúng mã cũ hoặc không có trần số lượt retry.",
            pitfall_branch_label="Hash lặp lại cùng mã / retry vô hạn",
            pitfall_title="Kết cục: Kẹt vòng lặp va chạm làm tăng vọt độ trễ và lỗi tạo link",
            pitfall_situation="Hàm hash thuần trên URL2 tiếp tục sinh ra đúng 'aB9xK2' ở mọi lần thử lại khiến mọi lượt INSERT đều đụng UNIQUE.",
            pitfall_consequence="Worker B tiêu tốn nhiều lượt gọi DB vô ích rồi trả lỗi thất bại cho người dùng.",
            pitfall_impact="An toàn dữ liệu giữ được nhưng trải nghiệm tạo link bị gãy khi không gian mã đầy dần.",
            pitfall_tradeoff="Khi retry va chạm bắt buộc phải đổi salt/nonce và đặt số lần thử tối đa (ví dụ 3-5 lần).",
            pitfall_state="URL 1 an toàn · Worker B lặp lỗi UniqueViolation liên tiếp",
            pitfall_trace=(
                ("t = 0ms", "Worker B (Lần 1)", "Hash(URL2) ra 'aB9xK2', đụng UNIQUE.", "Thất bại lần 1"),
                ("t = 6ms", "Worker B (Lần 2..N)", "Hash lại không đổi salt vẫn ra 'aB9xK2' và tiếp tục đụng UNIQUE.", "Nghẽn vòng lặp retry"),
            ),
            pitfall_safety_status="preserved",
            pitfall_safety_detail="UNIQUE constraint tại DB vẫn giữ ánh xạ 1-1 không bị ghi đè.",
            pitfall_op_name="Độ trễ tạo mã rút gọn và giới hạn số vòng retry",
            pitfall_op_status="broken",
            pitfall_op_detail="Thiếu salt mới và trần retry gây tốn truy vấn DB lặp lại trên mỗi lần va chạm.",
            opt_safe_label="Bắt lỗi UniqueViolation trong savepoint/transaction mới, thêm salt ngẫu nhiên và giới hạn tối đa 3-5 lần thử",
            opt_safe_summary="Sinh mã ứng viên mới khi đụng UNIQUE (hoặc dùng counter Base62 không va chạm) và kiểm thử song song.",
            safe_branch_label="UNIQUE index + Retry đổi salt có giới hạn",
            safe_title="Kết cục: Ánh xạ duy nhất tuyệt đối và tạo mã mới mượt mà trong 1 lần thử lại",
            safe_situation="Worker B bắt lỗi trùng mã, sinh mã mới kèm nonce ngẫu nhiên 'kP4mQ9' và lưu thành công ngay ở lượt thử thứ hai.",
            safe_consequence="Cả hai URL đều nhận mã rút gọn riêng biệt, không trùng lặp và độ trễ ổn định.",
            safe_impact="Đảm bảo bất biến ánh xạ duy nhất trên mọi số lượng instance.",
            safe_tradeoff="Khi kho mã ngắn đạt tỷ lệ lấp đầy cao, có thể tăng chiều dài mã lên thêm 1 ký tự Base62.",
            safe_state="URL 1 gắn 'aB9xK2' (duy nhất) · URL 2 gắn 'kP4mQ9' (duy nhất)",
            safe_trace=(
                ("t = 0ms", "Worker A", "INSERT ('aB9xK2', URL1) thành công.", "Đã cấp 'aB9xK2'"),
                ("t = 4ms (song song)", "Worker B", "Đụng UNIQUE ở 'aB9xK2', đổi salt sinh 'kP4mQ9' và INSERT thành công.", "Đã cấp 'kP4mQ9' an toàn"),
            ),
            safe_safety_detail="UNIQUE constraint ở PostgreSQL bảo đảm mỗi short_code chỉ ánh xạ tới tối đa một URL.",
            safe_op_name="Chi phí xử lý va chạm có trần xác định",
            safe_op_detail="Đổi salt ngẫu nhiên kèm giới hạn retry giữ số lượt chạm DB ở mức O(1).",
        )

    @staticmethod
    def _n_plus_one_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Tối ưu truy vấn ORM N+1 trên API danh sách phân trang",
            summary="Mô phỏng truy vấn danh sách N bản ghi cha kèm quan hệ con trên SQLAlchemy / JPA dưới tải đồng thời.",
            root_matched_title="Điểm xuất phát từ bài làm: Loại bỏ truy vấn lặp N+1 trong vòng lặp serialize",
            root_matched_situation="Bài làm của bạn đã chỉ ra nguyên nhân lazy loading; hãy đối chiếu các chiến lược nạp trước dữ liệu và giới hạn kích thước trang.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt chiến lược Eager Loading và kiểm chứng số câu SQL",
            root_unspecified_situation="Bài làm gốc chưa nói rõ cách gom truy vấn quan hệ về hằng số câu lệnh SQL hoặc cách khóa số lượng query trong kiểm thử.",
            root_consequence="Với cỡ trang N = 100, truy cập thuộc tính quan hệ lười (lazy load) phát sinh 101 round-trip tới PostgreSQL cho mỗi HTTP request.",
            root_state="Trang N = 100 dòng cha · Nhiều request gọi danh sách đồng thời",
            root_cues=(r"n\+1", r"selectinload", r"joinedload", r"eager", r"join", r"lazy"),
            naive_cues=(r"giữ nguyên lazy", r"query trong vòng for", r"gọi từng bản ghi"),
            safe_mech_cues=(r"selectinload", r"joinedload", r"entitygraph", r"join\s+fetch", r"where.*in"),
            pitfall_cues=(r"không giới hạn limit", r"joinedload.*1-n.*lớn", r"cartesian"),
            safe_verify_cues=(r"o\(1\)", r"2\s+queries", r"đếm số query", r"assert", r"limit"),
            opt_naive_label="Giữ cơ chế lazy-loading mặc định khi lặp qua N phần tử để dựng JSON response",
            opt_naive_summary="Mỗi phần tử trong danh sách tự phát sinh thêm 1 câu SELECT sang bảng con.",
            naive_branch_label="Lazy-loading phát sinh 1 + N câu SQL",
            naive_title="Kết cục: Độ trễ nhân lên theo N và làm nghẽn connection pool khi tải tăng",
            naive_situation="Mỗi request giữ kết nối DB suốt 101 vòng mạng liên tiếp để nạp từng danh sách con.",
            naive_consequence="Khi N tăng từ 10 lên 100, số câu SQL vọt gấp 10 lần khiến API chậm hàng trăm mili-giây.",
            naive_impact="Chiếm dụng kết nối DB lâu và làm sụt thông lượng toàn dịch vụ.",
            naive_tradeoff="Tiện lúc viết mẫu nhỏ vài bản ghi nhưng gây suy thoái tuyến tính trên dữ liệu thật.",
            naive_state="1 câu SELECT cha + 100 câu SELECT con = 101 round-trips / request",
            naive_trace=(
                ("t = 0ms", "ORM", "Chạy 1 câu SELECT lấy 100 bản ghi cha.", "queries = 1"),
                ("t = 5ms..180ms", "Serializer Loop", "Lặp qua 100 phần tử, mỗi lần chạm thuộc tính con lại bắn thêm 1 câu SELECT.", "queries = 101 (VỠ O(1))"),
            ),
            naive_safety_detail="Số lượng câu truy vấn tăng tuyến tính O(N) theo kích thước danh sách thay vì giữ hằng số O(1).",
            naive_op_name="Độ trễ round-trip mạng và thời gian chiếm kết nối DB",
            naive_op_detail="Hàng trăm round-trip nhỏ giữ chặt kết nối trong pool và kéo dài thời gian phản hồi.",
            opt_mech_label="Dùng Eager Loading (selectinload / lô WHERE parent_id IN (...) hoặc JOIN phù hợp)",
            opt_mech_summary="Gom toàn bộ dữ liệu liên quan vào số lượng câu lệnh SQL cố định không phụ thuộc N.",
            mech_branch_label="Eager Loading gom câu lệnh O(1)",
            mech_title="Điểm rẽ tiếp theo: Tránh tích Đề-các (Cartesian explosion) trên quan hệ 1-nhiều và khóa test đếm query",
            mech_situation="Số câu SQL đã rút từ 101 về 1-2 câu. Cần chọn đúng kiểu eager load cho quan hệ 1-nhiều kèm giới hạn cỡ trang và test tự động.",
            mech_consequence="Dùng bừa nhiều phép LEFT JOIN lồng nhau cho tập con lớn có thể nhân bản hàng vạn dòng kết quả trên đường truyền.",
            mech_impact="Số câu lệnh đã đạt O(1), cần kiểm soát dung lượng dòng trả về và chống hồi quy.",
            mech_tradeoff="selectinload (2 câu SQL gọn) thường an toàn bộ nhớ hơn joinedload khi quan hệ 1-nhiều có nhiều bản ghi con.",
            mech_state="Số câu SQL giảm còn 2 câu cố định cho mọi N",
            mech_trace=(
                ("t = 0ms", "ORM (Query 1)", "SELECT 100 bản ghi cha có phân trang.", "queries = 1"),
                ("t = 4ms", "ORM (Query 2)", "SELECT bảng con WHERE parent_id IN (100 IDs) có đánh index khóa ngoại.", "queries = 2 (hằng số)"),
            ),
            opt_pitfall_label="Ghép nhiều LEFT JOIN 1-nhiều không giới hạn cỡ trang và không có index trên khóa ngoại bảng con",
            opt_pitfall_summary="Nhân bản dữ liệu truyền qua mạng và quét toàn bảng con khi chạy IN (...).",
            pitfall_branch_label="JOIN nhân bản dòng + thiếu index FK",
            pitfall_title="Kết cục: Số câu SQL là O(1) nhưng tốn RAM giải mã và quét bảng chậm khi dữ liệu lớn",
            pitfall_situation="Thiếu index trên cột parent_id khiến câu lệnh nạp con phải Seq Scan, đồng thời thiếu trần page_size cho phép client truyền limit=10000.",
            pitfall_consequence="Dù chỉ tốn 1-2 câu SQL nhưng thời gian thực thi và bộ nhớ ORM vẫn tăng mạnh.",
            pitfall_impact="Nguy cơ OOM trên worker ứng dụng khi gặp trang lớn.",
            pitfall_tradeoff="Sửa N+1 ở ORM luôn phải đi đôi với index trên khóa ngoại và giới hạn max page_size.",
            pitfall_state="queries = 2 (đạt O(1)) · Seq Scan bảng con + tải bộ nhớ cao",
            pitfall_trace=(
                ("t = 0ms", "PostgreSQL", "Chạy câu lệnh nạp bảng con nhưng thiếu B-Tree index trên parent_id.", "Phải quét tuần tự bảng con"),
                ("t = 120ms", "Worker RAM", "Nhận tập kết quả lớn do không khóa trần kích thước trang.", "Độ trễ và RAM tăng cao"),
            ),
            pitfall_safety_status="preserved",
            pitfall_safety_detail="Số câu truy vấn vẫn giữ hằng số O(1) theo số phần tử.",
            pitfall_op_name="Chi phí quét chỉ mục và bảo vệ bộ nhớ phân trang",
            pitfall_op_status="warning",
            pitfall_op_detail="Cần đánh index khóa ngoại parent_id và khóa cứng giới hạn page_size tối đa.",
            opt_safe_label="Dùng selectinload + index trên parent_id + trần page_size + viết test assert số câu SQL không đổi khi tăng N",
            opt_safe_summary="Đảm bảo 2 truy vấn đánh trúng index và khóa tự động chống tái phát N+1.",
            safe_branch_label="selectinload + Index FK + Assert Query Count",
            safe_title="Kết cục: Giữ cứng O(1) câu SQL, trúng chỉ mục và khóa hồi quy bằng test tự động",
            safe_situation="API luôn chạy đúng 2 câu SQL đánh trúng B-Tree index dù trang có 10 hay 100 mục, được bảo vệ bởi bài test đếm câu lệnh SQL.",
            safe_consequence="Độ trễ ổn định ở mức vài mili-giây và không tái phát lỗi khi đồng đội sửa serializer sau này.",
            safe_impact="Giải quyết triệt để cả hiệu năng truy vấn lẫn chất lượng kiểm chứng.",
            safe_tradeoff="Chỉ nạp các cột/quan hệ thực sự cần cho DTO đầu ra thay vì nạp toàn bộ cây đối tượng.",
            safe_state="queries = 2 cố định với N=10 và N=100 · Index Scan ~4ms",
            safe_trace=(
                ("t = 0ms", "Query 1 & 2", "Thực thi 2 câu SELECT gọn có Index Scan trên khóa ngoại.", "Tổng thời gian DB ~4ms"),
                ("t = 5ms", "Kịch bản kiểm chứng", "Đối chiếu số câu SQL khi N=5 và N=50 đều bằng đúng 2.", "Không thể hồi quy N+1"),
            ),
            safe_safety_detail="Số lượng câu lệnh SQL giữ bất biến O(1) độc lập với kích thước trang N.",
            safe_op_name="Hiệu năng Index Scan và giới hạn bộ nhớ trang",
            safe_op_detail="Kết nối DB được trả về pool nhanh chóng và dung lượng mỗi trang luôn nằm trong ngưỡng an toàn.",
        )

    @staticmethod
    def _seat_locking_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Đặt chỗ ngồi sự kiện: Optimistic vs Pessimistic Lock",
            summary="Mô phỏng nhiều người dùng cùng bấm giữ một ghế trống cuối cùng trên PostgreSQL.",
            root_matched_title="Điểm xuất phát từ bài làm: Ngăn đặt trùng cùng một ghế dưới tải đồng thời",
            root_matched_situation="Bài làm của bạn đã nêu hướng khóa bản ghi ghế; hãy so sánh hành vi giữa kiểm tra ở ứng dụng, Optimistic Lock và Pessimistic Lock.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt rõ cơ chế khóa chống đặt trùng ghế",
            root_unspecified_situation="Bài làm gốc chưa nói rõ cách ngăn hai giao dịch cùng cập nhật một mã ghế từ trạng thái trống sang đã đặt.",
            root_consequence="Khi 20 người cùng chọn ghế A12 một lúc, tối đa chỉ 1 người được xác nhận thành công.",
            root_state="Ghế A12 đang AVAILABLE (version = 1) · Nhiều request đặt cùng ghế A12",
            root_cues=(r"optimistic", r"pessimistic", r"for\s+update", r"version", r"seat", r"ghế"),
            naive_cues=(r"select.*available.*rồi\s+update", r"kiểm tra ở python", r"khóa trong ram"),
            safe_mech_cues=(r"version", r"where.*status\s*=\s*'available'", r"for\s+update", r"affected"),
            pitfall_cues=(r"không kiểm tra rowcount", r"giữ lock khi gọi thanh toán"),
            safe_verify_cues=(r"rowcount\s*==\s*1", r"affected_rows", r"rollback", r"concurrent"),
            opt_naive_label="Đọc SELECT status == 'AVAILABLE' ở ứng dụng rồi chạy UPDATE SET user_id = ? không kèm điều kiện",
            opt_naive_summary="Tách rời bước đọc trạng thái ghế và bước ghi người đặt.",
            naive_branch_label="SELECT trước rồi UPDATE đè",
            naive_title="Kết cục: Ghi đè người đặt trước (Lost Update) làm 2 người cùng nhận vé cho 1 ghế",
            naive_situation="Hai request cùng thấy ghế A12 trống; Request 2 ghi đè user_id lên dòng ghế mà Request 1 vừa đặt xong.",
            naive_consequence="Cả hai khách đều nhận thông báo đặt ghế A12 thành công.",
            naive_impact="Trùng chỗ ngồi thực tế và sai lệch dữ liệu vé.",
            naive_tradeoff="Hoàn toàn không an toàn dưới truy cập song song.",
            naive_state="2 vé phát hành cho cùng ghế A12 (VỠ BẤT BIẾN)",
            naive_trace=(
                ("t = 0ms (song song)", "User 1 & User 2", "Cùng đọc SELECT thấy seat A12 có status = AVAILABLE.", "Cả hai cùng vượt kiểm tra"),
                ("t = 6ms", "PostgreSQL", "User 1 ghi nhận vé, ngay sau đó User 2 chạy UPDATE đè lên ghế A12.", "Phát hành trùng 2 vé"),
            ),
            naive_safety_detail="Thiếu điều kiện nguyên tử tại câu lệnh cập nhật khiến hai giao dịch cùng thành công.",
            naive_op_name="Xung đột vận hành do trùng chỗ ngồi",
            naive_op_detail="Phải hủy vé và đền bù thủ công cho khách bị ghi đè.",
            opt_mech_label="Dùng cập nhật có điều kiện WHERE status = 'AVAILABLE' AND version = :v (hoặc SELECT FOR UPDATE ngắn)",
            opt_mech_summary="Ép PostgreSQL kiểm tra trạng thái trống và tăng version nguyên tử ngay lúc ghi.",
            mech_branch_label="CAS theo version / Khóa dòng tại DB",
            mech_title="Điểm rẽ tiếp theo: Kiểm tra số dòng cập nhật và tách bước gọi cổng thanh toán chậm",
            mech_situation="PostgreSQL chỉ cập nhật đúng 1 dòng cho người nhanh nhất (rowcount = 1). Cần kiểm tra rowcount và tránh giữ khóa DB trong lúc chờ thanh toán ngoài.",
            mech_consequence="Quên kiểm tra rowcount == 0 vẫn tạo vé giả, còn giữ lock DB chờ cổng thanh toán ngoài sẽ làm treo cạn pool kết nối.",
            mech_impact="Đã chặn ghi đè trên bảng seats, cần khép kín transaction tạo vé và trạng thái giữ chỗ tạm.",
            mech_tradeoff="Với đặt vé có thanh toán chậm, nên chuyển ghế sang trạng thái HELD có hạn trong 1 transaction ngắn thay vì giữ DB lock.",
            mech_state="User 1 nhận rowcount = 1 · Các request còn lại nhận rowcount = 0",
            mech_trace=(
                ("t = 0ms", "User 1", "UPDATE seats SET status='BOOKED', version=version+1 WHERE id='A12' AND status='AVAILABLE' (rowcount=1).", "User 1 giữ ghế thành công"),
                ("t = 3ms (song song)", "User 2..20", "Chạy cùng lệnh UPDATE và nhận rowcount = 0 vì status không còn AVAILABLE.", "Cần trả thông báo hết chỗ ngay"),
            ),
            opt_pitfall_label="Giữ nguyên transaction SELECT FOR UPDATE mở trong lúc gọi API thanh toán bên ngoài mất 3-5 giây",
            opt_pitfall_summary="Kéo dài thời gian giữ khóa dòng và kết nối DB qua tác vụ mạng bên ngoài.",
            pitfall_branch_label="Giữ DB lock chờ API thanh toán ngoài",
            pitfall_title="Kết cục: Không trùng ghế nhưng nghẽn hàng loạt kết nối DB khi cổng thanh toán chậm",
            pitfall_situation="Dòng ghế và kết nối PostgreSQL bị giữ cứng suốt nhiều giây chờ phản hồi HTTP từ đối tác thanh toán.",
            pitfall_consequence="Chỉ cần vài chục người đặt vé cùng lúc là toàn bộ connection pool bị chiếm hết.",
            pitfall_impact="Các API đọc thông thường khác cũng bị vạ lây timeout vì hết kết nối DB.",
            pitfall_tradeoff="Bảo toàn được bất biến 1 ghế 1 vé nhưng thất bại về mặt kiến trúc vận hành.",
            pitfall_state="Tối đa 1 vé/ghế · Connection pool bị ngâm 3000ms mỗi lượt",
            pitfall_trace=(
                ("t = 0ms", "User 1", "Mở transaction giữ khóa ghế A12 rồi gọi HTTP sang cổng thanh toán.", "Kết nối DB bị giữ cứng"),
                ("t = 2500ms", "Hệ thống", "Các request khác xếp hàng chờ kết nối từ pool đang cạn.", "Nghẽn toàn cục dịch vụ"),
            ),
            pitfall_safety_status="preserved",
            pitfall_safety_detail="Khóa dòng vẫn ngăn được việc bán trùng cùng một ghế.",
            pitfall_op_name="Thời gian giữ kết nối DB và độ sẵn sàng của pool",
            pitfall_op_status="broken",
            pitfall_op_detail="Giữ transaction mở qua lời gọi mạng ngoài làm kiệt quệ connection pool.",
            opt_safe_label="Kiểm tra rowcount == 1 và tạo bản ghi giữ chỗ/vé trong 1 transaction ngắn thuần DB, trả hết chỗ ngay khi rowcount == 0",
            opt_safe_summary="Hoàn tất giao dịch DB trong vài mili-giây và trả kết nối về pool trước mọi tác vụ ngoài.",
            safe_branch_label="Transaction ngắn thuần DB + kiểm tra rowcount",
            safe_title="Kết cục: Đúng duy nhất 1 người đặt được ghế với độ trễ khóa vài mili-giây",
            safe_situation="Cập nhật ghế có điều kiện và chèn bản ghi đặt chỗ nằm gọn trong 1 transaction ngắn; các luồng nhận rowcount = 0 báo ghế đã có người chọn ngay lập tức.",
            safe_consequence="Không bao giờ bán trùng ghế, rollback sạch nếu lưu đơn lỗi và connection pool luôn thông thoáng.",
            safe_impact="Cân bằng tối ưu giữa tính toàn vẹn dữ liệu và thông lượng hệ thống đặt vé.",
            safe_tradeoff="Nếu nghiệp vụ cần thanh toán sau đó, dùng trạng thái HELD kèm thời điểm hết hạn thay cho khóa DB kéo dài.",
            safe_state="Đúng 1 đặt chỗ thành công · 19 request nhận thông báo hết ghế trong < 5ms",
            safe_trace=(
                ("t = 0ms", "User 1 (Tx 1)", "UPDATE điều kiện nhận rowcount = 1, INSERT reservation và COMMIT gọn.", "Ghế A12 được gán duy nhất cho User 1"),
                ("t = 4ms (song song)", "User 2..20", "Nhận rowcount = 0, kết thúc ngay và trả mã 409 ghế đã được đặt.", "Không giữ lock kéo dài"),
            ),
            safe_safety_detail="Điều kiện nguyên tử tại PostgreSQL bảo đảm tối đa 1 đặt chỗ thành công cho mỗi ghế.",
            safe_op_name="Giải phóng nhanh kết nối DB và fail-fast khi hết ghế",
            safe_op_detail="Giao dịch thuần DB hoàn tất trong vài mili-giây, không giữ lock qua mạng ngoài.",
        )

    @staticmethod
    def _outbox_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Transactional Outbox đồng bộ DB và Message Broker",
            summary="Mô phỏng nghiệp vụ tạo đơn hàng trong PostgreSQL đồng thời phải phát sự kiện sang Kafka/RabbitMQ.",
            root_matched_title="Điểm xuất phát từ bài làm: Đồng bộ trạng thái đơn hàng DB với sự kiện phát đi",
            root_matched_situation="Bài làm của bạn đã xem xét bài toán ghi kép (dual-write); hãy kiểm tra từng nhánh khi broker sập hoặc khi transaction DB rollback.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt mẫu Transactional Outbox chống mất sự kiện",
            root_unspecified_situation="Bài làm gốc chưa nói rõ cách ngăn lệch trạng thái khi ghi DB thành công nhưng gửi sự kiện sang message broker thất bại (hoặc ngược lại).",
            root_consequence="PostgreSQL và Message Broker là hai hệ thống riêng không chung giao thức commit mặc định.",
            root_state="Yêu cầu tạo đơn mới: cần lưu bảng orders và phát sự kiện order.created",
            root_cues=(r"outbox", r"dual-write", r"kafka", r"rabbitmq", r"event", r"relay"),
            naive_cues=(r"commit.*rồi\s+publish", r"gửi kafka trực tiếp", r"publish trước khi commit"),
            safe_mech_cues=(r"outbox", r"bảng\s+outbox", r"cùng\s+.*transaction"),
            pitfall_cues=(r"xóa ngay trước khi ack", r"consumer không idempotent", r"chỉ gửi 1 lần không lưu"),
            safe_verify_cues=(r"idempoten", r"ack", r"for\s+update\s+skip\s+locked", r"published_at"),
            opt_naive_label="Ghi kép trực tiếp (Dual-Write): COMMIT bảng orders trước rồi gọi hàm publish lên Broker ở code ứng dụng",
            opt_naive_summary="Tách rời giao dịch DB và lời gọi mạng tới Message Broker.",
            naive_branch_label="Dual-Write: Commit DB rồi bắn Broker",
            naive_title="Kết cục: Mất sự kiện vĩnh viễn khi ứng dụng crash hoặc Broker rớt mạng sau khi DB đã commit",
            naive_situation="Bảng orders đã lưu đơn thành công nhưng ngay trước dòng lệnh publish, kết nối tới Broker bị đứt hoặc pod khởi động lại.",
            naive_consequence="Đơn hàng nằm im trong DB mà các dịch vụ kho/thông báo phía sau không bao giờ nhận được sự kiện.",
            naive_impact="Đứt gãy quy trình nghiệp vụ liên dịch vụ (hoặc phát sự kiện ma nếu đảo ngược bắn Broker trước khi commit DB).",
            naive_tradeoff="Dual-write trực tiếp luôn tồn tại khe hở mất đồng bộ khi có lỗi một phần.",
            naive_state="orders đã COMMIT · 0 sự kiện trên Broker (MẤT SỰ KIỆN)",
            naive_trace=(
                ("t = 0ms", "App", "INSERT INTO orders và COMMIT thành công tại PostgreSQL.", "Đơn #101 đã lưu"),
                ("t = 5ms", "Mạng / Broker", "Gọi broker.publish('order.created') gặp timeout hoặc pod bị kill.", "Sự kiện biến mất không dấu vết"),
            ),
            naive_safety_detail="Ghi kép không nguyên tử khiến đơn đã commit vẫn có thể mất sự kiện (hoặc đơn rollback nhưng vẫn lọt sự kiện ma).",
            naive_op_name="Khả năng tự phục hồi khi Message Broker gián đoạn",
            naive_op_detail="Phải viết script quét đối soát thủ công để tìm các đơn bị rơi sự kiện.",
            opt_mech_label="Ghi đồng thời bảng orders và bảng outbox_events trong cùng một PostgreSQL transaction",
            opt_mech_summary="Biến bài toán ghi 2 hệ thống thành 1 giao dịch ACID duy nhất trên PostgreSQL.",
            mech_branch_label="Ghi bảng outbox_events chung 1 DB transaction",
            mech_title="Điểm rẽ tiếp theo: Tiến trình Relay đọc Outbox, xác nhận ACK và tính Idempotent phía Consumer",
            mech_situation="Nếu đơn commit thì chắc chắn có dòng outbox; nếu đơn rollback thì dòng outbox cũng biến mất theo. Tiếp theo cần thiết kế worker đọc bảng outbox đẩy sang Broker.",
            mech_consequence="Nếu worker đánh dấu đã gửi trước khi Broker ACK (hoặc nhiều relay worker quét đè nhau), sự kiện có thể mất hoặc trùng không kiểm soát.",
            mech_impact="Đã khóa chặt tính nguyên tử lúc tạo đơn, cần hoàn thiện cơ chế phát tiếp sức (relay).",
            mech_tradeoff="Relay phát theo chuẩn at-least-once nên mỗi sự kiện cần mang event_id để consumer xử lý idempotent.",
            mech_state="orders và outbox_events cùng COMMIT nguyên tử (status = PENDING)",
            mech_trace=(
                ("t = 0ms", "App (Tx 1)", "BEGIN; INSERT orders; INSERT outbox_events(id='evt_1', status='PENDING'); COMMIT.", "Cả đơn lẫn sự kiện an toàn trên đĩa"),
                ("t = 10ms", "Outbox Relay", "Chuẩn bị quét các dòng outbox PENDING để gửi sang Broker.", "Chọn cơ chế khóa quét và đánh dấu ACK"),
            ),
            opt_pitfall_label="Đánh dấu DONE/xóa dòng outbox trước khi Broker xác nhận ACK hoặc chạy nhiều worker quét không khóa SKIP LOCKED",
            opt_pitfall_summary="Xóa sớm bản ghi outbox và để nhiều worker quét trùng cùng lô bản ghi.",
            pitfall_branch_label="Đánh dấu DONE trước ACK / thiếu SKIP LOCKED",
            pitfall_title="Kết cục: Mất sự kiện khi gửi lỗi hoặc các worker relay tự chặn khóa lẫn nhau",
            pitfall_situation="Worker xóa dòng outbox ngay lúc vừa đọc lên RAM rồi gặp lỗi mạng khi đẩy sang Broker khiến sự kiện mất hẳn.",
            pitfall_consequence="Làm hỏng chính cam kết bền vững mà bảng Outbox vừa tạo ra.",
            pitfall_impact="Mất thông điệp khi relay crash giữa chừng và nghẽn quét bảng outbox.",
            pitfall_tradeoff="Chỉ được cập nhật published_at SAU khi nhận ACK từ Broker.",
            pitfall_state="Dòng outbox bị xóa sớm trước khi Broker nhận được tin (RỦI RO MẤT TIN)",
            pitfall_trace=(
                ("t = 0ms", "Relay Worker", "Đọc và xóa ngay dòng outbox evt_1 trong DB.", "Không còn bản sao lưu trong outbox"),
                ("t = 8ms", "Broker", "Từ chối kết nối tạm thời nên tin nhắn chưa từng lên hàng đợi.", "Mất sự kiện evt_1"),
            ),
            pitfall_safety_status="broken",
            pitfall_safety_detail="Xóa outbox trước khi nhận ACK từ Broker làm mất sự kiện của đơn đã commit.",
            pitfall_op_name="Hiệu năng quét đồng thời nhiều Relay Worker",
            pitfall_op_status="warning",
            pitfall_op_detail="Thiếu FOR UPDATE SKIP LOCKED khiến các worker relay tranh chấp cùng các dòng PENDING.",
            opt_safe_label="Relay quét bằng FOR UPDATE SKIP LOCKED, chỉ cập nhật published_at sau khi Broker ACK, kèm event_id cho Consumer idempotent",
            opt_safe_summary="Bảo đảm không mất sự kiện khi lỗi mạng và cho phép nhiều relay worker mở rộng ngang.",
            safe_branch_label="SKIP LOCKED + cập nhật sau ACK + Consumer Idempotent",
            safe_title="Kết cục: Không bao giờ mất sự kiện của đơn đã commit, không phát sự kiện ma khi rollback",
            safe_situation="Đơn hàng và dòng outbox gắn chặt theo ACID; relay chỉ đánh dấu hoàn tất sau khi Broker ACK và consumer khử trùng theo event_id.",
            safe_consequence="Dù Broker ngắt kết nối tạm thời hay relay khởi động lại, sự kiện vẫn được phát bù đầy đủ và chính xác.",
            safe_impact="Kiến trúc chuẩn mực cho giao tiếp bất đồng bộ tin cậy giữa các dịch vụ.",
            safe_tradeoff="Chấp nhận độ trễ phát sự kiện vài chục mili-giây và cần dọn các dòng outbox đã gửi cũ định kỳ.",
            safe_state="Đơn commit luôn có sự kiện · Đơn rollback 0 sự kiện · Relay mở rộng ngang an toàn",
            safe_trace=(
                ("t = 0ms", "App (Tx 1)", "COMMIT đồng thời đơn hàng và dòng outbox evt_1 (nếu lỗi thì cả hai cùng ROLLBACK).", "Nhất quán tuyệt đối tại DB"),
                ("t = 15ms", "Relay Worker", "SELECT ... FOR UPDATE SKIP LOCKED, gửi Broker nhận ACK rồi mới ghi published_at.", "Phát tin bền vững và song song"),
            ),
            safe_safety_detail="Transactional Outbox gắn chặt việc tồn tại sự kiện với kết quả commit hay rollback của đơn hàng.",
            safe_op_name="Mở rộng Relay không nghẽn khóa và chịu lỗi mất mạng Broker",
            safe_op_detail="SKIP LOCKED chia tải sạch giữa nhiều worker và tự động gửi bù khi Broker phục hồi.",
        )

    @staticmethod
    def _pool_exhaustion_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Chống cạn kiệt DB Connection Pool khi gọi API chậm",
            summary="Mô phỏng endpoint vừa đọc/ghi PostgreSQL (pool_size giới hạn) vừa phải gọi dịch vụ HTTP đối tác độ trễ cao.",
            root_matched_title="Điểm xuất phát từ bài làm: Tách lời gọi mạng ngoài khỏi thời gian giữ kết nối DB",
            root_matched_situation="Bài làm của bạn đã nhận diện nút thắt giữ kết nối DB; hãy kiểm tra tác động lên pool kết nối và cách giữ toàn vẹn trạng thái khi tách bước.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chỉ rõ ranh giới đóng mở DB session quanh lời gọi HTTP",
            root_unspecified_situation="Bài làm gốc chưa nói rõ cách trả kết nối về pool trước khi gọi API bên ngoài hoặc cách cập nhật trạng thái an toàn sau khi HTTP trả về.",
            root_consequence="Khi đối tác ngoài phản hồi chậm 3 giây mà kết nối DB vẫn đang mở, 20 request đồng thời sẽ chiếm sạch toàn bộ pool_size = 20.",
            root_state="DB pool_size = 20 · API đối tác ngoài đang chậm 3000ms",
            root_cues=(r"pool", r"connection", r"http", r"external", r"timeout", r"ngoài transaction"),
            naive_cues=(r"giữ nguyên session", r"gọi http trong transaction", r"tăng pool lên 1000"),
            safe_mech_cues=(r"đóng kết nối", r"trả về pool", r"ngoài transaction", r"tách.*transaction", r"short db"),
            pitfall_cues=(r"không đặt timeout http", r"ghi đè trạng thái mù", r"không lưu trạng thái pending"),
            safe_verify_cues=(r"pending", r"timeout", r"idempoten", r"status", r"circuit"),
            opt_naive_label="Mở DB session/transaction ở đầu request, gọi HTTP đối tác ở giữa rồi mới ghi kết quả và đóng kết nối",
            opt_naive_summary="Ngâm kết nối PostgreSQL nhàn rỗi suốt thời gian chờ phản hồi mạng bên ngoài.",
            naive_branch_label="Giữ kết nối DB suốt lúc chờ HTTP ngoài",
            naive_title="Kết cục: Cạn sạch Connection Pool làm tê liệt cả các API đọc đơn giản không liên quan",
            naive_situation="20 luồng đầu tiên giữ chặt cả 20 kết nối DB chỉ để đứng đợi mạng từ dịch vụ đối tác.",
            naive_consequence="Request thứ 21 (kể cả API đăng nhập hay xem trang chủ chỉ cần 2ms DB) bị treo rồi nổ lỗi QueuePool Timeout.",
            naive_impact="Sự cố chậm của 1 đối tác phụ lan thành sập toàn bộ hệ thống backend.",
            naive_tradeoff="Tăng pool_size quá lớn chỉ đẩy gánh nặng sang RAM và tiến trình của PostgreSQL chứ không chữa gốc.",
            naive_state="20/20 kết nối DB bị ngâm 3000ms · Toàn bộ request mới lỗi PoolTimeout",
            naive_trace=(
                ("t = 0ms (song song)", "20 Requests", "Lấy hết 20 kết nối từ DB pool rồi đứng chờ gọi HTTP đối tác.", "active_db_conns = 20/20"),
                ("t = 50ms", "API Khác", "Xin 1 kết nối DB để đọc hồ sơ 2ms nhưng pool đã rỗng nên bị treo chờ.", "Sập dây chuyền toàn dịch vụ"),
            ),
            naive_safety_detail="Kết nối cơ sở dữ liệu bị giữ xuyên qua tác vụ mạng bên ngoài vi phạm nguyên tắc ranh giới tài nguyên.",
            naive_op_name="Độ sẵn sàng của Connection Pool cho toàn hệ thống",
            naive_op_detail="Pool kết nối bị chiếm rỗng bởi thời gian chờ I/O mạng ngoài DB.",
            opt_mech_label="Đọc/ghi trạng thái PENDING bằng Tx ngắn (~3ms) rồi trả kết nối về pool trước khi gọi HTTP ngoài",
            opt_mech_summary="Chỉ mượn kết nối DB đúng vài mili-giây thực sự chạy câu lệnh SQL.",
            mech_branch_label="Trả kết nối về pool trước khi gọi HTTP",
            mech_title="Điểm rẽ tiếp theo: Đặt HTTP timeout và chuyển trạng thái có điều kiện ở giao dịch DB thứ hai",
            mech_situation="Mỗi lượt chỉ giữ kết nối DB vài mili-giây nên pool 20 kết nối dư sức phục vụ hàng nghìn request. Tiếp theo cần khóa timeout HTTP và cập nhật kết quả an toàn.",
            mech_consequence="Nếu không đặt timeout cho HTTP client hoặc cập nhật bước 2 không kiểm tra trạng thái PENDING, worker thread sẽ bị ngâm hoặc ghi đè trạng thái trùng.",
            mech_impact="Connection pool DB đã được giải phóng hoàn toàn khỏi độ trễ mạng ngoài.",
            mech_tradeoff="Chuyển từ 1 transaction dài sang mô hình máy trạng thái 2 bước (PENDING sang SUCCEEDED hoặc FAILED).",
            mech_state="Mỗi bước DB giữ kết nối ~3ms · Trong lúc chờ HTTP tốn 0 kết nối DB",
            mech_trace=(
                ("t = 0ms", "Tx ngắn 1", "INSERT bản ghi trạng thái PENDING, COMMIT và trả ngay kết nối về pool.", "active_db_conns quay về 0"),
                ("t = 4ms..3000ms", "HTTP Client", "Chờ phản hồi từ đối tác mà không chiếm giữ bất kỳ kết nối PostgreSQL nào.", "Các API khác chạy bình thường"),
            ),
            opt_pitfall_label="Gọi HTTP ngoài không đặt timeout và ở Tx 2 cập nhật thẳng không kiểm tra trạng thái hiện tại",
            opt_pitfall_summary="Để luồng ứng dụng treo vô hạn khi đối tác đơ và thiếu kiểm soát chuyển trạng thái.",
            pitfall_branch_label="Thiếu HTTP timeout & thiếu kiểm tra trạng thái",
            pitfall_title="Kết cục: Pool DB an toàn nhưng cạn worker ứng dụng và dễ ghi đè trạng thái khi có hủy/retry",
            pitfall_situation="Đối tác treo không phản hồi khiến các luồng worker bị giữ vô hạn; hoặc đơn đã hủy giữa chừng vẫn bị ghi đè lại thành công khi HTTP trễ trở về.",
            pitfall_consequence="Rò rỉ tài nguyên tầng ứng dụng và chuyển trạng thái nghiệp vụ thiếu nhất quán.",
            pitfall_impact="Vẫn còn điểm yếu vận hành khi đối tác gặp sự cố nặng.",
            pitfall_tradeoff="Tách 2 transaction bắt buộc phải dùng câu lệnh chuyển trạng thái có điều kiện WHERE status = 'PENDING'.",
            pitfall_state="DB pool khỏe · Luồng HTTP treo lâu và có nguy cơ ghi đè trạng thái trễ",
            pitfall_trace=(
                ("t = 0ms", "Worker Pool", "Gọi HTTP không có connect/read timeout nên các worker bị giữ cứng khi mạng treo.", "Worker ứng dụng cạn dần"),
                ("t = 15000ms", "Tx ngắn 2", "Gói HTTP về muộn chạy UPDATE đè lên bản ghi đã chuyển sang CANCELED trước đó.", "Lệch trạng thái nghiệp vụ"),
            ),
            pitfall_safety_status="preserved",
            pitfall_safety_detail="Kết nối DB chỉ được giữ cho công việc DB ngắn, không giữ qua I/O mạng ngoài.",
            pitfall_op_name="Bảo vệ luồng ứng dụng bằng HTTP timeout và chuyển trạng thái nguyên tử",
            pitfall_op_status="warning",
            pitfall_op_detail="Cần bắt buộc đặt HTTP timeout rõ ràng và kiểm tra WHERE status = 'PENDING' khi chốt kết quả.",
            opt_safe_label="Đặt HTTP timeout chặt + ở Tx ngắn 2 cập nhật có điều kiện WHERE status = 'PENDING' kèm khóa chống gọi trùng",
            opt_safe_summary="Khép kín vòng đời máy trạng thái an toàn cả cho DB pool, worker lẫn dữ liệu.",
            safe_branch_label="2 Tx ngắn + HTTP Timeout + Chuyển trạng thái nguyên tử",
            safe_title="Kết cục: DB Pool luôn thông thoáng, cô lập hoàn toàn sự cố đối tác chậm",
            safe_situation="Tx 1 ghi PENDING và trả kết nối ngay; HTTP chạy với timeout xác định; Tx 2 chỉ mượn kết nối vài ms để chuyển từ PENDING sang kết quả cuối.",
            safe_consequence="Ngay cả khi đối tác ngoài chậm 3 giây hoặc lỗi hàng loạt, toàn bộ các API khác trong hệ thống vẫn phản hồi tức thì.",
            safe_impact="Đạt chuẩn cô lập lỗi (bulkhead) và quản lý tài nguyên kết nối CSDL.",
            safe_tradeoff="Cần có job đối soát nhẹ cho các bản ghi kẹt ở trạng thái PENDING quá thời gian quy định.",
            safe_state="Thời gian giữ DB mỗi bước < 5ms · Không rò rỉ pool hay ghi đè trạng thái",
            safe_trace=(
                ("t = 0ms", "Tx ngắn 1", "Ghi trạng thái PENDING rồi trả kết nối DB về pool ngay.", "Giữ kết nối DB ~3ms"),
                ("t = 3ms..1500ms", "HTTP có Timeout", "Gọi đối tác với timeout giới hạn, hoàn toàn không giữ kết nối DB.", "0 kết nối DB bị ngâm"),
                ("t = 1505ms", "Tx ngắn 2", "Mượn kết nối DB chạy UPDATE ... WHERE id = ? AND status = 'PENDING' rồi trả ngay.", "Hoàn tất sạch sẽ"),
            ),
            safe_safety_detail="Kết nối DB chỉ phục vụ truy vấn ngắn và chuyển trạng thái có điều kiện giữ dữ liệu nhất quán.",
            safe_op_name="Cô lập độ trễ mạng ngoài khỏi DB Connection Pool",
            safe_op_detail="Pool kết nối và luồng worker đều có trần thời gian bảo vệ rõ ràng.",
        )

    @staticmethod
    def _cursor_pagination_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Phân trang Cursor (Keyset) khi dữ liệu chèn đồng thời",
            summary="Mô phỏng người dùng cuộn trang bảng tin/lịch sử giao dịch trên PostgreSQL trong lúc có dữ liệu mới liên tục INSERT vào đầu danh sách.",
            root_matched_title="Điểm xuất phát từ bài làm: Chống trượt dòng và lặp bản ghi khi cuộn trang",
            root_matched_situation="Bài làm của bạn đã nêu hướng phân trang theo con trỏ (cursor); hãy kiểm tra điều gì xảy ra nếu nhiều bản ghi có cùng mốc created_at.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt khóa phân trang chống lặp khi dữ liệu chèn đồng thời",
            root_unspecified_situation="Bài làm gốc chưa nói rõ lý do OFFSET bị lặp dòng khi có INSERT mới hoặc cách tạo con trỏ kết hợp không trùng.",
            root_consequence="Khi sắp xếp giảm dần theo thời gian, mỗi dòng mới chèn vào đầu sẽ đẩy toàn bộ vị trí OFFSET phía sau dịch xuống.",
            root_state="Danh sách sắp giảm dần · Trang 1 vừa đọc 20 mục trong lúc có 3 mục mới vừa INSERT",
            root_cues=(r"cursor", r"keyset", r"offset", r"created_at", r"tie-breaker", r"phân trang"),
            naive_cues=(r"limit.*offset", r"dùng page\s*\*\s*size", r"giữ nguyên offset"),
            safe_mech_cues=(r"cursor", r"keyset", r"\(created_at,\s*id\)", r"where.*created_at"),
            pitfall_cues=(r"chỉ lọc created_at\s*<", r"không cần cột id"),
            safe_verify_cues=(r"\(created_at,\s*id\)", r"tie", r"composite\s+index", r"index.*created_at.*id"),
            opt_naive_label="Dùng ORDER BY created_at DESC LIMIT 20 OFFSET 20 cho trang tiếp theo",
            opt_naive_summary="Tính vị trí bắt đầu bằng số đếm dòng tuyệt đối từ đầu bảng.",
            naive_branch_label="LIMIT 20 OFFSET K truyền thống",
            naive_title="Kết cục: Lặp lại bản ghi cũ ở trang 2 và quét bỏ qua hàng vạn dòng khi cuộn sâu",
            naive_situation="Trong lúc người dùng đọc trang 1, có 3 bản ghi mới chèn vào đầu; khi tải trang 2 (OFFSET 20), 3 dòng cuối của trang 1 bị đẩy sang đầu trang 2.",
            naive_consequence="Người dùng thấy mục trùng lặp ngay trên giao diện và câu lệnh OFFSET 100000 khiến PostgreSQL phải đọc rồi vứt bỏ 100.000 dòng.",
            naive_impact="Vừa sai lệch danh sách hiển thị vừa suy giảm hiệu năng tuyến tính O(OFFSET).",
            naive_tradeoff="OFFSET chỉ phù hợp cho bảng dữ liệu tĩnh quy mô nhỏ cần nhảy tới số trang bất kỳ.",
            naive_state="3 bản ghi cuối Trang 1 xuất hiện lặp lại ở đầu Trang 2 (VỠ BẤT BIẾN)",
            naive_trace=(
                ("t = 0ms", "Client (Trang 1)", "Đọc 20 bản ghi đầu tiên (mục thứ 20 là post_81).", "Hiển thị post_100..post_81"),
                ("t = 500ms (song song)", "Writers", "INSERT thêm 3 bản ghi mới post_101, post_102, post_103 vào đầu bảng.", "Vị trí các dòng cũ dịch +3"),
                ("t = 900ms", "Client (Trang 2)", "Gọi OFFSET 20 LIMIT 20 nên nhận lại post_83, post_82, post_81 đã xem ở Trang 1.", "Trùng 3 bản ghi"),
            ),
            naive_safety_detail="Phân trang OFFSET dịch chuyển vị trí khi có INSERT đồng thời, làm xuất hiện bản ghi trùng giữa hai trang liên tiếp.",
            naive_op_name="Chi phí quét dòng khi cuộn trang sâu",
            naive_op_detail="PostgreSQL vẫn phải quét qua toàn bộ K dòng đầu trước khi bỏ qua bằng OFFSET K.",
            opt_mech_label="Dùng Keyset Cursor neo theo mốc của phần tử cuối trang trước thay cho OFFSET",
            opt_mech_summary="Định vị trang kế tiếp dựa trên giá trị khóa thực tế của dòng cuối cùng đã đọc.",
            mech_branch_label="Phân trang theo con trỏ (Keyset Cursor)",
            mech_title="Điểm rẽ tiếp theo: Xử lý các dòng trùng mốc thời gian created_at và chỉ mục kết hợp",
            mech_situation="Các bản ghi mới chèn ở đầu không còn làm trôi mốc con trỏ. Tuy nhiên nhiều bản ghi tạo trong cùng một mili-giây sẽ có cùng giá trị created_at.",
            mech_consequence="Nếu con trỏ chỉ so sánh WHERE created_at < :last_ts, các bản ghi cùng mốc thời gian với dòng cuối trang 1 sẽ bị bỏ sót vĩnh viễn.",
            mech_impact="Đã triệt tiêu hiện tượng trượt trang, cần chốt khóa phụ phân định thứ tự tuyệt đối (tie-breaker).",
            mech_tradeoff="Cần kết hợp thêm khóa duy nhất (id) vào cả mệnh đề WHERE, ORDER BY và B-Tree index.",
            mech_state="3 mục mới chèn phía trên không ảnh hưởng tới mốc cuối trang 1",
            mech_trace=(
                ("t = 0ms", "Trang 1", "Trả về 20 mục và mã hóa con trỏ từ mục cuối cùng.", "Mốc neo ổn định"),
                ("t = 10ms", "Điểm rẽ", "Giả sử có 4 bản ghi cùng mang created_at = '10:00:00.123' nằm vắt ngang ranh giới trang.", "Chọn cấu trúc điều kiện con trỏ"),
            ),
            opt_pitfall_label="Chỉ dùng một cột WHERE created_at < :last_created_at ORDER BY created_at DESC",
            opt_pitfall_summary="Không đưa cột định danh duy nhất (id) vào điều kiện so sánh bộ đôi.",
            pitfall_branch_label="Cursor đơn cột created_at (thiếu tie-breaker)",
            pitfall_title="Kết cục: Không lặp dòng nhưng làm rơi mất các bản ghi trùng mốc created_at ở ranh giới trang",
            pitfall_situation="Trang 1 cắt đúng giữa nhóm bản ghi có cùng created_at; điều kiện dấu nhỏ hơn nghiêm ngặt (<) loại bỏ luôn phần còn lại của nhóm đó ở trang 2.",
            pitfall_consequence="Người dùng bị mất dữ liệu lịch sử giao dịch dù bản ghi vẫn nằm trong DB.",
            pitfall_impact="Sai lệch tính đầy đủ khi duyệt danh sách dưới tải ghi cao.",
            pitfall_tradeoff="Mọi con trỏ phân trang bắt buộc phải tạo ra thứ tự toàn phần duy nhất.",
            pitfall_state="0 bản ghi trùng · Bị mất các bản ghi đồng thời gian tại mép trang",
            pitfall_trace=(
                ("t = 0ms", "Trang 1", "Kết thúc tại (created_at = T0, id = 50); vẫn còn id = 49 cũng có created_at = T0.", "Cắt ngang mốc T0"),
                ("t = 20ms", "Trang 2", "Lọc WHERE created_at < T0 nên bỏ qua luôn bản ghi id = 49.", "Rơi mất bản ghi hợp lệ"),
            ),
            pitfall_safety_status="warning",
            pitfall_safety_detail="Thiếu cột tie-breaker duy nhất làm bỏ sót bản ghi cùng mốc thời gian dù không bị lặp.",
            pitfall_op_name="Tính ổn định thứ tự quét chỉ mục",
            pitfall_op_status="warning",
            pitfall_op_detail="Thứ tự giữa các dòng đồng created_at không tất định nếu thiếu id trong ORDER BY và index.",
            opt_safe_label="Dùng con trỏ bộ đôi WHERE (created_at, id) < (:last_ts, :last_id) ORDER BY created_at DESC, id DESC kèm index ghép",
            opt_safe_summary="Tạo thứ tự toàn phần tuyệt đối và nhảy thẳng vào B-Tree index trong O(log N).",
            safe_branch_label="Composite Cursor (created_at, id) + Index ghép",
            safe_title="Kết cục: Không trùng, không sót bản ghi dưới tải chèn song song và giữ tốc độ O(log N) ở mọi trang",
            safe_situation="Bộ đôi (created_at, id) là duy nhất cho mọi dòng và khớp chính xác thứ tự của composite B-Tree index.",
            safe_consequence="Trang 2 bắt đầu nối tiếp chính xác ngay sau phần tử cuối trang 1 bất kể có bao nhiêu bản ghi mới vừa chèn ở đầu hay trùng mili-giây.",
            safe_impact="Chuẩn mực cho bảng tin lớn và sổ lịch sử giao dịch thời gian thực.",
            safe_tradeoff="Không hỗ trợ nhảy thẳng tới 'Trang 47' ngẫu nhiên, đổi lại tốc độ và tính nhất quán vượt trội.",
            safe_state="0 bản ghi trùng · 0 bản ghi sót · Index Scan ~2ms ở trang bất kỳ",
            safe_trace=(
                ("t = 0ms", "Trang 1 & Chèn mới", "Đọc xong Trang 1 tại mốc (T0, id=50) trong lúc 5 dòng mới vừa INSERT ở đầu.", "Con trỏ lưu (T0, 50)"),
                ("t = 15ms", "Trang 2", "Truy vấn WHERE (created_at, id) < (T0, 50) lấy tiếp ngay từ (T0, 49) qua Index Scan.", "Chuẩn xác tuyệt đối"),
            ),
            safe_safety_detail="Con trỏ bộ đôi có tie-breaker duy nhất ngăn hoàn toàn cả lặp dòng lẫn sót dòng.",
            safe_op_name="Độ trễ ổn định O(log N) nhờ Composite B-Tree Index",
            safe_op_detail="Nhảy trực tiếp tới vị trí khóa trong index mà không phải đếm bỏ qua các trang trước.",
        )

    @staticmethod
    def _async_queue_blueprint() -> _CaseScenarioBlueprint:
        return _CaseScenarioBlueprint(
            title="Decision Replay: Hàng đợi tác vụ nền, giới hạn Retry và Dead-Letter Queue",
            summary="Mô phỏng xử lý tác vụ nặng/gửi email/xuất báo cáo qua hàng đợi nền thay vì giữ trong HTTP request.",
            root_matched_title="Điểm xuất phát từ bài làm: Tách tác vụ nặng sang hàng đợi nền kèm kiểm soát retry",
            root_matched_situation="Bài làm của bạn đã đưa tác vụ sang worker bất đồng bộ; hãy kiểm tra điều gì xảy ra khi có poison message lỗi liên tục hoặc retry trùng.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa chốt giới hạn số lần retry, DLQ và tính Idempotent của Worker",
            root_unspecified_situation="Bài làm gốc chưa nói rõ cách bảo vệ hàng đợi khi một job lỗi lặp lại mãi hoặc khi worker thực thi lại job sau lỗi mạng.",
            root_consequence="Đẩy việc ra nền giúp HTTP phản hồi nhanh, nhưng thiếu trần retry và DLQ sẽ làm kẹt cứng toàn bộ hàng đợi.",
            root_state="HTTP cần trả lời trong vài chục ms · Tác vụ nền mất 5-15 giây và có thể lỗi",
            root_cues=(r"queue", r"worker", r"dlq", r"dead\s*letter", r"backoff", r"retry", r"202"),
            naive_cues=(r"chạy đồng bộ trong http", r"đợi xử lý xong mới trả", r"background\s+thread\s+không lưu"),
            safe_mech_cues=(r"queue", r"celery", r"rq", r"rabbitmq", r"kafka", r"202", r"job"),
            pitfall_cues=(r"retry vô hạn", r"thử lại mãi", r"ngay lập tức không backoff"),
            safe_verify_cues=(r"dlq", r"dead[- ]letter", r"max_retries", r"backoff", r"idempoten"),
            opt_naive_label="Chạy thẳng tác vụ nặng bên trong HTTP handler (hoặc bắn thread trong RAM không lưu bền vững)",
            opt_naive_summary="Giữ kết nối người dùng chờ hàng chục giây hoặc mất sạch job khi pod khởi động lại.",
            naive_branch_label="Xử lý đồng bộ trong HTTP / Thread RAM tạm",
            naive_title="Kết cục: Timeout HTTP hàng loạt và mất tác vụ khi tiến trình khởi động lại",
            naive_situation="Người dùng phải chờ 15 giây trên mỗi cú bấm làm cạn worker web; nếu dùng thread nhẩm trong RAM thì lúc deploy lại sẽ mất sạch việc đang chạy.",
            naive_consequence="Độ trễ API vượt ngưỡng chịu đựng và không có khả năng theo dõi hay thử lại khi lỗi.",
            naive_impact="Trải nghiệm người dùng kém và thiếu độ tin cậy vận hành.",
            naive_tradeoff="Chỉ chấp nhận được cho thao tác cực nhẹ dưới vài chục mili-giây.",
            naive_state="HTTP ngâm 15.000ms (timeout) · Mất job khi restart container",
            naive_trace=(
                ("t = 0ms", "HTTP Request", "Gọi tác vụ nặng ngay trên luồng phục vụ HTTP.", "Giữ chặt worker web"),
                ("t = 12000ms", "Load Balancer", "Ngắt kết nối trả 504 Gateway Timeout hoặc mất job khi deploy.", "Thất bại độ trễ và độ bền"),
            ),
            naive_safety_detail="HTTP không phản hồi nhanh trong vài mili-giây và không bảo toàn vòng đời tác vụ khi lỗi.",
            naive_op_name="Độ sẵn sàng của tầng HTTP và khả năng phục hồi tác vụ",
            naive_op_detail="Tác vụ chậm chiếm hết luồng phục vụ web và không có cơ chế quản lý lỗi.",
            opt_mech_label="Ghi nhận job bền vững vào hàng đợi, trả ngay HTTP 202 Accepted kèm job_id để worker nền xử lý",
            opt_mech_summary="Tách hoàn toàn thời gian phản hồi HTTP khỏi thời gian chạy tác vụ nặng.",
            mech_branch_label="Hàng đợi bền vững + HTTP 202 Accepted",
            mech_title="Điểm rẽ tiếp theo: Chính sách Retry khi lỗi, Dead-Letter Queue (DLQ) và chống chạy trùng",
            mech_situation="HTTP đã phản hồi dưới 15ms. Tuy nhiên trong hàng đợi xuất hiện các job gặp lỗi tạm thời xen lẫn các 'poison job' luôn gây ngoại lệ.",
            mech_consequence="Nếu retry ngay lập tức không giới hạn số lần, các poison job sẽ quay vòng mãi mãi làm nghẽn toàn bộ worker.",
            mech_impact="Tầng HTTP đã mượt, cần bảo vệ tầng Worker và dịch vụ đích.",
            mech_tradeoff="Cần kết hợp exponential backoff, giới hạn max_retries đẩy sang DLQ và khóa idempotency cho hiệu ứng phụ.",
            mech_state="HTTP trả 202 trong 8ms · Worker nền nhận job từ hàng đợi",
            mech_trace=(
                ("t = 0ms", "HTTP Handler", "Lưu job bền vững và trả ngay 202 Accepted kèm mã tra cứu.", "Độ trễ HTTP ~8ms"),
                ("t = 20ms", "Worker", "Nhận job nhưng gặp lỗi từ dịch vụ phụ trợ hoặc dữ liệu hỏng.", "Cần quy tắc retry có kiểm soát"),
            ),
            opt_pitfall_label="Tự động đẩy lại đầu hàng đợi để retry tức thì vô hạn lần mà không có DLQ hay khóa idempotency",
            opt_pitfall_summary="Thử lại dồn dập không nghỉ và không tách các bản ghi lỗi cố hữu ra khỏi luồng chính.",
            pitfall_branch_label="Retry tức thì vô hạn không có DLQ",
            pitfall_title="Kết cục: Poison Message làm kẹt cứng toàn bộ Worker và bắn trùng hiệu ứng phụ",
            pitfall_situation="Một vài job lỗi dữ liệu cứ thất bại lại nhảy ngay lên đầu hàng đợi nghìn lần mỗi giây, đồng thời các job lỗi nửa chừng gửi lặp email/ghi trùng dữ liệu.",
            pitfall_consequence="Các job hợp lệ của khách hàng khác bị dồn ứ phía sau không tới lượt chạy.",
            pitfall_impact="Tê liệt hàng đợi nền và gây bão tải lên dịch vụ phụ thuộc đang yếu.",
            pitfall_tradeoff="Retry không có backoff và không có trần max_retries nguy hiểm ngang với tấn công từ chối dịch vụ nội bộ.",
            pitfall_state="HTTP vẫn nhanh · Hàng đợi nền tắc nghẽn bởi vòng lặp retry vô tận",
            pitfall_trace=(
                ("t = 0ms..1000ms", "Worker Pool", "Chạy đi chạy lại cùng một poison job hàng trăm lần liên tiếp.", "CPU worker 100%, job mới bị kẹt"),
                ("t = 1200ms", "Dịch vụ đích", "Bị dội bão request retry không có khoảng nghỉ.", "Quá tải dây chuyền"),
            ),
            pitfall_safety_status="broken",
            pitfall_safety_detail="Các tác vụ lỗi không được giới hạn bởi max_retries để chuyển sang DLQ.",
            pitfall_op_name="Chống tắc nghẽn hàng đợi bởi Poison Message và bão retry",
            pitfall_op_status="broken",
            pitfall_op_detail="Thiếu exponential backoff, max_retries và DLQ làm kẹt toàn bộ năng lực xử lý nền.",
            opt_safe_label="Áp dụng Exponential Backoff có jitter, giới hạn max_retries chuyển sang DLQ kèm cảnh báo và xử lý Worker Idempotent",
            opt_safe_summary="Cho dịch vụ đích thời gian hồi phục, cô lập job hỏng vào DLQ và ngăn tác dụng phụ lặp.",
            safe_branch_label="Backoff + Max Retries sang DLQ + Idempotent Worker",
            safe_title="Kết cục: HTTP phản hồi tức thì, hàng đợi luôn thông suốt và cô lập an toàn mọi job lỗi",
            safe_situation="Job lỗi tạm thời được thử lại giãn cách dần; sau tối đa N lần vẫn lỗi sẽ chuyển gọn sang DLQ để kỹ sư kiểm tra và phát lại có kiểm soát.",
            safe_consequence="Hàng đợi chính không bao giờ bị poison message chặn đường và mỗi job chỉ tạo hiệu ứng nghiệp vụ tối đa 1 lần.",
            safe_impact="Kiến trúc xử lý nền bền vững, quan sát được và phục hồi an toàn.",
            safe_tradeoff="Cần gắn giám sát độ sâu của DLQ và công cụ replay lại từ DLQ sau khi sửa lỗi.",
            safe_state="HTTP ~8ms · Retry tối đa 5 lần có backoff rồi vào DLQ · 0 tác dụng phụ trùng",
            safe_trace=(
                ("t = 0ms", "HTTP Handler", "Đẩy job kèm idempotency_key vào hàng đợi và trả 202 trong 8ms.", "Phản hồi nhanh"),
                ("t = 50ms..30s", "Worker", "Thử lại theo backoff tăng dần; nếu quá max_retries thì chuyển sang DLQ và giải phóng luồng.", "Hàng đợi chính thông suốt"),
            ),
            safe_safety_detail="HTTP trả kết quả nhanh trong vài ms và mọi job lỗi đều bị chặn trần bởi max_retries sang DLQ.",
            safe_op_name="Cô lập lỗi vào DLQ và bảo vệ dịch vụ đích bằng Backoff",
            safe_op_detail="Không xảy ra bão retry và các job lành mạnh luôn được xử lý đúng hạn.",
        )

    def _build_generic_grounded_tree(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        grounding = question.replay_grounding
        assumptions = (
            tuple(grounding.environment_assumptions)
            if grounding and grounding.environment_assumptions
            else ("Hệ thống backend nhiều instance dùng chung cơ sở dữ liệu.",)
        )
        focus = (
            _grounding_vi(grounding.decision_focus[0])
            if grounding and grounding.decision_focus
            else "Lựa chọn cơ chế bảo vệ nguyên tử và ranh giới transaction."
        )
        bp = _CaseScenarioBlueprint(
            title=f"Decision Replay: {_resolve_case_title(question, is_en=False)}",
            summary="Mô phỏng đa nhánh bám sát các giả định môi trường và bất biến đã kiểm duyệt của câu hỏi.",
            root_matched_title="Điểm xuất phát từ bài làm: Hướng xử lý kiến trúc đã nêu",
            root_matched_situation="Bài làm của bạn đã đề cập hướng xử lý cốt lõi; chọn từng nhánh bên dưới để kiểm tra hệ quả Dữ liệu và Vận hành.",
            root_unspecified_title="Điểm xuất phát: Bài làm chưa nêu tường minh cơ chế bảo vệ nguyên tử",
            root_unspecified_situation="Bài làm gốc chưa xác định rõ cơ chế đồng bộ và ranh giới giao dịch ở điểm chốt này, hãy chọn một nhánh bên dưới để mô phỏng.",
            root_consequence=focus,
            root_state="Trạng thái khởi đầu dưới tải đồng thời nhiều instance",
            root_cues=(r"transaction", r"rollback", r"lock", r"khóa", r"update", r"index", r"cache", r"unique"),
            naive_cues=(r"khóa trong ram", r"kiểm tra ở ứng dụng", r"tách rời"),
            safe_mech_cues=(r"transaction", r"for\s+update", r"unique", r"atomic", r"nguyên tử"),
            pitfall_cues=(r"tách\s+2\s+transaction", r"giữ khóa lâu"),
            safe_verify_cues=(r"rollback", r"lock_timeout", r"đồng thời", r"concurrent"),
            opt_naive_label="Xử lý tách bước ở tầng ứng dụng (không bảo vệ nguyên tử tại nguồn dữ liệu chung)",
            opt_naive_summary="Đọc kiểm tra ở ứng dụng rồi mới gửi lệnh cập nhật tách rời.",
            naive_branch_label="Xử lý tách bước ở ứng dụng",
            naive_title="Kết cục: Vỡ bất biến dữ liệu khi các instance chạy song song",
            naive_situation="Hai request chạy đồng thời cùng vượt qua bước kiểm tra trước khi dữ liệu kịp cập nhật.",
            naive_consequence="Phát sinh ghi đè hoặc sai lệch trạng thái khi có sự cố giữa chừng.",
            naive_impact="Vi phạm bất biến cốt lõi của bài toán.",
            naive_tradeoff="Đơn giản khi chạy đơn luồng nhưng không an toàn trên môi trường đa instance.",
            naive_state="Hai luồng cùng ghi đè trạng thái chia sẻ (VỠ BẤT BIẾN)",
            naive_trace=(
                ("t = 0ms (song song)", "Request 1 & 2", "Cùng đọc trạng thái cũ trước khi bên kia kịp ghi.", "Cùng vượt điều kiện kiểm tra"),
                ("t = 7ms", "Database", "Ghi chồng hai lần liên tiếp không có ranh giới rollback.", "Bất biến bị phá vỡ"),
            ),
            naive_safety_detail="Không có khóa hoặc ràng buộc nguyên tử tại DB chung và thiếu ranh giới rollback.",
            naive_op_name="Rủi ro vận hành khi ghi đè đồng thời",
            naive_op_detail="Phát sinh dữ liệu sai lệch cần xử lý đối soát thủ công.",
            opt_mech_label="Đưa kiểm tra điều kiện và cập nhật về tầng cơ sở dữ liệu dùng chung",
            opt_mech_summary="Áp dụng khóa hoặc ràng buộc nguyên tử tại nguồn chân lý dữ liệu.",
            mech_branch_label="Bảo vệ nguyên tử tại DB dùng chung",
            mech_title="Điểm rẽ tiếp theo: Ranh giới Transaction, tác vụ chậm và kiểm thử xác nhận",
            mech_situation="Các thao tác tranh chấp đã được tuần tự hóa tại DB. Tiếp theo cần chốt ranh giới rollback và độ rộng cửa sổ giữ khóa.",
            mech_consequence="Giữ tác vụ chậm bên trong transaction hoặc tách rời các bước phụ thuộc sẽ gây nghẽn pool hoặc mất rollback.",
            mech_impact="Đúng hướng cơ chế chính, cần khóa chặt ranh giới giao dịch.",
            mech_tradeoff="Giữ transaction thuần thao tác DB ngắn gọn kèm timeout bảo vệ.",
            mech_state="DB tuần tự hóa truy cập trên bản ghi chia sẻ",
            mech_trace=(
                ("t = 0ms", "Request 1", "Giữ khóa hoặc kiểm tra điều kiện nguyên tử tại DB.", "Tài nguyên được bảo vệ"),
                ("t = 3ms (song song)", "Request 2", "Đợi ngắn để đọc trạng thái mới nhất sau khi Request 1 kết thúc.", "Không ghi đè chéo"),
            ),
            opt_pitfall_label="Chèn lời gọi mạng chậm vào giữa transaction đang giữ khóa (hoặc tách bước ghi phụ sang transaction riêng)",
            opt_pitfall_summary="Mở rộng cửa sổ giữ khóa hoặc làm gãy tính nguyên tử khi lỗi giữa chừng.",
            pitfall_branch_label="Giữ khóa qua I/O chậm / tách transaction",
            pitfall_title="Kết cục: Nguy cơ nghẽn Connection Pool hoặc không hoàn tác đủ khi bước phụ lỗi",
            pitfall_situation="Khóa dòng bị ngâm lâu theo độ trễ mạng ngoài hoặc giao dịch đầu đã commit trước khi bước sau thất bại.",
            pitfall_consequence="Hệ thống chịu độ trễ đuôi cao và tiềm ẩn lệch trạng thái phụ.",
            pitfall_impact="Suy giảm khả năng chịu tải thực tế dù đã có khóa.",
            pitfall_tradeoff="Cần gom đúng các bước DB có phụ thuộc vào 1 transaction ngắn và đẩy I/O mạng ra ngoài.",
            pitfall_state="Cửa sổ giữ khóa kéo dài gây chờ đợi dây chuyền",
            pitfall_trace=(
                ("t = 0ms", "Request 1", "Giữ khóa DB trong lúc thực hiện thêm tác vụ ngoài kéo dài.", "Khóa bị ngâm lâu"),
                ("t = 800ms", "Request 2..N", "Xếp hàng chờ khóa làm tăng độ trễ p99.", "Cảnh báo nghẽn vận hành"),
            ),
            pitfall_safety_status="uncertain",
            pitfall_safety_detail="Tách bước hoặc giữ giao dịch kéo dài làm suy yếu khả năng rollback sạch khi gặp sự cố.",
            pitfall_op_name="Độ rộng cửa sổ khóa và bảo vệ Connection Pool",
            pitfall_op_status="warning",
            pitfall_op_detail="Giữ khóa lâu không có lock_timeout dễ gây nghẽn dây chuyền khi tải tăng.",
            opt_safe_label="Gom các thao tác DB phụ thuộc trong 1 transaction ngắn gọn kèm lock_timeout và kịch bản kiểm chứng song song",
            opt_safe_summary="Bảo toàn trọn vẹn cả bất biến dữ liệu lẫn độ ổn định vận hành.",
            safe_branch_label="1 Transaction ngắn + lock_timeout + Kiểm chứng",
            safe_title="Kết cục: Bảo toàn bất biến cốt lõi và giữ ổn định vận hành dưới tải đồng thời",
            safe_situation="Mọi kiểm tra và cập nhật liên quan hoàn tất nguyên tử trong vài mili-giây tại DB chung; lỗi giữa chừng được rollback toàn vẹn.",
            safe_consequence="Dữ liệu luôn nhất quán trên mọi số lượng instance và connection pool được giải phóng nhanh.",
            safe_impact="Đáp ứng đầy đủ yêu cầu kỹ thuật của tình huống.",
            safe_tradeoff="Cần duy trì kiểm thử đồng thời và kiểm thử chèn lỗi rollback trong bộ test.",
            safe_state="Bất biến giữ nguyên · Thời gian giữ khóa vài mili-giây",
            safe_trace=(
                ("t = 0ms", "Request 1", "Mở transaction ngắn kèm lock_timeout, cập nhật nguyên tử rồi COMMIT.", "Thành công hoặc rollback trọn vẹn"),
                ("t = 5ms (song song)", "Request 2", "Nhận khóa ngay sau đó và xử lý dựa trên trạng thái mới nhất.", "Dữ liệu và vận hành an toàn"),
            ),
            safe_safety_detail="Giao dịch nguyên tử tại cơ sở dữ liệu chung bảo toàn trọn vẹn bất biến này.",
            safe_op_name="An toàn vận hành và thời lượng giữ khóa ngắn",
            safe_op_detail="Giữ transaction gọn kèm SET LOCAL lock_timeout giúp tránh treo cạn connection pool.",
        )
        del assumptions
        return self._build_from_blueprint(question, answer_text, bp)

    def _build_english_case_tree(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        diag_cid, mech_cid, ver_cid = _criterion_ids_for_question(question)
        grounding = question.replay_grounding
        assumptions = [
            _strip_arrows(a, is_en=True)
            for a in (
                grounding.environment_assumptions
                if grounding and grounding.environment_assumptions
                else ["Multi-instance backend sharing a single PostgreSQL database under concurrent load."]
            )
        ]
        invariants = [
            _strip_arrows(inv, is_en=True)
            for inv in (
                grounding.core_invariants
                if grounding and grounding.core_invariants
                else ["Preserve data invariants under concurrent load.", "Roll back cleanly when errors occur."]
            )
        ]
        focus = _strip_arrows(
            grounding.decision_focus[0]
            if grounding and grounding.decision_focus
            else "Choosing synchronization, indexing, and transaction boundaries.",
            is_en=True,
        )
        matched = _find_exact_quote_match(
            answer_text,
            (
                r"transaction", r"rollback", r"for\s+update", r"unique", r"update",
                r"index", r"cache", r"keyset", r"cursor", r"idempoten", r"outbox", r"pool", r"dlq", r"del",
            ),
        )
        alignment: ReplayAnswerAlignment = "matched_from_answer" if matched else "unspecified"
        mech_align, mech_q = _align_branch(matched)
        short_title = _resolve_case_title(question, is_en=True)
        return GeneratedTreeResponseDTO(
            title=f"Decision Replay: {short_title}",
            summary="Step-by-step simulated scenario grounded in the approved environment assumptions and core invariants.",
            root_node_id="root",
            nodes=[
                GeneratedNodeDTO(
                    id="root",
                    parent_id=None,
                    branch_label="Starting point",
                    depth=0,
                    origin="answer_start",
                    answer_alignment=alignment,
                    answer_quote=matched,
                    decision_stage="diagnosis",
                    criterion_id=diag_cid,
                    title="Starting point: Inspect concurrency and failure boundaries",
                    situation=(
                        "Your answer identifies a core mechanism; trace each branch below to inspect data and operational trade-offs."
                        if matched
                        else "The answer has not pinned down every boundary yet; pick a concrete design branch below to compare simulated outcomes."
                    ),
                    consequence_summary=focus,
                    system_impact="Initial baseline before applying shared-store guarantees and operational guards.",
                    tradeoff_note="Each branch highlights concrete trade-offs between data consistency, tail latency, and failure recovery.",
                    assumptions_used=assumptions,
                    state_delta="Initial state under concurrent multi-instance traffic",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="System context", event=assumptions[0], state_after="Ready for concurrent requests"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (concurrent)", actor="Decision point", event=focus, state_after="Select a design branch below"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_naive_path",
                            label="Naive app-layer check or unguarded multi-step execution",
                            action_summary="Separates checks, side effects, or offset scans without shared atomic guarantees.",
                            target_node_id="n_naive_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_grounded_mechanism",
                            label="Enforce shared-store mechanism (atomic SQL, keyset index, or cohesive lock)",
                            action_summary="Moves the core invariant check to the shared database or coordinated boundary.",
                            target_node_id="n_mechanism_choice",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_naive_leaf",
                    parent_id="root",
                    branch_label="Unguarded multi-step handling",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Simulated outcome: Race condition or severe degradation under load",
                    situation="Concurrent requests interleave between separate checks and writes before state updates commit cleanly.",
                    consequence_summary="Produces duplicate/skipped records, stale overwrites, or lock and pool saturation.",
                    system_impact="Violates core correctness and operational reliability invariants.",
                    tradeoff_note="Works in isolated single-request checks, but breaks under concurrent instances or partial failures.",
                    assumptions_used=assumptions,
                    state_delta="Shared state diverges or stalls under concurrent load",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 & 2", event="Read stale snapshot or scan unindexed range simultaneously.", state_after="Both pass naive app check"),
                        GeneratedTraceStepDTO(time_label="t = 12ms (concurrent)", actor="Database / Worker", event="Conflicting writes or partial failure leave inconsistent state.", state_after="Core invariant violated"),
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(
                                category="safety",
                                name=f"Data: {inv}",
                                status="broken",
                                detail="Lacks atomic shared-store enforcement or cohesive rollback boundary.",
                            )
                            for inv in invariants
                        ),
                        GeneratedInvariantDTO(
                            category="operational",
                            name="Operations: Stability and latency under concurrency",
                            status="broken",
                            detail="Causes inconsistent records or cascading contention requiring manual remediation.",
                        ),
                    ],
                    comparison_note="Simulated scenario illustrating why app-only checks break across multiple instances.",
                ),
                GeneratedNodeDTO(
                    id="n_mechanism_choice",
                    parent_id="root",
                    branch_label="Shared-store mechanism",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=mech_align,
                    answer_quote=mech_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Next split: Transaction scope, tie-breakers, and operational timeouts",
                    situation="The primary shared-store mechanism is in place; next decide how transaction boundaries, tie-breaker columns, or slow I/O are handled.",
                    consequence_summary="Even with the right core mechanism, holding slow I/O inside transactions or omitting tie-breakers creates subtle edge failures.",
                    system_impact="Primary race is blocked at the shared store; operational hygiene determines tail latency.",
                    tradeoff_note="Compare leaving slow I/O or unguarded edge cases open vs completing transaction and timeout hygiene.",
                    assumptions_used=assumptions,
                    state_delta="Core mechanism active; evaluating boundary and operational guards",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1", event="Enters shared-store guard or indexed predicate.", state_after="Primary invariant protected"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (concurrent)", actor="Request 2", event="Serialized or filtered cleanly; waiting on boundary completion.", state_after="Inspecting operational edge cases"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_boundary_pitfall",
                            label="Keep slow external I/O inside lock or omit tie-breaker / timeout guard",
                            action_summary="Leaves transaction window wide or misses secondary edge-case protection.",
                            target_node_id="n_pitfall_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_verified_safe",
                            label="Short DB-only boundary with complete tie-breakers, timeouts, and verification",
                            action_summary="Keeps locks brief, enforces complete constraints, and verifies concurrent edge cases.",
                            target_node_id="n_safe_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_pitfall_leaf",
                    parent_id="n_mechanism_choice",
                    branch_label="Incomplete boundary hygiene",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Simulated outcome: Core mechanism holds, but edge contention spikes",
                    situation="Holding network I/O inside an open transaction or omitting tie-breaker/timeout guards degrades behavior under burst traffic.",
                    consequence_summary="Tail latency rises and edge-case retries or connection-pool waits accumulate.",
                    system_impact="Partial protection: primary race is reduced, yet operational resilience suffers under spikes.",
                    tradeoff_note="Separate external calls from DB locks and add explicit timeout/tie-breaker rules.",
                    assumptions_used=assumptions,
                    state_delta="Elevated lock wait or edge-case anomaly under burst traffic",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1", event="Holds DB resource while waiting on slow step or unguarded tie.", state_after="Resource held longer than needed"),
                        GeneratedTraceStepDTO(time_label="t = 350ms (concurrent)", actor="Queued requests", event="Wait behind open transaction or encounter boundary tie.", state_after="Tail latency warning"),
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(
                                category="safety",
                                name=f"Data: {inv}",
                                status="warning" if idx == len(invariants) - 1 else "preserved",
                                detail="Primary guard holds, but secondary boundary or tie-breaker remains vulnerable.",
                            )
                            for idx, inv in enumerate(invariants)
                        ),
                        GeneratedInvariantDTO(
                            category="operational",
                            name="Operations: Contention window and pool saturation",
                            status="warning",
                            detail="Wide transaction windows or missing timeouts risk exhausting worker pools under load.",
                        ),
                    ],
                    comparison_note="Highlights the common gap between choosing the right mechanism and hardening its operational boundary.",
                ),
                GeneratedNodeDTO(
                    id="n_safe_leaf",
                    parent_id="n_mechanism_choice",
                    branch_label="Complete atomic & operational guard",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Expected outcome (simulated): All data and operational invariants preserved",
                    situation="Atomic constraints, deterministic tie-breakers, and short timeout-bounded transactions operate cohesively.",
                    consequence_summary="Concurrent requests complete deterministically and partial failures roll back cleanly.",
                    system_impact="Maintains correctness and predictable p99 latency across all application instances.",
                    tradeoff_note="Pair production timeouts with automated concurrent and failure-injection tests.",
                    assumptions_used=assumptions,
                    state_delta="Consistent shared state with bounded millisecond lock/query windows",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1", event="Executes short atomic boundary with deterministic guards and commits.", state_after="Committed cleanly"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (concurrent)", actor="Request 2", event="Observes post-commit state deterministically with zero corruption.", state_after="All invariants preserved"),
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(
                                category="safety",
                                name=f"Data: {inv}",
                                status="preserved",
                                detail="Protected end to end by atomic shared-store constraints and cohesive rollback boundaries.",
                            )
                            for inv in invariants
                        ),
                        GeneratedInvariantDTO(
                            category="operational",
                            name="Operations: Bounded contention and timeout hygiene",
                            status="preserved",
                            detail="Short DB-only transactions and explicit timeouts keep connection pools healthy.",
                        ),
                    ],
                    comparison_note="Reference simulated branch preserving both data safety and operational stability.",
                ),
            ],
        )

    def _build_inventory_race_tree_en(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        diag_cid, mech_cid, ver_cid = _criterion_ids_for_question(question)
        assumptions = [
            _strip_arrows(a, is_en=True)
            for a in (
                question.replay_grounding.environment_assumptions
                if question.replay_grounding
                else ["2+ app instances sharing 1 PostgreSQL database (Read Committed), initial stock = 1."]
            )
        ]
        invariants = [
            _strip_arrows(inv, is_en=True)
            for inv in (
                question.replay_grounding.core_invariants
                if question.replay_grounding
                else ["At most 1 order created when stock = 1", "Inventory stock never drops below 0"]
            )
        ]
        db_quote = _find_exact_quote_match(
            answer_text, (r"for\s+update", r"where\s+stock\s*>=\s*1", r"atomic", r"transaction", r"rollback")
        )
        alignment: ReplayAnswerAlignment = "matched_from_answer" if db_quote else "unspecified"
        mech_align, mech_q = _align_branch(db_quote)
        return GeneratedTreeResponseDTO(
            title="Decision Replay: Inventory race condition with 1 item remaining",
            summary="Step-by-step simulated scenario of two concurrent purchase requests across multiple app instances sharing PostgreSQL.",
            root_node_id="root",
            nodes=[
                GeneratedNodeDTO(
                    id="root",
                    parent_id=None,
                    branch_label="Starting point",
                    depth=0,
                    origin="answer_start",
                    answer_alignment=alignment,
                    answer_quote=db_quote,
                    decision_stage="diagnosis",
                    criterion_id=diag_cid,
                    title="Starting point: Multi-instance stock contention",
                    situation="When stock = 1 and two purchase requests arrive concurrently on separate instances, locking strategy and transaction boundaries determine whether stock oversells.",
                    consequence_summary="Choose one of the strategies below (or propose your own branch) to compare data safety and lock contention.",
                    system_impact="Initial state before picking locking and rollback behavior.",
                    tradeoff_note="Each option balances lock duration, error handling, and pool overhead differently.",
                    assumptions_used=assumptions,
                    state_delta="Initial: stock = 1, orders = 0, 2 concurrent requests",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="PostgreSQL", event="Product starts at stock = 1.", state_after="stock = 1, orders = 0"),
                        GeneratedTraceStepDTO(time_label="t = 1ms (concurrent)", actor="Instance A & B", event="Req 1 and Req 2 arrive nearly simultaneously.", state_after="Select a branch below to simulate"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_app_check",
                            label="SELECT stock first, check `stock >= 1` in app code (or local RAM lock)",
                            action_summary="Splits read and write without PostgreSQL row locking.",
                            target_node_id="n_app_race",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_db_sync",
                            label="Synchronize at PostgreSQL (`UPDATE ... WHERE stock >= 1` or `SELECT ... FOR UPDATE`)",
                            action_summary="Serializes concurrent decrements at the shared database row.",
                            target_node_id="n_tx_boundary",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_app_race",
                    parent_id="root",
                    branch_label="Unguarded app check",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Simulated outcome: Oversold inventory (stock = -1)",
                    situation="Both instances read `stock = 1` under Read Committed before either commits, then both decrement stock.",
                    consequence_summary="Creates 2 orders for 1 physical item and pushes stock negative.",
                    system_impact="Breaks core single-order and non-negative stock invariants.",
                    tradeoff_note="Per-instance RAM locks cannot serialize requests across multiple instances.",
                    assumptions_used=assumptions,
                    state_delta="stock = -1, orders = 2 (OVERSOLD)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Instance A & B", event="Both run plain SELECT stock and read 1.", state_after="stock = 1 on both"),
                        GeneratedTraceStepDTO(time_label="t = 6ms (concurrent)", actor="PostgreSQL", event="Both issue blind decrements and create 2 orders.", state_after="stock = -1, orders = 2"),
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(category="safety", name=f"Data: {inv}", status="broken", detail="No shared DB row lock or atomic conditional UPDATE prevented double decrement.")
                            for inv in invariants
                        ),
                        GeneratedInvariantDTO(category="operational", name="Operations: Post-incident manual recovery", status="broken", detail="Requires manual refund and inventory reconciliation."),
                    ],
                    comparison_note="Illustrates classic check-then-act race conditions across independent app instances.",
                ),
                GeneratedNodeDTO(
                    id="n_tx_boundary",
                    parent_id="root",
                    branch_label="PostgreSQL row guard",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=mech_align,
                    answer_quote=mech_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Next split: Transaction scope around order insert and external I/O",
                    situation="PostgreSQL serializes the stock decrement; next decide whether order creation shares the same short DB transaction or holds slow HTTP calls inside the lock.",
                    consequence_summary="Keeping slow HTTP calls inside an open row lock stalls the pool, while cohesive DB-only transactions stay fast and atomic.",
                    system_impact="Row lock active on product row; awaiting transaction completion.",
                    tradeoff_note="Keep only DB writes in the transaction and move external HTTP notifications out via Outbox.",
                    assumptions_used=assumptions,
                    state_delta="Req 1 holds row lock; Req 2 waits on row lock",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Req 1 (PostgreSQL)", event="Acquires row lock via UPDATE WHERE stock >= 1.", state_after="1 row locked"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (concurrent)", actor="Req 2 (PostgreSQL)", event="Waits on row lock until Req 1 commits or rolls back.", state_after="Serialized safely"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_for_update_slow",
                            label="Keep a slow external HTTP call inside the open row-locked transaction",
                            action_summary="Holds row lock and DB connection while waiting on external network I/O.",
                            target_node_id="n_pool_exhaust",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_atomic_ok",
                            label="Short single DB transaction (`UPDATE ... WHERE stock >= 1` + insert order + `COMMIT`)",
                            action_summary="Enforces atomic check-and-decrement plus order insert with zero external I/O inside the lock.",
                            target_node_id="n_atomic_ok",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_pool_exhaust",
                    parent_id="n_tx_boundary",
                    branch_label="Slow I/O inside transaction",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Simulated outcome: Data safe, but pool and lock contention spikes",
                    situation="Keeping a slow external HTTP call inside the open transaction forces queued requests to block while holding DB connections.",
                    consequence_summary="Data invariants hold, yet tail latency surges and the connection pool can saturate.",
                    system_impact="Operational bottleneck despite passing data correctness.",
                    tradeoff_note="Move slow HTTP calls outside transactions (Outbox/async workflow) and set `SET LOCAL lock_timeout`.",
                    assumptions_used=assumptions,
                    state_delta="stock = 0, orders = 1, pool connections blocked over 1.2s",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Req 1", event="Acquires row lock, then stalls waiting 1200ms on external HTTP call before COMMIT.", state_after="Row lock + pool slot held"),
                        GeneratedTraceStepDTO(time_label="t = 5ms (concurrent)", actor="Req 2+", event="Blocks waiting for row lock while occupying connection pool slots.", state_after="Pool saturation risk"),
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(category="safety", name=f"Data: {inv}", status="preserved", detail="Row locking still prevents double decrement.")
                            for inv in invariants
                        ),
                        GeneratedInvariantDTO(category="operational", name="Operations: Connection pool and lock-hold duration", status="warning", detail="Holding external I/O inside an open transaction causes tail latency and pool exhaustion."),
                    ],
                    comparison_note="Shows why separating slow I/O from DB locks matters even when row locking keeps data accurate.",
                ),
                GeneratedNodeDTO(
                    id="n_atomic_ok",
                    parent_id="n_tx_boundary",
                    branch_label="Short atomic DB transaction",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Expected outcome (simulated): Strictly 1 order created, stock stays >= 0",
                    situation="Req 1 updates `stock = stock - 1 WHERE stock >= 1`, inserts the order, and commits. Req 2 sees `0 rows affected` and exits cleanly.",
                    consequence_summary="Guarantees no oversell and full rollback if inserting into `orders` fails.",
                    system_impact="Preserves every invariant across all instances.",
                    tradeoff_note="Requires only 1 SQL round-trip for stock check+decrement and takes lightweight `FOR NO KEY UPDATE` lock.",
                    assumptions_used=assumptions,
                    state_delta="stock = 0, orders = 1, 0 oversells",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Req 1 (PostgreSQL)", event="Atomic UPDATE decrements stock (1 row affected), inserts order, COMMIT and release lock.", state_after="stock = 0, orders = 1, lock = released"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (concurrent)", actor="Req 2 (PostgreSQL)", event="Waits briefly for row lock, evaluates WHERE stock >= 1 with 0 rows affected, ends cleanly.", state_after="stock = 0, orders = 1 (out of stock)"),
                    ],
                    is_terminal=True,
                    invariants=[
                        *(
                            GeneratedInvariantDTO(category="safety", name=f"Data: {inv}", status="preserved", detail="Enforced atomically inside a single PostgreSQL transaction.")
                            for inv in invariants
                        ),
                        GeneratedInvariantDTO(category="operational", name="Operations: Lock window and throughput", status="preserved", detail="Short DB-only transaction with 1 round-trip and optional lock_timeout protects the pool."),
                    ],
                    comparison_note="Reference strategy protecting both correctness and connection-pool efficiency.",
                ),
            ],
        )

    def _build_transfer_deadlock_tree_en(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        diag_cid, mech_cid, ver_cid = _criterion_ids_for_question(question)
        assumptions = [
            _strip_arrows(a, is_en=True)
            for a in (
                question.replay_grounding.environment_assumptions
                if question.replay_grounding
                else ["Two concurrent wallet transfers: T1 (11111 to 22222) and T2 (22222 to 11111)."]
            )
        ]
        matched = _find_exact_quote_match(
            answer_text, (r"min", r"max", r"order", r"sort", r"for\s+update", r"deadlock")
        )
        alignment: ReplayAnswerAlignment = "matched_from_answer" if matched else "unspecified"
        mech_align, mech_q = _align_branch(matched)
        return GeneratedTreeResponseDTO(
            title="Decision Replay: Preventing deadlocks in two-way wallet transfers",
            summary="Simulating opposing concurrent transfers between wallets 11111 and 22222.",
            root_node_id="root",
            nodes=[
                GeneratedNodeDTO(
                    id="root",
                    parent_id=None,
                    branch_label="Starting point",
                    depth=0,
                    origin="answer_start",
                    answer_alignment=alignment,
                    answer_quote=matched,
                    decision_stage="diagnosis",
                    criterion_id=diag_cid,
                    title="Starting point: Opposite-direction wallet locks",
                    situation="T1 transfers 100 from 11111 to 22222 while T2 simultaneously transfers 50 from 22222 to 11111.",
                    consequence_summary="Compare lock acquisition ordering and balance validation placement below.",
                    system_impact="Initial state: wallet(11111)=200, wallet(22222)=200, total=400.",
                    tradeoff_note="Lock acquisition order determines whether circular waits can occur.",
                    assumptions_used=assumptions,
                    state_delta="11111 = 200, 22222 = 200, sum = 400",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="PostgreSQL", event="Both wallets start with balance 200.", state_after="sum = 400"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (concurrent)", actor="T1 & T2", event="Two reverse transfers arrive concurrently.", state_after="Choose locking order below"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_naive_order",
                            label="Lock source wallet first, then destination wallet",
                            action_summary="Locks in parameter order (11111 then 22222 vs 22222 then 11111).",
                            target_node_id="n_deadlock_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_sorted_order",
                            label="Canonical lock ordering (always lock lower wallet ID first)",
                            action_summary="Sorts wallet IDs ascending before acquiring `SELECT ... FOR UPDATE` row locks.",
                            target_node_id="n_sorted_mid",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_deadlock_leaf",
                    parent_id="root",
                    branch_label="Unordered source-then-dest locking",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Simulated outcome: Circular wait triggers PostgreSQL DeadlockDetected",
                    situation="T1 holds 11111 and waits for 22222 while T2 holds 22222 and waits for 11111.",
                    consequence_summary="PostgreSQL aborts one transaction after deadlock_timeout so the other can proceed, requiring retry handling.",
                    system_impact="Deadlock aborts requests and spikes retry latency under hot accounts.",
                    tradeoff_note="Relying solely on retry still stalls transactions for `deadlock_timeout` (~1s default).",
                    assumptions_used=assumptions,
                    state_delta="Deadlock detected; 1 transaction rolled back",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 & T2", event="T1 locks 11111; T2 simultaneously locks 22222.", state_after="Both hold 1 lock"),
                        GeneratedTraceStepDTO(time_label="t = 5ms (concurrent)", actor="Circular Wait", event="T1 requests 22222 and T2 requests 11111.", state_after="DeadlockDetected aborted"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Data: No lock deadlock cycle", status="broken", detail="Opposite acquisition orders create a circular wait."),
                        GeneratedInvariantDTO(category="safety", name="Data: Conserve total wallet balance", status="preserved", detail="Rollback restores victim wallet atomically."),
                        GeneratedInvariantDTO(category="operational", name="Operations: Predictable tail latency", status="warning", detail="Deadlock detection waits up to deadlock_timeout (~1s) before aborting."),
                    ],
                    comparison_note="Demonstrates why locking arbitrary source-then-destination causes cyclic waits.",
                ),
                GeneratedNodeDTO(
                    id="n_sorted_mid",
                    parent_id="root",
                    branch_label="Canonical ID lock order",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment=mech_align,
                    answer_quote=mech_q,
                    decision_stage="mechanism",
                    criterion_id=mech_cid,
                    title="Next split: Where `balance >= amount` is verified relative to row locks",
                    situation="Both T1 and T2 sort lock acquisition as `11111` then `22222`, eliminating circular waits. Next check whether balance validation runs before or after acquiring row locks.",
                    consequence_summary="Checking balance before acquiring row locks allows concurrent debits to push a wallet negative.",
                    system_impact="Deadlocks eliminated; verifying non-negative balance invariant.",
                    tradeoff_note="Always validate `balance >= amount` after `SELECT ... FOR UPDATE` inside the same transaction.",
                    assumptions_used=assumptions,
                    state_delta="T1 holds locks on 11111 & 22222; T2 waits cleanly in order",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1", event="Locks wallet 11111 then 22222 in ascending ID order.", state_after="Holds both row locks"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (concurrent)", actor="T2", event="Also requests wallet 11111 first and waits without cycle.", state_after="Zero circular wait"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_stale_balance",
                            label="Check `balance >= amount` before opening the locked transaction",
                            action_summary="Validates balance on an unlocked read before acquiring `FOR UPDATE` locks.",
                            target_node_id="n_negative_balance_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_locked_balance",
                            label="Validate `balance >= amount` inside the locked transaction + `SET LOCAL lock_timeout`",
                            action_summary="Checks current locked balance atomically and bounds lock wait duration.",
                            target_node_id="n_sorted_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_negative_balance_leaf",
                    parent_id="n_sorted_mid",
                    branch_label="Balance check outside lock",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Simulated outcome: Zero deadlocks, but concurrent debits overdraft wallet",
                    situation="Two concurrent debits of 150 from wallet 11111 (balance 200) both pass the unlocked pre-check before locking and subtracting.",
                    consequence_summary="Deadlocks are avoided, yet wallet 11111 drops to -100 because the check happened outside the lock.",
                    system_impact="Breaks the non-negative wallet balance invariant.",
                    tradeoff_note="Deadlock prevention alone is half the fix; business predicates must run on locked state.",
                    assumptions_used=assumptions,
                    state_delta="wallet(11111) = -100 (OVERDRAWN), deadlocks = 0",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Two concurrent debits", event="Both read unlocked balance = 200 >= 150.", state_after="Both pass pre-check"),
                        GeneratedTraceStepDTO(time_label="t = 6ms (concurrent)", actor="PostgreSQL", event="Acquire sorted locks sequentially and subtract 150 twice.", state_after="wallet(11111) = -100"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Data: No lock deadlock cycle", status="preserved", detail="Sorted lock order prevented circular waits."),
                        GeneratedInvariantDTO(category="safety", name="Data: No negative wallet balance", status="broken", detail="Unlocked pre-check allowed balance to drop below zero."),
                        GeneratedInvariantDTO(category="operational", name="Operations: Predicate integrity inside lock", status="warning", detail="Move balance >= amount validation inside the FOR UPDATE transaction."),
                    ],
                    comparison_note="Shows why canonical lock ordering must be paired with in-lock balance validation.",
                ),
                GeneratedNodeDTO(
                    id="n_sorted_leaf",
                    parent_id="n_sorted_mid",
                    branch_label="Canonical ID order + in-lock check",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    decision_stage="verification",
                    criterion_id=ver_cid,
                    title="Expected outcome (simulated): Zero deadlocks, 150 + 250 = 400",
                    situation="Both T1 and T2 sort lock order as `11111` then `22222` and verify `balance >= amount` after locking. T1 commits; T2 runs cleanly afterward.",
                    consequence_summary="Eliminates circular waits, preserves total balance 400, and prevents negative balances.",
                    system_impact="Consistent balances with zero deadlock aborts.",
                    tradeoff_note="Pair canonical ordering with `SET LOCAL lock_timeout` for hot-wallet contention.",
                    assumptions_used=assumptions,
                    state_delta="wallet(11111) = 150, wallet(22222) = 250, sum = 400, deadlocks = 0",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1", event="Locks 11111 then 22222, verifies balance, transfers 100, COMMIT and release locks.", state_after="11111 = 100, 22222 = 300"),
                        GeneratedTraceStepDTO(time_label="t = 3ms (concurrent)", actor="T2", event="Waits on 11111, locks 11111 then 22222, verifies balance, transfers 50, COMMIT.", state_after="11111 = 150, 22222 = 250, deadlocks = 0"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Data: No lock deadlock cycle", status="preserved", detail="Deterministic ascending lock order prevents circular waits."),
                        GeneratedInvariantDTO(category="safety", name="Data: Conserve total wallet balance", status="preserved", detail="Total remains 400 (150 + 250)."),
                        GeneratedInvariantDTO(category="safety", name="Data: No negative wallet balance", status="preserved", detail="Balance >= amount checked after row locks are acquired."),
                        GeneratedInvariantDTO(category="operational", name="Operations: Serialized lock wait efficiency", status="preserved", detail="Short transaction + SET LOCAL lock_timeout protects pool."),
                    ],
                    comparison_note="Reference strategy eliminating circular deadlocks while upholding balance invariants.",
                ),
            ],
        )


class AntigravityReplaySimulator:
    """Live Decision Replay generator calling local signed-in Antigravity CLI (`agy`)."""

    def __init__(
        self,
        *,
        model_id: str = DEFAULT_ANTIGRAVITY_MODEL,
        timeout_seconds: float = DEFAULT_ANTIGRAVITY_TIMEOUT_SECONDS,
        limits: GeminiLimits = GeminiLimits(),
        budget: RequestBudgetRepository | None = None,
        executable: str = DEFAULT_ANTIGRAVITY_EXECUTABLE,
        prompt_builder: ReplayPromptBuilder | None = None,
        runner: Any = None,
    ) -> None:
        self.model_id = model_id
        self.timeout_seconds = timeout_seconds
        self.limits = limits
        self._budget = budget or RequestBudget(limits.request_budget, None)
        self.executable = executable
        self._prompt_builder = prompt_builder or ReplayPromptBuilder()
        self._runner = runner

    @classmethod
    def from_settings(cls, settings: Any) -> AntigravityReplaySimulator:
        budget_path = (
            None
            if str(settings.database_path) == ":memory:"
            else Path(settings.database_path)
        )
        return cls(
            model_id=settings.antigravity_model or DEFAULT_ANTIGRAVITY_MODEL,
            timeout_seconds=settings.antigravity_timeout_seconds,
            limits=settings.gemini_limits,
            budget=RequestBudget(settings.gemini_limits.request_budget, budget_path),
            executable=settings.antigravity_executable,
        )

    def _build_command(self, executable: str, schema: dict[str, Any]) -> list[str]:
        timeout_arg = (
            int(self.timeout_seconds)
            if self.timeout_seconds.is_integer()
            else self.timeout_seconds
        )
        return [
            executable,
            "--settings",
            json.dumps(AntigravityProvider.session_settings()),
            "--model",
            self.model_id,
            "--disable-slash-commands",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--json-schema",
            json.dumps(schema, ensure_ascii=False),
            "--print-timeout",
            f"{timeout_arg}s",
        ]

    def _invoke_structured(
        self,
        prompt: str,
        schema: dict[str, Any],
        validator: Any | None = None,
    ) -> Any:
        helper = AntigravityProvider(
            model_id=self.model_id,
            timeout_seconds=self.timeout_seconds,
            limits=self.limits,
            budget=self._budget,
            executable=self.executable,
            runner=self._runner,
        )
        executable = helper.executable_path()
        if executable is None:
            raise AntigravityProviderError(
                ProviderErrorKind.CONFIG,
                "Antigravity CLI (`agy`) is unavailable; install and sign in before live Decision Replay.",
                retryable=False,
            )
        if len(prompt.encode("utf-8")) > MAX_REQUEST_BYTES:
            raise AntigravityProviderError(
                ProviderErrorKind.INPUT_LIMIT,
                "Decision Replay payload exceeds safety byte limit.",
                retryable=False,
            )
        command = self._build_command(executable, schema)
        correction_hint: str | None = None
        for attempt in range(self.limits.max_retries + 1):
            attempt_prompt = (
                prompt
                if correction_hint is None
                else (
                    f"{prompt}\n\n"
                    f"VALIDATION CORRECTION (attempt {attempt + 1}): {correction_hint} "
                    "Return strict JSON matching the schema."
                )
            )
            stdin_ndjson = (
                json.dumps({"event": "user", "message": {"content": attempt_prompt}}, ensure_ascii=False)
                + "\n"
            )
            if len(stdin_ndjson.encode("utf-8")) > self.limits.input_bytes:
                raise AntigravityProviderError(ProviderErrorKind.INPUT_LIMIT, "Request exceeds byte limit.")
            try:
                try:
                    reserved = self._budget.reserve()
                except RepositoryError:
                    raise AntigravityProviderError(
                        ProviderErrorKind.CONFIG, "Cannot reserve request budget."
                    ) from None
                if not reserved:
                    raise AntigravityProviderError(
                        ProviderErrorKind.QUOTA, "Configured request budget exhausted."
                    )

                with tempfile.TemporaryDirectory(prefix="interview-replay-agy-") as workdir:
                    runner = self._runner or helper._bounded_runner
                    proc = runner(
                        command,
                        input=stdin_ndjson,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        timeout=self.timeout_seconds + 10.0,
                        cwd=workdir,
                        env=helper.subscription_environment(),
                        shell=False,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    )
            except subprocess.TimeoutExpired:
                error = AntigravityProviderError(
                    ProviderErrorKind.TIMEOUT,
                    "Antigravity CLI timed out while generating Decision Replay; saved answer is unchanged.",
                    retryable=True,
                )
                if attempt >= self.limits.max_retries:
                    raise error from None
                continue
            except (OSError, UnicodeError):
                raise AntigravityProviderError(
                    ProviderErrorKind.NETWORK,
                    "Cannot execute Antigravity CLI; check installation and sign-in.",
                    retryable=True,
                ) from None

            if max(len(proc.stdout.encode("utf-8")), len(proc.stderr.encode("utf-8"))) > MAX_RESPONSE_BYTES:
                raise AntigravityProviderError(
                    ProviderErrorKind.INVALID_OUTPUT,
                    "Antigravity replay response exceeded byte limit.",
                    retryable=False,
                )
            try:
                raw_dict = self._extract_json_result(proc.returncode, proc.stdout, proc.stderr)
                if validator is not None:
                    try:
                        return validator(raw_dict)
                    except (ValidationError, ValueError) as err:
                        raise AntigravityProviderError(
                            ProviderErrorKind.INVALID_OUTPUT,
                            f"Invalid AI Decision Replay payload: {err}",
                            retryable=True,
                        ) from None
                return raw_dict
            except AntigravityProviderError as err:
                if (
                    attempt >= self.limits.max_retries
                    or not err.retryable
                    or err.code not in {ProviderErrorKind.INVALID_OUTPUT, ProviderErrorKind.TIMEOUT, ProviderErrorKind.QUOTA}
                ):
                    raise
                if err.code is ProviderErrorKind.INVALID_OUTPUT:
                    correction_hint = str(err)
                time.sleep(min(2.0, 0.5 * (attempt + 1)))
        raise AntigravityProviderError(
            ProviderErrorKind.INVALID_OUTPUT, "Decision Replay generation failed after retries."
        )

    @staticmethod
    def _extract_json_result(returncode: int, stdout: str, stderr: str) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        malformed = False
        for line in stdout.splitlines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError:
                malformed = True
                continue
            if not isinstance(event, dict):
                malformed = True
                continue
            if event.get("event") == "result" and isinstance(event.get("result"), dict):
                results.append(event["result"])
        has_runtime_error = any(line.startswith("AGY_ERROR:") for line in stderr.splitlines())
        if (
            has_runtime_error
            or returncode != 0
            or len(results) != 1
            or results[0].get("status") != "SUCCESS"
        ):
            AntigravityProvider._raise_provider_failure(stderr, results)
        if malformed:
            raise AntigravityProviderError(
                ProviderErrorKind.INVALID_OUTPUT,
                "Antigravity CLI emitted malformed NDJSON lines.",
                retryable=True,
            )
        content = results[0].get("structured_output")
        if content is None:
            content = results[0].get("response")
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except ValueError as err:
                raise AntigravityProviderError(
                    ProviderErrorKind.INVALID_OUTPUT,
                    f"Replay output is not valid JSON: {err}",
                    retryable=True,
                ) from None
        if not isinstance(content, dict):
            raise AntigravityProviderError(
                ProviderErrorKind.INVALID_OUTPUT,
                "Replay output must be a JSON object.",
                retryable=True,
            )
        return content

    def generate_initial_tree(
        self,
        *,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...] = (),
    ) -> ReplayTreeGenerationResult:
        user_json = self._prompt_builder.build_initial_tree_json(
            question=question,
            answer_text=answer_text,
            evaluation_notes=evaluation_notes,
        )
        prompt = (
            f"{self._prompt_builder.system_instruction()}\n"
            "Submit the replay tree JSON using the finish structured-output tool only. "
            "Do not use command, file, workspace, web, or MCP tools.\n"
            f"{user_json}"
        )
        schema = GeneratedTreeResponseDTO.model_json_schema()

        def _validate_tree(raw_dict: dict[str, Any]) -> tuple[GeneratedTreeResponseDTO, str, tuple[ReplayTreeNode, ...]]:
            dto = GeneratedTreeResponseDTO.model_validate(raw_dict)
            root_id, nodes = validate_and_anchor_tree(dto, answer_text=answer_text)
            return dto, root_id, nodes

        dto, root_id, nodes = self._invoke_structured(prompt, schema, validator=_validate_tree)
        return ReplayTreeGenerationResult(
            title=_strip_arrows(dto.title),
            summary=_strip_arrows(dto.summary),
            root_node_id=root_id,
            nodes=nodes,
            prompt_version=self._prompt_builder.version,
            model_id=self.model_id,
            demo_mode_label=None,
        )

    def simulate_custom_branch(
        self,
        *,
        question: Question,
        parent_node: ReplayTreeNode,
        path_titles: tuple[str, ...],
        answer_text: str | None,
        user_proposal: str,
        new_node_id: str,
        new_option_id: str,
    ) -> CustomBranchGenerationResult:
        user_json = self._prompt_builder.build_custom_branch_json(
            question=question,
            parent_node=parent_node,
            path_titles=path_titles,
            answer_text=answer_text,
            user_proposal=user_proposal,
        )
        prompt = (
            f"{self._prompt_builder.system_instruction()}\n"
            "Submit the custom branch JSON using the finish structured-output tool only. "
            "Do not use command, file, workspace, web, or MCP tools.\n"
            f"{user_json}"
        )
        schema = GeneratedCustomBranchResponseDTO.model_json_schema()
        dto: GeneratedCustomBranchResponseDTO = self._invoke_structured(
            prompt, schema, validator=GeneratedCustomBranchResponseDTO.model_validate
        )
        now = datetime.now(UTC)
        clean_proposal = _strip_arrows(user_proposal.strip())
        node = ReplayTreeNode(
            id=new_node_id,
            parent_id=parent_node.id,
            branch_label=_strip_arrows(dto.branch_label),
            depth=parent_node.depth + 1,
            origin="custom_user_branch",
            answer_alignment="what_if_branch",
            title=_strip_arrows(dto.title),
            situation=_strip_arrows(dto.situation),
            consequence_summary=_strip_arrows(dto.consequence_summary),
            system_impact=_strip_arrows(dto.system_impact),
            tradeoff_note=_strip_arrows(dto.tradeoff_note),
            decision_stage="mechanism",
            assumptions_used=tuple(_strip_arrows(a) for a in dto.assumptions_used),
            state_delta=_strip_arrows(dto.state_delta),
            trace_steps=tuple(
                ReplayTraceStep(
                    actor=_strip_arrows(s.actor),
                    event=_strip_arrows(s.event),
                    state_after=_strip_arrows(s.state_after) if s.state_after else None,
                    time_label=_strip_arrows(s.time_label) if s.time_label else None,
                )
                for s in dto.trace_steps
            ),
            is_terminal=True,
            invariants=tuple(
                ReplayInvariantCheck(
                    name=_strip_arrows(i.name),
                    status=i.status,
                    detail=_strip_arrows(i.detail),
                    category=i.category,
                )
                for i in dto.invariants
            ),
            comparison_note=_strip_arrows(dto.comparison_note),
            options=(),
            user_proposal=user_proposal.strip(),
            created_at=now,
        )
        short_label = clean_proposal if len(clean_proposal) <= 64 else f"{clean_proposal[:61]}..."
        option = ReplayOptionBranch(
            option_id=new_option_id,
            label=_strip_arrows(dto.branch_label) or f"Tự thử: {short_label}",
            action_summary=clean_proposal,
            target_node_id=new_node_id,
        )
        return CustomBranchGenerationResult(
            node=node,
            option=option,
            model_id=self.model_id,
        )


__all__ = [
    "AntigravityReplaySimulator",
    "CustomBranchGenerationResult",
    "FixtureReplaySimulator",
    "GeneratedCustomBranchResponseDTO",
    "GeneratedInvariantDTO",
    "GeneratedNodeDTO",
    "GeneratedOptionDTO",
    "GeneratedTraceStepDTO",
    "GeneratedTreeResponseDTO",
    "MAX_PREBUILT_DEPTH",
    "MAX_PREBUILT_NODES",
    "ReplaySimulator",
    "ReplayTreeGenerationResult",
    "validate_and_anchor_tree",
]
