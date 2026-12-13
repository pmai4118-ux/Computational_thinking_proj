"""Owner-scoped reads for the comparison page and profile timeline."""
from typing import Annotated

from fastapi import APIRouter, Query, Request

from source.Control.repractice_controller import OWNER_COOKIE_NAME, handle, owner_hash
from source.service.comparison_service import ComparisonService


class ComparisonController:
    def __init__(self, service: ComparisonService):
        self.service = service

    def read(self, token, sid, answer_id=None, from_revision=None, to_revision=None, criterion_id=None):
        return handle(self.service.detail, owner_hash(token), sid, answer_id, from_revision, to_revision, criterion_id)

    def page(self, token, page=1, size=12):
        return handle(self.service.page, owner_hash(token), page, size)


def build_comparison_router(controller: ComparisonController):
    router = APIRouter(prefix="/api")

    @router.get("/sessions/{sid}/comparison")
    def comparison(sid: str, request: Request, answer_id: str | None = None,
                   from_revision: int | None = None, to_revision: int | None = None,
                   criterion_id: str | None = None):
        return controller.read(request.cookies.get(OWNER_COOKIE_NAME), sid, answer_id,
                               from_revision, to_revision, criterion_id)

    @router.get("/profile/comparisons")
    def timeline(request: Request, page: Annotated[int, Query(ge=1, le=1000000)] = 1,
                 size: Annotated[int, Query(ge=1, le=50)] = 12):
        return controller.page(request.cookies.get(OWNER_COOKIE_NAME), page, size)
    return router
