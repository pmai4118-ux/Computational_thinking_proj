"""AI & Fixture Decision Replay simulators with strict schema and exact-quote anchoring."""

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
    answer_alignment: Literal["matched_from_answer", "unspecified", "what_if_branch"]
    title: str = Field(min_length=1)
    situation: str = Field(min_length=1)
    consequence_summary: str = Field(min_length=1)
    system_impact: str = Field(min_length=1)
    tradeoff_note: str = Field(min_length=1)
    answer_quote: str | None = None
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
) -> tuple[str, tuple[ReplayTreeNode, ...]]:
    """Validate acyclic bounded tree topology and enforce exact-quote anti-guessing rules."""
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
        alignment = item.answer_alignment
        quote = item.answer_quote
        quote_start: int | None = None
        quote_end: int | None = None
        situation = item.situation

        if alignment == "matched_from_answer":
            if answer_text and quote and quote.strip():
                idx = answer_text.find(quote)
                if idx != -1:
                    quote_start = idx
                    quote_end = idx + len(quote)
                else:
                    # Anti-guessing enforcement: fabricated or non-exact quotes downgrade cleanly.
                    alignment = "unspecified"
                    quote = None
                    if "chưa xác định" not in situation.lower():
                        situation = (
                            "Bài làm gốc chưa xác định rõ bước này — không suy đoán hệ quả chắc chắn. "
                            + situation
                        )
            else:
                alignment = "unspecified"
                quote = None
        else:
            quote = None

        anchored_nodes.append(
            ReplayTreeNode(
                id=item.id,
                parent_id=computed_parent[item.id],
                branch_label=item.branch_label,
                depth=computed_depth[item.id],
                origin=item.origin,
                answer_alignment=alignment,
                title=item.title,
                situation=situation,
                consequence_summary=item.consequence_summary,
                system_impact=item.system_impact,
                tradeoff_note=item.tradeoff_note,
                answer_quote=quote,
                answer_quote_start=quote_start,
                answer_quote_end=quote_end,
                assumptions_used=tuple(item.assumptions_used),
                state_delta=item.state_delta,
                trace_steps=tuple(
                    ReplayTraceStep(
                        actor=s.actor,
                        event=s.event,
                        state_after=s.state_after,
                        time_label=s.time_label,
                    )
                    for s in item.trace_steps
                ),
                is_terminal=item.is_terminal,
                invariants=tuple(
                    ReplayInvariantCheck(
                        name=inv.name,
                        status=inv.status,
                        detail=inv.detail,
                        category=inv.category,
                    )
                    for inv in item.invariants
                ),
                comparison_note=item.comparison_note,
                options=tuple(
                    ReplayOptionBranch(
                        option_id=o.option_id,
                        label=o.label,
                        action_summary=o.action_summary,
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
            # Expand to sentence/line slice around match, still strictly verbatim substring
            start = max(0, answer_text.rfind("\n", 0, match.start()) + 1)
            end = answer_text.find("\n", match.end())
            if end == -1:
                end = len(answer_text)
            snippet = answer_text[start:end].strip()
            if snippet and snippet in answer_text:
                return snippet[:240]
            return answer_text[match.start():match.end()]
    return None


class FixtureReplaySimulator:
    """Deterministic offline simulator producing rich grounded multi-branch Replay trees."""

    DEMO_LABEL = "Mô phỏng mẫu (Fixture — không gọi AI)"
    DEMO_LABEL_EN = "Sample simulation (Fixture — no AI call)"

    def generate_initial_tree(
        self,
        *,
        question: Question,
        answer_text: str | None,
        evaluation_notes: tuple[str, ...] = (),
    ) -> ReplayTreeGenerationResult:
        del evaluation_notes
        qid = str(question.id)
        is_en = question.language == "en"
        if qid.startswith("case.c03.inventory_race"):
            raw = (
                self._build_inventory_race_tree_en(question, answer_text)
                if is_en
                else self._build_inventory_race_tree(question, answer_text)
            )
        elif qid.startswith("case.c03.transfer_deadlock"):
            raw = (
                self._build_transfer_deadlock_tree_en(question, answer_text)
                if is_en
                else self._build_transfer_deadlock_tree(question, answer_text)
            )
        else:
            raw = self._build_generic_grounded_tree(question, answer_text)
        root_id, nodes = validate_and_anchor_tree(raw, answer_text=answer_text)
        return ReplayTreeGenerationResult(
            title=raw.title,
            summary=raw.summary,
            root_node_id=root_id,
            nodes=nodes,
            prompt_version=REPLAY_PROMPT_VERSION,
            model_id="fixture-replay-v1",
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
        assumptions = (
            question.replay_grounding.environment_assumptions
            if question.replay_grounding
            else ("Hệ thống nhiều instance dùng chung một cơ sở dữ liệu PostgreSQL.",)
        )
        invariants_src = (
            question.replay_grounding.core_invariants
            if question.replay_grounding
            else ("Bảo toàn tính đúng dữ liệu dưới tải đồng thời.", "Rollback toàn vẹn khi gặp lỗi.")
        )

        if any(k in lower for k in ("redis", "redlock", "distributed lock", "etcd", "zookeeper")):
            title = "Thử nhánh tự đề xuất: Khóa phân tán (Redis / Distributed Lock)"
            state_delta = "Khóa ở Redis TTL → trừ DB; rủi ro hết TTL hoặc giữ DB lock nếu tác vụ chậm"
            trace = (
                ReplayTraceStep("Request 1", "Xin khóa phân tán key=lock:resource với TTL = 5s thành công.", "lock_holder = Req 1", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Đến song song, xin cùng khóa bị từ chối hoặc chờ retry trong lúc Req 1 đang chạy.", "Req 2 đợi/trả 429", "t = 5ms (song song)"),
                ReplayTraceStep("GC / Mạng chậm", "Nếu Req 1 bị treo > 5s, khóa TTL tự hết hạn trong khi giao dịch DB cũ chưa kịp commit.", "2 request có thể cùng vào DB nếu DB không kiểm tra thêm", "t = 5100ms"),
                ReplayTraceStep("PostgreSQL", "Cần kết hợp điều kiện nguyên tử ở DB (và SET LOCAL lock_timeout nếu cần) + chung 1 transaction mới bảo đảm rollback khi tạo đơn lỗi.", "Phụ thuộc lớp bảo vệ tại DB", "t = 5150ms"),
            )
            impact = "Giảm xung đột sớm trước khi chạm DB, nhưng khóa TTL bên ngoài không tự bảo đảm tính nguyên tử khi ghi DB thất bại."
            tradeoff = "Thêm hạ tầng phụ (Redis) và rủi ro khóa hết hạn sớm (lease expiry); vẫn nên giữ ràng buộc WHERE/transaction tại PostgreSQL làm tuyến phòng thủ cuối."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=inv,
                        status="uncertain" if idx == 0 else ("broken" if "rollback" in inv.lower() and "transaction" not in lower else "uncertain"),
                        detail="Phụ thuộc thời hạn TTL của khóa phân tán và việc vẫn giữ kiểm tra/transaction tại PostgreSQL.",
                        category="safety",
                    )
                    for idx, inv in enumerate(invariants_src)
                ),
                ReplayInvariantCheck(
                    name="Độ phức tạp vận hành & Rủi ro hết TTL / độ trễ mạng Redis",
                    status="warning",
                    detail="Phụ thuộc kết nối Redis và đồng bộ clock/TTL; nếu Redis gián đoạn hoặc lease expiry xảy ra giữa chừng sẽ cần DB lock/retry bảo vệ.",
                    category="operational",
                ),
            )
            comparison = "Nhánh tự đề xuất giải quyết được hạn chế khóa cục bộ giữa nhiều instance, nhưng phát sinh rủi ro hết TTL và vẫn cần ranh giới transaction tại DB."
        elif any(k in lower for k in ("version", "optimistic", "cas", "compare-and-swap")):
            title = "Thử nhánh tự đề xuất: Optimistic Locking (cột version + retry)"
            state_delta = "Req 1 cập nhật version 1 → 2 (1 row); Req 2 cập nhật version 1 (0 rows → conflict/retry)"
            trace = (
                ReplayTraceStep("Request 1 & 2", "Cùng đọc dòng hiện tại với version = 1 (không giữ khóa dòng lúc đọc).", "version = 1", "t = 0ms (song song)"),
                ReplayTraceStep("Request 1", "Chạy UPDATE ... SET version = version + 1 WHERE id = ? AND version = 1 trong cùng transaction.", "affected_rows = 1, version = 2", "t = 8ms"),
                ReplayTraceStep("Request 2", "Chạy UPDATE cùng điều kiện version = 1 nhưng thấy version đã lên 2 → affected_rows = 0.", "Xung đột được phát hiện, không ghi đè", "t = 12ms"),
                ReplayTraceStep("Ứng dụng", "Req 2 nhận xung đột và đọc lại trạng thái mới (hết hàng hoặc retry có giới hạn).", "Dữ liệu nhất quán", "t = 18ms"),
            )
            impact = "Không giữ khóa dòng lâu như SELECT FOR UPDATE; vẫn đảm bảo không ghi đè mất cập nhật."
            tradeoff = "Phải cài đặt vòng retry có giới hạn và kiểm tra affected_rows == 1; khi tranh chấp cực cao trên 1 hot row sẽ tốn nhiều lượt retry."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=inv,
                        status="preserved" if ("rollback" not in inv.lower() or "transaction" in lower or "rollback" in lower) else "uncertain",
                        detail="Cột version ngăn ghi đè đồng thời; cần gom bước cập nhật tiếp theo trong cùng transaction để rollback trọn vẹn.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Tỷ lệ xung đột & chi phí retry trên hot row",
                    status="warning",
                    detail="Giảm giữ lock nhưng nhiều request đến đồng thời sẽ gặp affected_rows = 0 và phải backoff/retry có giới hạn.",
                    category="operational",
                ),
            )
            comparison = "Optimistic Locking là đánh đổi hợp lệ thay cho Pessimistic Lock khi tỷ lệ xung đột thấp-trung bình, miễn giữ chung 1 transaction rollback."
        elif any(k in lower for k in ("order by", "for update", "where stock", "transaction", "rollback", "min(", "lock_timeout", "nowait")):
            title = "Thử nhánh tự đề xuất: Đồng bộ và khóa ngay tại tầng cơ sở dữ liệu"
            state_delta = "PostgreSQL tuần tự hóa truy cập dòng chia sẻ trong cùng 1 transaction ngắn gọn"
            trace = (
                ReplayTraceStep("Request 1", "Mở transaction ngắn (có thể kèm SET LOCAL lock_timeout), khóa/cập nhật điều kiện ngay tại PostgreSQL.", "Dòng được khóa an toàn", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Đến đồng thời, chờ khóa ngắn hoặc fail-fast theo lock_timeout rồi kiểm tra lại điều kiện mới nhất.", "Không ghi đè sai", "t = 3ms (song song)"),
                ReplayTraceStep("PostgreSQL", "Nếu bước ghi sau thất bại, tự động rollback toàn bộ transaction; giữ không gọi API chậm bên trong lock.", "Bất biến được giữ nguyên", "t = 12ms"),
            )
            impact = "Bảo vệ đúng bất biến ngay tại nguồn chân lý (database) trên mọi số lượng instance."
            tradeoff = "Bất kỳ tác vụ chậm nào đặt trước COMMIT (dù dùng UPDATE hay SELECT FOR UPDATE) đều kéo dài lock; nên dùng transaction ngắn + SET LOCAL lock_timeout hoặc NOWAIT."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=inv,
                        status="preserved",
                        detail="Cơ chế khóa/điều kiện nguyên tử và transaction trong phương án tự đề xuất đáp ứng bất biến này.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Độ rộng cửa sổ khóa & bảo vệ connection pool",
                    status="preserved" if ("lock_timeout" in lower or "nowait" in lower or "ngắn" in lower) else "warning",
                    detail="An toàn vận hành nếu giữ transaction thuần thao tác DB và đặt van an toàn SET LOCAL lock_timeout / NOWAIT khi tải cao.",
                    category="operational",
                ),
            )
            comparison = "Hướng tự đề xuất bám sát ràng buộc DB dùng chung; giữ transaction gọn và cấu hình lock_timeout sẽ bảo vệ cả Safety lẫn Operational."
        else:
            title = "Thử nhánh tự đề xuất của bạn"
            state_delta = "Đề xuất chưa nêu đủ cơ chế khóa tại DB chung hoặc ranh giới rollback"
            trace = (
                ReplayTraceStep("Request 1", f"Áp dụng hướng thử nghiệm: \"{proposal[:120]}\".", "Bắt đầu xử lý đồng thời", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Đến song song trên instance thứ hai ngay trong lúc Request 1 đang chạy.", "Hai luồng chạm cùng tài nguyên chia sẻ", "t = 4ms (song song)"),
                ReplayTraceStep("PostgreSQL", "Chưa có xác nhận rõ về khóa cấp dòng chung và rollback cùng transaction nên kết quả còn rủi ro khi chạy đa instance.", "Trạng thái cần kiểm chứng thêm", "t = 10ms"),
            )
            impact = "Phương án chưa chốt tường minh ranh giới đồng bộ giữa các instance và cách khôi phục khi bước ghi sau bị lỗi."
            tradeoff = "Cần chỉ rõ: (1) đồng bộ đặt tại DB chia sẻ ra sao, (2) bước cập nhật & ghi phụ có chung transaction rollback không."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=inv,
                        status="uncertain",
                        detail="Mô tả phương án tự nhập chưa đủ chi tiết về khóa chia sẻ và ranh giới rollback để khẳng định bảo toàn bất biến.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Rủi ro vận hành & tắc nghẽn đồng thời",
                    status="warning",
                    detail="Chưa rõ cơ chế xử lý hàng đợi/timeout (lock_timeout/NOWAIT) khi nhiều request tranh chấp cùng lúc.",
                    category="operational",
                ),
            )
            comparison = "Bạn có thể tua lại điểm rẽ trước và bổ sung rõ cơ chế khóa DB hoặc ranh giới transaction để so sánh kết cục cụ thể hơn."

        short_label = proposal if len(proposal) <= 64 else f"{proposal[:61]}..."
        node = ReplayTreeNode(
            id=new_node_id,
            parent_id=parent_node.id,
            branch_label=f"Tự thử: {short_label}",
            depth=parent_node.depth + 1,
            origin="custom_user_branch",
            answer_alignment="what_if_branch",
            title=title,
            situation=f"Mô phỏng phương án bạn tự đề xuất tại điểm rẽ \"{parent_node.title}\": {proposal}",
            consequence_summary=impact,
            system_impact=impact,
            tradeoff_note=tradeoff,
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
            action_summary=proposal,
            target_node_id=new_node_id,
        )
        return CustomBranchGenerationResult(
            node=node,
            option=option,
            model_id="fixture-replay-v1",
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
        assumptions = (
            question.replay_grounding.environment_assumptions
            if question.replay_grounding
            else ("Multiple application instances share one PostgreSQL database.",)
        )
        invariants_src = (
            question.replay_grounding.core_invariants
            if question.replay_grounding
            else ("Preserve data consistency under concurrent load.", "Roll back cleanly on errors.")
        )
        if any(k in lower for k in ("redis", "redlock", "distributed lock", "etcd", "zookeeper")):
            title = "Custom branch: Distributed Lock (Redis / Redlock)"
            state_delta = "Redis TTL lock -> DB update; TTL expiry or DB lock contention risks remain"
            trace = (
                ReplayTraceStep("Request 1", "Acquires distributed lock key=lock:resource with TTL = 5s.", "lock_holder = Req 1", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Arrives concurrently; lock request is rejected or retried while Req 1 runs.", "Req 2 waits/returns 429", "t = 5ms (concurrent)"),
                ReplayTraceStep("GC / Slow network", "If Req 1 pauses > 5s, TTL expires before the DB transaction commits.", "2 requests can touch DB concurrently without DB-level guards", "t = 5100ms"),
                ReplayTraceStep("PostgreSQL", "Requires atomic DB condition + shared transaction boundary (plus SET LOCAL lock_timeout) to guarantee rollback safety.", "Safety still depends on DB guards", "t = 5150ms"),
            )
            impact = "Reduces contention before hitting PostgreSQL, but an external TTL lease cannot guarantee DB atomicity on its own."
            tradeoff = "Adds Redis operational dependency and lease-expiry edge cases; keep atomic DB constraints as the final safety net."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=inv,
                        status="warning" if "rollback" not in inv.lower() else "uncertain",
                        detail="Distributed lock limits concurrent entry but still requires DB transaction and atomic checks to uphold invariants.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Extra dependency & lock TTL management",
                    status="warning",
                    detail="Adds Redis SPOF/latency and fencing-token requirements if application workers stall longer than TTL.",
                    category="operational",
                ),
            )
            comparison = "Solves single-instance memory lock limitations, but still needs DB-level transaction boundaries and atomic predicates."
        elif any(k in lower for k in ("for update", "where", "optimistic", "version", "lock_timeout", "min", "order", "atomic", "outbox", "idempoten")):
            title = "Custom branch: Database-level synchronization & transaction boundary"
            state_delta = "Shared DB locking/atomicity preserves core invariants across instances"
            trace = (
                ReplayTraceStep("Request 1", f"Starts a shared DB transaction using: {proposal[:110]}.", "Holds DB row lock / atomic predicate", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Arrives concurrently and is serialized by PostgreSQL against the committed state.", "Zero conflicting write", "t = 4ms (concurrent)"),
                ReplayTraceStep("Commit / Rollback", "Commits once all steps succeed, or rolls back cleanly on error.", "Data remains consistent", "t = 12ms"),
            )
            impact = "Enforces invariants at the shared source of truth regardless of how many app instances run."
            tradeoff = "Keep transactions brief (no external HTTP calls inside locks) and configure lock_timeout to protect connection pools."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=inv,
                        status="preserved",
                        detail="Upheld by atomic constraints/locks and transaction boundaries on the shared database.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Lock hold window & connection pool safety",
                    status="preserved" if ("lock_timeout" in lower or "nowait" in lower or "short" in lower) else "warning",
                    detail="Safe under load when keeping transactions DB-only and bounding wait time with SET LOCAL lock_timeout / NOWAIT.",
                    category="operational",
                ),
            )
            comparison = "Aligns directly with shared-DB guarantees; concise transactions plus lock_timeout protect both safety and liveness."
        else:
            title = "Custom branch: Your proposal"
            state_delta = "Proposal does not yet specify shared-DB locking or rollback boundaries"
            trace = (
                ReplayTraceStep("Request 1", f"Applies custom approach: \"{proposal[:120]}\".", "Starts concurrent execution", "t = 0ms"),
                ReplayTraceStep("Request 2 (Instance 2)", "Arrives concurrently on a second instance while Request 1 is still active.", "Both workers reach shared state", "t = 4ms (concurrent)"),
                ReplayTraceStep("PostgreSQL", "Without explicit shared-DB locks and transaction boundaries, race risks remain under multi-instance concurrency.", "Requires stronger guarantees", "t = 10ms"),
            )
            impact = "Does not explicitly isolate concurrent writers or guarantee rollback across failures."
            tradeoff = "Clarify (1) how shared DB synchronization is enforced and (2) which writes share the same transaction."
            inv_checks = (
                *(
                    ReplayInvariantCheck(
                        name=inv,
                        status="uncertain",
                        detail="Proposal lacks explicit shared locking and rollback boundaries to verify this invariant.",
                        category="safety",
                    )
                    for inv in invariants_src
                ),
                ReplayInvariantCheck(
                    name="Concurrency contention & timeout handling",
                    status="warning",
                    detail="No explicit queueing/timeout guard (lock_timeout / NOWAIT) specified under concurrent bursts.",
                    category="operational",
                ),
            )
            comparison = "Rewind to the parent split point and specify explicit DB locks or atomic predicates to compare outcomes."

        short_label = proposal if len(proposal) <= 64 else f"{proposal[:61]}..."
        node = ReplayTreeNode(
            id=new_node_id,
            parent_id=parent_node.id,
            branch_label=f"Custom: {short_label}",
            depth=parent_node.depth + 1,
            origin="custom_user_branch",
            answer_alignment="what_if_branch",
            title=title,
            situation=f"Simulating your proposed approach at \"{parent_node.title}\": {proposal}",
            consequence_summary=impact,
            system_impact=impact,
            tradeoff_note=tradeoff,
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
            action_summary=proposal,
            target_node_id=new_node_id,
        )
        return CustomBranchGenerationResult(
            node=node,
            option=option,
            model_id="fixture-replay-v1",
        )

    def _build_inventory_race_tree(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        assumptions = list(
            question.replay_grounding.environment_assumptions
            if question.replay_grounding
            else ["2 instance ứng dụng dùng chung 1 PostgreSQL (Read Committed), stock ban đầu = 1."]
        )
        local_quote = _find_exact_quote_match(
            answer_text, (r"khóa cục bộ", r"threading\.lock", r"synchronized", r"lock trong ram", r"trong python")
        )
        db_quote = _find_exact_quote_match(
            answer_text, (r"for update", r"where\s+stock\s*>=\s*1", r"atomic", r"transaction", r"rollback")
        )

        if local_quote:
            root_alignment: Literal["matched_from_answer", "unspecified"] = "matched_from_answer"
            root_quote: str | None = local_quote
            root_title = "Điểm xuất phát từ bài làm: Đồng bộ cục bộ ở tầng ứng dụng"
            root_situation = (
                "Bài làm của bạn hướng tới khóa cục bộ hoặc đọc-rồi-ghi ở từng instance ứng dụng. "
                "Khi triển khai từ 2 instance trở lên, mỗi tiến trình có RAM riêng nên hai request vẫn đồng thời chạm DB."
            )
            root_state = "Ban đầu: stock = 1 trên PostgreSQL, 2 request đến 2 instance khác nhau"
            root_trace = [
                GeneratedTraceStepDTO(actor="Instance A (Req 1)", event="Xin khóa cục bộ trên RAM A thành công và đọc stock từ DB.", state_after="Req 1 thấy stock = 1"),
                GeneratedTraceStepDTO(actor="Instance B (Req 2)", event="Xin khóa cục bộ trên RAM B cũng thành công (không chia sẻ với A) và đọc stock.", state_after="Req 2 cũng thấy stock = 1"),
                GeneratedTraceStepDTO(actor="Điểm rẽ quyết định", event="Cả hai instance đều tin còn hàng và chuẩn bị trừ tồn kho.", state_after="Nguy cơ tạo 2 đơn, stock → -1"),
            ]
        elif db_quote:
            root_alignment = "matched_from_answer"
            root_quote = db_quote
            root_title = "Điểm xuất phát từ bài làm: Đưa đồng bộ về tầng cơ sở dữ liệu"
            root_situation = (
                "Bài làm của bạn đã nhắc tới cơ chế đồng bộ / transaction ở DB dùng chung. "
                "Hãy chọn từng hướng cài đặt bên dưới để quan sát diễn biến chi tiết và đánh đổi khi có lỗi ghi đơn."
            )
            root_state = "Ban đầu: stock = 1, 2 request chạy đồng thời vào PostgreSQL Read Committed"
            root_trace = [
                GeneratedTraceStepDTO(actor="Hệ thống", event="Sản phẩm X còn đúng stock = 1 trong bảng inventory.", state_after="stock = 1, orders = 0"),
                GeneratedTraceStepDTO(actor="Instance A & B", event="Request 1 và Request 2 gửi lệnh mua gần như cùng lúc tới cùng PostgreSQL.", state_after="Cần cơ chế khóa/cập nhật nguyên tử + ranh giới rollback"),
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
                GeneratedTraceStepDTO(actor="Hệ thống", event="Kho còn đúng stock = 1 cho sản phẩm X.", state_after="stock = 1, orders = 0"),
                GeneratedTraceStepDTO(actor="Instance A & B", event="Request 1 và Request 2 đến song song; chưa chốt cơ chế ngăn đọc-kiểm-tra-ghi chéo.", state_after="Chọn nhánh bên dưới để mô phỏng"),
            ]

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
                    title=root_title,
                    situation=root_situation,
                    consequence_summary="Tại thời điểm stock = 1, lựa chọn nơi đặt khóa và ranh giới transaction quyết định liệu kho có bị âm hay mất hàng khi tạo đơn lỗi.",
                    system_impact="Chưa rẽ nhánh mô phỏng; hãy chọn hướng thiết kế bên dưới hoặc tự nhập phương án của bạn.",
                    tradeoff_note="Mỗi chiến lược khóa đều có đánh đổi giữa độ dài giữ khóa, độ phức tạp retry và mức độ an toàn rollback.",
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
                    answer_alignment="what_if_branch",
                    title="Kết cục: Vỡ bất biến tồn kho do Check-Then-Act giữa 2 instance",
                    situation="Hai request chạy qua 2 instance ứng dụng độc lập, cùng thực hiện SELECT trước khi một bên kịp ghi xuống DB.",
                    consequence_summary="Cả hai request đều đọc thấy stock = 1, vượt qua lệnh if ở ứng dụng và cùng trừ kho xuống -1, tạo ra 2 đơn thành công cho 1 sản phẩm.",
                    system_impact="Bán vượt tồn kho (overselling), dữ liệu kho âm và phải xử lý hủy đơn thủ công sau đó.",
                    tradeoff_note="Nhanh và dễ viết trên máy cá nhân 1 luồng nhưng sụp đổ ngay khi chạy đa tiến trình hoặc nhiều container.",
                    assumptions_used=assumptions,
                    state_delta="stock: 1 → 0 → -1 · orders: 0 → 2",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Instance A)", event="SELECT stock FROM inventory WHERE id=X (không khóa dòng) → đọc được 1.", state_after="stock = 1, orders = 0, lock = không"),
                        GeneratedTraceStepDTO(time_label="t = 3ms (song song)", actor="Request 2 (Instance B)", event="Đến song song, chạy SELECT stock (Read Committed không chặn đọc) → cũng đọc được 1.", state_after="stock = 1, orders = 0, lock = không"),
                        GeneratedTraceStepDTO(time_label="t = 8ms", actor="Request 1 (Instance A)", event="Pass if stock >= 1 → UPDATE stock = stock - 1, INSERT order #1 → COMMIT & nhả khóa.", state_after="stock = 0, orders = 1, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 11ms (song song)", actor="Request 2 (Instance B)", event="Đã pass if từ trước → tiếp tục UPDATE stock = stock - 1, INSERT order #2 → COMMIT.", state_after="stock = -1, orders = 2, trạng thái = VỠ"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Tối đa chỉ 1 đơn hàng thành công", status="broken", detail="Cả 2 đơn đều được ghi nhận vì 2 instance cùng đọc snapshot stock = 1."),
                        GeneratedInvariantDTO(category="safety", name="Không âm kho (stock >= 0)", status="broken", detail="Tồn kho rơi xuống -1 sau khi Request 2 trừ tiếp."),
                        GeneratedInvariantDTO(category="safety", name="Rollback toàn vẹn khi ghi đơn lỗi", status="broken", detail="Không có ranh giới transaction đồng bộ giữa kiểm tra, trừ kho và tạo đơn."),
                        GeneratedInvariantDTO(category="operational", name="Tính đúng đắn vận hành (không overselling)", status="broken", detail="Phát sinh đơn lỗi phải bồi hoàn/hủy tay sau sự cố."),
                    ],
                    comparison_note="Nhánh này minh họa trực tiếp lý do khóa trong RAM hoặc SELECT-rồi-UPDATE tách rời thất bại dưới tải đồng thời nhiều instance.",
                ),
                GeneratedNodeDTO(
                    id="n_atomic_tx_choice",
                    parent_id="root",
                    branch_label="UPDATE nguyên tử WHERE stock >= 1",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Điểm rẽ tiếp theo: Ranh giới Transaction giữa trừ kho và tạo đơn",
                    situation="Lệnh UPDATE ... WHERE stock >= 1 đã chặn được hai request cùng trừ kho ngay trong 1 round-trip với khóa nhẹ FOR NO KEY UPDATE. Tuy nhiên bước INSERT vào bảng orders có thể lỗi ràng buộc hoặc rớt kết nối.",
                    consequence_summary="Tồn kho đã được khóa ở bước UPDATE; quyết định tiếp theo là đặt INSERT orders trong cùng transaction gọn hay tách ra 2 transaction riêng.",
                    system_impact="Nếu đặt sai ranh giới transaction (hoặc chèn tác vụ chậm vào trong transaction trước khi COMMIT), hệ thống sẽ mất hàng hoặc nghẽn lock tương ứng.",
                    tradeoff_note="So với SELECT FOR UPDATE cùng giữ transaction gọn: UPDATE WHERE giảm 1 round-trip mạng và lấy khóa FOR NO KEY UPDATE thay vì FOR UPDATE (tránh chặn khóa ngoại FOR KEY SHARE từ bảng orders).",
                    assumptions_used=assumptions,
                    state_delta="Req 1 giữ khóa dòng nhẹ (FOR NO KEY UPDATE) tại UPDATE (stock: 1 → 0, rowcount = 1)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1", event="Chạy UPDATE inventory SET stock = stock - 1 WHERE id=X AND stock >= 1.", state_after="Khóa FOR NO KEY UPDATE, stock tạm = 0, rowcount = 1"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (song song)", actor="Request 2 (Instance B)", event="Đến cùng lúc, chạy lệnh UPDATE tương tự và chờ mở khóa (nếu đặt SET LOCAL lock_timeout sẽ fail-fast khi chờ quá lâu).", state_after="Request 2 đang chờ khóa"),
                        GeneratedTraceStepDTO(time_label="t = 8ms", actor="Điểm rẽ", event="Bước tiếp theo là INSERT vào bảng orders (có thể phát sinh lỗi DB/constraint).", state_after="Chọn ranh giới transaction bên dưới"),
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
                            action_summary="Giữ nguyên tử cả hai thao tác trên cùng kết nối DB; tuyệt đối không gọi tác vụ chậm bên trong transaction.",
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
                    answer_alignment="what_if_branch",
                    title="Kết cục: Mất tồn kho (Lost Inventory) khi INSERT orders thất bại",
                    situation="Transaction 1 trừ stock từ 1 xuống 0 và COMMIT thành công. Ngay sau đó Transaction 2 chạy INSERT orders gặp lỗi ràng buộc và bị hủy.",
                    consequence_summary="Tồn kho vẫn về 0 không âm, nhưng sản phẩm đã 'bốc hơi' mà không tạo được đơn nào vì Transaction 1 không thể rollback lại nữa.",
                    system_impact="Sai lệch giữa số hàng thật trong kho và bảng orders, khách hàng khác cũng thấy hết hàng oan.",
                    tradeoff_note="Mỗi transaction ngắn hơn một chút nhưng đánh mất hoàn toàn tính nguyên tử (Atomicity) của nghiệp vụ đặt hàng.",
                    assumptions_used=assumptions,
                    state_delta="stock: 1 → 0 (đã commit) · orders: 0 (INSERT lỗi)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Tx 1)", event="Lấy khóa dòng & chạy UPDATE stock = 0 WHERE stock >= 1 → COMMIT & nhả khóa sớm.", state_after="stock = 0, orders = 0, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (song song)", actor="Request 2", event="Đến song song, kiểm tra WHERE stock >= 1 thấy stock = 0 → không có dòng nào được cập nhật; kết thúc transaction và trả về hết hàng.", state_after="stock = 0, orders = 0, rowcount = 0"),
                        GeneratedTraceStepDTO(time_label="t = 9ms", actor="Request 1 (Tx 2)", event="Mở Tx 2 để INSERT INTO orders nhưng gặp lỗi ràng buộc/timeout → ROLLBACK chỉ áp dụng cho Tx 2.", state_after="stock = 0, orders = 0, trạng thái = MẤT HÀNG"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Tối đa chỉ 1 đơn hàng thành công", status="preserved", detail="Không tạo quá 1 đơn, nhưng thực tế tạo 0 đơn dù còn hàng."),
                        GeneratedInvariantDTO(category="safety", name="Không âm kho (stock >= 0)", status="preserved", detail="Lệnh WHERE stock >= 1 giữ tồn kho không âm."),
                        GeneratedInvariantDTO(category="safety", name="Rollback toàn vẹn khi ghi đơn lỗi", status="broken", detail="Tx 1 đã COMMIT nên không thể tự hoàn tác stock về 1 khi INSERT orders thất bại."),
                        GeneratedInvariantDTO(category="operational", name="Khả dụng tồn kho (không thất thoát hàng oan)", status="broken", detail="Hàng biến mất trên hệ thống dù chưa tạo được đơn hàng."),
                    ],
                    comparison_note="Nhánh này cho thấy dù đã chặn được âm kho ở lệnh UPDATE, việc tách transaction vẫn phá vỡ yêu cầu rollback khi tạo đơn lỗi.",
                ),
                GeneratedNodeDTO(
                    id="n_atomic_same_tx_leaf",
                    parent_id="n_atomic_tx_choice",
                    branch_label="Chung 1 transaction gọn + kiểm tra rowcount",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Kết cục: Bảo toàn trọn vẹn bất biến với cửa sổ giữ khóa hẹp nhất",
                    situation="UPDATE WHERE stock >= 1 và INSERT orders nằm chung 1 transaction ngắn (không chèn gọi mạng/tác vụ chậm bên trong), kèm SET LOCAL lock_timeout phòng nghẽn khi quá tải.",
                    consequence_summary="Chỉ tối đa 1 request trừ kho và tạo đơn thành công; request thứ 2 nhận rowcount = 0. Nếu INSERT lỗi, PostgreSQL tự rollback khôi phục stock = 1.",
                    system_impact="Đáp ứng đồng thời 3 bất biến dữ liệu và giữ cửa sổ lock hẹp (1 round-trip lấy khóa nhẹ FOR NO KEY UPDATE, không chặn kiểm tra FK FOR KEY SHARE).",
                    tradeoff_note="Cần kiểm tra rowcount == 1 để trả hết hàng; vẫn tuyệt đối tránh đặt tác vụ chậm vào giữa UPDATE và COMMIT (vì lệnh UPDATE vẫn giữ lock tới khi COMMIT), và nên cấu hình SET LOCAL lock_timeout.",
                    assumptions_used=assumptions,
                    state_delta="Thành công: stock 1 → 0, orders 0 → 1 · Lỗi INSERT: rollback về stock = 1 · Thời gian lock ~5ms",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Tx 1)", event="BEGIN; SET LOCAL lock_timeout = '500ms'; lấy khóa nhẹ FOR NO KEY UPDATE và chạy UPDATE stock = stock - 1 WHERE stock >= 1 (1 round-trip, rowcount = 1).", state_after="stock = 0 (chưa commit), orders = 0, lock = Tx 1 (FOR NO KEY UPDATE)"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="Request 2 (Tx 2)", event="Đến song song trên Instance B, chạy lệnh UPDATE tương tự → tạm chờ khóa dòng X từ Tx 1.", state_after="stock = 1 (committed), orders = 0, lock = Tx 2 chờ (~3ms)"),
                        GeneratedTraceStepDTO(time_label="t = 5ms", actor="Request 1 (Tx 1)", event="INSERT INTO orders thành công → COMMIT & nhả khóa ngay (nếu INSERT lỗi sẽ ROLLBACK hoàn tác stock = 1).", state_after="stock = 0, orders = 1, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 6ms", actor="Request 2 (Tx 2)", event="Nhận khóa, PostgreSQL kiểm tra lại WHERE stock >= 1 trên bản ghi vừa commit (0) → không có dòng nào được cập nhật; kết thúc transaction và trả về hết hàng.", state_after="stock = 0, orders = 1, rowcount = 0"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Tối đa chỉ 1 đơn hàng thành công", status="preserved", detail="Chỉ giao dịch nhận affected_rows = 1 mới tiến tới INSERT orders."),
                        GeneratedInvariantDTO(category="safety", name="Không âm kho (stock >= 0)", status="preserved", detail="Điều kiện WHERE stock >= 1 được PostgreSQL đánh giá lại sau khi Tx 1 commit."),
                        GeneratedInvariantDTO(category="safety", name="Rollback toàn vẹn khi ghi đơn lỗi", status="preserved", detail="UPDATE và INSERT nằm chung 1 transaction nên lỗi INSERT tự hoàn tác stock = 1."),
                        GeneratedInvariantDTO(category="operational", name="Hiệu năng & An toàn vận hành (cửa sổ khóa hẹp)", status="preserved", detail="Giảm 1 round-trip so với SELECT FOR UPDATE, dùng khóa nhẹ FOR NO KEY UPDATE và giữ tx ngắn gọn kèm lock_timeout."),
                    ],
                    comparison_note="Khi cả hai đều giữ transaction gọn, Atomic Conditional UPDATE tối ưu hơn SELECT ... FOR UPDATE nhờ bớt 1 round-trip, lấy khóa nhẹ FOR NO KEY UPDATE và tránh bẫy chèn logic chậm giữa bước SELECT và UPDATE.",
                ),
                GeneratedNodeDTO(
                    id="n_pessimistic_leaf",
                    parent_id="root",
                    branch_label="SELECT ... FOR UPDATE trong 1 transaction",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Kết cục: Pessimistic Lock (SELECT ... FOR UPDATE) — An toàn dữ liệu nhưng nhạy cảm với cửa sổ khóa",
                    situation="Giao dịch chạy SELECT stock ... FOR UPDATE rồi kiểm tra ở ứng dụng, sau đó mới gửi UPDATE và INSERT orders trong cùng 1 transaction.",
                    consequence_summary="Nếu transaction giữ ngắn gọn chỉ gồm các lệnh SQL thì an toàn cả dữ liệu lẫn vận hành; nhưng vì tách đọc-ghi làm 2 round-trip nên dễ vô tình nhét thêm xử lý chậm giữa SELECT và COMMIT gây nghẽn connection pool.",
                    system_impact="Dữ liệu chính xác tuyệt đối; nhưng khóa FOR UPDATE mạnh hơn (chặn cả FOR KEY SHARE khi bảng con check FK) và cửa sổ lock rộng hơn 1 round-trip so với Atomic UPDATE.",
                    tradeoff_note="Lưu ý quan trọng: tác vụ chậm đặt trong transaction khiến MỌI loại lock (kể cả UPDATE ... WHERE) đều giữ khóa gây nghẽn, không chỉ riêng SELECT FOR UPDATE. Nên đặt SET LOCAL lock_timeout hoặc NOWAIT để fail-fast khi hàng bị tranh chấp nóng.",
                    assumptions_used=assumptions,
                    state_delta="2 round-trips (SELECT FOR UPDATE → App → UPDATE/INSERT → COMMIT) · Mức khóa: FOR UPDATE",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 (Tx 1)", event="BEGIN → lấy khóa mạnh SELECT stock ... FOR UPDATE (round-trip 1, chặn cả kiểm tra khóa ngoại FOR KEY SHARE).", state_after="stock = 1, orders = 0, lock = Tx 1 (FOR UPDATE)"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (song song)", actor="Request 2 (Instance B)", event="Đến song song, bị chặn chờ khóa ngay tại SELECT ... FOR UPDATE; thiếu lock_timeout/NOWAIT sẽ giữ connection chờ.", state_after="stock = 1, orders = 0, lock = Tx 2 chờ"),
                        GeneratedTraceStepDTO(time_label="t = 12ms", actor="Request 1 (Tx 1)", event="Round-trip 2: gửi UPDATE stock = 0 + INSERT order #1 → COMMIT & nhả khóa (nếu chèn tác vụ chậm ở giữa thì Tx 2 bị treo kéo dài).", state_after="stock = 0, orders = 1, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 14ms", actor="Request 2 (Instance B)", event="Nhận khóa, đọc thấy stock = 0 → không cập nhật dữ liệu; kết thúc transaction và trả về hết hàng.", state_after="stock = 0, orders = 1, lock = đã nhả"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Tối đa chỉ 1 đơn hàng thành công", status="preserved", detail="SELECT FOR UPDATE tuần tự hóa các giao dịch tranh chấp trên cùng dòng."),
                        GeneratedInvariantDTO(category="safety", name="Không âm kho (stock >= 0)", status="preserved", detail="Giao dịch thứ hai đọc thấy stock = 0 sau khi giao dịch một commit."),
                        GeneratedInvariantDTO(category="safety", name="Rollback toàn vẹn khi ghi đơn lỗi", status="preserved", detail="Mọi thao tác trừ kho và ghi đơn thuộc chung một DB transaction."),
                        GeneratedInvariantDTO(category="operational", name="Độ rộng cửa sổ khóa & rủi ro nghẽn (FOR UPDATE + 2 round-trips)", status="warning", detail="Tốn thêm 1 round-trip mạng, dùng khóa mạnh FOR UPDATE và dễ vướng bẫy chèn logic chậm vào giữa SELECT và UPDATE nếu thiếu lock_timeout/NOWAIT."),
                    ],
                    comparison_note="Khác biệt cốt lõi khi giữ transaction gọn: SELECT ... FOR UPDATE cần 2 round-trips và lấy khóa FOR UPDATE nặng hơn khóa FOR NO KEY UPDATE của Atomic UPDATE, đồng thời dễ phát sinh khe hở chèn logic chậm ở code ứng dụng.",
                ),
            ],
        )

    def _build_transfer_deadlock_tree(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        assumptions = list(
            question.replay_grounding.environment_assumptions
            if question.replay_grounding
            else ["Ví 11111 = 200, Ví 22222 = 200; hai giao dịch chuyển chéo chạy song song trên PostgreSQL."]
        )
        order_quote = _find_exact_quote_match(
            answer_text, (r"order by\s+wallet_id", r"thứ tự khóa", r"min\(", r"lock ordering", r"tăng dần")
        )
        deadlock_quote = _find_exact_quote_match(
            answer_text, (r"deadlock", r"11111", r"22222", r"vòng chờ", r"retry", r"transaction")
        )

        if order_quote:
            root_alignment: Literal["matched_from_answer", "unspecified"] = "matched_from_answer"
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
                "Bài làm của bạn đã nhắc tới cơ chế xung đột/transaction giữa hai giao dịch chuyển ví. "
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

        return GeneratedTreeResponseDTO(
            title="Decision Replay: Phòng tránh Deadlock khi chuyển ví hai chiều",
            summary="Mô phỏng hai giao dịch chuyển chéo 11111 → 22222 và 22222 → 11111 chạy song song trên PostgreSQL.",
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
                    title=root_title,
                    situation=root_situation,
                    consequence_summary="Khi T1 cập nhật ví 11111→22222 cùng lúc T2 cập nhật ví 22222→11111, thứ tự xin khóa dòng quyết định hệ thống có bị vòng chờ khóa hay không.",
                    system_impact="Chọn nhánh bên dưới để xem trace khóa dòng trên PostgreSQL hoặc tự đề xuất hướng xử lý riêng.",
                    tradeoff_note="Phải cân bằng giữa tránh deadlock, giữ tính nguyên tử (tổng số dư = 400) và độ đơn giản khi retry.",
                    assumptions_used=assumptions,
                    state_delta="Ban đầu: wallet(11111) = 200, wallet(22222) = 200 · Tổng = 400",
                    trace_steps=[
                        GeneratedTraceStepDTO(actor="Trạng thái ban đầu", event="Ví 11111 có 200 điểm, ví 22222 có 200 điểm.", state_after="Tổng số dư = 400"),
                        GeneratedTraceStepDTO(actor="Request 1 (T1)", event="Chuyển 100 điểm từ ví 11111 sang ví 22222.", state_after="Bắt đầu giao dịch T1"),
                        GeneratedTraceStepDTO(actor="Request 2 (T2)", event="Đồng thời chuyển 50 điểm từ ví 22222 sang ví 11111.", state_after="Bắt đầu giao dịch T2"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_keep_order_retry",
                            label="Giữ nguyên khóa ví nguồn trước → ví đích sau (chỉ thêm retry khi DB báo deadlock)",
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
                    branch_label="Giữ thứ tự nguồn→đích + chỉ retry",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Kết cục: Vẫn phát sinh Deadlock lặp lại dưới tải cao",
                    situation="T1 khóa 11111 trước, T2 khóa 22222 trước; sau đó T1 chờ 22222 còn T2 chờ 11111 tạo vòng chờ khép kín.",
                    consequence_summary="PostgreSQL phải chờ hết deadlock_timeout mới phát hiện và hủy 1 giao dịch; retry giúp cứu lỗi nhưng làm tăng độ trễ đuôi (tail latency) khi hai ví hay chuyển qua lại.",
                    system_impact="Tổng số dư vẫn bảo toàn nhờ rollback của DB, nhưng vòng chờ khóa vẫn xảy ra liên tục thay vì được ngăn từ gốc.",
                    tradeoff_note="Retry chỉ nên là lớp phòng thủ phụ cho lỗi tạm thời, không thay thế cho việc sắp xếp thứ tự khóa toàn cục.",
                    assumptions_used=assumptions,
                    state_delta="T1 giữ 11111 chờ 22222 ↔ T2 giữ 22222 chờ 11111 → DB abort 1 bên",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 (11111 → 22222)", event="UPDATE wallets ... WHERE wallet_id = 11111 → giữ khóa dòng 11111.", state_after="Lock(11111) = T1"),
                        GeneratedTraceStepDTO(time_label="t = 2ms (song song)", actor="T2 (22222 → 11111)", event="Đến cùng lúc, UPDATE wallets ... WHERE wallet_id = 22222 → giữ khóa dòng 22222.", state_after="Lock(22222) = T2"),
                        GeneratedTraceStepDTO(time_label="t = 5ms (song song)", actor="T1 & T2", event="T1 xin khóa 22222 (bị chặn bởi T2), đồng thời T2 xin khóa 11111 (bị chặn bởi T1).", state_after="CIRCULAR WAIT (Deadlock)"),
                        GeneratedTraceStepDTO(time_label="t = 1005ms", actor="PostgreSQL", event="Hết deadlock_timeout → hủy T2 (ERROR 40P01), T1 chạy tiếp; T2 phải thử lại từ đầu.", state_after="Phát sinh deadlock + tốn độ trễ chờ"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Không phát sinh vòng chờ khóa (deadlock)", status="broken", detail="Thứ tự khóa ngược chiều 11111↔22222 vẫn liên tục gây deadlock."),
                        GeneratedInvariantDTO(category="safety", name="Bảo toàn tổng số dư hai ví", status="preserved", detail="PostgreSQL rollback giao dịch bị hủy nên tổng vẫn là 400."),
                        GeneratedInvariantDTO(category="safety", name="Không ví nào có số dư âm", status="preserved", detail="Điều kiện balance >= amount vẫn ngăn âm số dư."),
                        GeneratedInvariantDTO(category="operational", name="Độ trễ đuôi & áp lực retry deadlock", status="warning", detail="Chờ hết deadlock_timeout mới abort làm tăng tail latency và tái thử nhiều lần khi tải cao."),
                    ],
                    comparison_note="Retry giúp hệ thống không mất tiền nhưng chưa loại bỏ được nguyên nhân gốc rễ là vòng chờ khóa ngược chiều.",
                ),
                GeneratedNodeDTO(
                    id="n_split_wallet_leaf",
                    parent_id="root",
                    branch_label="Tách 2 transaction trừ/cộng riêng",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Kết cục: Mất tiền giữa chừng vì vỡ tính nguyên tử Transaction",
                    situation="T1 trừ 100 điểm từ ví 11111 và COMMIT xong, nhưng gặp sự cố mạng hoặc crash trước khi chạy Tx 2 cộng 100 điểm cho ví 22222.",
                    consequence_summary="Deadlock biến mất vì mỗi lệnh chỉ khóa 1 dòng, nhưng tổng số dư hai ví tụt từ 400 xuống 300 — vi phạm bất biến kế toán nghiêm trọng nhất.",
                    system_impact="Thất thoát số dư người dùng, phải đối soát thủ công để bù tiền.",
                    tradeoff_note="Không bao giờ tách hai vế ghi sổ nợ/có (debit/credit) ra 2 transaction độc lập nếu không có cơ chế bù trừ kế toán nghiêm ngặt.",
                    assumptions_used=assumptions,
                    state_delta="wallet(11111): 200 → 100 · wallet(22222): 200 · Tổng: 400 → 300 (VỠ)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 (Tx 1)", event="Trừ 100 từ ví 11111 và COMMIT thành công.", state_after="11111 = 100, 22222 = 200"),
                        GeneratedTraceStepDTO(time_label="t = 6ms", actor="Ứng dụng", event="Instance crash hoặc rớt kết nối DB trước khi thực thi Tx 2 cộng 100 cho ví 22222.", state_after="Tx 2 không chạy"),
                        GeneratedTraceStepDTO(time_label="t = 10ms", actor="Hệ thống", event="Kiểm tra tổng số dư: 100 + 200 = 300 ≠ 400 ban đầu.", state_after="MẤT 100 ĐIỂM (VỠ BẤT BIẾN)"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Không phát sinh vòng chờ khóa (deadlock)", status="preserved", detail="Mỗi transaction chỉ giữ khóa 1 dòng."),
                        GeneratedInvariantDTO(category="safety", name="Bảo toàn tổng số dư hai ví", status="broken", detail="Trừ ví nguồn đã commit nhưng cộng ví đích thất bại làm hụt 100 điểm."),
                        GeneratedInvariantDTO(category="safety", name="Không ví nào có số dư âm", status="preserved", detail="Số dư không âm nhưng tổng tiền bị thất thoát."),
                        GeneratedInvariantDTO(category="operational", name="Chi phí đối soát & sửa dữ liệu lệch", status="broken", detail="Phải đối soát thủ công vì sổ cái mất cân bằng."),
                    ],
                    comparison_note="Nhánh này cho thấy cái giá của việc né deadlock bằng cách phá bỏ ranh giới transaction.",
                ),
                GeneratedNodeDTO(
                    id="n_ordered_lock_choice",
                    parent_id="root",
                    branch_label="Khóa theo thứ tự wallet_id tăng dần",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Điểm rẽ tiếp theo: Kiểm tra số dư & kịch bản kiểm thử chuyển chéo",
                    situation="Cả T1 (11111→22222) và T2 (22222→11111) đều chạy SELECT ... WHERE wallet_id IN (11111, 22222) ORDER BY wallet_id FOR UPDATE nên luôn xin khóa 11111 trước, 22222 sau.",
                    consequence_summary="Vòng chờ khóa đã bị triệt tiêu hoàn toàn vì mọi giao dịch đi theo cùng một thứ tự khóa toàn cục.",
                    system_impact="T2 xếp hàng gọn sau T1 tại khóa dòng 11111; cần quyết định cách kiểm tra số dư và kiểm thử xác nhận.",
                    tradeoff_note="Cần chắc chắn kiểm tra số dư không âm sau khi đã khóa dòng, và chạy kiểm thử đồng thời hai chiều A↔B thay vì test tuần tự.",
                    assumptions_used=assumptions,
                    state_delta="T1 lấy khóa (11111 → 22222); T2 đợi ở khóa 11111 (không còn vòng chờ)",
                    trace_steps=[
                        GeneratedTraceStepDTO(actor="T1 (11111 → 22222)", event="SELECT ... WHERE wallet_id IN (11111, 22222) ORDER BY wallet_id FOR UPDATE → khóa 11111 rồi 22222.", state_after="T1 giữ cả 2 khóa theo thứ tự tăng dần"),
                        GeneratedTraceStepDTO(actor="T2 (22222 → 11111)", event="Cũng xin khóa theo thứ tự 11111 trước → đứng chờ tại dòng 11111 (chưa giữ 22222).", state_after="Không có vòng chờ khóa"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_ordered_full_tx",
                            label="Kiểm tra balance >= amount sau khi khóa, cập nhật cả hai ví trong cùng 1 transaction và chạy test song song A↔B",
                            action_summary="Hoàn tất trừ/cộng nguyên tử, rollback nếu thiếu số dư, và kiểm chứng tổng số dư = 400 dưới tải song song.",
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
                    answer_alignment="what_if_branch",
                    title="Kết cục: Triệt tiêu Deadlock và bảo toàn nguyên vẹn tổng số dư",
                    situation="T1 hoàn tất chuyển 100 (11111: 100, 22222: 300) và COMMIT; T2 nhận khóa ngay sau đó, đọc số dư mới nhất và chuyển 50 (11111: 150, 22222: 250).",
                    consequence_summary="Cả hai giao dịch đều thành công sạch sẽ, không deadlock, không âm ví, tổng số dư giữ nguyên 400.",
                    system_impact="Hệ thống ổn định dưới tải chuyển chéo đồng thời giữa nhiều instance.",
                    tradeoff_note="Các cặp chuyển tiền liên quan cùng ví được tuần tự hóa trong vài mili-giây giữ khóa, đổi lại triệt tiêu hoàn toàn deadlock và sai lệch sổ cái.",
                    assumptions_used=assumptions,
                    state_delta="Sau T1: (100, 300) · Sau T2: (150, 250) · Tổng = 400 · Deadlocks = 0",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 (11111 → 22222)", event="Lấy khóa tăng dần (11111 → 22222), đọc 11111 = 200 >= 100 → trừ 11111 về 100, cộng 22222 lên 300 → COMMIT & nhả khóa.", state_after="wallet(11111) = 100, wallet(22222) = 300, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 3ms (song song)", actor="T2 (22222 → 11111)", event="Đến song song, chờ ở khóa 11111 rồi nhận khóa, đọc 22222 = 300 >= 50 → chuyển về 150 / 250 → COMMIT & nhả khóa.", state_after="wallet(11111) = 150, wallet(22222) = 250, lock = đã nhả"),
                        GeneratedTraceStepDTO(time_label="t = 9ms", actor="Kết quả kỳ vọng (mô phỏng)", event="150 + 250 = 400, không ví nào âm, 0 vòng chờ deadlock phát sinh theo cơ chế khóa tăng dần.", state_after="tổng = 400, deadlocks = 0"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Không phát sinh vòng chờ khóa (deadlock)", status="preserved", detail="Thứ tự khóa xác định min→max loại bỏ hoàn toàn circular wait."),
                        GeneratedInvariantDTO(category="safety", name="Bảo toàn tổng số dư hai ví", status="preserved", detail="Tổng trước và sau luôn bằng 400 (150 + 250)."),
                        GeneratedInvariantDTO(category="safety", name="Không ví nào có số dư âm", status="preserved", detail="Kiểm tra balance >= amount diễn ra sau khi đã giữ khóa dòng trong cùng transaction."),
                        GeneratedInvariantDTO(category="operational", name="Tuần tự hóa không nghẽn vòng chờ", status="preserved", detail="Giữ transaction gọn kèm SET LOCAL lock_timeout giúp phòng ngừa treo pool khi ví nóng."),
                    ],
                    comparison_note="Nhánh này bảo vệ đầy đủ cả 3 bất biến và cho thấy vì sao thứ tự khóa + kiểm tra số dư bên trong khóa phải đi cùng nhau.",
                ),
                GeneratedNodeDTO(
                    id="n_stale_balance_leaf",
                    parent_id="n_ordered_lock_choice",
                    branch_label="Kiểm tra số dư ngoài transaction",
                    depth=2,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Kết cục: Hết deadlock nhưng vẫn có thể bị âm số dư do đọc dữ liệu cũ",
                    situation="Hai giao dịch rút từ cùng ví 11111 (còn 200) cùng đọc balance = 200 trước khi mở khóa, rồi mới vào transaction trừ lần lượt 150 và 150.",
                    consequence_summary="Deadlock không xảy ra nhờ khóa theo thứ tự, nhưng vì kiểm tra số dư dựa trên snapshot cũ ngoài transaction nên ví bị trừ xuống -100.",
                    system_impact="Vi phạm bất biến không âm số dư dù đã xử lý đúng thứ tự khóa.",
                    tradeoff_note="Mọi kiểm tra điều kiện số dư (balance >= amount) bắt buộc phải thực hiện SAU khi đã khóa dòng hoặc ngay trong điều kiện WHERE của lệnh UPDATE.",
                    assumptions_used=assumptions,
                    state_delta="wallet(11111): 200 → 50 → -100 (ÂM SỐ DƯ)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms (song song)", actor="T1 & T3", event="Cùng đọc balance(11111) = 200 bên ngoài transaction và thấy đủ 150.", state_after="Cả hai đều pass if ở app"),
                        GeneratedTraceStepDTO(time_label="t = 5ms", actor="T1", event="Khóa theo thứ tự và trừ 150 không kiểm tra lại → COMMIT.", state_after="wallet(11111) = 50"),
                        GeneratedTraceStepDTO(time_label="t = 7ms (song song)", actor="T3", event="Nhận khóa và trừ tiếp 150 mà không kiểm tra lại → COMMIT.", state_after="wallet(11111) = -100 (VỠ)"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="Không phát sinh vòng chờ khóa (deadlock)", status="preserved", detail="Thứ tự khóa tăng dần ngăn được deadlock."),
                        GeneratedInvariantDTO(category="safety", name="Bảo toàn tổng số dư hai ví", status="preserved", detail="Tiền vẫn chuyển trọn vẹn trong transaction nhưng đã cho vay âm không phép."),
                        GeneratedInvariantDTO(category="safety", name="Không ví nào có số dư âm", status="broken", detail="Kiểm tra số dư ngoài khóa khiến ví bị trừ âm xuống -100."),
                        GeneratedInvariantDTO(category="operational", name="Tính toàn vẹn kiểm tra trước khi ghi", status="warning", detail="Cần chuyển kiểm tra balance >= amount vào bên trong transaction đã khóa dòng."),
                    ],
                    comparison_note="Nhánh này giúp thấy rõ: ngăn deadlock mới là một nửa bài toán, kiểm tra điều kiện phải nằm bên trong vùng đã khóa.",
                ),
            ],
        )

    def _build_generic_grounded_tree(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        is_en = question.language == "en"
        grounding = question.replay_grounding
        assumptions = list(
            grounding.environment_assumptions
            if grounding
            else (
                ["Multi-instance backend sharing a single PostgreSQL database."]
                if is_en
                else ["Hệ thống backend nhiều instance dùng chung cơ sở dữ liệu."]
            )
        )
        invariants = list(
            grounding.core_invariants
            if grounding
            else (
                ["Preserve data invariants under concurrent load.", "Roll back cleanly when errors occur."]
                if is_en
                else ["Bảo toàn bất biến dữ liệu dưới tải đồng thời.", "Rollback toàn vẹn khi xảy ra lỗi."]
            )
        )
        focus = (
            grounding.decision_focus[0]
            if grounding and grounding.decision_focus
            else (
                "Choosing synchronization and transaction boundaries."
                if is_en
                else "Lựa chọn cơ chế đồng bộ và ranh giới transaction."
            )
        )
        matched = _find_exact_quote_match(
            answer_text,
            (
                r"transaction", r"rollback", r"lock", r"khóa", r"update", r"index",
                r"cache", r"keyset", r"cursor", r"idempoten", r"outbox", r"pool",
            ),
        )
        alignment: Literal["matched_from_answer", "unspecified"] = (
            "matched_from_answer" if matched else "unspecified"
        )
        if is_en:
            return GeneratedTreeResponseDTO(
                title=f"Decision Replay: {question.prompt[:72]}",
                summary="Step-by-step what-if simulation grounded in the approved assumptions and core invariants for this technical scenario.",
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
                        title="Starting point: Inspect architecture choices",
                        situation=(
                            "Your answer touches on a key control mechanism; open a branch below to inspect how the system behaves step by step."
                            if matched
                            else "Choose a concrete approach below (or propose your own branch) to simulate data safety and operational behavior."
                        ),
                        consequence_summary=focus,
                        system_impact="Initial baseline before applying synchronization, caching, or query guarantees.",
                        tradeoff_note="Each branch highlights concrete trade-offs between correctness, latency, and operational complexity.",
                        assumptions_used=assumptions,
                        state_delta="Initial state under concurrent production requests",
                        trace_steps=[
                            GeneratedTraceStepDTO(time_label="t = 0ms", actor="System", event=assumptions[0], state_after="Ready for concurrent traffic"),
                            GeneratedTraceStepDTO(time_label="t = 1ms", actor="Decision point", event=focus, state_after="Select a branch below to simulate"),
                        ],
                        is_terminal=False,
                        options=[
                            GeneratedOptionDTO(
                                option_id="opt_naive",
                                label="Naive app-layer check or unguarded multi-step execution",
                                action_summary="Separates checks, external side effects, or query steps without shared atomic guarantees.",
                                target_node_id="n_naive_leaf",
                            ),
                            GeneratedOptionDTO(
                                option_id="opt_grounded_tx",
                                label="Enforce atomic constraints & cohesive boundaries at the shared data store",
                                action_summary="Keeps invariants protected inside a single atomic transaction/query boundary.",
                                target_node_id="n_safe_leaf",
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
                        title="Outcome: Data race or tail-latency bottleneck under load",
                        situation="Concurrent requests interleave between separate checks and writes before state updates commit cleanly.",
                        consequence_summary="Produces inconsistent state, duplicate side effects, or pool/lock saturation on failure.",
                        system_impact="Violates core correctness and operational reliability invariants.",
                        tradeoff_note="Appears simple in isolated single-threaded testing, but fails under concurrent instances or partial failures.",
                        assumptions_used=assumptions,
                        state_delta="Shared state diverges or stalls under concurrent requests",
                        trace_steps=[
                            GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1 & 2", event="Read stale snapshot or hold shared resources simultaneously.", state_after="Both pass naive app check"),
                            GeneratedTraceStepDTO(time_label="t = 12ms (concurrent)", actor="Database / Worker", event="Conflicting writes or partial commit leave corrupted state.", state_after="Core invariant violated"),
                        ],
                        is_terminal=True,
                        invariants=[
                            GeneratedInvariantDTO(category="safety", name=inv, status="broken", detail="Lacks atomic shared-store protection or cohesive rollback boundary.")
                            for inv in invariants
                        ] + [
                            GeneratedInvariantDTO(category="operational", name="Operational stability under concurrency", status="broken", detail="Produces corrupt records or cascading timeouts needing manual recovery."),
                        ],
                        comparison_note="This simulated branch illustrates what happens when concurrency or failure boundaries are omitted.",
                    ),
                    GeneratedNodeDTO(
                        id="n_safe_leaf",
                        parent_id="root",
                        branch_label="Atomic shared-store boundary",
                        depth=1,
                        origin="prebuilt_branch",
                        answer_alignment="what_if_branch",
                        title="Outcome: Core invariants preserved under concurrency",
                        situation="Condition checks, indexing/locking, and state mutations are enforced atomically at the shared store with short transactions.",
                        consequence_summary="Concurrent requests stay serialized safely and partial failures roll back cleanly without leaving corrupt state.",
                        system_impact="Maintains consistency across arbitrary application instances.",
                        tradeoff_note="Keep transaction windows DB-only and verify concurrency + failure-rollback paths with automated tests.",
                        assumptions_used=assumptions,
                        state_delta="Shared state stays consistent with zero partial corruption",
                        trace_steps=[
                            GeneratedTraceStepDTO(time_label="t = 0ms", actor="Request 1", event="Enters short atomic transaction/query boundary and commits cleanly.", state_after="Committed consistently"),
                            GeneratedTraceStepDTO(time_label="t = 4ms (concurrent)", actor="Request 2", event="Reads/updates post-commit state safely without stale overwrite.", state_after="Invariants preserved"),
                        ],
                        is_terminal=True,
                        invariants=[
                            GeneratedInvariantDTO(category="safety", name=inv, status="preserved", detail="Protected by atomic constraints and cohesive transaction boundaries.")
                            for inv in invariants
                        ] + [
                            GeneratedInvariantDTO(category="operational", name="Bounded contention & timeout hygiene", status="preserved", detail="Keeping slow I/O out of DB transactions and setting timeouts prevents pool exhaustion."),
                        ],
                        comparison_note="Reference simulated branch preserving all reviewed safety and operational invariants.",
                    ),
                ],
            )
        return GeneratedTreeResponseDTO(
            title=f"Decision Replay: {question.prompt[:72]}",
            summary="Mô phỏng nhánh quyết định bám sát các giả định và bất biến đã kiểm duyệt của câu hỏi Tình huống kỹ thuật.",
            root_node_id="root",
            nodes=[
                GeneratedNodeDTO(
                    id="root",
                    parent_id=None,
                    branch_label="Xuất phát từ bài làm",
                    depth=0,
                    origin="answer_start",
                    answer_alignment=alignment,
                    answer_quote=matched,
                    title="Điểm xuất phát từ bài làm",
                    situation=(
                        "Bài làm của bạn đã đề cập hướng xử lý cốt lõi; chọn nhánh bên dưới để kiểm tra hệ quả."
                        if matched
                        else "Bài làm chưa nêu tường minh cơ chế đồng bộ/giao dịch ở điểm chốt này — chọn một nhánh bên dưới để mô phỏng."
                    ),
                    consequence_summary=focus,
                    system_impact="Trạng thái ban đầu trước khi áp dụng quyết định kiến trúc.",
                    tradeoff_note="Mỗi quyết định bên dưới có đánh đổi riêng giữa hiệu năng, độ phức tạp và khả năng giữ bất biến.",
                    assumptions_used=assumptions,
                    state_delta="Trạng thái khởi đầu dưới tải đồng thời",
                    trace_steps=[
                        GeneratedTraceStepDTO(actor="Hệ thống", event=assumptions[0], state_after="Sẵn sàng nhận 2 request đồng thời"),
                        GeneratedTraceStepDTO(actor="Điểm rẽ", event=focus, state_after="Chọn hướng xử lý để xem kết cục"),
                    ],
                    is_terminal=False,
                    options=[
                        GeneratedOptionDTO(
                            option_id="opt_naive",
                            label="Xử lý tách bước ở tầng ứng dụng (không bảo vệ nguyên tử tại nguồn dữ liệu chung)",
                            action_summary="Đọc trước ở ứng dụng rồi ghi cập nhật tách rời.",
                            target_node_id="n_naive_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_grounded_tx",
                            label="Bảo vệ điều kiện và cập nhật nguyên tử trong cùng 1 transaction tại DB dùng chung",
                            action_summary="Áp đặt đồng bộ tại DB và rollback toàn bộ khi gặp lỗi.",
                            target_node_id="n_safe_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_naive_leaf",
                    parent_id="root",
                    branch_label="Xử lý tách bước ở ứng dụng",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Kết cục: Rủi ro tranh chấp dữ liệu giữa nhiều instance",
                    situation="Hai request chạy song song cùng vượt qua bước kiểm tra ở tầng ứng dụng trước khi dữ liệu kịp cập nhật.",
                    consequence_summary="Phát sinh ghi đè hoặc sai lệch trạng thái khi có sự cố giữa chừng.",
                    system_impact="Vi phạm bất biến cốt lõi của bài toán.",
                    tradeoff_note="Đơn giản khi chạy đơn luồng nhưng không an toàn trên môi trường đa instance.",
                    assumptions_used=assumptions,
                    state_delta="Hai luồng cùng ghi đè trạng thái chia sẻ",
                    trace_steps=[
                        GeneratedTraceStepDTO(actor="Request 1 & 2", event="Cùng đọc trạng thái cũ trước khi bên kia ghi.", state_after="Cùng vượt điều kiện kiểm tra"),
                        GeneratedTraceStepDTO(actor="Database", event="Ghi hai lần liên tiếp hoặc thất bại nửa chừng không rollback.", state_after="Bất biến bị phá vỡ"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name=inv, status="broken", detail="Không có khóa/nguyên tử chung ở DB và không có ranh giới rollback.")
                        for inv in invariants
                    ] + [
                        GeneratedInvariantDTO(category="operational", name="Rủi ro vận hành khi ghi đè đồng thời", status="broken", detail="Phát sinh dữ liệu sai lệch cần xử lý thủ công."),
                    ],
                    comparison_note="Nhánh này minh họa hậu quả khi bỏ qua cơ chế bảo vệ ở nguồn dữ liệu chia sẻ.",
                ),
                GeneratedNodeDTO(
                    id="n_safe_leaf",
                    parent_id="root",
                    branch_label="Nguyên tử & Transaction tại DB chung",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Kết cục: Bảo toàn bất biến cốt lõi dưới tải đồng thời",
                    situation="Mọi kiểm tra điều kiện và cập nhật liên quan được khóa/bảo vệ nguyên tử trong cùng một transaction.",
                    consequence_summary="Các request đồng thời được tuần tự hóa an toàn; lỗi giữa chừng được rollback hoàn toàn.",
                    system_impact="Giữ dữ liệu nhất quán trên mọi số lượng instance.",
                    tradeoff_note="Cần giữ transaction ngắn gọn và viết test đồng thời + test rollback để xác minh.",
                    assumptions_used=assumptions,
                    state_delta="Trạng thái chia sẻ được cập nhật nguyên tử, không sai lệch",
                    trace_steps=[
                        GeneratedTraceStepDTO(actor="Request 1", event="Mở transaction, giữ khóa/điều kiện nguyên tử và cập nhật.", state_after="Thành công hoặc rollback trọn vẹn"),
                        GeneratedTraceStepDTO(actor="Request 2", event="Chờ và đọc trạng thái mới nhất sau khi Request 1 commit.", state_after="Bất biến được giữ nguyên"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name=inv, status="preserved", detail="Được bảo vệ bởi giao dịch nguyên tử tại DB dùng chung.")
                        for inv in invariants
                    ] + [
                        GeneratedInvariantDTO(category="operational", name="An toàn vận hành & thời lượng khóa", status="preserved", detail="Giữ transaction gọn kèm SET LOCAL lock_timeout giúp tránh treo pool."),
                    ],
                    comparison_note="Đây là nhánh tham chiếu bảo vệ trọn vẹn các bất biến đã kiểm duyệt trong đề bài.",
                ),
            ],
        )

    def _build_inventory_race_tree_en(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        assumptions = list(
            question.replay_grounding.environment_assumptions
            if question.replay_grounding
            else ["2+ app instances sharing 1 PostgreSQL database (Read Committed), initial stock = 1."]
        )
        db_quote = _find_exact_quote_match(
            answer_text, (r"for update", r"where\s+stock\s*>=\s*1", r"atomic", r"transaction", r"rollback")
        )
        alignment: Literal["matched_from_answer", "unspecified"] = (
            "matched_from_answer" if db_quote else "unspecified"
        )
        return GeneratedTreeResponseDTO(
            title="Decision Replay: Inventory race condition with 1 item remaining",
            summary="Step-by-step simulation of two concurrent purchase requests across multiple app instances sharing PostgreSQL.",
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
                            option_id="opt_atomic_update",
                            label="Single-transaction `UPDATE ... SET stock = stock - 1 WHERE stock >= 1`",
                            action_summary="Enforces atomic check-and-decrement + order insert inside one DB transaction.",
                            target_node_id="n_atomic_ok",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_for_update_slow",
                            label="Keep a slow external HTTP call inside an open row-locked transaction",
                            action_summary="Holds row lock + DB connection while waiting on external network I/O.",
                            target_node_id="n_pool_exhaust",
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
                    title="Outcome: Oversold inventory (stock = -1)",
                    situation="Both instances read `stock = 1` under Read Committed before either commits, then both decrement stock.",
                    consequence_summary="Creates 2 orders for 1 physical item and pushes stock negative.",
                    system_impact="Breaks core single-order and non-negative stock invariants.",
                    tradeoff_note="Per-instance RAM locks cannot serialize requests across multiple instances.",
                    assumptions_used=assumptions,
                    state_delta="stock = -1, orders = 2 (OVERSOLD)",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Instance A & B", event="Both run plain SELECT stock -> read 1.", state_after="stock = 1 on both"),
                        GeneratedTraceStepDTO(time_label="t = 6ms (concurrent)", actor="PostgreSQL", event="Both issue blind decrements and create 2 orders.", state_after="stock = -1, orders = 2"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name=inv, status="broken", detail="No shared DB row lock or atomic conditional UPDATE prevented double decrement.")
                        for inv in (question.replay_grounding.core_invariants if question.replay_grounding else ["At most 1 order created", "stock >= 0"])
                    ] + [
                        GeneratedInvariantDTO(category="operational", name="Post-incident manual recovery", status="broken", detail="Requires manual refund and inventory reconciliation."),
                    ],
                    comparison_note="Illustrates classic check-then-act race conditions across independent app instances.",
                ),
                GeneratedNodeDTO(
                    id="n_atomic_ok",
                    parent_id="root",
                    branch_label="Atomic DB transaction",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Outcome: Strictly 1 order created, stock stays >= 0",
                    situation="Req 1 updates `stock = stock - 1 WHERE stock >= 1`, inserts the order, and commits. Req 2 sees `0 rows affected` and exits cleanly.",
                    consequence_summary="Guarantees no oversell and full rollback if inserting into `orders` fails.",
                    system_impact="Preserves every invariant across all instances.",
                    tradeoff_note="Requires only 1 SQL round-trip for stock check+decrement and takes lightweight `FOR NO KEY UPDATE` lock.",
                    assumptions_used=assumptions,
                    state_delta="stock = 0, orders = 1, 0 oversells",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Req 1 (PostgreSQL)", event="Atomic UPDATE decrements stock (1 row affected), inserts order, COMMIT & release lock.", state_after="stock = 0, orders = 1, lock = released"),
                        GeneratedTraceStepDTO(time_label="t = 4ms (concurrent)", actor="Req 2 (PostgreSQL)", event="Waits briefly for row lock, evaluates WHERE stock >= 1 -> 0 rows affected, ends cleanly.", state_after="stock = 0, orders = 1 (out of stock)"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name=inv, status="preserved", detail="Enforced atomically inside a single PostgreSQL transaction.")
                        for inv in (question.replay_grounding.core_invariants if question.replay_grounding else ["At most 1 order created", "stock >= 0"])
                    ] + [
                        GeneratedInvariantDTO(category="operational", name="Lock window & throughput", status="preserved", detail="Short DB-only transaction with 1 round-trip and optional lock_timeout protects the pool."),
                    ],
                    comparison_note="Reference strategy protecting both correctness and connection-pool efficiency.",
                ),
                GeneratedNodeDTO(
                    id="n_pool_exhaust",
                    parent_id="root",
                    branch_label="Slow I/O inside transaction",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Outcome: Data safe, but pool & lock contention spikes",
                    situation="Keeping a slow external HTTP call inside the open transaction forces queued requests to block holding DB connections.",
                    consequence_summary="Data invariants hold, yet tail latency surges and the connection pool can saturate.",
                    system_impact="Operational bottleneck despite passing data correctness.",
                    tradeoff_note="Move slow HTTP calls outside transactions (Outbox/async workflow) and set `SET LOCAL lock_timeout`.",
                    assumptions_used=assumptions,
                    state_delta="stock = 0, orders = 1, pool connections blocked > 1.2s",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="Req 1", event="Acquires row lock, then stalls waiting 1200ms on external HTTP call before COMMIT.", state_after="Row lock + pool slot held"),
                        GeneratedTraceStepDTO(time_label="t = 5ms (concurrent)", actor="Req 2+", event="Blocks waiting for row lock while occupying connection pool slots.", state_after="Pool saturation risk"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name=inv, status="preserved", detail="Locking still prevents double decrement.")
                        for inv in (question.replay_grounding.core_invariants if question.replay_grounding else ["At most 1 order created", "stock >= 0"])
                    ] + [
                        GeneratedInvariantDTO(category="operational", name="Connection pool & lock-hold duration", status="warning", detail="Holding external I/O inside an open transaction causes tail latency and pool exhaustion."),
                    ],
                    comparison_note="Shows why separating slow I/O from DB locks matters even when row locking keeps data accurate.",
                ),
            ],
        )

    def _build_transfer_deadlock_tree_en(
        self, question: Question, answer_text: str | None
    ) -> GeneratedTreeResponseDTO:
        assumptions = list(
            question.replay_grounding.environment_assumptions
            if question.replay_grounding
            else ["Two concurrent wallet transfers: T1 (11111 -> 22222) and T2 (22222 -> 11111)."]
        )
        matched = _find_exact_quote_match(
            answer_text, (r"min", r"max", r"order", r"sort", r"for update", r"deadlock")
        )
        alignment: Literal["matched_from_answer", "unspecified"] = (
            "matched_from_answer" if matched else "unspecified"
        )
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
                    title="Starting point: Opposite-direction wallet locks",
                    situation="T1 transfers 100 from 11111 to 22222 while T2 simultaneously transfers 50 from 22222 to 11111.",
                    consequence_summary="Compare lock ordering vs un-ordered acquisition below.",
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
                            action_summary="Locks in parameter order (11111->22222 vs 22222->11111).",
                            target_node_id="n_deadlock_leaf",
                        ),
                        GeneratedOptionDTO(
                            option_id="opt_sorted_order",
                            label="Canonical lock ordering (always lock lower wallet ID first)",
                            action_summary="Sorts wallet IDs min->max before `SELECT ... FOR UPDATE` and checks balance inside lock.",
                            target_node_id="n_sorted_leaf",
                        ),
                    ],
                ),
                GeneratedNodeDTO(
                    id="n_deadlock_leaf",
                    parent_id="root",
                    branch_label="Unordered source->dest locking",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Outcome: Circular wait triggers PostgreSQL DeadlockDetected",
                    situation="T1 holds 11111 and waits for 22222 while T2 holds 22222 and waits for 11111.",
                    consequence_summary="PostgreSQL aborts one transaction (~deadlock_timeout) so the other can proceed, requiring retry handling.",
                    system_impact="Deadlock aborts requests and spikes retry latency under hot accounts.",
                    tradeoff_note="Relying solely on retry still stalls transactions for `deadlock_timeout` (~1s default).",
                    assumptions_used=assumptions,
                    state_delta="Deadlock detected -> 1 transaction rolled back",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1 & T2", event="T1 locks 11111; T2 simultaneously locks 22222.", state_after="Both hold 1 lock"),
                        GeneratedTraceStepDTO(time_label="t = 5ms (concurrent)", actor="Circular Wait", event="T1 requests 22222 and T2 requests 11111.", state_after="DeadlockDetected aborted"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="No lock deadlock cycle", status="broken", detail="Opposite acquisition orders create a circular wait."),
                        GeneratedInvariantDTO(category="safety", name="Conserve total wallet balance", status="preserved", detail="Rollback restores victim wallet atomically."),
                        GeneratedInvariantDTO(category="operational", name="Predictable tail latency", status="warning", detail="Deadlock detection waits up to deadlock_timeout (~1s) before aborting."),
                    ],
                    comparison_note="Demonstrates why locking arbitrary source-then-destination causes cyclic waits.",
                ),
                GeneratedNodeDTO(
                    id="n_sorted_leaf",
                    parent_id="root",
                    branch_label="Canonical ID order + balance check",
                    depth=1,
                    origin="prebuilt_branch",
                    answer_alignment="what_if_branch",
                    title="Outcome: Zero deadlocks, 150 + 250 = 400",
                    situation="Both T1 and T2 sort lock order as `11111 -> 22222`. T1 completes and releases locks; T2 runs cleanly afterward.",
                    consequence_summary="Eliminates circular waits, preserves total balance 400, and validates balance >= amount inside the lock.",
                    system_impact="Consistent balances with zero deadlock aborts.",
                    tradeoff_note="Pair canonical ordering with `SET LOCAL lock_timeout` for hot-wallet contention.",
                    assumptions_used=assumptions,
                    state_delta="wallet(11111) = 150, wallet(22222) = 250, sum = 400, deadlocks = 0",
                    trace_steps=[
                        GeneratedTraceStepDTO(time_label="t = 0ms", actor="T1", event="Locks 11111 -> 22222, transfers 100, COMMIT & release locks.", state_after="11111 = 100, 22222 = 300"),
                        GeneratedTraceStepDTO(time_label="t = 3ms (concurrent)", actor="T2", event="Waits on 11111, locks 11111 -> 22222, transfers 50, COMMIT & release.", state_after="11111 = 150, 22222 = 250, deadlocks = 0"),
                    ],
                    is_terminal=True,
                    invariants=[
                        GeneratedInvariantDTO(category="safety", name="No lock deadlock cycle", status="preserved", detail="Deterministic min->max lock order prevents circular waits."),
                        GeneratedInvariantDTO(category="safety", name="Conserve total wallet balance", status="preserved", detail="Total remains 400 (150 + 250)."),
                        GeneratedInvariantDTO(category="safety", name="No negative wallet balance", status="preserved", detail="Balance >= amount checked after row locks are acquired."),
                        GeneratedInvariantDTO(category="operational", name="Serialized lock wait efficiency", status="preserved", detail="Short transaction + SET LOCAL lock_timeout protects pool."),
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
        # Resolve executable via AntigravityProvider helper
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
            title=dto.title,
            summary=dto.summary,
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
        node = ReplayTreeNode(
            id=new_node_id,
            parent_id=parent_node.id,
            branch_label=dto.branch_label,
            depth=parent_node.depth + 1,
            origin="custom_user_branch",
            answer_alignment="what_if_branch",
            title=dto.title,
            situation=dto.situation,
            consequence_summary=dto.consequence_summary,
            system_impact=dto.system_impact,
            tradeoff_note=dto.tradeoff_note,
            assumptions_used=tuple(dto.assumptions_used),
            state_delta=dto.state_delta,
            trace_steps=tuple(
                ReplayTraceStep(
                    actor=s.actor,
                    event=s.event,
                    state_after=s.state_after,
                    time_label=s.time_label,
                )
                for s in dto.trace_steps
            ),
            is_terminal=True,
            invariants=tuple(
                ReplayInvariantCheck(
                    name=i.name,
                    status=i.status,
                    detail=i.detail,
                    category=i.category,
                )
                for i in dto.invariants
            ),
            comparison_note=dto.comparison_note,
            options=(),
            user_proposal=user_proposal.strip(),
            created_at=now,
        )
        short_label = user_proposal.strip()
        if len(short_label) > 64:
            short_label = f"{short_label[:61]}..."
        option = ReplayOptionBranch(
            option_id=new_option_id,
            label=dto.branch_label or f"Tự thử: {short_label}",
            action_summary=user_proposal.strip(),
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
    "GeneratedTreeResponseDTO",
    "MAX_PREBUILT_DEPTH",
    "MAX_PREBUILT_NODES",
    "ReplaySimulator",
    "ReplayTreeGenerationResult",
    "validate_and_anchor_tree",
]
