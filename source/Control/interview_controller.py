"""Controller and FastAPI router for opening and reading interview sessions (I02)."""

from __future__ import annotations

import logging
import secrets
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fastapi import APIRouter, FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from source.Control.schemas import (
    AnswerRevisionRefDTO,
    ApiErrorResponse,
    CodingConfigDTO,
    CreateSessionRequest,
    ErrorCode,
    NextQuestionRequest,
    QuestionPromptDTO,
    RecordSessionElapsedRequest,
    RecordSessionElapsedResponse,
    RenameSessionRequest,
    RenameSessionResponse,
    SavedAnswerDTO,
    SaveDraftRequest,
    DiscardDraftRequest,
    SaveDraftResponse,
    SessionProgressDTO,
    SessionState as SchemaSessionState,
    SessionViewDTO,
    SourceAttributionDTO,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
    VersionedRefDTO,
)
from source.Model.identity import hash_owner_token
from source.Model.ids import QuestionId, SessionId, VersionedRef
from source.Model.interview import Answer, EvaluationTiming
from source.Model.question import Question, SourceMetadata
from source.Model.repositories.interfaces import DuplicateSubmissionConflictError
from source.service.interview_service import (
    InsufficientQuestionBankError,
    InterviewService,
    InvalidSessionStateError,
    SessionExpiredError,
    SessionForbiddenError,
    SessionNotFoundError,
    SessionSnapshot,
    SessionTiming,
    UnsupportedBlueprintError,
)

if TYPE_CHECKING:
    from source.service.evaluation_queue import EvaluationQueue

OWNER_COOKIE_NAME = "interview_owner_id"
OWNER_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
logger = logging.getLogger(__name__)


def port_owner_cookie_name(request: Request) -> str | None:
    """Return a port-scoped owner cookie name for non-standard HTTP(S) ports, or None."""
    try:
        port = request.url.port
    except ValueError:
        port = None
    if port is None:
        host_header = (
            request.headers.get("x-forwarded-host")
            or request.headers.get("host")
            or ""
        ).split(",", 1)[0].strip()
        if host_header:
            try:
                port = urlsplit(f"//{host_header}").port
            except ValueError:
                port = None
    if port is not None and port not in (80, 443):
        return f"{OWNER_COOKIE_NAME}_{port}"
    return None


class ApiControllerError(Exception):
    """Domain-mapped controller exception carrying HTTP status and P04 ApiErrorResponse."""

    def __init__(self, status_code: int, payload: ApiErrorResponse) -> None:
        super().__init__(payload.message)
        self.status_code = status_code
        self.payload = payload


def ensure_owner_cookie_token(existing_cookie: str | None) -> tuple[str, bool]:
    """Return the authenticated owner token, creating a binding only when absent."""
    if existing_cookie and existing_cookie.strip():
        return existing_cookie.strip(), False
    return secrets.token_urlsafe(32), True


def apply_owner_cookie(response: Response, token: str) -> None:
    """Attach the HttpOnly owner binding cookie to an HTTP response."""
    max_age = OWNER_COOKIE_MAX_AGE if token.startswith("account_") else None
    response.set_cookie(
        key=OWNER_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        path="/",
    )


def _to_source_dto(source_id: str, source: SourceMetadata | None) -> SourceAttributionDTO:
    if source is None:
        return SourceAttributionDTO(source_id=source_id)
    return SourceAttributionDTO(
        source_id=source.id,
        title=source.author,
        url=source.url,
        license_spdx=source.license_identifier,
        required_notice=source.required_notice,
    )


def _to_question_prompt_dto(
    question: Question,
    source: SourceMetadata | None,
) -> QuestionPromptDTO:
    return QuestionPromptDTO(
        id=question.id,
        version=question.version,
        category=question.category,
        language=question.language,
        prompt=question.prompt,
        code=question.code,
        code_language=question.code_language,
        constraints=question.constraints,
        coding_config=(
            CodingConfigDTO(
                mode=question.coding_config.mode,
                language=question.coding_config.language,
                starter_code=question.coding_config.starter_code,
                placeholder=question.coding_config.placeholder,
            )
            if question.coding_config is not None
            else None
        ),
        skill_ids=question.skill_ids,
        rubric_ref=VersionedRefDTO(
            id=question.rubric_ref.id,
            version=question.rubric_ref.version,
        ),
        source=_to_source_dto(question.source_id, source),
    )


