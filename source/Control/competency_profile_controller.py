"""Read the current browser owner's evidence-linked competency profile."""

from __future__ import annotations

from fastapi import APIRouter, Request

from source.Control.interview_controller import OWNER_COOKIE_NAME, hash_owner_token
from source.Control.schemas import (
    AnswerRevisionRefDTO,
    CompetencyProfileEntryDTO,
    CompetencyProfileResponseDTO,
    CompetencyProgressionReportDTO,
    RecentCriterionScoreDTO,
    SkillProgressionSummaryDTO,
    SkillSessionObservationDTO,
)
from source.Model.repositories.interfaces import ContentRepository
from source.service.competency_profile_service import CompetencyProfileService


class CompetencyProfileController:
    def __init__(
        self,
        service: CompetencyProfileService,
        content_repo: ContentRepository | None = None,
    ) -> None:
        self._service = service
        self._content_repo = content_repo

    def skill_labels(self) -> dict[str, str]:
        if self._content_repo is None:
            return {}
        return {str(skill.id): skill.label for skill in self._content_repo.list_skills()}

    def read(self, owner_token: str | None) -> CompetencyProfileResponseDTO:
        if not owner_token:
            return CompetencyProfileResponseDTO(
                message="Chưa có phiên nào gắn với trình duyệt này."
            )
        owner_hash = hash_owner_token(owner_token)
        entries = self._service.refresh(owner_hash)
        prog = self._service.build_progression(owner_hash)
        progression_dto = CompetencyProgressionReportDTO(
            skills=tuple(
                SkillProgressionSummaryDTO(
                    skill_id=skill.skill_id,
                    skill_label=skill.skill_label,
                    state=skill.state,
                    insufficient_data=skill.insufficient_data,
                    gap_tier=skill.gap_tier,
                    needs_clarification_probe=skill.needs_clarification_probe,
                    session_history=tuple(
                        SkillSessionObservationDTO(
                            session_id=obs.session_id,
                            evaluated_at=obs.evaluated_at,
                            display_status=obs.display_status,
                            observed_count=obs.observed_count,
                            met_count=obs.met_count,
                            partial_count=obs.partial_count,
                            unmet_count=obs.unmet_count,
                            unresolved_count=obs.unresolved_count,
                        )
                        for obs in skill.session_history
                    ),
                    summary_label=skill.summary_label,
                    observed_session_count=skill.observed_session_count,
                    decidable_session_count=skill.decidable_session_count,
                    observed_criterion_count=skill.observed_criterion_count,
                    period_start=skill.period_start,
                    period_end=skill.period_end,
                )
                for skill in prog.skills
            ),
            insufficient_data=(
                prog.sample_session_count < 2
                or (bool(prog.skills) and all(skill.insufficient_data for skill in prog.skills))
            ),
            sample_session_count=prog.sample_session_count,
            period_start=prog.period_start,
            period_end=prog.period_end,
            scope_note=prog.scope_note,
        )
        return CompetencyProfileResponseDTO(
            entries=tuple(
                CompetencyProfileEntryDTO(
                    skill_id=item.skill_id,
                    criterion_type=item.criterion_type,
                    state=item.state,
                    trend=item.trend,
                    evidence_confidence=item.evidence_confidence,
                    observed_count=item.observed_count,
                    met_count=item.met_count,
                    unmet_count=item.unmet_count,
                    unresolved_count=item.unresolved_count,
                    selection_priority=item.selection_priority,
                    latest_status=item.latest_status,
                    latest_evaluated_at=item.latest_evaluated_at,
                    latest_session_id=item.latest_session_id,
                    latest_answer_ref=AnswerRevisionRefDTO(
                        id=item.latest_answer_ref.id,
                        revision=item.latest_answer_ref.revision,
                    ),
                    latest_evaluation_id=item.latest_evaluation_id,
                    latest_evaluation_version=item.latest_evaluation_version,
                    latest_criterion_id=item.latest_criterion_id,
                    recent_scored=tuple(
                        RecentCriterionScoreDTO(
                            score=score.score,
                            maximum_score=score.maximum_score,
                            status=score.status,
                        )
                        for score in item.recent_scored
                    ),
                )
                for item in entries
            ),
            progression=progression_dto,
            message=None if entries else "Chưa có kết quả chấm hoàn tất để tạo hồ sơ năng lực.",
        )


def build_competency_profile_router(controller: CompetencyProfileController) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["profile"])

    @router.get("/profile", response_model=CompetencyProfileResponseDTO)
    def read_profile(request: Request) -> CompetencyProfileResponseDTO:
        return controller.read(request.cookies.get(OWNER_COOKIE_NAME))

    return router


__all__ = ["CompetencyProfileController", "build_competency_profile_router"]
