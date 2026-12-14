"""Keep old bookmarks usable while the learning UI is retired."""

from fastapi import APIRouter
from fastapi.responses import RedirectResponse


def build_learning_pages_router() -> APIRouter:
    router = APIRouter(tags=["pages"])

    @router.get("/learning-path", include_in_schema=False)
    def learning_path_bookmark() -> RedirectResponse:
        return RedirectResponse("/dashboard", status_code=303)

    return router
