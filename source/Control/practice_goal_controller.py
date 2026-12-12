"""Validate the goal form before passing account-scoped actions to the service."""

from source.Model.candidate_profile import CandidateProfile
from source.Model.practice_goal import PracticeGoal
from source.Model.repositories.interfaces import RepositoryError
from source.service.practice_goal_service import (
    InvalidPracticeGoal,
    PracticeGoalService,
    PracticeSuggestion,
)


class GoalSaveError(RuntimeError):
    """The submitted choices are valid, but the goal could not be stored."""


class PracticeGoalController:
    def __init__(self, service: PracticeGoalService) -> None:
        self._service = service

    def read(self, account_id: str) -> PracticeGoal | None:
        return self._service.read(account_id)

    def initial_selection(self, account_id: str) -> PracticeGoal:
        return self._service.initial_selection(account_id)

    @staticmethod
    def profile_defaults(profile: CandidateProfile | None) -> PracticeGoal:
        return PracticeGoalService.profile_defaults(profile)

    def selection(self, track: str, level: str, days: str) -> PracticeGoal:
        if days not in ("1", "2", "3", "4", "5", "6", "7"):
            raise InvalidPracticeGoal("Invalid weekly frequency")
        return self._service.validate(track, level, int(days))

    def preview(self, selection: PracticeGoal, language: str) -> PracticeSuggestion | None:
        return self._service.suggest(selection, language)

    def save(self, account_id: str, selection: PracticeGoal) -> PracticeGoal:
        try:
            return self._service.save(
                account_id, selection.track, selection.level, selection.weekly_days
            )
        except RepositoryError as error:
            raise GoalSaveError("The practice goal was not saved.") from error


__all__ = ["GoalSaveError", "InvalidPracticeGoal", "PracticeGoalController"]
