"""One owner's submitted answers for the dashboard, learning path and badges."""

from dataclasses import dataclass
from datetime import UTC, date, datetime

from source.Model.ids import SessionId
from source.Model.interview import Answer, Session, SessionState, session_can_open_results
from source.Model.repositories.interfaces import SessionRepository
from source.service.practice_goal_service import VIETNAM_TZ


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def question_family_ids(question_ids: set[str]) -> set[str]:
    """Expand only reviewed VI/EN variants of submitted questions."""
    from source.service.content_localization_service import families

    expanded = set(question_ids)
    for family in families():
        variants = {ref["id"] for ref in family["variants"].values()}
        if variants & question_ids:
            expanded.update(variants)
    return expanded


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
    def practiced_question_ids(self) -> set[str]:
        return question_family_ids({str(a.question_ref.id) for answers in self.answers.values() for a in answers})

    def question_answers(self, question_id: str) -> tuple[tuple[Session, Answer], ...]:
        """Owner-scoped submissions, newest first; never includes drafts."""
        ids = question_family_ids({question_id})
        return tuple(sorted(
            ((session, answer) for session in self.sessions for answer in self.answers[session.id]
             if str(answer.question_ref.id) in ids),
            key=lambda pair: (utc(pair[1].submitted_at), str(pair[1].id), pair[1].revision), reverse=True,
        ))

    @property
    def days(self) -> set[date]:
        """Count every submission date in Vietnam, including older revisions."""
        return {utc(a.submitted_at).astimezone(VIETNAM_TZ).date()
                for answers in self.answers.values() for a in answers}

    def can_open_results(self, session: Session) -> bool:
        answered_count = len(
            {a.question_ref for a in self.answers[session.id]} & set(session.question_refs)
        )
        return session_can_open_results(session.state, answered_count, len(session.question_refs))

    def matching_sessions(self, track: str, question_id: str, version: int, since: datetime) -> list[str]:
        # A session opened for an earlier assignment must not complete its replacement.
        return [
            str(s.id) for s in self.sessions
            if s.track == track and s.created_at and utc(s.created_at) >= utc(since)
            and any(str(a.question_ref.id) == question_id and a.question_ref.version == version
                    and utc(a.submitted_at) >= utc(since) for a in self.answers[s.id])
        ]
