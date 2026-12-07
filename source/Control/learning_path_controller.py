"""Learning-plan orchestration, active plan retrieval, and progress persistence."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, Callable, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from source.Control.interview_controller import (
    OWNER_COOKIE_NAME,
    apply_owner_cookie,
    ensure_owner_cookie_token,
    hash_owner_token,
)
from source.Model.learning_path import LearningPlanRequest, SavedLearningPlanRecord
from source.Model.repositories.interfaces import RepositoryError
from source.Model.repositories.learning_path_repository import LearningPathRepository
from source.service.competency_profile_service import CompetencyProfileService
from source.service.learning_path_service import LearningPathService


class LearningProgressUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    language: Literal["java", "python"] = "python"
    catalog_version: str | None = Field(default=None, max_length=64)
    item_key: str | None = Field(default=None, min_length=1, max_length=160)
    lesson_id: str | None = Field(default=None, min_length=1, max_length=64)
    completed: bool = True
    completed_item_keys: tuple[str, ...] | None = Field(default=None, max_length=200)
    completed_lesson_ids: tuple[str, ...] | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def require_item_or_batch(self) -> LearningProgressUpdateRequest:
        resolved_item_key = self.item_key
        if resolved_item_key is None and self.lesson_id is not None:
            cleaned_lid = self.lesson_id.strip()
            resolved_item_key = (
                cleaned_lid if cleaned_lid.startswith("lesson:") else f"lesson:{cleaned_lid}"
            )
            object.__setattr__(self, "item_key", resolved_item_key)
        resolved_batch = self.completed_item_keys
        if resolved_batch is None and resolved_item_key is None and self.completed_lesson_ids is not None:
            resolved_batch = tuple(
                lid.strip() if lid.strip().startswith("lesson:") else f"lesson:{lid.strip()}"
                for lid in self.completed_lesson_ids
                if lid and lid.strip()
            )
            object.__setattr__(self, "completed_item_keys", resolved_batch)
        if resolved_item_key is None and resolved_batch is None:
            raise ValueError("Cần cung cấp item_key hoặc danh sách completed_item_keys.")
        if resolved_batch is not None:
            for key in resolved_batch:
                if not key or not key.strip() or len(key) > 160:
                    raise ValueError("Khóa tiến độ học tập không hợp lệ.")
        return self


class LearningPathController:
    """Coordinates catalog export, personalized plan generation, and progress persistence."""

    def __init__(
        self,
        service: LearningPathService,
        profile_service: CompetencyProfileService,
        *,
        learning_path_repo: LearningPathRepository | None = None,
        jd_seed_resolver: Callable[[str, str], dict[str, Any] | None] | None = None,
    ) -> None:
        self._service = service
        self._profile_service = profile_service
        self._learning_path_repo = learning_path_repo
        self._jd_seed_resolver = jd_seed_resolver

    @property
    def _repo(self) -> LearningPathRepository | None:
        return self._learning_path_repo or self._service.learning_path_repo

    @property
    def _seed_resolver(self) -> Callable[[str, str], dict[str, Any] | None] | None:
        return self._jd_seed_resolver or self._service.jd_seed_resolver

    def get_catalog(
        self,
        *,
        track: str | None = None,
        language: Literal["java", "python"] | None = None,
    ) -> dict[str, Any]:
        target_lang = language or ("python" if track and "python" in track.lower() else None)
        cat = self._service.get_catalog(target_lang)
        return cat.model_dump(mode="json")

    def get_markdown(
        self,
        *,
        track: str | None = None,
        language: Literal["java", "python"] | None = None,
    ) -> Response:
        from source.service.learning_path_export import catalog_markdown

        target_lang = language or ("python" if track and "python" in track.lower() else "java")
        cat = self._service.get_catalog(target_lang)
        return Response(
            catalog_markdown(cat),
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{target_lang}-backend-roadmap.md"'
            },
        )

    def create_plan(
        self,
        payload: LearningPlanRequest,
        *,
        owner_token: str | None,
        language: Literal["java", "python"] | None = None,
    ) -> dict[str, Any]:
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        entries = ()
        profile_warning: str | None = None
        if payload.use_profile and owner_hash:
            try:
                entries = self._profile_service.refresh(owner_hash)
            except RepositoryError:
                profile_warning = (
                    "Chưa đọc được hồ sơ; đã giữ lựa chọn và tạo kế hoạch theo mục tiêu bạn xác nhận."
                )

        jd_seed = None
        resolver = self._seed_resolver
        if payload.jd_analysis_id and resolver is not None:
            try:
                raw_seed = resolver(payload.jd_analysis_id, owner_hash)
                jd_seed = raw_seed.to_dict() if hasattr(raw_seed, "to_dict") else raw_seed
            except Exception:
                jd_seed = None

        repo = self._repo
        stored_keys: tuple[str, ...] = ()
        prelim_lang = language or payload.technology
        if prelim_lang is None and jd_seed and jd_seed.get("recommended_language"):
            prelim_lang = str(jd_seed["recommended_language"])
        if repo is not None and owner_hash:
            probe_lang = (
                "python"
                if (prelim_lang and prelim_lang.lower() in ("python", "python_backend", "py"))
                or any(
                    lid.startswith("PY")
                    for lid in (*payload.target_lesson_ids, *payload.completed_lesson_ids)
                )
                else "java"
            )
            probe_cat = self._service.get_catalog(probe_lang)
            try:
                stored_keys = tuple(
                    item.item_key
                    for item in repo.list_completed_items(
                        owner_hash,
                        language=probe_lang,
                        catalog_version=probe_cat.version,
                    )
                )
            except RepositoryError:
                stored_keys = ()

        try:
            result = self._service.plan(
                payload,
                entries,
                technology=language or payload.technology,
                owner_token_hash=owner_hash,
                jd_seed=jd_seed,
                completed_item_keys=stored_keys,
            )
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

        if profile_warning:
            result["warnings"].append(profile_warning)

        if repo is not None and owner_hash:
            resolved_lang: Literal["python", "java"] = (
                "python" if result.get("language") == "python" else "java"
            )
            cat_version = str(result["catalog_version"])
            now = datetime.now(UTC)
            try:
                for lid in payload.completed_lesson_ids:
                    repo.set_item_completed(
                        owner_token_hash=owner_hash,
                        language=resolved_lang,
                        catalog_version=cat_version,
                        item_key=f"lesson:{lid}",
                        completed=True,
                        completed_at=now,
                    )
                saved = repo.save_active_plan(
                    SavedLearningPlanRecord(
                        id=f"lplan.{uuid4().hex[:12]}",
                        owner_token_hash=owner_hash,
                        language=resolved_lang,
                        catalog_version=cat_version,
                        jd_analysis_id=payload.jd_analysis_id,
                        request_payload=payload.model_dump(mode="json"),
                        plan_payload=result,
                        is_active=True,
                        created_at=now,
                        updated_at=now,
                    )
                )
                result["plan_id"] = saved.id
            except RepositoryError:
                result["warnings"].append(
                    "Chưa lưu được bản kế hoạch lên máy chủ; kết quả tính toán hiện tại vẫn giữ nguyên."
                )

        return result

    def get_active_plan(
        self,
        *,
        owner_token: str | None,
        language: Literal["java", "python"] | None = None,
    ) -> dict[str, Any]:
        repo = self._repo
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        if repo is None or not owner_hash:
            return {
                "has_active_plan": False,
                "plan_id": None,
                "language": language,
                "catalog_version": None,
                "jd_analysis_id": None,
                "completed_item_keys": [],
                "active_plan": None,
            }

        saved = repo.get_active_plan(owner_hash, language=language)
        if saved is None:
            if language is not None:
                cat = self._service.get_catalog(language)
                keys = [
                    item.item_key
                    for item in repo.list_completed_items(
                        owner_hash,
                        language=language,
                        catalog_version=cat.version,
                    )
                ]
                return {
                    "has_active_plan": False,
                    "plan_id": None,
                    "language": language,
                    "catalog_version": cat.version,
                    "jd_analysis_id": None,
                    "completed_item_keys": keys,
                    "active_plan": None,
                }
            return {
                "has_active_plan": False,
                "plan_id": None,
                "language": None,
                "catalog_version": None,
                "jd_analysis_id": None,
                "completed_item_keys": [],
                "active_plan": None,
            }

        keys = [
            item.item_key
            for item in repo.list_completed_items(
                owner_hash,
                language=saved.language,
                catalog_version=saved.catalog_version,
            )
        ]
        refreshed = self._service.refresh_saved_plan_progress(
            plan_payload=saved.plan_payload,
            completed_item_keys=keys,
            language=saved.language,
        )
        return {
            "has_active_plan": True,
            "plan_id": saved.id,
            "language": saved.language,
            "catalog_version": saved.catalog_version,
            "jd_analysis_id": saved.jd_analysis_id,
            "completed_item_keys": keys,
            "active_plan": refreshed,
            "updated_at": saved.updated_at.isoformat(),
        }

    def _validate_progress_key(self, key: str, *, language: Literal["java", "python"]) -> str:
        cleaned = key.strip()
        cat = self._service.get_catalog(language)
        lesson_ids = {l.id for l in cat.lessons}
        if cleaned.startswith("lesson:"):
            lid = cleaned.removeprefix("lesson:")
            if lid not in lesson_ids:
                raise HTTPException(status_code=422, detail=f"Lesson ID không tồn tại: {lid}")
        elif cleaned.startswith(("PY", "JB")) and ":" not in cleaned and "-" not in cleaned and "." not in cleaned:
            if cleaned not in lesson_ids:
                raise HTTPException(status_code=422, detail=f"Lesson ID không tồn tại: {cleaned}")
        return cleaned

    def update_progress(
        self,
        payload: LearningProgressUpdateRequest,
        *,
        owner_token: str,
    ) -> dict[str, Any]:
        cat = self._service.get_catalog(payload.language)
        cat_version = payload.catalog_version or cat.version
        if payload.item_key is not None:
            validated_single = self._validate_progress_key(
                payload.item_key, language=payload.language
            )
        else:
            validated_single = None

        validated_batch: list[str] | None = None
        if payload.completed_item_keys is not None:
            validated_batch = [
                self._validate_progress_key(k, language=payload.language)
                for k in payload.completed_item_keys
            ]

        repo = self._repo
        if repo is None:
            fallback_keys = (
                sorted(set(validated_batch))
                if validated_batch is not None
                else ([validated_single] if (validated_single and payload.completed) else [])
            )
            return {
                "persisted": False,
                "language": payload.language,
                "catalog_version": cat_version,
                "completed_item_keys": fallback_keys,
                "active_plan": None,
            }

        owner_hash = hash_owner_token(owner_token)
        now = datetime.now(UTC)
        try:
            if validated_batch is not None:
                keys = list(
                    repo.replace_completed_items(
                        owner_token_hash=owner_hash,
                        language=payload.language,
                        catalog_version=cat_version,
                        item_keys=validated_batch,
                        completed_at=now,
                    )
                )
            else:
                assert validated_single is not None
                keys = list(
                    repo.set_item_completed(
                        owner_token_hash=owner_hash,
                        language=payload.language,
                        catalog_version=cat_version,
                        item_key=validated_single,
                        completed=payload.completed,
                        completed_at=now,
                    )
                )

            refreshed_plan: dict[str, Any] | None = None
            saved = repo.get_active_plan(owner_hash, language=payload.language)
            if saved is not None and saved.catalog_version == cat_version:
                refreshed_plan = self._service.refresh_saved_plan_progress(
                    plan_payload=saved.plan_payload,
                    completed_item_keys=keys,
                    language=payload.language,
                )
                repo.save_active_plan(
                    replace(
                        saved,
                        plan_payload=refreshed_plan,
                        updated_at=now,
                    )
                )
        except RepositoryError as error:
            raise HTTPException(
                status_code=503,
                detail="Chưa lưu được tiến độ học tập lên máy chủ; vui lòng thử lại.",
            ) from error

        return {
            "persisted": True,
            "language": payload.language,
            "catalog_version": cat_version,
            "completed_item_keys": keys,
            "active_plan": refreshed_plan,
        }


def build_learning_path_router(
    service: LearningPathService,
    profile_service: CompetencyProfileService,
    *,
    learning_path_repo: LearningPathRepository | None = None,
    jd_seed_resolver: Callable[[str, str], dict[str, Any] | None] | None = None,
    badge_refresh: Callable[[str | None], None] | None = None,
) -> APIRouter:
    controller = LearningPathController(
        service,
        profile_service,
        learning_path_repo=learning_path_repo,
        jd_seed_resolver=jd_seed_resolver,
    )
    router = APIRouter(prefix="/api/learning-paths", tags=["learning paths"])

    @router.get("/catalog")
    def catalog(
        track: str | None = None,
        language: Literal["java", "python"] | None = None,
    ) -> dict[str, Any]:
        return controller.get_catalog(track=track, language=language)

    @router.get("/markdown")
    def markdown(
        track: str | None = None,
        language: Literal["java", "python"] | None = None,
    ) -> Response:
        return controller.get_markdown(track=track, language=language)

    @router.get("/active")
    def active_plan(
        request: Request,
        language: Literal["java", "python"] | None = None,
    ) -> dict[str, Any]:
        return controller.get_active_plan(
            owner_token=request.cookies.get(OWNER_COOKIE_NAME),
            language=language,
        )

    @router.put("/progress")
    def update_progress(
        payload: LearningProgressUpdateRequest,
        request: Request,
        response: Response,
    ) -> dict[str, Any]:
        token, created = ensure_owner_cookie_token(request.cookies.get(OWNER_COOKIE_NAME))
        if created:
            apply_owner_cookie(response, token)
        result = controller.update_progress(payload, owner_token=token)
        if badge_refresh and getattr(request.state, "account_id", None):
            badge_refresh(token)
        return result

    @router.post("/plan")
    def plan(
        payload: LearningPlanRequest,
        request: Request,
        response: Response,
        language: Literal["java", "python"] | None = None,
    ) -> dict[str, Any]:
        raw_cookie = request.cookies.get(OWNER_COOKIE_NAME)
        if raw_cookie is None and controller._repo is not None:
            token, created = ensure_owner_cookie_token(None)
            if created:
                apply_owner_cookie(response, token)
            raw_cookie = token
        result = controller.create_plan(
            payload,
            owner_token=raw_cookie,
            language=language,
        )
        if badge_refresh and getattr(request.state, "account_id", None):
            badge_refresh(raw_cookie)
        return result

    return router


__all__ = [
    "LearningPathController",
    "LearningProgressUpdateRequest",
    "build_learning_path_router",
]
