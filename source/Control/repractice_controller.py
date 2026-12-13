"""HTTP boundary for exact-version, owner-scoped practice."""
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from source.Control.interview_controller import ApiControllerError, OWNER_COOKIE_NAME, hash_owner_token
from source.Control.schemas import ApiErrorResponse, ErrorCode, VersionedRefDTO
from source.Model.evaluation import AnswerRevisionRef
from source.Model.ids import VersionedRef
from source.Model.practice_attempt import Attempt, AttemptSource
from source.Model.repositories.interfaces import AttemptConflict
from source.service.repractice_service import AttemptError


class RetryRef(VersionedRefDTO):
    id: str = Field(min_length=1, pattern=r"\S")
    version: int = Field(ge=1, strict=True)


class RetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(min_length=1, max_length=128, pattern=r"\S")
    criterion_id: str = Field(min_length=1)
    source_evaluation_ref: RetryRef
    exercise_ref: RetryRef | None = None
    expected_question_ref: RetryRef
    expected_rubric_ref: RetryRef
    mode: Literal["same_version", "updated_independent"]


def owner_hash(token):
    return hash_owner_token(token) if token else ""


def handle(action, *args):
    try:
        return action(*args)
    except (AttemptError, AttemptConflict) as exc:
        status = 409 if isinstance(exc, AttemptConflict) else exc.status
        code = ErrorCode.SUBMISSION_CONFLICT if isinstance(exc, AttemptConflict) else {
            403: ErrorCode.SESSION_FORBIDDEN, 404: ErrorCode.SESSION_NOT_FOUND,
            409: ErrorCode.INVALID_STATE_TRANSITION, 410: ErrorCode.SESSION_EXPIRED,
            422: ErrorCode.INVALID_INPUT,
        }[status]
        raise ApiControllerError(status, ApiErrorResponse(
            error_code=code, message="Không thể mở lượt luyện với lựa chọn này.",
            recovery_action="Tải lại lựa chọn hoặc quay về lịch sử.",
        )) from exc


class RepracticeController:
    def __init__(self, service):
        self.service = service

    def context(self, sid, token):
        return self.service.context(sid, owner_hash(token))


def build_repractice_router(controller):
    router = APIRouter(prefix="/api/sessions/{sid}/answers/{aid}/revisions/{revision}")
    service = controller.service

    @router.get("/repractice-options")
    def options(sid: str, aid: str, revision: int, request: Request, criterion_id: str,
                evaluation_id: str, exercise_id: str | None = None, exercise_version: int | None = None):
        if revision < 1 or (exercise_id is None) != (exercise_version is None) or (
                exercise_id is not None and (not exercise_id.strip() or exercise_version < 1)):
            raise ApiControllerError(422, ApiErrorResponse(error_code=ErrorCode.INVALID_INPUT, message="Ref không hợp lệ."))
        return handle(service.options, owner_hash(request.cookies.get(OWNER_COOKIE_NAME)), sid,
                      AnswerRevisionRef(aid, revision), criterion_id, evaluation_id,
                      VersionedRef(exercise_id, exercise_version) if exercise_id else None)

    @router.post("/repractice")
    def start(sid: str, aid: str, revision: int, request: Request, body: RetryRequest, response: Response):
        if revision < 1:
            raise ApiControllerError(422, ApiErrorResponse(error_code=ErrorCode.INVALID_INPUT, message="Revision không hợp lệ."))
        def ref(item):
            return VersionedRef(item.id, item.version)
        src = AttemptSource(sid, AnswerRevisionRef(aid, revision), ref(body.source_evaluation_ref),
                            body.criterion_id, ref(body.exercise_ref) if body.exercise_ref else None)
        attempt = Attempt(src, ref(body.expected_question_ref), ref(body.expected_rubric_ref), body.mode)
        session, created = handle(service.start, owner_hash(request.cookies.get(OWNER_COOKIE_NAME)), attempt, body.request_id)
        response.status_code = 201 if created else 200
        return dict(session_id=session.id, redirect_url=f"/sessions/{session.id}", mode=attempt.mode,
                    source_answer_ref=src.answer, criterion_id=src.criterion_id,
                    comparison_eligible=attempt.mode == "same_version")
    return router
