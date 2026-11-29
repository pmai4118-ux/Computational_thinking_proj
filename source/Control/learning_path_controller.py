"""Public link catalog and anonymous-owner learning-plan orchestration."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from source.Control.interview_controller import OWNER_COOKIE_NAME, hash_owner_token
from source.Model.learning_path import LearningPlanRequest
from source.Model.repositories.interfaces import RepositoryError
from source.service.competency_profile_service import CompetencyProfileService
from source.service.learning_path_service import LearningPathService


def build_learning_path_router(service: LearningPathService, profile_service: CompetencyProfileService) -> APIRouter:
    router = APIRouter(prefix="/api/learning-paths", tags=["learning paths"])

    @router.get("/catalog")
    def catalog(track: str | None = None, language: Literal["java", "python"] | None = None) -> dict:
        target_lang = language or ("python" if track and "python" in track.lower() else None)
        cat = service.get_catalog(target_lang)
        return cat.model_dump(mode="json")

    @router.get("/markdown")
    def markdown(track: str | None = None, language: Literal["java", "python"] | None = None) -> Response:
        # Generated from the same catalog; never execute or fetch remote resources.
        from source.service.learning_path_export import catalog_markdown
        target_lang = language or ("python" if track and "python" in track.lower() else "java")
        cat = service.get_catalog(target_lang)
        return Response(
            catalog_markdown(cat),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{target_lang}-backend-roadmap.md"'},
        )

    @router.post("/plan")
    def plan(payload: LearningPlanRequest, request: Request, language: Literal["java", "python"] | None = None) -> dict:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        entries = ()
        profile_warning = None
        if payload.use_profile and owner_token:
            try:
                entries = profile_service.refresh(hash_owner_token(owner_token))
            except RepositoryError:
                profile_warning = "Chưa đọc được hồ sơ; đã giữ lựa chọn và tạo kế hoạch theo mục tiêu bạn xác nhận."
        try:
            result = service.plan(payload, entries, technology=language or payload.technology)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        if profile_warning:
            result["warnings"].append(profile_warning)
        return result

    return router