def _to_saved_answer_dto(answer: Answer) -> SavedAnswerDTO:
    return SavedAnswerDTO(
        answer_id=answer.id,
        revision=answer.revision,
        session_id=answer.session_id,
        question_ref=VersionedRefDTO(
            id=answer.question_ref.id,
            version=answer.question_ref.version,
        ),
        client_submission_id=answer.client_submission_id or f"server-{answer.id}-r{answer.revision}",
        text=answer.text,
        submitted_at=answer.submitted_at,
    )


class InterviewController:
    """Coordinates session actions between View/HTTP routes and InterviewService."""

    def __init__(
        self,
        *,
        interview_service: InterviewService,
        demo_mode_label: str | None = None,
        evaluation_queue: EvaluationQueue | None = None,
    ) -> None:
        self._service = interview_service
        self._demo_mode_label = demo_mode_label
        self._evaluation_queue = evaluation_queue

    @property
    def demo_mode_label(self) -> str | None:
        return self._demo_mode_label

    def create_session(
        self,
        request_dto: CreateSessionRequest,
        *,
        owner_token: str,
    ) -> SessionViewDTO:
        owner_hash = hash_owner_token(owner_token)
        try:
            snapshot = self._service.open_session(
                owner_token_hash=owner_hash,
                role=request_dto.role,
                level=request_dto.level,
                language=request_dto.language,
                track=request_dto.track,
                session_kind=request_dto.session_kind,
                target_question_count=request_dto.target_question_count,
                jd_analysis_id=request_dto.jd_analysis_id,
                excluded_jd_topic_ids=request_dto.excluded_jd_topic_ids,
                blueprint_id=request_dto.blueprint_id,
                evaluation_timing=request_dto.evaluation_timing,
            )
        except UnsupportedBlueprintError as error:
            raise ApiControllerError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message="Cấu hình vai trò hoặc cấp độ chưa được hỗ trợ trong bản MVP.",
                    retryable=False,
                    field_errors={"role": str(error)},
                    recovery_action="Chọn vai trò Backend Developer (Intern / Fresher, tiếng Việt hoặc tiếng Anh) rồi thử lại.",
                ),
            ) from error
        except InsufficientQuestionBankError as error:
            missing_desc = ", ".join(
                f"{cat} ({skill})" for cat, skill in error.missing_by_category.items()
            )
            raise ApiControllerError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                ApiErrorResponse(
                    error_code=ErrorCode.INSUFFICIENT_QUESTION_BANK,
                    message=f"Ngân hàng câu hỏi đã duyệt chưa đủ độ phủ cho các nhóm: {missing_desc}.",
                    retryable=False,
                    recovery_action="Kiểm tra lại dữ liệu seed câu hỏi đã duyệt trước khi mở phiên.",
                ),
            ) from error
        return self._snapshot_to_dto(snapshot)

    def create_session_from_form(
        self,
        *,
        role: str,
        level: str,
        language: str,
        owner_token: str,
        evaluation_timing: str = EvaluationTiming.AFTER_SESSION.value,
        track: str | None = None,
        session_kind: str | None = None,
        target_question_count: int | None = None,
        jd_analysis_id: str | None = None,
        excluded_jd_topic_ids: tuple[str, ...] | list[str] = (),
    ) -> SessionViewDTO:
        """Validate setup form values, then coordinate session creation."""
        try:
            request_dto = CreateSessionRequest(
                role=role,
                level=level,
                language=language,
                track=track if track and track.strip() else None,
                evaluation_timing=evaluation_timing,
                session_kind=session_kind if session_kind and session_kind.strip() else None,
                target_question_count=target_question_count,
                jd_analysis_id=jd_analysis_id if jd_analysis_id and jd_analysis_id.strip() else None,
                excluded_jd_topic_ids=tuple(excluded_jd_topic_ids),
            )
        except ValidationError as error:
            field_errors = {
                str(err["loc"][0]): err["msg"]
                for err in error.errors()
                if err.get("loc")
            }
            raise ApiControllerError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message="Thông tin thiết lập phiên chưa hợp lệ.",
                    retryable=False,
                    field_errors=field_errors,
                    recovery_action=(
                        "Vui lòng chọn vai trò và cấp độ hợp lệ rồi bấm Xác nhận bắt đầu."
                    ),
                ),
            ) from error
        return self.create_session(request_dto, owner_token=owner_token)

    def get_session(
        self,
        session_id: SessionId,
        *,
        owner_token: str | None,
    ) -> SessionViewDTO:
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            snapshot = self._service.get_owned_session(
                session_id=session_id,
                owner_token_hash=owner_hash,
            )
        except SessionNotFoundError as error:
            raise ApiControllerError(
                status.HTTP_404_NOT_FOUND,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_NOT_FOUND,
                    message="Không tìm thấy phiên luyện tập yêu cầu.",
                    retryable=False,
                    session_id=session_id,
                    recovery_action="Quay về màn hình bắt đầu để mở phiên mới.",
                ),
            ) from error
        except SessionForbiddenError as error:
            raise ApiControllerError(
                status.HTTP_403_FORBIDDEN,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_FORBIDDEN,
                    message="Phiên luyện tập này không thuộc trình duyệt hiện tại.",
                    retryable=False,
                    session_id=session_id,
                    recovery_action="Sao chép bản nháp nếu có và bắt đầu phiên mới trên trình duyệt này.",
                ),
            ) from error
        except SessionExpiredError as error:
            raise ApiControllerError(
                status.HTTP_410_GONE,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_EXPIRED,
                    message="Phiên luyện tập đã hết hạn khả dụng.",
                    retryable=False,
                    session_id=session_id,
                    recovery_action="Bắt đầu phiên luyện tập mới.",
                ),
            ) from error
        except InvalidSessionStateError as error:
            raise ApiControllerError(
                status.HTTP_409_CONFLICT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_STATE_TRANSITION,
                    message=str(error),
                    retryable=False,
                    session_id=session_id,
                ),
            ) from error
        if self._evaluation_queue is not None:
            try:
                self._evaluation_queue.resume_session(session_id)
            except Exception:
                logger.exception("Could not resume evaluation jobs; saved answers remain intact.")
        return self._snapshot_to_dto(snapshot)

    def require_complete(self, session_id: SessionId, *, owner_token: str | None) -> SessionViewDTO:
        """Authorize access to summary/review only after session is finished (COMPLETED or ENDED_EARLY)."""
        session = self.get_session(session_id, owner_token=owner_token)
        is_finished = session.state in {
            SchemaSessionState.COMPLETED,
            SchemaSessionState.ENDED_EARLY,
        } or (
            session.state is SchemaSessionState.EXPIRED
            and session.progress.answered_count >= session.progress.total_questions
        )
        if not is_finished:
            raise ApiControllerError(
                status.HTTP_409_CONFLICT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_STATE_TRANSITION,
                    message="Hãy hoàn tất hoặc kết thúc sớm phiên trước khi xem kết quả.",
                    retryable=False,
                    session_id=session_id,
                    recovery_action="Tiếp tục trả lời câu hỏi hiện tại hoặc kết thúc sớm phiên.",
                ),
            )
        return session

    require_finished = require_complete

    def save_draft(
        self, session_id: SessionId, payload: SaveDraftRequest, *, owner_token: str | None
    ) -> SaveDraftResponse:
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            self._service.save_draft(
                session_id=session_id,
                owner_token_hash=owner_hash,
                question_ref=VersionedRef(
                    QuestionId(payload.question_id), payload.question_version
                ),
                text=payload.text,
                keep_in_history=payload.keep_in_history,
                elapsed_seconds=payload.elapsed_seconds,
            )
        except (
            SessionNotFoundError,
            SessionForbiddenError,
            SessionExpiredError,
            InvalidSessionStateError,
        ) as error:
            raise self._session_action_error(error, session_id) from error
        return SaveDraftResponse(text=payload.text)

    def discard_draft(
        self, session_id: SessionId, payload: DiscardDraftRequest, *, owner_token: str | None
    ) -> None:
        try:
            self._service.discard_draft(
                session_id=session_id,
                owner_token_hash=hash_owner_token(owner_token) if owner_token else "",
                question_ref=VersionedRef(QuestionId(payload.question_id), payload.question_version),
            )
        except (SessionNotFoundError, SessionForbiddenError, SessionExpiredError, InvalidSessionStateError) as error:
            raise self._session_action_error(error, session_id) from error

    def discard_session(
        self, session_id: SessionId, payload: DiscardDraftRequest, *, owner_token: str | None,
    ) -> None:
        try:
            stored = self._service.discard_session(
                session_id=session_id, owner_token_hash=hash_owner_token(owner_token) if owner_token else "",
                question_ref=VersionedRef(QuestionId(payload.question_id), payload.question_version),
            )
        except (SessionNotFoundError, SessionForbiddenError, SessionExpiredError, InvalidSessionStateError) as error:
            raise self._session_action_error(error, session_id) from error
        if stored is not None and self._evaluation_queue is not None:
            try:
                self._evaluation_queue.resume_session(session_id)
            except Exception:
                logger.exception("Could not resume evaluation of previously submitted answers.")

    def record_elapsed(
        self,
        session_id: SessionId,
        payload: RecordSessionElapsedRequest,
        *,
        owner_token: str | None,
    ) -> RecordSessionElapsedResponse:
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            updated = self._service.record_elapsed_seconds(
                session_id=session_id,
                owner_token_hash=owner_hash,
                elapsed_seconds=payload.elapsed_seconds,
            )
        except (
            SessionNotFoundError,
            SessionForbiddenError,
            SessionExpiredError,
            InvalidSessionStateError,
        ) as error:
            raise self._session_action_error(error, session_id) from error
        return RecordSessionElapsedResponse(
            session_id=updated.id,
            elapsed_seconds=updated.elapsed_seconds,
        )

    def rename_session(
        self,
        session_id: SessionId,
        payload: RenameSessionRequest,
        *,
        owner_token: str | None,
    ) -> RenameSessionResponse:
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            updated = self._service.rename_session(
                session_id=session_id,
                owner_token_hash=owner_hash,
                title=payload.title,
            )
        except (
            SessionNotFoundError,
            SessionForbiddenError,
            SessionExpiredError,
            InvalidSessionStateError,
        ) as error:
            raise self._session_action_error(error, session_id) from error
        except ValueError as error:
            raise ApiControllerError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message=str(error),
                    recovery_action="Nhập tên ngắn gọn tối đa 120 ký tự rồi thử lại.",
                ),
            ) from error
        return RenameSessionResponse(
            session_id=updated.id,
            custom_title=updated.custom_title,
        )

    def list_sessions_for_owner(
        self,
        *,
        owner_token: str | None,
    ) -> tuple[SessionViewDTO, ...]:
        if not owner_token or not owner_token.strip():
            return ()
        owner_hash = hash_owner_token(owner_token.strip())
        sessions = self._service.list_owner_sessions(owner_token_hash=owner_hash)
        views: list[SessionViewDTO] = []
        for sess in sessions:
            snap = self._service.get_owned_session(
                session_id=sess.id,
                owner_token_hash=owner_hash,
            )
            views.append(self._snapshot_to_dto(snap))
        return tuple(views)

    def list_session_timing_for_owner(
        self,
        *,
        owner_token: str | None,
    ) -> dict[SessionId, SessionTiming]:
        """Return timing for sessions in the current learner's history."""
        if not owner_token or not owner_token.strip():
            return {}
        owner_hash = hash_owner_token(owner_token.strip())
        sessions = self._service.list_owner_sessions(owner_token_hash=owner_hash)
        return {sess.id: SessionTiming.from_session(sess) for sess in sessions}

    def get_session_timing(
        self,
        session_id: SessionId,
        *,
        owner_token: str | None,
    ) -> SessionTiming | None:
        """Return timing for a single owned session."""
        if not owner_token or not owner_token.strip():
            return None
        owner_hash = hash_owner_token(owner_token.strip())
        try:
            snapshot = self._service.get_owned_session(
                session_id=session_id,
                owner_token_hash=owner_hash,
            )
        except (SessionNotFoundError, SessionForbiddenError, SessionExpiredError):
            return None
        return SessionTiming.from_session(snapshot.session)

    def next_question(
        self,
        session_id: SessionId,
        request_dto: NextQuestionRequest,
        *,
        owner_token: str | None,
    ) -> SessionViewDTO:
        """Advance once the current answer has been saved."""
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            snapshot = self._service.advance_question(
                session_id=session_id,
                owner_token_hash=owner_hash,
                from_question_index=request_dto.from_question_index,
                elapsed_seconds=request_dto.elapsed_seconds,
            )
        except (
            SessionNotFoundError,
            SessionForbiddenError,
            SessionExpiredError,
            InvalidSessionStateError,
        ) as error:
            raise self._session_action_error(error, session_id) from error
        return self._snapshot_to_dto(snapshot)

    def end_session(
        self,
        session_id: SessionId,
        *,
        owner_token: str | None,
        reason: str,
        elapsed_seconds: int | None = None,
    ) -> None:
        """End an owned session early while preserving all saved answers."""
        if reason != "student_requested":
            raise ApiControllerError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message="Lý do kết thúc phiên chưa được hỗ trợ.",
                    session_id=session_id,
                    field_errors={"reason": "Chỉ hỗ trợ student_requested."},
                    recovery_action="Gửi reason=student_requested để kết thúc sớm.",
                ),
            )
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            self._service.end_session(
                session_id=session_id,
                owner_token_hash=owner_hash,
                elapsed_seconds=elapsed_seconds,
            )
        except (
            SessionNotFoundError,
            SessionForbiddenError,
            SessionExpiredError,
            InvalidSessionStateError,
        ) as error:
            raise self._session_action_error(error, session_id) from error
        if self._evaluation_queue is not None:
            try:
                self._evaluation_queue.resume_session(session_id)
            except Exception:
                logger.exception("Could not resume evaluation jobs after ending session early.")

    @staticmethod
    def _session_action_error(error: Exception, session_id: SessionId) -> ApiControllerError:
        if isinstance(error, SessionNotFoundError):
            code = ErrorCode.SESSION_NOT_FOUND
            http_status = status.HTTP_404_NOT_FOUND
            message = "Không tìm thấy phiên luyện tập yêu cầu."
            recovery = "Mở phiên mới từ màn hình bắt đầu."
        elif isinstance(error, SessionForbiddenError):
            code = ErrorCode.SESSION_FORBIDDEN
            http_status = status.HTTP_403_FORBIDDEN
            message = "Phiên luyện tập này không thuộc trình duyệt hiện tại."
            recovery = "Mở phiên của bạn hoặc bắt đầu phiên mới."
        elif isinstance(error, SessionExpiredError):
            code = ErrorCode.SESSION_EXPIRED
            http_status = status.HTTP_410_GONE
            message = "Phiên luyện tập đã hết hạn khả dụng."
            recovery = "Bắt đầu phiên luyện tập mới."
        else:
            code = ErrorCode.INVALID_STATE_TRANSITION
            http_status = status.HTTP_409_CONFLICT
            message = str(error)
            recovery = "Tải lại trạng thái phiên và gửi câu trả lời hiện tại."
        return ApiControllerError(
            http_status,
            ApiErrorResponse(
                error_code=code,
                message=message,
                retryable=False,
                session_id=session_id,
                recovery_action=recovery,
            ),
        )

    def submit_answer(
        self,
        session_id: SessionId,
        request_dto: SubmitAnswerRequest,
        *,
        owner_token: str | None,
    ) -> SubmitAnswerResponse:
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        question_ref = VersionedRef(
            QuestionId(request_dto.question_id),
            request_dto.question_version,
        )
        try:
            outcome = self._service.submit_answer(
                session_id=session_id,
                owner_token_hash=owner_hash,
                question_ref=question_ref,
                text=request_dto.text,
                client_submission_id=request_dto.client_submission_id,
                elapsed_seconds=request_dto.elapsed_seconds,
            )
        except SessionNotFoundError as error:
            raise ApiControllerError(
                status.HTTP_404_NOT_FOUND,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_NOT_FOUND,
                    message="Không tìm thấy phiên luyện tập để lưu câu trả lời.",
                    retryable=False,
                    session_id=session_id,
                    client_submission_id=request_dto.client_submission_id,
                    recovery_action="Sao chép nội dung đang nhập và mở phiên luyện tập mới.",
                ),
            ) from error
        except SessionForbiddenError as error:
            raise ApiControllerError(
                status.HTTP_403_FORBIDDEN,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_FORBIDDEN,
                    message="Bạn không có quyền gửi câu trả lời vào phiên này.",
                    retryable=False,
                    session_id=session_id,
                    client_submission_id=request_dto.client_submission_id,
                    recovery_action="Sao chép bản nháp trên màn hình và bắt đầu phiên mới.",
                ),
            ) from error
        except SessionExpiredError as error:
            raise ApiControllerError(
                status.HTTP_410_GONE,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_EXPIRED,
                    message="Phiên luyện tập đã hết hạn; câu trả lời chưa thể ghi vào phiên cũ.",
                    retryable=False,
                    session_id=session_id,
                    client_submission_id=request_dto.client_submission_id,
                    recovery_action="Giữ lại bản nháp trên trình duyệt và mở phiên mới.",
                ),
            ) from error
        except DuplicateSubmissionConflictError as error:
            existing = error.existing_answer
            raise ApiControllerError(
                status.HTTP_409_CONFLICT,
                ApiErrorResponse(
                    error_code=ErrorCode.SUBMISSION_CONFLICT,
                    message="Mã gửi bài (client_submission_id) đã được dùng cho một nội dung trả lời khác.",
                    retryable=False,
                    session_id=session_id,
                    answer_ref=AnswerRevisionRefDTO(
                        id=existing.id,
                        revision=existing.revision,
                    ),
                    client_submission_id=request_dto.client_submission_id,
                    recovery_action="Tải lại câu trả lời đã lưu hoặc tạo mã gửi mới khi gửi bản chỉnh sửa mới.",
                ),
            ) from error
        except InvalidSessionStateError as error:
            raise ApiControllerError(
                status.HTTP_409_CONFLICT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_STATE_TRANSITION,
                    message=str(error),
                    retryable=False,
                    session_id=session_id,
                    client_submission_id=request_dto.client_submission_id,
                    recovery_action="Tải lại trạng thái phiên hiện tại trước khi gửi tiếp.",
                ),
            ) from error
        except ValueError as error:
            raise ApiControllerError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message=str(error),
                    retryable=False,
                    session_id=session_id,
                    client_submission_id=request_dto.client_submission_id,
                    field_errors={"text": str(error)},
                ),
            ) from error

        if self._evaluation_queue is not None:
            try:
                self._evaluation_queue.enqueue(outcome.answer.ref)
            except Exception:
                logger.exception("Could not queue evaluation; the submitted answer remains saved.")
        return SubmitAnswerResponse(
            answer=_to_saved_answer_dto(outcome.answer),
            idempotent_replay=outcome.idempotent_replay,
            evaluation_status=outcome.evaluation_status,
        )

    def _snapshot_to_dto(self, snapshot: SessionSnapshot) -> SessionViewDTO:
        session = snapshot.session
        question_dto = (
            _to_question_prompt_dto(snapshot.current_question, snapshot.current_source)
            if snapshot.current_question is not None
            else None
        )
        answer_dto = (
            _to_saved_answer_dto(snapshot.current_answer)
            if snapshot.current_answer is not None
            else None
        )
        latest_eval_id = (
            snapshot.latest_evaluation.id
            if snapshot.latest_evaluation is not None
            else None
        )
        return SessionViewDTO(
            session_id=session.id,
            state=SchemaSessionState(session.state.value),
            role=session.role,
            level=session.level,
            language=session.language,
            track=session.track,
            session_kind=session.session_kind,
            blueprint_id=session.blueprint_id,
            jd_analysis_id=session.jd_analysis_id,
            selection_notice=session.selection_notice,
            slot_categories=snapshot.slot_categories,
            evaluation_timing=session.evaluation_timing,
            elapsed_seconds=session.elapsed_seconds,
            custom_title=session.custom_title,
            demo_mode_label=self._demo_mode_label,
            progress=SessionProgressDTO(
                current_index=session.current_index,
                total_questions=len(session.question_refs),
                answered_count=snapshot.answered_count,
                evaluated_count=snapshot.evaluated_count,
            ),
            current_question=question_dto,
            current_answer=answer_dto,
            current_draft=snapshot.current_draft,
            latest_evaluation_id=latest_eval_id,
        )


