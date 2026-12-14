"""One owner's submitted answers for the dashboard, learning path and badges."""

from dataclasses import dataclass
from datetime import UTC, date, datetime

from source.Model.ids import SessionId
from source.Model.interview import Answer, Session, SessionState
from source.Model.repositories.interfaces import SessionRepository
from source.service.practice_goal_service import VIETNAM_TZ


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


@dataclass(frozen=True)
class PracticeActivity:
    sessions: tuple[Session, ...]
    answers: dict[SessionId, tuple[Answer, ...]]
    resume: SessionId | None

    @classmethod
    def read(cls, repo: SessionRepository, owner: str | None) -> "PracticeActivity":
        sessions = tuple(sorted(
            repo.list_history_sessions_by_owner(owner) if owner else (),
            key=lambda s: (utc(s.created_at or datetime.min), str(s.id)),
            reverse=True,
        ))
        resume = next((s.id for s in sessions if s.state is SessionState.IN_PROGRESS), None)
        return cls(sessions, {s.id: tuple(repo.list_answers_for_session(s.id)) for s in sessions}, resume)

    @property
    def days(self) -> set[date]:
        """Count every submission date in Vietnam, including older revisions."""
        return {utc(a.submitted_at).astimezone(VIETNAM_TZ).date()
                for answers in self.answers.values() for a in answers}

    def matching_sessions(self, track: str, question_id: str, version: int, since: datetime) -> list[str]:
        # A session opened for an earlier assignment must not complete its replacement.
        return [
            str(s.id) for s in self.sessions
            if s.track == track and s.created_at and utc(s.created_at) >= utc(since)
            and any(str(a.question_ref.id) == question_id and a.question_ref.version == version
                    and utc(a.submitted_at) >= utc(since) for a in self.answers[s.id])
        ]
