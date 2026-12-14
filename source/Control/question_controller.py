"""Question Bank and AI Hint Generator Controller.

Curated by Khoa + Phuc for the Computational Thinking technical interview platform.
"""
from __future__ import annotations

from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field

from source.Control.interview_controller import (
    OWNER_COOKIE_NAME,
    apply_owner_cookie,
    ensure_owner_cookie_token,
    hash_owner_token,
)
from source.Control.schemas import RepracticeSourceDTO
from source.Model.ids import QuestionId, SourceId, VersionedRef
from source.Model.interview import EvaluationTiming, RepracticeSource, Session
from source.Model.repositories.interfaces import ContentRepository, SessionRepository
from source.service.hint_service import HintService
from source.service.interview_service import (
    InterviewService, InvalidSessionStateError, QuestionNotFoundError,
    SessionForbiddenError, SessionNotFoundError,
)
from source.service.java_track_adapter import (
    adapt_hint_item_for_track,
    adapt_question_for_track,
    adapt_rubric_for_track,
)
from source.service.question_metadata_service import get_card_copy
from source.service.practice_activity import PracticeActivity


class QuestionFilterDTO(BaseModel):
    category: str | None = None
    skill_id: str | None = None
    difficulty: str | None = None
    search: str | None = None


class HintRequestDTO(BaseModel):
    level: int = Field(default=1, ge=1, le=3)
    current_answer: str | None = Field(default=None, max_length=20000)
    track: str | None = Field(default=None, max_length=64)
    question_version: int | None = Field(default=None, ge=1)