def register_api_exception_handlers(app: FastAPI) -> None:
    """Translate controller and `/api/*` validation errors into P04 ApiErrorResponse JSON."""

    @app.exception_handler(ApiControllerError)
    async def _handle_controller_error(
        _request: Request,
        exc: ApiControllerError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.payload.model_dump(mode="json"),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        field_errors: dict[str, str] = {}
        for err in exc.errors():
            loc_parts = [str(part) for part in err.get("loc", ()) if part != "body"]
            key = ".".join(loc_parts) if loc_parts else "request"
            field_errors[key] = err.get("msg", "Giá trị không hợp lệ.")
        payload = ApiErrorResponse(
            error_code=ErrorCode.INVALID_INPUT,
            message="Dữ liệu gửi lên không hợp lệ. Vui lòng kiểm tra lại các trường đánh dấu.",
            retryable=False,
            field_errors=field_errors,
            recovery_action="Chỉnh sửa trường dữ liệu chưa hợp lệ rồi gửi lại.",
        )
        if request.url.path.startswith("/api/"):
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                content=payload.model_dump(mode="json"),
            )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=payload.model_dump(mode="json"),
        )


def build_interview_router(controller: InterviewController) -> APIRouter:
    """Create the `/api/sessions` router bound to `controller`."""
    router = APIRouter(prefix="/api/sessions", tags=["sessions"])

    @router.post(
        "",
        response_model=SessionViewDTO,
        status_code=status.HTTP_201_CREATED,
    )
    def create_session_endpoint(
        payload: CreateSessionRequest,
        request: Request,
        response: Response,
    ) -> SessionViewDTO:
        token, created_new = ensure_owner_cookie_token(
            request.cookies.get(OWNER_COOKIE_NAME)
        )
        dto = controller.create_session(payload, owner_token=token)
        if created_new:
            apply_owner_cookie(response, token)
        return dto

    @router.get(
        "/{session_id}",
        response_model=SessionViewDTO,
        status_code=status.HTTP_200_OK,
    )
    def get_session_endpoint(
        session_id: str,
        request: Request,
    ) -> SessionViewDTO:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        return controller.get_session(SessionId(session_id), owner_token=owner_token)

    @router.post(
        "/{session_id}/answers",
        response_model=SubmitAnswerResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def submit_answer_endpoint(
        session_id: str,
        payload: SubmitAnswerRequest,
        request: Request,
        response: Response,
    ) -> SubmitAnswerResponse:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        result = controller.submit_answer(
            SessionId(session_id),
            payload,
            owner_token=owner_token,
        )
        if result.idempotent_replay:
            response.status_code = status.HTTP_200_OK
        return result

    @router.put("/{session_id}/draft", response_model=SaveDraftResponse)
    def save_draft_endpoint(
        session_id: str, payload: SaveDraftRequest, request: Request
    ) -> SaveDraftResponse:
        return controller.save_draft(
            SessionId(session_id), payload, owner_token=request.cookies.get(OWNER_COOKIE_NAME)
        )

    @router.post("/{session_id}/draft/discard", status_code=204)
    def discard_draft_endpoint(session_id: str, payload: DiscardDraftRequest, request: Request) -> Response:
        controller.discard_draft(
            SessionId(session_id), payload, owner_token=request.cookies.get(OWNER_COOKIE_NAME)
        )
        return Response(status_code=204)

    @router.post("/{session_id}/discard", status_code=204)
    def discard_session_endpoint(session_id: str, payload: DiscardDraftRequest, request: Request) -> Response:
        controller.discard_session(SessionId(session_id), payload, owner_token=request.cookies.get(OWNER_COOKIE_NAME))
        return Response(status_code=204)

    @router.post("/{session_id}/elapsed", response_model=RecordSessionElapsedResponse)
    def record_elapsed_endpoint(
        session_id: str, payload: RecordSessionElapsedRequest, request: Request
    ) -> RecordSessionElapsedResponse:
        return controller.record_elapsed(
            SessionId(session_id), payload, owner_token=request.cookies.get(OWNER_COOKIE_NAME)
        )

    @router.patch("/{session_id}/title", response_model=RenameSessionResponse)
    def rename_session_endpoint(
        session_id: str, payload: RenameSessionRequest, request: Request
    ) -> RenameSessionResponse:
        return controller.rename_session(
            SessionId(session_id), payload, owner_token=request.cookies.get(OWNER_COOKIE_NAME)
        )

    @router.post("/{session_id}/next", response_model=SessionViewDTO)
    def next_question_endpoint(
        session_id: str,
        payload: NextQuestionRequest,
        request: Request,
    ) -> SessionViewDTO:
        return controller.next_question(
            SessionId(session_id),
            payload,
            owner_token=request.cookies.get(OWNER_COOKIE_NAME),
        )

    return router


__all__ = [
    "ApiControllerError",
    "InterviewController",
    "OWNER_COOKIE_MAX_AGE",
    "OWNER_COOKIE_NAME",
    "apply_owner_cookie",
    "build_interview_router",
    "ensure_owner_cookie_token",
    "hash_owner_token",
    "port_owner_cookie_name",
    "register_api_exception_handlers",
]
