"""Domain models for multi-branch AI-assisted Decision Replay (X02/X03 & Figma D09 v2)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from source.Model.evaluation import AnswerRevisionRef
from source.Model.ids import QuestionId, SessionId, SkillId, SourceId

ReplayDecisionStage = Literal["diagnosis", "mechanism", "verification"]
ReplayAnswerAlignment = Literal[
    "matched_from_answer",
    "partial_from_answer",
    "unspecified",
    "what_if_branch",
]


class BlindSpotKind(StrEnum):
    """Canonical engineering blind-spot tags derived deterministically from Replay + Rubric."""

    SINGLE_INSTANCE_ASSUMPTION = "SINGLE_INSTANCE_ASSUMPTION"
    CHECK_THEN_ACT_RACE = "CHECK_THEN_ACT_RACE"
    SPLIT_TRANSACTION_BOUNDARY = "SPLIT_TRANSACTION_BOUNDARY"
    LOCK_ORDER_INVERSION = "LOCK_ORDER_INVERSION"
    LOCK_HELD_ACROSS_SLOW_IO = "LOCK_HELD_ACROSS_SLOW_IO"
    SEQUENTIAL_MOCK_TEST_BLINDSPOT = "SEQUENTIAL_MOCK_TEST_BLINDSPOT"
    INSUFFICIENT_DECISION_EVIDENCE = "INSUFFICIENT_DECISION_EVIDENCE"


@dataclass(frozen=True, slots=True)
class ReplayBlindSpotTag:
    """One deterministic cognitive/architectural blind spot persisted on a ReplayRun."""

    code: BlindSpotKind
    label_vi: str
    evidence_summary: str
    question_id: QuestionId
    criterion_id: str | None = None
    target_skill_ids: tuple[SkillId, ...] = ()
    suggested_topic_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": str(self.code.value),
            "label_vi": self.label_vi,
            "evidence_summary": self.evidence_summary,
            "question_id": str(self.question_id),
            "criterion_id": self.criterion_id,
            "target_skill_ids": [str(s) for s in self.target_skill_ids],
            "suggested_topic_ids": list(self.suggested_topic_ids),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ReplayBlindSpotTag:
        return cls(
            code=BlindSpotKind(str(raw["code"])),
            label_vi=str(raw.get("label_vi", "")),
            evidence_summary=str(raw.get("evidence_summary", "")),
            question_id=QuestionId(str(raw["question_id"])),
            criterion_id=str(raw["criterion_id"]) if raw.get("criterion_id") else None,
            target_skill_ids=tuple(SkillId(str(s)) for s in raw.get("target_skill_ids", ())),
            suggested_topic_ids=tuple(str(t) for t in raw.get("suggested_topic_ids", ())),
        )


@dataclass(frozen=True, slots=True)
class ReplayTraceStep:
    """One concrete step in a simulated execution trace (e.g. Request 1 reads stock = 1)."""

    actor: str
    event: str
    state_after: str | None = None
    time_label: str | None = None


@dataclass(frozen=True, slots=True)
class ReplayInvariantCheck:
    """Non-scored outcome shown at a terminal Replay node (Safety 'Dữ liệu:' vs Operational 'Vận hành:')."""

    name: str
    status: str  # "preserved" | "warning" | "broken" | "uncertain"
    detail: str
    category: str = "safety"  # "safety" | "operational"


@dataclass(frozen=True, slots=True)
class ReplayOptionBranch:
    """One neutral technical action leading to a child node in the replay tree."""

    option_id: str
    label: str
    action_summary: str
    target_node_id: str


@dataclass(frozen=True, slots=True)
class ReplayTreeNode:
    """One node in a non-destructive multi-branch Decision Replay tree."""

    id: str
    parent_id: str | None
    branch_label: str
    depth: int
    origin: str  # "answer_start" | "prebuilt_branch" | "custom_user_branch"
    answer_alignment: str  # "matched_from_answer" | "partial_from_answer" | "unspecified" | "what_if_branch"
    title: str
    situation: str
    consequence_summary: str
    system_impact: str
    tradeoff_note: str
    answer_quote: str | None = None
    answer_quote_start: int | None = None
    answer_quote_end: int | None = None
    decision_stage: ReplayDecisionStage | None = None
    criterion_id: str | None = None
    assumptions_used: tuple[str, ...] = ()
    state_delta: str = ""
    trace_steps: tuple[ReplayTraceStep, ...] = ()
    is_terminal: bool = False
    invariants: tuple[ReplayInvariantCheck, ...] = ()
    comparison_note: str | None = None
    options: tuple[ReplayOptionBranch, ...] = ()
    user_proposal: str | None = None
    created_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ReplayCaseCatalogItem:
    """Summary of one approved technical_case question eligible for Decision Replay."""

    question_id: QuestionId
    question_version: int
    title: str
    summary: str
    related_skill_ids: tuple[SkillId, ...]
    assumptions: tuple[str, ...]
    core_invariants: tuple[str, ...]
    source_id: SourceId


@dataclass(frozen=True, slots=True)
class ReplayRun:
    """Owner-scoped multi-branch Decision Replay tree cached in persistence.

    Navigating or rewinding NEVER deletes previously explored branches so the learner
    can compare alternative technical decisions side-by-side without altering scores.
    """

    id: str
    question_id: QuestionId
    question_version: int
    owner_token_hash: str
    root_node_id: str
    active_node_id: str
    visited_node_ids: tuple[str, ...]
    nodes: tuple[ReplayTreeNode, ...]
    created_at: datetime
    updated_at: datetime
    title: str = ""
    summary: str = ""
    linked_session_id: SessionId | None = None
    linked_answer_ref: AnswerRevisionRef | None = None
    linked_evaluation_id: str | None = None
    blind_spots: tuple[ReplayBlindSpotTag, ...] = ()
    custom_branches_used: int = 0
    custom_branch_limit: int = 2
    prompt_version: str = "decision_replay/v1"
    model_id: str | None = None
    demo_mode_label: str | None = None
    generation_status: str = "ready"  # "generating" | "ready" | "failed"
    generation_error: str | None = None

    @property
    def active_node(self) -> ReplayTreeNode:
        for node in self.nodes:
            if node.id == self.active_node_id:
                return node
        return self.nodes[0]

    def node_map(self) -> dict[str, ReplayTreeNode]:
        return {node.id: node for node in self.nodes}


__all__ = [
    "BlindSpotKind",
    "ReplayAnswerAlignment",
    "ReplayBlindSpotTag",
    "ReplayCaseCatalogItem",
    "ReplayDecisionStage",
    "ReplayInvariantCheck",
    "ReplayOptionBranch",
    "ReplayRun",
    "ReplayTraceStep",
    "ReplayTreeNode",
]