class QuestionController:
    """Controller orchestrating Question Bank queries, AI hints and practice launch."""

    def __init__(
        self,
        content_repo: ContentRepository,
        session_repo: SessionRepository | None = None,
        hint_service: HintService | None = None,
        *,
        interview_service: InterviewService | None = None,
    ) -> None:
        self._content_repo = content_repo
        self._session_repo = session_repo
        self._hint_service = hint_service or HintService()
        self._interview_service = interview_service or (
            InterviewService(content_repo=content_repo, session_repo=session_repo)
            if session_repo is not None
            else None
        )

    def question_attempts(self, question_id: str, *, owner_token: str | None, offset: int = 0, limit: int = 20) -> dict[str, Any]:
        if not owner_token:
            raise HTTPException(status_code=401, detail="Sign in to view your answers.")
        if self._session_repo is None:
            raise HTTPException(status_code=503, detail="Answer history is not available.")
        activity = PracticeActivity.read(self._session_repo, hash_owner_token(owner_token))
        rows = activity.question_answers(question_id)
        return {"total": len(rows), "offset": offset, "attempts": [
            {"session_id": str(session.id), "session_title": session.custom_title,
             "answer_id": str(answer.id), "answer_revision": answer.revision,
             "question_id": str(answer.question_ref.id), "text": answer.text,
             "submitted_at": answer.submitted_at.isoformat(),
             "session_state": session.state.value,
             "can_open_results": activity.can_open_results(session)}
            for session, answer in rows[offset:offset + limit]
        ]}

    def _source_metadata(self, source_id: SourceId) -> dict[str, Any] | None:
        source = self._content_repo.get_source(source_id)
        if source is None:
            return None

        def web_url(value: str | None) -> str | None:
            try:
                parts = urlsplit(value or "")
                return value if parts.scheme in {"https", "http"} and parts.netloc else None
            except ValueError:
                return None

        return {
            "id": str(source.id),
            "url": web_url(source.url),
            "author": source.author,
            "revision": source.revision,
            "license_identifier": source.license_identifier,
            "license_url": web_url(source.license_url),
            "required_notice": source.required_notice,
        }

    def _load_questions_for_languages(
        self,
        *,
        role: str,
        level: str,
        language: str | None,
    ) -> tuple[Any, ...]:
        langs = ("vi", "en") if language in (None, "", "all") else (language,)
        items: list[Any] = []
        for lang in langs:
            items.extend(
                self._content_repo.list_approved_questions(
                    role=role, level=level, language=lang
                )
            )
        return tuple(items)

    @staticmethod
    def _extract_company(adaptation_note: str | None) -> str | None:
        if not adaptation_note:
            return None
        import re

        match = re.search(r"\[Company:\s*([^\]]+)\]", adaptation_note)
        return match.group(1).strip() if match else None

    def list_questions(
        self,
        *,
        owner_token: str | None = None,
        role: str = "backend_developer",
        level: str = "intern_fresher",
        language: str = "all",
        category: str | None = None,
        skill_id: str | None = None,
        difficulty: str | None = None,
        search: str | None = None,
    ) -> dict[str, Any]:
        all_questions = self._load_questions_for_languages(
            role=role, level=level, language=language
        )
        skills_map = {s.id: s.label for s in self._content_repo.list_skills()}
        activity = (
            PracticeActivity.read(self._session_repo, hash_owner_token(owner_token))
            if self._session_repo is not None and owner_token else None
        )
        practiced = activity.practiced_question_ids if activity else set()
        source_cache: dict[SourceId, dict[str, Any] | None] = {}

        filtered = []
        for q in all_questions:
            if category and q.category != category:
                continue
            if difficulty and q.difficulty != difficulty:
                continue
            if skill_id and skill_id not in q.skill_ids:
                continue
            if search:
                term = search.lower().strip()
                if (
                    term not in q.prompt.lower()
                    and term not in q.id.lower()
                    and term not in (q.adaptation_note or "").lower()
                ):
                    continue

            rubric = self._content_repo.get_rubric(q.rubric_ref)
            max_score = rubric.maximum_score if rubric else 0
            criteria_count = len(rubric.criteria) if rubric else 0

            hints = self._hint_service.get_hints_for_question(
                str(q.id), question_version=q.version
            )

            if q.source_id not in source_cache:
                source_cache[q.source_id] = self._source_metadata(q.source_id)

            dynamic_card = get_card_copy(str(q.id), q.language)
            filtered.append(
                {
                    "id": str(q.id),
                    "practiced": str(q.id) in practiced,
                    "version": q.version,
                    "category": q.category,
                    "role": q.role,
                    "level": q.level,
                    "difficulty": q.difficulty,
                    "language": q.language,
                    "company": self._extract_company(q.adaptation_note),
                    "card_title": dynamic_card[0] if dynamic_card else None,
                    "card_summary": dynamic_card[1] if dynamic_card else None,
                    "prompt": q.prompt,
                    "has_code": bool(q.code),
                    "code_language": q.code_language,
                    "constraints": list(q.constraints),
                    "skill_ids": [str(s) for s in q.skill_ids],
                    "skill_labels": [skills_map.get(s, str(s)) for s in q.skill_ids],
                    "rubric_ref": {
                        "id": str(q.rubric_ref.id),
                        "version": q.rubric_ref.version,
                    },
                    "criteria_count": criteria_count,
                    "max_score": max_score,
                    "hints_count": len(hints),
                    "source": source_cache[q.source_id],
                }
            )

        return {
            "total": len(filtered),
            "questions": filtered,
            "categories": [
                {"id": "programming_knowledge", "label": "Kiến thức lập trình"},
                {"id": "technical_case", "label": "Tình huống kỹ thuật"},
                {"id": "algorithm_explanation", "label": "Giải thích thuật toán"},
                {"id": "ai_code_review", "label": "Đánh giá mã AI"},
            ],
        }

    def get_question_detail(
        self,
        question_id: str,
        *,
        role: str = "backend_developer",
        level: str = "intern_fresher",
        language: str = "all",
    ) -> dict[str, Any]:
        all_questions = self._load_questions_for_languages(
            role=role, level=level, language=language
        )
        target = next((q for q in all_questions if str(q.id) == question_id), None)
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Question '{question_id}' not found.",
            )

        rubric = self._content_repo.get_rubric(target.rubric_ref)
        skills_map = {s.id: s.label for s in self._content_repo.list_skills()}
        hints = [
            h.to_dict()
            for h in self._hint_service.get_hints_for_question(
                question_id, question_version=target.version
            )
        ]

        criteria_list = []
        if rubric:
            for c in rubric.criteria:
                criteria_list.append(
                    {
                        "id": str(c.id),
                        "label": c.label,
                        "criterion_type": c.criterion_type,
                        "expected_evidence": list(c.expected_evidence),
                        "levels": [
                            {"score": lvl.score, "description": lvl.description}
                            for lvl in c.levels
                        ],
                        "equivalent_answers": c.equivalent_answers_note,
                    }
                )

        return {
            "id": str(target.id),
            "version": target.version,
            "category": target.category,
            "role": target.role,
            "level": target.level,
            "difficulty": target.difficulty,
            "language": target.language,
            "company": self._extract_company(target.adaptation_note),
            "prompt": target.prompt,
            "code": target.code,
            "code_language": target.code_language,
            "constraints": list(target.constraints),
            "skill_ids": [str(s) for s in target.skill_ids],
            "skill_labels": [skills_map.get(s, str(s)) for s in target.skill_ids],
            "source": self._source_metadata(target.source_id),
            "rubric": {
                "id": str(rubric.id) if rubric else "",
                "version": rubric.version if rubric else 1,
                "maximum_score": rubric.maximum_score if rubric else 0,
                "criteria": criteria_list,
            },
            "hints": hints,
        }

    def get_question_preview(self, question_id: str) -> dict[str, Any]:
        """Return public question content without rubric criteria or hints."""
        detail = self.get_question_detail(question_id)
        public_fields = (
            "id",
            "version",
            "category",
            "role",
            "level",
            "difficulty",
            "language",
            "company",
            "prompt",
            "code",
            "code_language",
            "constraints",
            "skill_ids",
            "skill_labels",
            "source",
        )
        return {field: detail[field] for field in public_fields}

    def get_hints(
        self,
        question_id: str,
        level: int | None = None,
        *,
        track: str | None = None,
        question_version: int | None = None,
    ) -> list[dict[str, Any]]:
        hints = self._hint_service.get_hints_for_question(
            question_id, level=level, question_version=question_version
        )
        return [
            adapt_hint_item_for_track(h.to_dict(), track, question_id=question_id)
            for h in hints
        ]

    def generate_hint(
        self,
        question_id: str,
        payload: HintRequestDTO,
    ) -> dict[str, Any]:
        if payload.question_version is not None:
            target = self._content_repo.get_question(
                VersionedRef(QuestionId(question_id), payload.question_version)
            )
        else:
            all_questions = self._load_questions_for_languages(
                role="backend_developer", level="intern_fresher", language="all"
            )
            target = next((q for q in all_questions if str(q.id) == question_id), None)
        rubric = self._content_repo.get_rubric(target.rubric_ref) if target is not None else None
        if target is not None and payload.track == "java_backend":
            target = adapt_question_for_track(target, payload.track)
            if rubric is not None:
                rubric = adapt_rubric_for_track(rubric, payload.track, language=target.language)
        hint = self._hint_service.generate_ai_hint(
            question_id,
            level=payload.level,
            question=target,
            rubric=rubric,
            current_answer=payload.current_answer,
            question_version=payload.question_version,
        )
        return adapt_hint_item_for_track(
            hint.to_dict(),
            payload.track,
            question_id=question_id,
            language=target.language if target is not None else None,
        )

    def repractice(
        self, question_id: str, source: RepracticeSourceDTO, *, owner_token: str | None,
    ) -> Session:
        if not owner_token:
            raise HTTPException(403, "Missing session owner.")
        if self._interview_service is None:
            raise HTTPException(503, "Practice session service is not configured.")
        try:
            return self._interview_service.open_repractice(
                question_id=question_id, owner_token_hash=hash_owner_token(owner_token),
                source=RepracticeSource(**source.model_dump()),
            )
        except SessionForbiddenError as error:
            raise HTTPException(403, "Cannot access this session.") from error
        except (SessionNotFoundError, QuestionNotFoundError) as error:
            raise HTTPException(404, "Practice question unavailable.") from error
        except InvalidSessionStateError as error:
            raise HTTPException(409, str(error)) from error

    def create_practice_session(
        self,
        question_id: str,
        *,
        owner_token: str,
        track: str = "python_backend",
        level: str = "intern_fresher",
        evaluation_timing: EvaluationTiming = EvaluationTiming.AFTER_SESSION,
    ) -> Session:
        if self._interview_service is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Practice session service is not configured.",
            )
        try:
            return self._interview_service.open_practice_session(
                question_id=question_id,
                owner_token_hash=hash_owner_token(owner_token),
                track=track,
                level=level,
                evaluation_timing=evaluation_timing,
            )
        except QuestionNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(error),
            ) from error


def build_question_router(controller: QuestionController) -> APIRouter:
    router = APIRouter(prefix="/api/questions", tags=["questions"])

    @router.get("")
    def list_questions(
        request: Request,
        category: str | None = Query(None),
        skill_id: str | None = Query(None),
        difficulty: str | None = Query(None),
        language: Literal["all", "vi", "en"] = Query("all"),
        search: str | None = Query(None),
    ) -> dict[str, Any]:
        return controller.list_questions(
            owner_token=request.cookies.get(OWNER_COOKIE_NAME) if getattr(request.state, "account_id", None) else None,
            category=category,
            skill_id=skill_id,
            difficulty=difficulty,
            language=language,
            search=search,
        )

    @router.get("/{question_id}/attempts")
    def question_attempts(
        question_id: str, request: Request, offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
    ) -> dict[str, Any]:
        return controller.question_attempts(question_id, owner_token=request.cookies.get(OWNER_COOKIE_NAME), offset=offset, limit=limit)

    @router.get("/{question_id}")
    def get_question(question_id: str) -> dict[str, Any]:
        return controller.get_question_detail(question_id)

    @router.get("/{question_id}/preview")
    def get_question_preview(question_id: str) -> dict[str, Any]:
        return controller.get_question_preview(question_id)

    @router.get("/{question_id}/hints")
    def get_hints(
        question_id: str,
        level: int | None = Query(None, ge=1, le=3),
        track: str | None = Query(None),
        question_version: int | None = Query(None, ge=1),
    ) -> list[dict[str, Any]]:
        return controller.get_hints(
            question_id, level=level, track=track, question_version=question_version
        )

    @router.post("/{question_id}/hints")
    def generate_hint(
        question_id: str,
        payload: HintRequestDTO,
    ) -> dict[str, Any]:
        return controller.generate_hint(question_id, payload)

    @router.post("/{question_id}/repractice")
    def repractice(
        question_id: str, payload: RepracticeSourceDTO, request: Request,
    ) -> dict[str, str]:
        session = controller.repractice(
            question_id, payload, owner_token=request.cookies.get(OWNER_COOKIE_NAME),
        )
        return {"session_id": str(session.id), "redirect_url": f"/sessions/{session.id}"}

    @router.post("/{question_id}/practice")
    def start_practice(
        question_id: str,
        request: Request,
        response: Response,
    ) -> dict[str, str]:
        raw_cookie = request.cookies.get(OWNER_COOKIE_NAME)
        owner_token, is_new = ensure_owner_cookie_token(raw_cookie)
        if is_new:
            apply_owner_cookie(response, owner_token)
        session = controller.create_practice_session(question_id, owner_token=owner_token)
        return {"session_id": str(session.id), "redirect_url": f"/sessions/{session.id}"}

    return router
